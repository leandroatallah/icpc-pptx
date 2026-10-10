#!/usr/bin/env python3
"""Build the PDF→config prompt and emit it to stdout.

Load the shared frontend prompt template so ``make pdf-to-prompt`` can run from
repo root using only Python and the checked-in song catalog.

On macOS the prompt is also copied to the clipboard (pbcopy) so the user can
paste it directly into the LLM UI.

Usage:
    python backend/pdf_to_prompt.py  # no PDF or other input required; prints prompt and copies on macOS
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = REPO_ROOT / "frontend"


def _resolve_songs_json() -> Path:
    """Find the songs JSON the prompt should embed (same source of truth as the
    backend's fallback and the frontend's offline catalog)."""
    candidates = [
        REPO_ROOT / "data" / "songs.json",
        REPO_ROOT / "frontend" / "public" / "data" / "songs.json",
    ]
    for p in candidates:
        if p.is_file():
            return p
    raise FileNotFoundError(
        "Não achei data/songs.json. Execute `make export-songs-json` primeiro."
    )


def _load_catalog() -> list[dict]:
    songs = json.loads(_resolve_songs_json().read_text(encoding="utf-8"))
    out: list[dict] = []
    for e in songs:
        code = str(e.get("code", e.get("id", ""))).strip().upper()
        title = str(e.get("title", ""))
        lyrics = str(e.get("lyrics_text", e.get("lyrics", "")))
        if code and title:
            out.append({"code": code, "title": title, "lyrics_text": lyrics})
    return out


def _song_list(catalog: list[dict]) -> str:
    lines = ["# Registered songs (code → title)", ""]
    for s in catalog:
        lines.append(f"- **{s['code']}** — {s['title']}")
    lines.extend(("", f"Total: {len(catalog)} registered songs."))
    return "\n".join(lines)


def main() -> int:
    if len(sys.argv) > 1:
        print(
            "Uso: python backend/pdf_to_prompt.py "
            "(não recebe PDF; forneça o arquivo separadamente ao LLM externo).",
            file=sys.stderr,
        )
        return 2

    pdf_text = (
        "Attach or provide the reunion PDF alongside this prompt. "
        "Read the PDF directly; its layout may vary, so infer its structure from the content. "
        "No separate extracted-text file is required."
    )
    catalog = _load_catalog()

    song_list = _song_list(catalog)
    catalog_json = json.dumps(catalog, ensure_ascii=False, indent=2)

    # Re-use the same template the frontend uses, so prompt + UI stay in sync.
    template_path = FRONTEND_DIR / "src" / "lib" / "pdfToConfigPrompt.ts"
    if not template_path.is_file():
        print(
            f"❌ Template não encontrado: {template_path}",
            file=sys.stderr,
        )
        return 1

    raw = template_path.read_text(encoding="utf-8")
    # The template is a TS module exporting a default string literal. Extract the
    # string content between the first backtick after "export default `" and the
    # closing backtick that ends the literal.
    marker = "export default `"
    start = raw.find(marker)
    if start == -1:
        print("❌ Não consegui achar o template no arquivo.", file=sys.stderr)
        return 1
    start += len(marker)
    # Find the closing backtick: the literal ends at the last backtick before the
    # final semicolon/trailing code. We scan from the end for a backtick followed
    # by optional whitespace/newlines then "`;" or end-of-significant-content.
    # Simpler: the template literal is the whole rest of the file after the marker
    # up to the closing backtick that is followed by ";\n".
    end_marker = "`;"
    end = raw.rfind(end_marker, start)
    if end == -1:
        print("❌ Não consegui achar o fechamento do template.", file=sys.stderr)
        return 1
    # Backticks are escaped in the TypeScript template literal; restore them
    # for the standalone prompt emitted by this Python CLI.
    prompt_template = raw[start:end].replace("\\`", "`")

    prompt = (
        prompt_template.replace("<PDF_TEXT_PLACEHOLDER>", pdf_text)
        .replace("<SONG_LIST_PLACEHOLDER>", song_list)
        .replace("<CATALOG_JSON_PLACEHOLDER>", catalog_json)
    )

    # Emit only the prompt to stdout, so shell redirection remains useful.
    print(prompt)

    # macOS clipboard.
    if sys.platform == "darwin":
        try:
            proc = subprocess.run(
                ["pbcopy"],
                input=prompt.encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            if proc.returncode == 0:
                print("\n✅ Prompt copiado para a área de transferência.", file=sys.stderr)
            else:
                print(
                    f"\n⚠️ pbcopy falhou (exit {proc.returncode}); o prompt foi impresso acima.",
                    file=sys.stderr,
                )
        except OSError as exc:
            print(
                f"\n⚠️ Não consegui copiar para a área de transferência ({exc}); "
                "o prompt foi impresso acima.",
                file=sys.stderr,
            )

    # Stats go to stderr so they do not pollute redirected prompt output.
    print(
        f"\n📊 Prompt: {len(prompt):,} chars | "
        f"catálogo: {len(catalog)} cânticos | PDF: fornecido separadamente ao LLM",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
