"""FastAPI wrapper around PresentationEngine.

Run from repo root:
    uvicorn backend.api:app --port 8000
Run from backend/:
    uvicorn api:app --port 8000

Endpoints:
    GET  /health
    GET  /api/catalog      -> [{id, title}] from SQLite, else data/songs.json
    GET  /api/songs        -> search songs in the local replica
    GET/PUT /api/songs/{code}
    GET  /api/texts        -> search prefill text blocks in the local replica
    GET/PUT /api/texts/{code}
    POST /api/sync         -> pull + push songs AND texts (needs login)
    POST /api/generate     -> accepts canonical program[] config JSON, returns .pptx download
    POST /api/pdf-extract  -> upload a PDF, returns config.json via Claude tool-call loop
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

# Load backend/.env (FIREBASE_*) so the sync path works without exporting it.
from firebase_rest import load_env as _load_firebase_env  # noqa: E402

_load_firebase_env()

from fastapi import FastAPI, Header, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pptx import Presentation

from model.input import Input
from engine.presentation_engine import PresentationEngine
from paths import DEFAULT_TEMPLATE, resource_path

app = FastAPI(title="ICPC PPTX Generator")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


def _allowed_emails() -> set[str]:
    """Team allowlist from ICPC_ALLOWED_EMAILS (comma-separated, case-insensitive)."""
    import os

    raw = os.environ.get("ICPC_ALLOWED_EMAILS", "")
    return {part.strip().lower() for part in raw.split(",") if part.strip()}


def _require_auth(authorization: str | None, missing_detail: str) -> str:
    """Validate Firebase idToken + team allowlist. Returns updated_by email/uid.

    401: token present but invalid, or missing when required.
    403: valid token but the account is not in ICPC_ALLOWED_EMAILS.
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
        except RuntimeError as exc:
            raise HTTPException(
                status_code=503, detail=f"Backend sem acesso ao Firebase: {exc}"
            ) from exc
        except Exception as exc:
            raise HTTPException(status_code=401, detail=f"Token inválido: {exc}") from exc
        email = str(claims.get("email", "")).strip().lower()
        uid = str(claims.get("uid", "")).strip()
        allowed = _allowed_emails()
        if allowed and email not in allowed and uid not in allowed:
            raise HTTPException(
                status_code=403,
                detail="Conta não autorizada. Use o email da equipe.",
            )
        return email or uid or "equipe"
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
            return [{"id": s.code, "title": s.title} for s in stored]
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
        {"id": s.code, "title": s.title}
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
    import re

    if not re.fullmatch(r"(?:[AC]|CPC)\d+", code):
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


@app.get("/api/texts")
def list_text_blocks(q: str = "", limit: int = 200) -> list[dict]:
    # Réplica local apenas; sync via POST /api/sync.
    from texts_store import list_texts

    return [
        {"id": t.code, "title": t.title}
        for t in list_texts(query=q, limit=min(max(limit, 1), 500))
    ]


@app.get("/api/texts/{code}")
def get_text_block(code: str) -> dict:
    from texts_store import get_text

    text = get_text(code)
    if text is None or not text.title:
        raise HTTPException(status_code=404, detail=f"Texto não encontrado: {code}")
    return {
        "id": text.code,
        "title": text.title,
        "body": text.body,
        "subtitle": text.subtitle,
        "updated_at": text.updated_at,
    }


@app.put("/api/texts/{code}")
def upsert_text_block(
    code: str,
    payload: dict,
    authorization: str | None = Header(default=None),
) -> dict:
    """Write path for prefill text blocks (same auth/offline policy as songs).

    Header: Authorization: Bearer <idToken>. Offline Firestore: saves locally
    with dirty flag and queues the write (offline=True in the response).
    """
    code = code.strip().upper()
    if not code:
        raise HTTPException(status_code=422, detail="Código do texto obrigatório")
    updated_by = _require_auth(authorization, "Falta Authorization: Bearer <idToken>")

    from texts_store import TextText, push_to_firestore, queue_write, upsert_local

    title = str(payload.get("title", "")).strip()
    if not title:
        raise HTTPException(status_code=422, detail="Título obrigatório")
    body = str(payload.get("body", ""))
    subtitle = str(payload.get("subtitle", ""))
    text = TextText(code=code, title=title, body=body, subtitle=subtitle)
    upsert_local(text, dirty=0)
    try:
        push_to_firestore(text, updated_by=updated_by)
    except Exception:
        import json as jsonlib

        queue_write(code, payload=jsonlib.dumps({"title": title, "body": body, "subtitle": subtitle}))
        upsert_local(text, dirty=1)
        return {"ok": True, "offline": True, "id": code}
    return {"ok": True, "offline": False, "id": code}


@app.post("/api/sync")
def sync_songs(authorization: str | None = Header(default=None)) -> dict:
    """Único ponto de sync cloud↔local (cânticos + textos). Exige login (Bearer idToken).

    1. Pull Firestore → SQLite (atualiza as duas réplicas).
    2. Flush outbox pendente → Firestore.
    Offline/sem credencial: 503, réplicas locais intactas.
    """
    updated_by = _require_auth(authorization, "Entre antes de sincronizar")

    from songs_store import (
        flush_pending_writes as flush_song_writes,
        pending_count as songs_pending_count,
        pull_from_firestore as pull_songs,
    )
    from texts_store import (
        flush_pending_writes as flush_text_writes,
        pending_count as texts_pending_count,
        pull_from_firestore as pull_texts,
    )

    warnings: list[str] = []
    pulls = (("cânticos", pull_songs), ("textos", pull_texts))
    pulled = 0
    pull_failures = 0
    for name, pull in pulls:
        try:
            pulled += pull()
        except Exception as exc:  # noqa: BLE001 - name the failing collection
            pull_failures += 1
            warnings.append(f"{name}: {exc}")
    # Only a total outage is fatal; one misconfigured collection must not block
    # the other. The client shows the partial failures as warnings.
    if pull_failures == len(pulls):
        raise HTTPException(
            status_code=503, detail="Firestore inacessível — " + "; ".join(warnings)
        )
    flushed_songs = flush_song_writes(updated_by=updated_by)
    flushed_texts = flush_text_writes(updated_by=updated_by)
    failed = flushed_songs["failed"] + flushed_texts["failed"]
    if failed:
        raise HTTPException(
            status_code=207 if pulled else 503,
            detail=f"Push parcial: {'; '.join(failed[:5])}",
        )
    return {
        "ok": True,
        "pulled": pulled,
        "pushed": flushed_songs["pushed"] + flushed_texts["pushed"],
        "pending": songs_pending_count() + texts_pending_count(),
        "warnings": warnings,
    }


@app.post("/api/pdf-extract")
async def pdf_extract(
    file: UploadFile = File(...),
    authorization: str | None = Header(default=None),
) -> dict:
    """Upload a reunion PDF and get back a canonical config.json string.

    Claude Haiku runs the extraction using search_songs / search_texts tools
    to look up songs and text blocks without an embedded catalog.
    The ANTHROPIC_API_KEY must be set in backend/.env.

    Returns:
        { "config_json": "<raw JSON string>" }
    """
    import os

    if os.environ.get("ICPC_ENABLE_PDF", "0") != "1":
        raise HTTPException(
            status_code=503, detail="Importação de PDF desativada neste ambiente."
        )
    _require_auth(authorization, "Entre para importar PDF")

    if file.content_type not in ("application/pdf", "application/octet-stream"):
        # Be lenient: some browsers send octet-stream for PDFs.
        # Reject clearly non-PDF types like text/plain.
        if file.content_type and file.content_type.startswith("text/"):
            raise HTTPException(
                status_code=422, detail="Envie um arquivo PDF, não texto."
            )

    pdf_bytes = await file.read()
    if len(pdf_bytes) == 0:
        raise HTTPException(status_code=422, detail="Arquivo PDF vazio.")
    if len(pdf_bytes) > 20 * 1024 * 1024:  # 20 MB guard
        raise HTTPException(status_code=413, detail="PDF muito grande (máx. 20 MB).")

    try:
        from pdf_extract import extract_config_from_pdf

        config_json = extract_config_from_pdf(pdf_bytes)
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Dependência não instalada: {exc}. Execute: pip install anthropic",
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=500, detail=f"Erro ao processar PDF: {exc}"
        ) from exc

    return {"config_json": config_json}


@app.post("/api/generate")
def generate(
    payload: dict,
    skip_cover: bool = False,
    authorization: str | None = Header(default=None),
) -> FileResponse:
    _require_auth(authorization, "Entre para gerar o PPTX")

    import json as jsonlib
    import os

    requested_template = str((payload.get("files") or {}).get("template", "") or "").strip()
    if requested_template and requested_template != DEFAULT_TEMPLATE:
        raise HTTPException(
            status_code=422,
            detail="files.template não é configurável; use o template do servidor.",
        )
    try:
        data_dict = payload.get("data", payload)
        data = Input.from_dict(data_dict)
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    template = resource_path(DEFAULT_TEMPLATE)
    if not template.exists():
        raise HTTPException(status_code=500, detail=f"Ficheiro não encontrado: {template}")
    # Letras vêm do SQLite (com fallback data/songs.json); chave 'songs' legada ignorada.
    args = Namespace(template=str(template))
    with tempfile.TemporaryDirectory(prefix="icpc-") as tmp:
        # Engine saves to data.output_file in CWD; run isolated then move.
        prev_cwd = os.getcwd()
        os.chdir(tmp)
        try:
            try:
                warnings = PresentationEngine(args).generate(
                    data, with_cover=not skip_cover
                )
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


# Serve SPA build when present (Docker single-URL + desktop bundle mode).
_frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if _frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(_frontend_dist), html=True), name="spa")
