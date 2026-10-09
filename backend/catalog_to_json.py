"""Regenerate frontend mock catalog from the JSON song backup.

Usage (from repo root):
    python backend/catalog_to_json.py
    python backend/catalog_to_json.py --check   # CI: fail if mock is stale

Keeps the mock shape [{id, title}] so offline fallback keeps working.
IDs are catalog codes (A23/C3); numeric legacy ids still accepted by the app.
Source: data/songs.json (git-tracked backup), never the removed PPTX archive.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from paths import resource_path  # noqa: E402

MOCK_PATH = BACKEND_DIR.parent / "frontend" / "public" / "data" / "songs.mock.json"


def build_entries() -> list[dict]:
    backup = resource_path("data/songs.json")
    entries = json.loads(backup.read_text(encoding="utf-8"))
    out = []
    for e in sorted(entries, key=lambda x: str(x.get("code", x.get("id", "")))):
        code = str(e.get("code", e.get("id", ""))).strip().upper()
        title = str(e.get("title", "")).strip()
        if not code or not title:
            continue
        out.append({"id": code, "title": title})
    return out


def main() -> None:
    check_only = "--check" in sys.argv
    entries = build_entries()
    payload = json.dumps(entries, ensure_ascii=False, indent=2) + "\n"
    if check_only:
        current = MOCK_PATH.read_text(encoding="utf-8") if MOCK_PATH.exists() else ""
        if current != payload:
            print(f"STALE: {MOCK_PATH} differs from songs.json backup ({len(entries)} songs). Run catalog_to_json.py.")
            raise SystemExit(1)
        print(f"OK: mock in sync ({len(entries)} songs).")
        return
    MOCK_PATH.write_text(payload, encoding="utf-8")
    print(f"Wrote {len(entries)} songs -> {MOCK_PATH}")


if __name__ == "__main__":
    main()
