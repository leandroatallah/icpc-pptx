# AGENTS.md — ICPC PPTX (monorepo)

Monorepo: `frontend/` (Vite + React + TS + Tailwind v4) builds JSON config; `backend/` (Python FastAPI + PresentationEngine) generates PPTX; `data/` single source (Template/songs.json+songs.db/acf.json); `shared/schema.json` canonical contract; `src-tauri/` desktop shell. UI language: Portuguese. Code keys: English; user-visible values: Portuguese.

## Commands

- Frontend (run inside `frontend/`): `pnpm dev` / `pnpm build` (build = `tsc -b && vite build`). Package manager: pnpm@10.28.1. Dev proxies `/api`, `/health` → `http://localhost:8000`.
- Backend (run inside `backend/`): `pip install -r requirements.txt`; CLI `python main.py --config ../config.json`; API `uvicorn api:app --port 8000` (or `uvicorn backend.api:app` from root).

## Constraints (do not break)

- Never modify `ICPC_Culto_Dominical_18.pptx` (ordering reference only, NOT generated from `config.json`).
- `frontend/src/lib/buildConfig.ts` is the single output switch point. Canonical format only (`files, data{title, program}`); no week field, no `supper` boolean (ceia = `supper` block in `program[]`), no `music/child_music/read` keys. Output filename derives from title slug (`ICPC_{slug}.pptx`).
- `files.*` is a hidden constant; the form edits `data` only.
- V1 block types only: `song, reading, title, text, supper`. No `image`/`video`/`header` types. Engine renders `program[]` in order (positional builder on template-as-library); every block renders or produces a backend warning.
- Form starts empty (`emptyForm()`); draft persists in localStorage key `icpc-config-draft-v3`.
- Styling: light UI, olive (`olive-*` theme tokens in `frontend/src/index.css`) for highlights/primary actions; no CDN Tailwind.
- Copy/Download emit the canonical format.
- Backend imports assume CWD=`backend/` (`from model...`, `from operations...`, `from paths...`); `backend/paths.py:resource_path()` resolves `data/` for dev, `sys._MEIPASS` (PyInstaller), and `ICPC_RESOURCE_DIR` (Tauri).

## Conventions

- `frontend/src/lib/`: `types.ts` (model), `blocks.ts` (labels, `createBlock`, `emptyForm`), `buildConfig.ts` (canonical only), `importConfig.ts` (paste/upload `program[]` only, hard-rejects others), `catalog.ts` (`fold()` accent-insensitive — keep it; API-first `GET /api/catalog`, mock fallback; regenerate via `make sync-catalog`), `validation.ts` (`collectIssues` → IssuesModal; `songCandidates` accepts numeric + `A23`/`C3` codes), `generatePptx.ts` (`POST /api/generate` → blob + `X-ICPC-Slides`/`X-ICPC-Warnings` report), `storage.ts`, `download.ts`, `week18Example.ts` (reset button only).
- Song blocks lock after selection (`Trocar` reopens search); blank songs = `customTitle` + `paragraphs[]`.
- UX shape: editor + `Resumo` sidebar (total + block list only) + fixed footer (`Pré-visualizar JSON` modal, `Baixar PPTX` primary); footer pendências open `IssuesModal`; loader always confirms before replacing progress. Green result line reports filename + slide count + backend warnings.
- Verify with `pnpm --dir frontend build`. Backend: `make smoke` (`compileall` + `tests_smoke.py`: catalog 69, program parsing/slug, title passthrough, program-order generation with zero placeholder remnants).
