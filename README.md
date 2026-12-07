# ICPC PPTX — monorepo

Single-URL app for non-technical volunteers: open, fill, click Gerar, download PPTX.

## Layout

- `frontend/` — Vite + React + TS SPA (JSON config editor). Run commands inside this folder.
- `backend/` — Python engine (`engine/`, `model/`, `operations/`) + `main.py` CLI + `api.py` FastAPI (`POST /api/generate`, `GET /api/catalog`, `GET /health`).
- `data/` — single source: `ICPC_Culto_Dominical_Template.pptx`, `acf.json`, `songs.json` (backup) + `songs.db` (SQLite replica), `texts.json` (backup) + `texts.db` (SQLite replica).
- `shared/schema.json` — canonical contract (`program[]`).
- `src-tauri/` — desktop shell (Windows + macOS), bundles `frontend/dist` + `icpc-engine` sidecar + `data/`.
- `config.json` — canonical `program[]` example (week-18 service). `ICPC_Culto_Dominical_18.pptx` — ordering reference only, do not modify.

## Quickstart

Frontend:
```
pnpm --dir frontend install
pnpm --dir frontend dev      # proxies /api -> localhost:8000
```

Backend API:
```
pip install -r backend/requirements.txt
uvicorn backend.api:app --port 8000   # from repo root
# or: cd backend && uvicorn api:app --port 8000
```

CLI:
```
cd backend && python main.py --config ../config.json
```

## Cânticos: SQLite → JSON backup (export loop)

Runtime reads lyrics from SQLite (`data/songs.db`, auto-seeds from `data/songs.json`
when empty). `POST /api/sync` pulls Firestore → SQLite, but does **not** touch the
JSON files. After any lyric change (app edit or sync), refresh the backup and commit:

```
make export-songs-json   # SQLite -> data/songs.json + frontend/public/data/songs.json
make check-songs-json    # CI: fail if backup is stale
```

`frontend/public/data/songs.json` is the offline browsing copy (titles + lyrics).
The old `ICPC_Canticos.pptx` archive was removed; one-time restores use
`python backend/seed_songs.py --from-pptx <file>`.

## Cânticos: Firebase (login + sync)

Frontend login (email/senha) usa `VITE_FIREBASE_*` em `frontend/.env`.
O backend valida o idToken e lê/escreve o Firestore via **firebase-admin**,
que exige credencial de servidor. Sem ela, `POST /api/sync` e
`PUT /api/songs/{code}` respondem `503 Backend sem acesso ao Firebase`
(em vez de 401) e o app mostra a mensagem sem derrubar a sessão.

```
# 1. Firebase console → Project settings → Service accounts → Generate new private key
# 2. Rode o backend com a chave:
GOOGLE_APPLICATION_CREDENTIALS=/caminho/service-account.json uvicorn backend.api:app --port 8000
```

## Textos: prefill text blocks

Blocos de texto fixos (orações, avisos, Pai Nosso...) vivem em `data/texts.json`
+ `data/texts.db` e no Firestore (`texts/{CODE}`), editáveis na view "Textos".
Setup, endpoints, modelo de dados e troubleshooting: [`docs/texts.md`](docs/texts.md).

## Next steps

- `src-tauri/tauri.conf.json` is a skeleton; add icons in `src-tauri/icons/` and PyInstaller sidecar `binaries/icpc-engine` per OS before `tauri build`.
