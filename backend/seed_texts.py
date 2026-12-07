"""Seed texts store from the JSON backup.

Usage (from repo root):
    python backend/seed_texts.py               # data/texts.json -> SQLite (default)
    python backend/seed_texts.py --push         # JSON -> SQLite + Firestore (needs creds/emulator)
    python backend/seed_texts.py --export-json  # SQLite -> data/texts.json
    python backend/seed_texts.py --import-json  # data/texts.json -> SQLite (same as default)
    python backend/seed_texts.py --check-json   # CI: fail if JSON backup is stale vs SQLite

Export loop (JSON does NOT update on sync):
    edit via app (PUT /api/texts) or POST /api/sync (Firestore -> SQLite),
    then run --export-json and commit data/texts.json.
"""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from paths import resource_path  # noqa: E402
from texts_store import TextText, init_db, upsert_local  # noqa: E402

STRING_FIELDS = ("title", "body", "subtitle")


def main() -> None:
    from texts_store import backup_path, export_to_json, import_from_json

    if "--import-json" in sys.argv:
        db = init_db()
        count = import_from_json(path=db)
        print(f"SQLite: {count} texts from JSON -> {db}")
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
        targets = [backup_path(), BACKEND_DIR.parent / "frontend" / "public" / "data" / "texts.json"]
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
                        "body": str(e.get("body", "")),
                        "subtitle": str(e.get("subtitle", "")),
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
                print(f"STALE JSON backup ({count} texts): {', '.join(stale)}. Run seed_texts.py --export-json.")
                raise SystemExit(1)
            print(f"OK: JSON backup in sync ({count} texts).")
            return
        for target in targets:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(payload, encoding="utf-8")
            print(f"Wrote {count} texts -> {target}")
        return
    if "--from-pptx" in sys.argv:
        # Not applicable for texts — texts are manually curated.
        print("Text blocks are manually created, not extracted from PPTX.")
        raise SystemExit(1)
    else:
        import sqlite3

        from texts_store import list_texts as _list_texts

        db = init_db()
        with sqlite3.connect(str(db)) as con:
            have = int(con.execute("SELECT COUNT(*) FROM texts").fetchone()[0])
        if have:
            print(f"SQLite: {have} texts already in {db} (kept, backup not reimported)")
            if "--push" in sys.argv:
                texts = _list_texts(limit=10000, path=db)
            else:
                return
        else:
            count = import_from_json(path=db)
            if not count:
                print(f"SQLite: 0 texts from JSON -> {db} (empty backup is OK for texts)")
                return
            print(f"SQLite: {count} texts from JSON -> {db}")
            if "--push" in sys.argv:
                texts = _list_texts(limit=10000, path=db)
            else:
                return
    push = "--push" in sys.argv
    from texts_store import get_text as get_stored_text

    db = init_db()
    for text in texts:
        # Keep backup deterministic: preserve updated_at when content unchanged.
        try:
            existing = get_stored_text(text.code, path=db)
        except Exception:
            existing = None
        if (
            existing is not None
            and existing.title == text.title
            and existing.body == text.body
            and existing.subtitle == text.subtitle
            and existing.updated_at
        ):
            text.updated_at = existing.updated_at
        upsert_local(text, path=db)
    print(f"SQLite: {len(texts)} texts -> {db}")
    if push:
        from texts_store import push_to_firestore

        for i, text in enumerate(texts, start=1):
            push_to_firestore(text, updated_by="seed")
            if i % 50 == 0:
                print(f"  pushed {i}/{len(texts)}")
        print(f"Firestore: pushed {len(texts)} docs")


if __name__ == "__main__":
    main()
