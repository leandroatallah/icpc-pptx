"""Texts store: Firestore (cloud truth) + SQLite (offline replica).

Design:
- Firestore collection `texts/{CODE}` is source of truth when online.
  Doc fields: {code, title, body, subtitle, updated_at, updated_by}.
- SQLite file (default data/texts.db via resource_path) is offline replica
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

TEXTS_COLLECTION = "texts"


def fold(text: str) -> str:
    normalized = unicodedata.normalize("NFD", text or "")
    stripped = "".join(c for c in normalized if unicodedata.category(c) != "Mn")
    return stripped.lower()


@dataclass(slots=True)
class TextText:
    code: str
    title: str
    body: str = ""
    subtitle: str = ""
    updated_at: str = ""

    @property
    def paragraphs(self) -> list[str]:
        parts = [p.strip() for p in (self.body or "").split("\n\n")]
        return [p for p in parts if p]


def db_path() -> Path:
    override = os.environ.get("ICPC_TEXTS_DB")
    if override:
        return Path(override)
    # Local import to avoid cycle; paths has no deps. Mutable DB lives in a
    # writable dir (falls back to app-data when resources are read-only).
    from paths import data_dir

    return data_dir() / "texts.db"


def backup_path() -> Path:
    """Git-tracked JSON backup (offline browsing + reseed)."""
    override = os.environ.get("ICPC_TEXTS_JSON")
    if override:
        return Path(override)
    from paths import resource_path

    return resource_path("data/texts.json")


def export_to_json(backup: Path | None = None, path: Path | None = None) -> int:
    """Dump SQLite replica to JSON backup. Returns text count."""
    import json

    db = init_db(path)
    with closing(sqlite3.connect(str(db))) as con:
        rows = con.execute(
            "SELECT code,title,body,subtitle,updated_at FROM texts ORDER BY code"
        ).fetchall()
    entries = [
        {
            "code": code,
            "title": title,
            "body": body,
            "subtitle": subtitle,
            "updated_at": updated_at,
        }
        for code, title, body, subtitle, updated_at in rows
    ]
    out = backup or backup_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(entries)


def import_from_json(backup: Path | None = None, path: Path | None = None) -> int:
    """Load JSON backup into SQLite replica. Returns text count."""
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
            TextText(
                code=code,
                title=title,
                body=str(e.get("body", "")),
                subtitle=str(e.get("subtitle", "")),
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
        row = con.execute("SELECT COUNT(*) FROM texts").fetchone()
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
            """CREATE TABLE IF NOT EXISTS texts(
                code TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                body TEXT NOT NULL DEFAULT '',
                subtitle TEXT NOT NULL DEFAULT '',
                fold_title TEXT NOT NULL DEFAULT '',
                fold_body TEXT NOT NULL DEFAULT '',
                fold_code TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT '',
                dirty INTEGER NOT NULL DEFAULT 0
            )"""
        )
        cols = {row[1] for row in con.execute("PRAGMA table_info(texts)")}
        if "fold_code" not in cols:
            con.execute("ALTER TABLE texts ADD COLUMN fold_code TEXT NOT NULL DEFAULT ''")
            rows = con.execute("SELECT code FROM texts").fetchall()
            con.executemany(
                "UPDATE texts SET fold_code=? WHERE code=?",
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


def _row_to_text(row: tuple) -> TextText:
    code, title, body, subtitle, _ft, _fb, _fc, _updated_at, _dirty = row
    return TextText(
        code=code,
        title=title,
        body=body,
        subtitle=subtitle,
        updated_at=_updated_at,
    )


def upsert_local(text: TextText, dirty: int = 0, path: Path | None = None) -> None:
    db = init_db(path)
    with closing(sqlite3.connect(str(db))) as con:
        con.execute(
            """INSERT INTO texts(code,title,body,subtitle,fold_title,fold_body,
               fold_code,updated_at,dirty)
           VALUES(?,?,?,?,?,?,?,?,?)
           ON CONFLICT(code) DO UPDATE SET
             title=excluded.title, body=excluded.body, subtitle=excluded.subtitle,
             fold_title=excluded.fold_title, fold_body=excluded.fold_body,
             fold_code=excluded.fold_code,
             updated_at=excluded.updated_at,
             dirty=excluded.dirty""",
            (
                text.code.upper(),
                text.title,
                text.body,
                text.subtitle,
                fold(text.title),
                fold(text.body),
                fold(text.code.upper()),
                text.updated_at or _now_iso(),
                dirty,
            ),
        )
        con.commit()


def get_text(code: str, path: Path | None = None) -> TextText | None:
    _ensure_seeded_from_backup(path)
    db = init_db(path)
    with closing(sqlite3.connect(str(db))) as con:
        cur = con.execute(
            """SELECT code,title,body,subtitle,fold_title,fold_body,fold_code,
                      updated_at,dirty
               FROM texts WHERE code=?""",
            (code.upper(),),
        )
        row = cur.fetchone()
    return _row_to_text(row) if row else None


def list_texts(query: str = "", limit: int = 200, path: Path | None = None) -> list[TextText]:
    _ensure_seeded_from_backup(path)
    db = init_db(path)
    q = fold(query.strip()) if query else ""
    with closing(sqlite3.connect(str(db))) as con:
        if not q:
            cur = con.execute(
                """SELECT code,title,body,subtitle,fold_title,fold_body,fold_code,
                          updated_at,dirty
                   FROM texts ORDER BY code LIMIT ?""",
                (limit,),
            )
        else:
            like = f"%{q}%"
            cur = con.execute(
                """SELECT code,title,body,subtitle,fold_title,fold_body,fold_code,
                          updated_at,dirty
                   FROM texts
                   WHERE fold_title LIKE ? OR fold_body LIKE ? OR fold_code LIKE ?
                   ORDER BY code LIMIT ?""",
                (like, like, like, limit),
            )
        rows = cur.fetchall()
    return [_row_to_text(r) for r in rows]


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
            text = get_text(code, path=path)
            if text is None:
                raise ValueError(f"Sem réplica local: {code}")
            push_to_firestore(text, updated_by=updated_by)
            with closing(sqlite3.connect(str(db))) as con:
                con.execute("DELETE FROM pending_writes WHERE id=?", (row_id,))
                con.execute("UPDATE texts SET dirty=0 WHERE code=?", (code,))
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
    """Copy all Firestore texts into SQLite. Returns count. Raises on offline."""
    if firebase_rest.configured():
        count = 0
        for doc_id, data in firebase_rest.list_documents(TEXTS_COLLECTION):
            code = str(data.get("code", doc_id)).upper()
            text = TextText(
                code=code,
                title=str(data.get("title", "")),
                body=str(data.get("body", "")),
                subtitle=str(data.get("subtitle", "")),
                updated_at=str(data.get("updated_at", "")),
            )
            if text.title:
                upsert_local(text, dirty=0, path=path)
                count += 1
        return count
    client = _firestore_client()
    count = 0
    for doc in client.collection(TEXTS_COLLECTION).stream():
        data = doc.to_dict() or {}
        code = str(data.get("code", doc.id)).upper()
        text = TextText(
            code=code,
            title=str(data.get("title", "")),
            body=str(data.get("body", "")),
            subtitle=str(data.get("subtitle", "")),
            updated_at=str(data.get("updated_at", "")),
        )
        if text.title:
            upsert_local(text, dirty=0, path=path)
            count += 1
    return count


def push_to_firestore(text: TextText, updated_by: str = "") -> None:
    if firebase_rest.configured():
        firebase_rest.set_document(
            TEXTS_COLLECTION,
            text.code.upper(),
            {
                "code": text.code.upper(),
                "title": text.title,
                "body": text.body,
                "subtitle": text.subtitle,
                "updated_at": text.updated_at or _now_iso(),
                "updated_by": updated_by,
            },
        )
        return
    from firebase_admin import firestore  # type: ignore

    client = _firestore_client()
    client.collection(TEXTS_COLLECTION).document(text.code.upper()).set(
        {
            "code": text.code.upper(),
            "title": text.title,
            "body": text.body,
            "subtitle": text.subtitle,
            "updated_at": text.updated_at or _now_iso(),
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
