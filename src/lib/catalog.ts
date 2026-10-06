import type { SongCatalogEntry } from "./types";

let cache: SongCatalogEntry[] | null = null;

export async function loadCatalog(): Promise<SongCatalogEntry[]> {
  if (cache) return cache;
  const res = await fetch(`${import.meta.env.BASE_URL}data/songs.mock.json`);
  if (!res.ok) throw new Error(`Falha ao carregar catálogo (${res.status})`);
  cache = (await res.json()) as SongCatalogEntry[];
  return cache;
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
