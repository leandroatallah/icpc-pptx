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

interface LocalSong {
  code?: string;
  id?: string | number;
  title: string;
  lyrics_text?: string;
  lyrics?: string;
  is_child?: boolean;
  isKids?: boolean;
}

let localCache: LocalSong[] | null = null;

async function loadLocalSongs(): Promise<LocalSong[]> {
  if (localCache) return localCache;
  const res = await fetch(`${import.meta.env.BASE_URL}data/songs.json`);
  if (!res.ok) throw new Error(`Backup offline indisponível (${res.status})`);
  const raw = (await res.json()) as LocalSong[];
  localCache = Array.isArray(raw) ? raw : [];
  return localCache;
}

function localCode(e: LocalSong): string {
  return String(e.code ?? e.id ?? "").toUpperCase();
}

function localLyrics(e: LocalSong): string {
  return String(e.lyrics_text ?? e.lyrics ?? "");
}

function localFold(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

export async function searchSongs(query: string, limit = 8): Promise<SongCatalogEntry[]> {
  try {
    const res = await fetch(`/api/songs?q=${encodeURIComponent(query)}&limit=${limit}`);
    if (res.ok) {
      const items = (await res.json()) as Array<{ id: string; title: string; isKids?: boolean }>;
      if (Array.isArray(items) && items.length > 0) {
        return items.map((e) => ({ id: e.id, title: e.title }));
      }
    }
  } catch {
    // backend offline: fall through to local JSON backup
  }
  const all = await loadLocalSongs();
  const q = localFold(query.trim());
  const hits = (q
    ? all.filter(
        (e) =>
          localFold(e.title).includes(q) ||
          localFold(localLyrics(e)).includes(q) ||
          localCode(e).toLowerCase() === q,
      )
    : all
  ).slice(0, limit);
  return hits.map((e) => ({ id: localCode(e), title: e.title }));
}

export async function loadLyrics(code: string): Promise<SongLyrics> {
  try {
    const res = await fetch(`/api/songs/${encodeURIComponent(code)}`);
    if (res.ok) return (await res.json()) as SongLyrics;
  } catch {
    // backend offline: fall through to local JSON backup
  }
  const all = await loadLocalSongs();
  const want = code.trim().toUpperCase();
  const hit = all.find((e) => localCode(e) === want);
  if (!hit) throw new Error(`Cântico não encontrado (${code})`);
  const lyrics_text = localLyrics(hit);
  return {
    id: localCode(hit),
    title: hit.title,
    isKids: Boolean(hit.is_child ?? hit.isKids ?? localCode(hit).startsWith("C")),
    lyrics_text,
    paragraphs: lyrics_text
      .split("\n\n")
      .map((p) => p.trim())
      .filter(Boolean),
  };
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
