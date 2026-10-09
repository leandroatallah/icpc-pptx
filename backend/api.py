"""FastAPI wrapper around PresentationEngine.

Run from repo root:
    uvicorn backend.api:app --port 8000
Run from backend/:
    uvicorn api:app --port 8000

Endpoints:
    GET  /health
    GET  /api/catalog      -> [{id, title, isKids}] from SQLite, else data/songs.json
    POST /api/generate     -> accepts canonical program[] config JSON, returns .pptx download
    Serves frontend/dist/ at / when built (single-URL Docker / desktop mode).
"""
from __future__ import annotations

import sys
import tempfile
from argparse import Namespace
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pptx import Presentation

from model.input import Input
from engine.presentation_engine import PresentationEngine
from paths import resource_path

app = FastAPI(title="ICPC PPTX Generator")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


def _require_auth(authorization: str | None, missing_detail: str) -> str:
    """Validate Firebase idToken. Returns updated_by email/uid.

    401: token present but invalid, or missing when required.
    503: token present but backend itself lacks Firebase access
    (no service-account credentials) — server misconfig, not user fault.
    Emulator dev (FIRESTORE_EMULATOR_HOST set) allows missing token as 'dev'.
    """
    import os

    token = ""
    if (authorization or "").startswith("Bearer "):
        token = authorization[len("Bearer ") :].strip()
    emulator = bool(os.environ.get("FIRESTORE_EMULATOR_HOST"))
    if token:
        try:
            from songs_store import verify_id_token

            claims = verify_id_token(token)
            return str(claims.get("email", claims.get("uid", "equipe")))
        except RuntimeError as exc:
            raise HTTPException(
                status_code=503, detail=f"Backend sem acesso ao Firebase: {exc}"
            ) from exc
        except Exception as exc:
            raise HTTPException(status_code=401, detail=f"Token inválido: {exc}") from exc
    if not emulator and os.environ.get("ICPC_REQUIRE_AUTH", "1") == "1":
        raise HTTPException(status_code=401, detail=missing_detail)
    return "dev"


@app.get("/api/catalog")
def get_catalog() -> list[dict]:
    # Serve réplica local SQLite (auto-seeds from data/songs.json when empty);
    # sync cloud só via POST /api/sync.
    try:
        from songs_store import list_songs

        stored = list_songs(limit=1000)
        if stored:
            return [{"id": s.code, "title": s.title, "isKids": s.is_child} for s in stored]
    except Exception:
        pass
    # JSON backup: readable diff, offline copy of the SQLite replica.
    try:
        import json

        from paths import resource_path

        backup = resource_path("data/songs.json")
        if backup.exists():
            entries = json.loads(backup.read_text(encoding="utf-8"))
            items = [
                {
                    "id": str(e.get("code", e.get("id", ""))).upper(),
                    "title": str(e.get("title", "")),
                    "isKids": bool(e.get("is_child", e.get("isKids", False))),
                }
                for e in entries
                if str(e.get("title", "")).strip()
            ]
            if items:
                return items
    except Exception:
        pass
    raise HTTPException(status_code=500, detail="Catálogo vazio: sem réplica SQLite nem backup data/songs.json")


@app.get("/api/songs")
def list_song_texts(q: str = "", limit: int = 200) -> list[dict]:
    # Réplica local apenas; sync via POST /api/sync.
    from songs_store import list_songs

    return [
        {"id": s.code, "title": s.title, "isKids": s.is_child}
        for s in list_songs(query=q, limit=min(max(limit, 1), 500))
    ]


@app.get("/api/songs/{code}")
def get_song_text(code: str) -> dict:
    from songs_store import get_song

    song = get_song(code)
    if song is None or not song.title:
        raise HTTPException(status_code=404, detail=f"Cântico não encontrado: {code}")
    return {
        "id": song.code,
        "title": song.title,
        "isKids": song.is_child,
        "lyrics_text": song.lyrics_text,
        "paragraphs": song.paragraphs,
        "updated_at": song.updated_at,
    }


@app.put("/api/songs/{code}")
def upsert_song_text(
    code: str,
    payload: dict,
    authorization: str | None = Header(default=None),
) -> dict:
    """Write path V1: frontend sends Firebase idToken, backend validates.

    Header: Authorization: Bearer <idToken> (email/senha).
    Emulator dev (FIRESTORE_EMULATOR_HOST set) allows missing token as 'dev'.
    Offline Firestore: saves locally with dirty flag, queues write (HTTP 202 shape).
    """
    code = code.strip().upper()
    if not code or not (code.startswith("A") or code.startswith("C")):
        raise HTTPException(status_code=422, detail=f"Código inválido: {code}")
    updated_by = _require_auth(authorization, "Falta Authorization: Bearer <idToken>")

    from songs_store import SongText, push_to_firestore, queue_write, upsert_local

    title = str(payload.get("title", "")).strip()
    lyrics_text = str(payload.get("lyrics_text", payload.get("lyrics", "")))
    if not title:
        raise HTTPException(status_code=422, detail="Título obrigatório")
    song = SongText(
        code=code,
        title=title,
        lyrics_text=lyrics_text,
        is_child=code.startswith("C"),
    )
    upsert_local(song, dirty=0)
    try:
        push_to_firestore(song, updated_by=updated_by)
    except Exception:
        import json as jsonlib

        queue_write(code, payload=jsonlib.dumps({"title": title, "lyrics_text": lyrics_text}))
        upsert_local(song, dirty=1)
        return {"ok": True, "offline": True, "id": code}
    return {"ok": True, "offline": False, "id": code}


@app.post("/api/sync")
def sync_songs(authorization: str | None = Header(default=None)) -> dict:
    """Único ponto de sync cloud↔local. Exige login (Bearer idToken).

    1. Pull Firestore → SQLite (atualiza réplica).
    2. Flush outbox pendente → Firestore.
    Offline/sem credencial: 503, réplica local intacta.
    """
    updated_by = _require_auth(authorization, "Entre antes de sincronizar")

    from songs_store import flush_pending_writes, pending_count, pull_from_firestore

    try:
        pulled = pull_from_firestore()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Firestore inacessível: {exc}") from exc
    flushed = flush_pending_writes(updated_by=updated_by)
    if flushed["failed"]:
        raise HTTPException(
            status_code=207 if pulled else 503,
            detail=f"Push parcial: {'; '.join(flushed['failed'][:5])}",
        )
    return {
        "ok": True,
        "pulled": pulled,
        "pushed": flushed["pushed"],
        "pending": pending_count(),
    }


@app.post("/api/generate")
def generate(payload: dict) -> FileResponse:
    import json as jsonlib
    import os

    try:
        data_dict = payload.get("data", payload)
        files = payload.get("files", {})
        data = Input.from_dict(data_dict)
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    template = resource_path(files.get("template", "data/ICPC_Culto_Dominical_Template.pptx"))
    bible = resource_path(files.get("bible", "data/acf.json"))
    for path in (template, bible):
        if not path.exists():
            raise HTTPException(status_code=500, detail=f"Ficheiro não encontrado: {path}")
    # Letras vêm do SQLite (com fallback data/songs.json); chave 'songs' legada ignorada.
    args = Namespace(template=str(template), bible=str(bible))
    with tempfile.TemporaryDirectory(prefix="icpc-") as tmp:
        # Engine saves to data.output_file in CWD; run isolated then move.
        prev_cwd = os.getcwd()
        os.chdir(tmp)
        try:
            try:
                warnings = PresentationEngine(args).generate(data)
            except KeyError as exc:
                detail = exc.args[0] if exc.args else str(exc)
                raise HTTPException(status_code=422, detail=str(detail)) from exc
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            produced = Path(tmp) / data.output_file
            if not produced.exists():
                raise HTTPException(status_code=500, detail="Motor não produziu ficheiro.")
            out_dir = Path(tempfile.gettempdir()) / "icpc-out"
            out_dir.mkdir(exist_ok=True)
            final = out_dir / data.output_file
            final.write_bytes(produced.read_bytes())
            slide_count = len(Presentation(str(final)).slides)
        finally:
            os.chdir(prev_cwd)
    headers = {
        "X-ICPC-Slides": str(slide_count),
        # Headers must be latin-1 safe: keep ascii escapes, frontend JSON.parses them.
        "X-ICPC-Warnings": jsonlib.dumps(warnings, ensure_ascii=True),
    }
    return FileResponse(
        path=str(final),
        filename=data.output_file,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers=headers,
    )


# Serve SPA build when present (Docker single-URL + desktop sidecar mode).
_frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if _frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(_frontend_dist), html=True), name="spa")
