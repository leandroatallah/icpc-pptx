"""Seed songs text store from the real Canticos PPTX.

Usage (from repo root):
    python backend/seed_songs.py               # SQLite only (offline replica)
    python backend/seed_songs.py --push         # SQLite + Firestore (needs creds/emulator)

Lyrics extraction: for each song code, join lyric slide texts with blank line.
Header slide ("CÂNTICO Axx") excluded by CatalogHandler already.
Slide-level header lines matching SONG_HEADER_RE stripped from lyrics.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from pptx import Presentation  # noqa: E402

from operations.catalog_handler import CatalogHandler  # noqa: E402
from paths import resource_path  # noqa: E402
from songs_store import SongText, init_db, upsert_local  # noqa: E402

HEADER_LINE_RE = re.compile(r"C[ÂA]NTICO\s+(A\d+|C\d+)", re.IGNORECASE)


def _clean_slide_text(text: str) -> str:
    lines = [ln for ln in text.splitlines() if not HEADER_LINE_RE.search(ln)]
    return "\n".join(lines).strip()


def extract() -> list[SongText]:
    prs = Presentation(str(resource_path("data/ICPC_Canticos.pptx")))
    handler = CatalogHandler(prs)
    out: list[SongText] = []
    for code in sorted(handler._catalog.songs.keys()):
        song = handler._catalog.songs[code]
        parts = []
        for idx in song.slide_idxs:
            raw = CatalogHandler._extract_slide_text(prs.slides[idx])
            cleaned = _clean_slide_text(raw)
            if cleaned:
                parts.append(cleaned)
        out.append(
            SongText(
                code=code,
                title=song.title,
                lyrics_text="\n\n".join(parts),
                is_child=code.startswith("C"),
            )
        )
    return out


def main() -> None:
    push = "--push" in sys.argv
    songs = extract()
    db = init_db()
    for song in songs:
        upsert_local(song, path=db)
    print(f"SQLite: {len(songs)} songs -> {db}")
    if push:
        from songs_store import push_to_firestore

        for i, song in enumerate(songs, start=1):
            push_to_firestore(song, updated_by="seed")
            if i % 50 == 0:
                print(f"  pushed {i}/{len(songs)}")
        print(f"Firestore: pushed {len(songs)} docs")


if __name__ == "__main__":
    main()
