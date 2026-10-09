import type { SongCatalogEntry } from "./types";

let cache: SongCatalogEntry[] | null = null;

export function clearCatalogCache(): void {
  cache = null;
}

export async function loadCatalog(): Promise<SongCatalogEntry[]> {
  if (cache) return cache;
  try {
    const api = await fetch("/api/catalog");
    if (api.ok) {
      const items = (await api.json()) as Array<{ id: number | string; title: string }>;
      if (Array.isArray(items) && items.length > 0) {
        cache = items.map((e) => ({ id: e.id, title: e.title }));
        return cache;
      }
    }
  } catch {
    // backend offline (static hosting): fall back to bundled mock
  }
  // Full JSON backup (with lyrics for offline browsing) first, legacy titles-only mock last.
  for (const file of ["data/songs.json", "data/songs.mock.json"]) {
    try {
      const res = await fetch(`${import.meta.env.BASE_URL}${file}`);
      if (!res.ok) continue;
      const raw = (await res.json()) as Array<{
        id?: number | string;
        code?: string;
        title: string;
      }>;
      if (Array.isArray(raw) && raw.length > 0) {
        cache = raw.map((e) => ({
          id: e.code ?? e.id ?? "",
          title: e.title,
        })) as SongCatalogEntry[];
        return cache;
      }
    } catch {
      // try next fallback file
    }
  }
  throw new Error("Falha ao carregar catálogo offline");
}

/** Lowercase + strip diacritics so "tres" matches "Três". */
export function fold(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

export function searchCatalog(
  catalog: SongCatalogEntry[],
  query: string,
  limit = 8,
): SongCatalogEntry[] {
  const q = fold(query.trim());
  if (!q) return catalog.slice(0, limit);
  return catalog
    .filter(
      (e) =>
        fold(e.title).includes(q) ||
        String(e.id).toLowerCase() === q,
    )
    .slice(0, limit);
}
