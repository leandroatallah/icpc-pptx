/**
 * Build the PDF→config prompt with the live registered-song catalog embedded.
 *
 * The prompt template lives in ./pdfToConfigPrompt.ts as a markdown-ish string
 * with two placeholders:
 *   <SONG_LIST_PLACEHOLDER>  – short catalog summary (code + title) for the
 *                               "registered songs catalog" section header.
 *   <CATALOG_JSON_PLACEHOLDER> – full catalog JSON (code, title, lyrics_text)
 *                               for the LLM to match lyrics against.
 *
 * Both are filled from the same source of truth so the prompt never drifts from
 * the real database.
 */

export interface PdfToConfigPromptInput {
  /** Raw text extracted from the PDF (reunião service order + song lyrics). */
  pdfText: string;
}

/**
 * Registered-song catalog source for the prompt.
 *
 * Keep in sync with the real catalog:
 *  - Frontend catalog:  GET /api/catalog  →  [{ id: code, title }]
 *  - Full lyrics:       backend songs_store (SQLite replica of Firestore),
 *                       fallback data/songs.json
 *
 * For the prompt we need the FULL catalog with lyrics (not just id+title),
 * because the LLM matches PDF lyrics against registered lyrics.
 *
 * By default this reads from the bundled data/songs.json (the same file the
 * backend falls back to). In production you may pass a preloaded array (e.g.
 * fetched from GET /api/songs?limit=1000) to avoid the extra file read.
 */
export async function buildPdfToConfigPrompt(
  input: PdfToConfigPromptInput,
  catalogFull?: Array<{ code: string; title: string; lyrics_text: string }>,
): Promise<string> {
  const catalog = catalogFull ?? (await loadCatalogFull());
  const songList = catalogToSongList(catalog);
  const catalogJson = JSON.stringify(catalog, null, 2);

  const { default: template } = await import("./pdfToConfigPrompt.ts");

  return template
    .replace("<SONG_LIST_PLACEHOLDER>", songList)
    .replace("<CATALOG_JSON_PLACEHOLDER>", catalogJson)
    .replace("<PDF_TEXT_PLACEHOLDER>", input.pdfText);
}

/** Short human-readable catalog summary (code → title) for the prompt header. */
function catalogToSongList(catalog: Array<{ code: string; title: string }>): string {
  const lines = ["# Registered songs (code → title)", ""];
  for (const s of catalog) {
    lines.push(`- **${s.code}** — ${s.title}`);
  }
  lines.push(
    "",
    `Total: ${catalog.length} registered songs. Codes follow the pattern A1–A57 (adult), C1–C12 (children) and CPC001–CPC175 (songbook).`,
  );
  return lines.join("\n");
}

async function loadCatalogFull(): Promise<
  Array<{ code: string; title: string; lyrics_text: string }>
> {
  // Prefer the same JSON backup the backend uses (data/songs.json). This is the
  // canonical offline copy of the SQLite replica and is always in sync after a
  // seed/export run.
  const fallback = ["data/songs.json", "frontend/public/data/songs.json"];

  // Node path first (works in SSR/CLI): read from the project filesystem.
  // Resolve relative to the repo root (one level up from frontend/).
  try {
    const fs = await import("node:fs");
    const path = await import("node:path");
    const repoRoot = path.resolve();
    // If we're inside frontend/, step up to repo root.
    const baseDir = fs.existsSync(path.resolve("package.json")) &&
                    !fs.existsSync(path.resolve("../package.json"))
                      ? repoRoot
                      : path.dirname(repoRoot);
    for (const file of fallback) {
      // Try both relative-to-frontend and relative-to-repo-root.
      for (const rel of [file, path.join("..", file)]) {
        const p = path.resolve(baseDir, rel);
        if (!fs.existsSync(p)) continue;
        const raw = JSON.parse(fs.readFileSync(p, "utf-8")) as Array<{
          code?: string;
          id?: string;
          title?: string;
          lyrics_text?: string;
          lyrics?: string;
        }>;
        if (!Array.isArray(raw) || raw.length === 0) continue;
        return raw
          .map((e) => ({
            code: String(e.code ?? e.id ?? "").toUpperCase(),
            title: String(e.title ?? ""),
            lyrics_text: String(e.lyrics_text ?? e.lyrics ?? ""),
          }))
          .filter((e) => e.code && e.title);
      }
    }
  } catch {
    // not a Node environment — fall through to browser fetch path
  }

  // Browser path: fetch the bundled JSON via the Vite dev server / base URL.
  for (const file of fallback) {
    try {
      const base =
        typeof import.meta !== "undefined"
          ? String((import.meta as { env?: { BASE_URL?: string } }).env?.BASE_URL ?? "")
          : "";
      const res = await fetch(`${base}${file}`);
      if (!res.ok) continue;
      const raw = (await res.json()) as Array<{
        code?: string;
        id?: string;
        title?: string;
        lyrics_text?: string;
        lyrics?: string;
      }>;
      if (!Array.isArray(raw) || raw.length === 0) continue;
      return raw
        .map((e) => ({
          code: String(e.code ?? e.id ?? "").toUpperCase(),
          title: String(e.title ?? ""),
          lyrics_text: String(e.lyrics_text ?? e.lyrics ?? ""),
        }))
        .filter((e) => e.code && e.title);
    } catch {
      // try next fallback
    }
  }
  throw new Error("Não foi possível carregar o catálogo de cânticos para o prompt.");
}
