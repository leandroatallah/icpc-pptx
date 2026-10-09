import { getFirebaseAuth } from "./firebase";
import type { SongCatalogEntry } from "./types";

/** Lançado quando backend rejeita idToken: sessão local derrubada. */
export class AuthExpiredError extends Error {}

/** Encerra sessão local. Chamado em todo 401 de endpoint autenticado. */
export async function forceSignOut(): Promise<void> {
  try {
    await getFirebaseAuth()?.signOut();
  } catch {
    // sem auth configurado: nada a encerrar
  }
}

export interface SongLyrics {
  id: string;
  title: string;
  isKids: boolean;
  lyrics_text: string;
  paragraphs: string[];
}

export async function searchSongs(query: string, limit = 8): Promise<SongCatalogEntry[]> {
  const res = await fetch(`/api/songs?q=${encodeURIComponent(query)}&limit=${limit}`);
  if (!res.ok) throw new Error(`Busca falhou (${res.status})`);
  const items = (await res.json()) as Array<{ id: string; title: string; isKids?: boolean }>;
  return items.map((e) => ({ id: e.id, title: e.title }));
}

export async function loadLyrics(code: string): Promise<SongLyrics> {
  const res = await fetch(`/api/songs/${encodeURIComponent(code)}`);
  if (!res.ok) throw new Error(`Cântico não encontrado (${res.status})`);
  return (await res.json()) as SongLyrics;
}

async function currentIdToken(): Promise<string | null> {
  const auth = getFirebaseAuth();
  if (!auth?.currentUser) return null;
  return auth.currentUser.getIdToken();
}

export interface SyncResult {
  pulled: number;
  pushed: number;
  pending: number;
}

/** Único ponto de sync cloud↔local. Exige login (idToken). */
export async function syncNow(): Promise<SyncResult> {
  const token = await currentIdToken();
  const res = await fetch("/api/sync", {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (res.status === 401) {
    await forceSignOut();
    throw new AuthExpiredError("Sessão expirada. Entre de novo.");
  }
  if (res.status === 503) {
    let detail = "";
    try {
      const body = await res.json();
      detail = typeof body?.detail === "string" ? body.detail : "";
    } catch {
      // keep generic
    }
    throw new Error(detail || "Firestore inacessível (offline?)");
  }
  if (!res.ok) throw new Error(`Falha ao sincronizar (${res.status})`);
  return (await res.json()) as SyncResult;
}

export async function saveSong(
  code: string,
  data: { title: string; lyrics_text: string },
): Promise<{ offline: boolean }> {
  const token = await currentIdToken();
  const res = await fetch(`/api/songs/${encodeURIComponent(code)}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(data),
  });
  if (res.status === 401) {
    await forceSignOut();
    throw new AuthExpiredError("Sessão expirada. Entre de novo.");
  }
  if (!res.ok) {
    let detail = "";
    try {
      const body = await res.json();
      detail = typeof body?.detail === "string" ? body.detail : "";
    } catch {
      // keep generic
    }
    throw new Error(detail || `Falha ao salvar (${res.status})`);
  }
  const body = (await res.json()) as { offline?: boolean };
  return { offline: body.offline === true };
}
