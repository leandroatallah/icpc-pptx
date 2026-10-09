"""Regenerate frontend mock catalog from the real Canticos PPTX.

Usage (from repo root):
    python backend/catalog_to_json.py
    python backend/catalog_to_json.py --check   # CI: fail if mock is stale

Keeps the mock shape [{id, title}] so offline fallback keeps working.
IDs are numeric song numbers; the app disambiguates adult/kids via isKids.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from pptx import Presentation  # noqa: E402

from operations.catalog_handler import CatalogHandler  # noqa: E402
from paths import resource_path  # noqa: E402

MOCK_PATH = BACKEND_DIR.parent / "frontend" / "public" / "data" / "songs.mock.json"


def build_entries() -> list[dict]:
    prs = Presentation(str(resource_path("data/ICPC_Canticos.pptx")))
    catalog = CatalogHandler(prs)._catalog
    entries = []
    for code in sorted(catalog.songs.keys()):
        song = catalog.songs[code]
        entries.append({"id": int(code[1:]), "title": song.title})
    return entries


def main() -> None:
    check_only = "--check" in sys.argv
    entries = build_entries()
    payload = json.dumps(entries, ensure_ascii=False, indent=2) + "\n"
    if check_only:
        current = MOCK_PATH.read_text(encoding="utf-8") if MOCK_PATH.exists() else ""
        if current != payload:
            print(f"STALE: {MOCK_PATH} differs from real catalog ({len(entries)} songs). Run catalog_to_json.py.")
            raise SystemExit(1)
        print(f"OK: mock in sync ({len(entries)} songs).")
        return
    MOCK_PATH.write_text(payload, encoding="utf-8")
    print(f"Wrote {len(entries)} songs -> {MOCK_PATH}")


if __name__ == "__main__":
    main()
