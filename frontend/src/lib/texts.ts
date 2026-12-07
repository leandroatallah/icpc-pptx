import { getFirebaseAuth } from "./firebase";
import type { TextCatalogEntry } from "./types";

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

export interface TextContent {
  id: string;
  title: string;
  body: string;
  subtitle: string;
  updated_at: string;
}

interface LocalText {
  code?: string;
  id?: string;
  title: string;
  body?: string;
  subtitle?: string;
}

let localCache: LocalText[] | null = null;

async function loadLocalTexts(): Promise<LocalText[]> {
  if (localCache) return localCache;
  const res = await fetch(`${import.meta.env.BASE_URL}data/texts.json`);
  if (!res.ok) throw new Error(`Backup offline indisponível (${res.status})`);
  const raw = (await res.json()) as LocalText[];
  localCache = Array.isArray(raw) ? raw : [];
  return localCache;
}

function localCode(e: LocalText): string {
  return String(e.code ?? e.id ?? "").toUpperCase();
}

function localBody(e: LocalText): string {
  return String(e.body ?? "");
}

function localFold(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

export async function searchTexts(query: string, limit = 8): Promise<TextCatalogEntry[]> {
  try {
    const res = await fetch(`/api/texts?q=${encodeURIComponent(query)}&limit=${limit}`);
    if (res.ok) {
      const items = (await res.json()) as Array<{ id: string; title: string }>;
      if (Array.isArray(items) && items.length > 0) {
        return items.map((e) => ({ id: e.id, title: e.title }));
      }
    }
  } catch {
    // backend offline: fall through to local JSON backup
  }
  const all = await loadLocalTexts();
  const q = localFold(query.trim());
  const hits = (q
    ? all.filter(
        (e) =>
          localFold(e.title).includes(q) ||
          localFold(localBody(e)).includes(q) ||
          localFold(localCode(e)).includes(q),
      )
    : all
  ).slice(0, limit);
  return hits.map((e) => ({ id: localCode(e), title: e.title }));
}

export async function loadText(code: string): Promise<TextContent> {
  try {
    const res = await fetch(`/api/texts/${encodeURIComponent(code)}`);
    if (res.ok) return (await res.json()) as TextContent;
  } catch {
    // backend offline: fall through to local JSON backup
  }
  const all = await loadLocalTexts();
  const want = code.trim().toUpperCase();
  const hit = all.find((e) => localCode(e) === want);
  if (!hit) throw new Error(`Texto não encontrado (${code})`);
  const body = localBody(hit);
  return {
    id: localCode(hit),
    title: hit.title,
    body,
    subtitle: String(hit.subtitle ?? ""),
    updated_at: "",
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
  /** Non-fatal per-collection failures reported by the backend. */
  warnings?: string[];
}

/** Único ponto de sync cloud↔local. Exige login (idToken). */
export async function syncTexts(): Promise<SyncResult> {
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

export async function saveText(
  code: string,
  data: { title: string; body: string; subtitle: string },
): Promise<{ offline: boolean }> {
  const token = await currentIdToken();
  const res = await fetch(`/api/texts/${encodeURIComponent(code)}`, {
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
