"""Songs store: Firestore (cloud truth) + SQLite (offline replica).

Design:
- Firestore collection `songs/{CODE}` is source of truth when online.
  Doc fields: {code, title, lyrics_text, updated_at, updated_by}.
  `lyrics_text` paragraphs separated by blank line (\\n\\n).
- SQLite file (default data/songs.db via resource_path) is offline replica
  for desktop bundles + backend generate fallback. Same shape + fold columns
  for accent-insensitive search (mirrors frontend fold()).
- All firebase imports lazy so stdlib smoke tests keep working without
  firebase-admin installed or credentials configured.
"""
from __future__ import annotations

import os
import sqlite3
import unicodedata
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import firebase_rest

SONGS_COLLECTION = "songs"


def fold(text: str) -> str:
    normalized = unicodedata.normalize("NFD", text or "")
    stripped = "".join(c for c in normalized if unicodedata.category(c) != "Mn")
    return stripped.lower()


@dataclass(slots=True)
class SongText:
    code: str
    title: str
    lyrics_text: str = ""
    updated_at: str = ""

    @property
    def paragraphs(self) -> list[str]:
        parts = [p.strip() for p in (self.lyrics_text or "").split("\n\n")]
        return [p for p in parts if p]


def db_path() -> Path:
    override = os.environ.get("ICPC_SONGS_DB")
    if override:
        return Path(override)
    # Local import to avoid cycle; paths has no deps. Mutable DB lives in a
    # writable dir (falls back to app-data when resources are read-only).
    from paths import data_dir

    return data_dir() / "songs.db"


def backup_path() -> Path:
    """Git-tracked JSON backup (offline browsing + reseed)."""
    override = os.environ.get("ICPC_SONGS_JSON")
    if override:
        return Path(override)
    from paths import resource_path

    return resource_path("data/songs.json")


def export_to_json(backup: Path | None = None, path: Path | None = None) -> int:
    """Dump SQLite replica to JSON backup. Returns song count."""
    import json

    db = init_db(path)
    with closing(sqlite3.connect(str(db))) as con:
        rows = con.execute(                "SELECT code,title,lyrics_text,updated_at FROM songs ORDER BY code"
        ).fetchall()
    entries = [
        {
            "code": code,
            "title": title,
            "lyrics_text": lyrics_text,
            "updated_at": updated_at,
        }
        for code, title, lyrics_text, updated_at in rows
    ]
    out = backup or backup_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(entries)


def import_from_json(backup: Path | None = None, path: Path | None = None) -> int:
    """Load JSON backup into SQLite replica. Returns song count."""
    import json

    src = backup or backup_path()
    if not src.exists():
        return 0
    entries = json.loads(src.read_text(encoding="utf-8"))
    count = 0
    for e in entries:
        code = str(e.get("code", e.get("id", ""))).strip().upper()
        if not code:
            continue
        title = str(e.get("title", "")).strip()
        if not title:
            continue
        upsert_local(
            SongText(
                code=code,
                title=title,
                lyrics_text=str(e.get("lyrics_text", e.get("lyrics", ""))),
                updated_at=str(e.get("updated_at", "")),
            ),
            path=path,
        )
        count += 1
    return count


def _ensure_seeded_from_backup(path: Path | None = None) -> None:
    """Auto-seed default DB from JSON backup when table empty.

    Custom `path` (tests) never auto-seeds: keeps isolated fixtures empty.
    """
    if path is not None:
        return
    db = init_db(None)
    with closing(sqlite3.connect(str(db))) as con:
        row = con.execute("SELECT COUNT(*) FROM songs").fetchone()
    if row and int(row[0]) > 0:
        return
    try:
        import_from_json(path=None)
    except Exception:
        pass


def init_db(path: Path | None = None) -> Path:
    db = path or db_path()
    db.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(str(db))) as con:
        con.execute(
            """CREATE TABLE IF NOT EXISTS songs(
                code TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                lyrics_text TEXT NOT NULL DEFAULT '',
                fold_title TEXT NOT NULL DEFAULT '',
                fold_lyrics TEXT NOT NULL DEFAULT '',
                fold_code TEXT NOT NULL DEFAULT '',
                is_child INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT '',
                dirty INTEGER NOT NULL DEFAULT 0
            )"""
        )
        cols = {row[1] for row in con.execute("PRAGMA table_info(songs)")}
        if "fold_code" not in cols:
            con.execute("ALTER TABLE songs ADD COLUMN fold_code TEXT NOT NULL DEFAULT ''")
            rows = con.execute("SELECT code FROM songs").fetchall()
            con.executemany(
                "UPDATE songs SET fold_code=? WHERE code=?",
                [(fold(code), code) for (code,) in rows],
            )
        con.execute(
            """CREATE TABLE IF NOT EXISTS pending_writes(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                op TEXT NOT NULL,
                payload TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT ''
            )"""
        )
        con.commit()
    return db


def _row_to_song(row: tuple) -> SongText:
    code, title, lyrics_text, _ft, _fl, _fc, _is_child, _updated_at, _dirty = row
    return SongText(
        code=code,
        title=title,
        lyrics_text=lyrics_text,
        updated_at=_updated_at,
    )


def upsert_local(song: SongText, dirty: int = 0, path: Path | None = None) -> None:
    db = init_db(path)
    with closing(sqlite3.connect(str(db))) as con:
        con.execute(                """INSERT INTO songs(code,title,lyrics_text,fold_title,fold_lyrics,
                   fold_code,updated_at,dirty)
               VALUES(?,?,?,?,?,?,?,?)
               ON CONFLICT(code) DO UPDATE SET
                 title=excluded.title, lyrics_text=excluded.lyrics_text,
                 fold_title=excluded.fold_title, fold_lyrics=excluded.fold_lyrics,
                 fold_code=excluded.fold_code,
                 updated_at=excluded.updated_at,
                 dirty=excluded.dirty""",
            (
                song.code.upper(),
                song.title,
                song.lyrics_text,
                fold(song.title),
                fold(song.lyrics_text),
                fold(song.code.upper()),
                song.updated_at or _now_iso(),
                dirty,
            ),
        )
        con.commit()


def get_song(code: str, path: Path | None = None) -> SongText | None:
    _ensure_seeded_from_backup(path)
    db = init_db(path)
    with closing(sqlite3.connect(str(db))) as con:
        cur = con.execute(
            """SELECT code,title,lyrics_text,fold_title,fold_lyrics,fold_code,
                      is_child,updated_at,dirty
               FROM songs WHERE code=?""",
            (code.upper(),),
        )
        row = cur.fetchone()
    return _row_to_song(row) if row else None


def list_songs(query: str = "", limit: int = 200, path: Path | None = None) -> list[SongText]:
    _ensure_seeded_from_backup(path)
    db = init_db(path)
    q = fold(query.strip()) if query else ""
    with closing(sqlite3.connect(str(db))) as con:
        if not q:
            cur = con.execute(
                """SELECT code,title,lyrics_text,fold_title,fold_lyrics,fold_code,
                          is_child,updated_at,dirty
                   FROM songs ORDER BY code LIMIT ?""",
                (limit,),
            )
        else:
            like = f"%{q}%"
            cur = con.execute(
                """SELECT code,title,lyrics_text,fold_title,fold_lyrics,fold_code,
                          is_child,updated_at,dirty
                   FROM songs
                   WHERE fold_title LIKE ? OR fold_lyrics LIKE ? OR fold_code LIKE ?
                   ORDER BY code LIMIT ?""",
                (like, like, like, limit),
            )
        rows = cur.fetchall()
    return [_row_to_song(r) for r in rows]


def queue_write(code: str, op: str = "upsert", payload: str = "", path: Path | None = None) -> None:
    db = init_db(path)
    with closing(sqlite3.connect(str(db))) as con:
        con.execute(
            "INSERT INTO pending_writes(code,op,payload,created_at) VALUES(?,?,?,?)",
            (code.upper(), op, payload, _now_iso()),
        )
        con.commit()


def pending_count(path: Path | None = None) -> int:
    db = init_db(path)
    with closing(sqlite3.connect(str(db))) as con:
        cur = con.execute("SELECT COUNT(*) FROM pending_writes")
        row = cur.fetchone()
    return int(row[0]) if row else 0


def flush_pending_writes(updated_by: str = "", path: Path | None = None) -> dict:
    """Push queued offline writes to Firestore. Returns {pushed, failed}."""
    db = init_db(path)
    with closing(sqlite3.connect(str(db))) as con:
        rows = con.execute("SELECT id, code FROM pending_writes ORDER BY id").fetchall()
    pushed, failed = 0, []
    for row_id, code in rows:
        try:
            song = get_song(code, path=path)
            if song is None:
                raise ValueError(f"Sem réplica local: {code}")
            push_to_firestore(song, updated_by=updated_by)
            with closing(sqlite3.connect(str(db))) as con:
                con.execute("DELETE FROM pending_writes WHERE id=?", (row_id,))
                con.execute("UPDATE songs SET dirty=0 WHERE code=?", (code,))
                con.commit()
            pushed += 1
        except Exception as exc:  # noqa: BLE001 - collect per-item, report
            failed.append(f"{code}: {exc}")
    return {"pushed": pushed, "failed": failed}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---- Firestore gateway (lazy, optional) ----

def _firestore_client():
    """Return Firestore client or raise RuntimeError with clear reason."""
    try:
        import firebase_admin  # type: ignore
        from firebase_admin import credentials, firestore  # type: ignore
    except ImportError as exc:
        raise RuntimeError("firebase-admin não instalado") from exc
    emulator = os.environ.get("FIRESTORE_EMULATOR_HOST")
    try:
        firebase_admin.get_app()
    except ValueError:
        if emulator:
            firebase_admin.initialize_app(options={"projectId": os.environ.get("GCLOUD_PROJECT", "icpc-dev")})
        else:
            cred_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
            if cred_path and Path(cred_path).exists():
                firebase_admin.initialize_app(credentials.Certificate(cred_path))
            else:
                # Application default credentials (Cloud Run / local gcloud auth).
                firebase_admin.initialize_app()
    from firebase_admin import firestore as fs_mod  # type: ignore

    return fs_mod.client()


def pull_from_firestore(path: Path | None = None) -> int:
    """Copy all Firestore songs into SQLite. Returns count. Raises on offline."""
    if firebase_rest.configured():
        count = 0
        for doc_id, data in firebase_rest.list_documents(SONGS_COLLECTION):
            code = str(data.get("code", doc_id)).upper()
            song = SongText(
                code=code,
                title=str(data.get("title", "")),
                lyrics_text=str(data.get("lyrics_text", "")),
                updated_at=str(data.get("updated_at", "")),
            )
            if song.title:
                upsert_local(song, dirty=0, path=path)
                count += 1
        return count
    client = _firestore_client()
    count = 0
    for doc in client.collection(SONGS_COLLECTION).stream():
        data = doc.to_dict() or {}
        code = str(data.get("code", doc.id)).upper()
        song = SongText(
            code=code,
            title=str(data.get("title", "")),
            lyrics_text=str(data.get("lyrics_text", "")),
            updated_at=str(data.get("updated_at", "")),
        )
        if song.title:
            upsert_local(song, dirty=0, path=path)
            count += 1
    return count


def push_to_firestore(song: SongText, updated_by: str = "") -> None:
    if firebase_rest.configured():
        firebase_rest.set_document(
            SONGS_COLLECTION,
            song.code.upper(),
            {
                "code": song.code.upper(),
                "title": song.title,
                "lyrics_text": song.lyrics_text,
                "updated_at": song.updated_at or _now_iso(),
                "updated_by": updated_by,
            },
        )
        return
    from firebase_admin import firestore  # type: ignore

    client = _firestore_client()
    client.collection(SONGS_COLLECTION).document(song.code.upper()).set(
        {
            "code": song.code.upper(),
            "title": song.title,
            "lyrics_text": song.lyrics_text,
            "updated_at": song.updated_at or _now_iso(),
            "updated_by": updated_by,
        },
        merge=True,
    )


def verify_id_token(id_token: str) -> dict:
    if firebase_rest.configured():
        return firebase_rest.verify_id_token(id_token)
    from firebase_admin import auth  # type: ignore

    try:
        _firestore_client()  # ensure app initialized
    except RuntimeError:
        raise
    except Exception as exc:
        # Sem credencial/rede no backend: erro de servidor (api mapeia a 503),
        # nunca 401 — token do usuário pode estar válido.
        raise RuntimeError(f"firebase-admin indisponível: {exc}") from exc
    return auth.verify_id_token(id_token)
