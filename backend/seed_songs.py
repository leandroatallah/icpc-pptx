"""Seed songs text store from the JSON backup (PPTX archive removed).

Usage (from repo root):
    python backend/seed_songs.py               # data/songs.json -> SQLite (default)
    python backend/seed_songs.py --push         # JSON -> SQLite + Firestore (needs creds/emulator)
    python backend/seed_songs.py --export-json  # SQLite -> data/songs.json (+ frontend copy)
    python backend/seed_songs.py --import-json  # data/songs.json -> SQLite (same as default)
    python backend/seed_songs.py --check-json   # CI: fail if JSON backup is stale vs SQLite
    python backend/seed_songs.py --from-pptx <file>  # one-time restore from PPTX archive

Export loop (JSON does NOT update on sync):
    edit via app (PUT /api/songs) or POST /api/sync (Firestore -> SQLite),
    then run --export-json and commit data/songs.json (+ frontend copy).

Legacy PPTX extraction: for each song code, join lyric slide texts with blank line.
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

from paths import resource_path  # noqa: E402
from songs_store import SongText, init_db, upsert_local  # noqa: E402

HEADER_LINE_RE = re.compile(r"C[ÂA]NTICO\s+(A\d+|C\d+)", re.IGNORECASE)


def _clean_slide_text(text: str) -> str:
    lines = [ln for ln in text.splitlines() if not HEADER_LINE_RE.search(ln)]
    return "\n".join(lines).strip()


def extract(pptx_file: str | Path | None = None) -> list[SongText]:
    from pptx import Presentation  # noqa: E402

    from operations.catalog_handler import CatalogHandler  # noqa: E402

    src = Path(pptx_file) if pptx_file else resource_path("data/ICPC_Canticos.pptx")
    if not src.exists():
        raise FileNotFoundError(
            f"Arquivo PPTX não encontrado: {src}. "
            "O acervo vive em data/songs.json; use --import-json."
        )
    prs = Presentation(str(src))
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
    from songs_store import backup_path, export_to_json, import_from_json

    if "--import-json" in sys.argv:
        db = init_db()
        count = import_from_json(path=db)
        print(f"SQLite: {count} songs from JSON -> {db}")
        return
    if "--export-json" in sys.argv or "--check-json" in sys.argv:
        import json

        check_only = "--check-json" in sys.argv
        db = init_db()
        # Dump to temp first so --check never writes.
        import tempfile

        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            count = export_to_json(backup=tmp_path, path=db)
            payload = tmp_path.read_text(encoding="utf-8")
        finally:
            tmp_path.unlink(missing_ok=True)
        targets = [backup_path(), BACKEND_DIR.parent / "frontend" / "public" / "data" / "songs.json"]
        if check_only:
            def _normalized(text: str) -> list[dict]:
                try:
                    items = json.loads(text)
                except Exception:
                    return []
                return [
                    {
                        "code": str(e.get("code", e.get("id", ""))).strip().upper(),
                        "title": str(e.get("title", "")),
                        "lyrics_text": str(e.get("lyrics_text", e.get("lyrics", ""))),
                        "is_child": bool(e.get("is_child", e.get("isKids", False))),
                    }
                    for e in items
                ]

            want = _normalized(payload)
            stale = [
                str(t)
                for t in targets
                if not t.exists() or _normalized(t.read_text(encoding="utf-8")) != want
            ]
            if stale:
                print(f"STALE JSON backup ({count} songs): {', '.join(stale)}. Run seed_songs.py --export-json.")
                raise SystemExit(1)
            print(f"OK: JSON backup in sync ({count} songs).")
            return
        for target in targets:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(payload, encoding="utf-8")
            print(f"Wrote {count} songs -> {target}")
        # Keep legacy titles-only mock fresh as well (offline catalog fallback).
        try:
            from catalog_to_json import main as regen_mock

            regen_mock()
        except Exception as exc:  # noqa: BLE001 - mock refresh best-effort
            print(f"Mock refresh skipped: {exc}")
        return
    if "--from-pptx" in sys.argv:
        idx = sys.argv.index("--from-pptx")
        pptx_arg = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else None
        songs = extract(pptx_arg)
    else:
        import sqlite3

        from songs_store import list_songs as _list_songs

        db = init_db()
        with sqlite3.connect(str(db)) as con:
            have = int(con.execute("SELECT COUNT(*) FROM songs").fetchone()[0])
        if have:
            print(f"SQLite: {have} songs already in {db} (kept, backup not reimported)")
            if "--push" in sys.argv:
                songs = _list_songs(limit=10000, path=db)
            else:
                return
        else:
            count = import_from_json(path=db)
            if not count:
                raise SystemExit("Sem cânticos: data/songs.json ausente e SQLite vazio.")
            print(f"SQLite: {count} songs from JSON -> {db}")
            if "--push" in sys.argv:
                songs = _list_songs(limit=10000, path=db)
            else:
                return
    push = "--push" in sys.argv
    from songs_store import get_song as get_stored_song
    db = init_db()
    for song in songs:
        # Keep backup deterministic: preserve updated_at when content unchanged.
        try:
            existing = get_stored_song(song.code, path=db)
        except Exception:
            existing = None
        if (
            existing is not None
            and existing.title == song.title
            and existing.lyrics_text == song.lyrics_text
            and existing.updated_at
        ):
            song.updated_at = existing.updated_at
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
