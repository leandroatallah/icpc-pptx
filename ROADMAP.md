# ROADMAP — pendings + improvements (priority ordered)

Evidence from current tree. File refs are exact.

## Deployment roadmap — web production (added 2026-12-09)

Detailed plan: `/Users/leandroatallah/.opencode/plan/deploy-v2.md` (local).
The P0–P2 sections below are historical product backlog; this section tracks production rollout.

### Progress log (persists across sessions)

- **2026-12-09 — M0 complete.** `Dockerfile` + `.dockerignore`, auth allowlist (`ICPC_ALLOWED_EMAILS`), auth on `/api/generate` + `/api/pdf-extract`, fixed server template (request `files.template` rejected), feature flags, API + contract tests.
- **2026-12-09 — allowlist removida.** App sem dados sensíveis; `ICPC_ALLOWED_EMAILS` eliminado (env, API, testes, README). Auth segue exigindo idToken válido; cadastro fechado no console cobre abuso.
- **Verified:** `pnpm --dir frontend build`; `make smoke` (45 smoke + 5 contract + 9 API); `catalog_to_json.py --check`; `seed_songs.py --check-json`. `data/songs.json` + `frontend/public/data/songs.json` resynced from SQLite.
- **Open:** `docker build` not run (Docker daemon offline locally). Run once before M1.
- **Next action:** M1 — needs GCP project/region + Firebase users. Then build/push Artifact Registry, deploy Cloud Run `--tag=preview --no-traffic`, post-deploy smoke.

### M0 — production hardening

- [x] Add `Dockerfile` + `.dockerignore`; exclude `backend/.env`, `frontend/.env`, venvs, `node_modules`, SQLite DBs, reference deck.
- [x] Align `shared/schema.json` with `frontend/src/lib/buildConfig.ts` (`files.template` only; resolve `title`/`kyrie` drift).
- [x] Add backend email allowlist; reject non-team Firebase accounts. _(removida em 2026-12-09 — qualquer conta Firebase válida é aceita)_
- [x] Require auth on `POST /api/generate`; send Firebase ID token from `frontend/src/lib/generatePptx.ts`.
- [x] Send ID token from `frontend/src/lib/pdfExtract.ts` even while PDF is disabled.
- [x] Stop trusting request `files.template`; always use `data/ICPC_Culto_Dominical_Template.pptx`.
- [x] Add `VITE_ENABLE_ADMIN=0`, `VITE_ENABLE_PDF_IMPORT=0`, backend `ICPC_ENABLE_PDF=0`.
- [x] Add API smoke tests: health, catalog, generate, auth 401, traversal rejection, PDF 503.
- [x] Add contract test for schema vs `buildConfig()` and `config.json`.
- [x] Verify `pnpm --dir frontend build`, `make smoke`, `catalog_to_json --check`, `seed_songs --check-json`.

Exit: container builds, no secret in image, auth tests pass, `config.json` generates a valid PPTX.
Local note (2026-12-09): all gates above pass; `docker build` not executed here (Docker daemon offline) — run once before M1.

### M1 — Stage 1 MVP (read-only generator)

Scope: login, editor, catalog search, text presets, generate/preview/download. No Cânticos/Textos admin, no Firestore sync, no PDF.

- [ ] Build and push image to Artifact Registry.
- [ ] Deploy Cloud Run with `--tag=preview --no-traffic`.
- [ ] Configure Firebase Auth authorized domain + manual team users.
- [ ] Set `ICPC_REQUIRE_AUTH=1`, `ICPC_DATA_DIR=/tmp/icpc-data`, ADC project.
- [ ] Run post-deploy smoke: `/health`, `/api/catalog`, `/api/generate`.
- [ ] Test login, generation, download, PowerPoint open.
- [ ] Move 100% traffic; announce URL.

Exit: team can build a service and download a valid PPTX from production.

### M2 — Stage 2 (live catalog/admin)

- [ ] Grant Cloud Run service account `roles/datastore.user`.
- [ ] Add startup Firestore → SQLite pull for songs + texts (non-fatal).
- [ ] Add pending-write flush on startup.
- [ ] Enable Cânticos/Textos views.
- [ ] Choose cache durability: ephemeral `/tmp` + boot pull vs persistent volume + max instances 1.
- [ ] Schedule Firestore export/backup.
- [ ] Tighten `firestore.rules` (backend admin bypasses rules).
- [ ] Test edit → restart/redeploy → edit persists.

Exit: catalog edits survive redeploys without manual JSON refresh.

### M3 — Stage 3 (Importar PDF)

- [ ] Add `ANTHROPIC_API_KEY` via Secret Manager.
- [ ] Enable `VITE_ENABLE_PDF_IMPORT=1` and `ICPC_ENABLE_PDF=1`.
- [ ] Require auth; add per-user quota/rate limit (cost guard for Claude calls).
- [ ] Keep 20 MB cap; set 120–300s timeout; log token usage, not PDF content.
- [ ] Set Anthropic budget alert.
- [ ] Test authenticated import and anonymous rejection.

Exit: PDF import works for team only, with cost control.

### M4 — optional hardening

- [ ] Security headers + `noindex` while internal.
- [ ] IAP/Google Workspace if lyrics must not be public.
- [ ] Custom domain.
- [ ] Uptime/error alerts, image vulnerability scan, release runbook.

Not planned: desktop/Tauri build. Removed from the repository.

## P0 — correctness / silent data loss (do first)

### 1. Frontend still uses mock catalog — DONE; backend real catalog unused
- `frontend/src/lib/catalog.ts:5-11` fetches `public/data/songs.mock.json` (242 lines, mostly placeholder titles `Cântico 1`, `Cântico 2`).
- `backend/api.py:GET /api/catalog` served SQLite/JSON backup (69 songs: 57 adult + 12 kids, verified; PPTX archive since removed), but no frontend caller.
- Consequence: `App.tsx:catalogIds` validates against mock IDs, so real songs can be rejected and mock IDs can pass validation then fail at generation (`Catalog.get_song` raises `KeyError` → HTTP 500, Portuguese message lost).
- Do:
  - `loadCatalog()` tries `GET /api/catalog` first, falls back to mock JSON offline; keep `fold()` accent-insensitive search unchanged.
  - Unify ID scheme: mock uses bare numbers, backend resolves `A{n}`/`C{n}` via `isKids`. Store canonical `A23`/`C3` codes end to end, or map explicitly at `buildLegacyConfig` boundary with a test.
  - Surface backend `KeyError: Cântico não encontrado` as HTTP 422 with song code so footer banner shows which block failed.
- Accept: catalog search shows real titles; selecting song + `Baixar PPTX` never 500s on ID mismatch.

### 2. Bible readings never inserted — DONE (largest "unfilled slides" item)
- `backend/engine/presentation_engine.py:55` has `#self._execute_read_insertions(...)` commented out; module-level `_execute_read_insertions:174` references `self`, nonexistent `Inserter.move_slide_after` and `self._create_bible_read_slides` — dead code.
- `Replacer` only substitutes the reference string into `<readN>`; no verse slides are created. Read slides remain stubs without verse text.
- Do:
  - Implement verse-slide creation (duplicate reference slide layout, fill `verse_text` from `BibleHandler.get_verse`), insert after anchor with offset accumulation (same pattern as `_execute_insertions:129`), then remove the `<readN>` anchor or keep it as section header — decide vs reference deck `ICPC_Culto_Dominical_18.pptx`.
  - Handle long passages (split across slides), invalid references (422 with reference string).
- Accept: `read: ["Rm 8:28-30"]` produces filled verse slides, zero `<readN>` remnants (verified by placeholder scan).

### 3. `program[]` order + block types dropped — PARTIAL (warn path done, full program[] backend open) by legacy bridge
- `frontend/src/lib/buildConfig.ts:53 buildLegacyConfig` flattens only `song` (with `songId`) and `reading`. `title`, `text`, `supper` blocks, blank songs (`customTitle` + `paragraphs[]`), and `supper.notes` are silently discarded.
- `backend/model/input.py` knows only `week/music/child_music/reads/supper` — no `program[]`, no `title`.
- Consequence: user arranges meaningful order, backend regenerates fixed template order; blank-song content lost without warning.
- Do (pick one, in order of preference):
  - a) Backend accepts canonical `program[]` (`shared/schema.json`) and drives insertion order from it; keep legacy adapter for old payloads.
  - b) Short-term: `collectIssues` warns `title/text` blocks and blank songs are ignored by backend (explicit, not silent) until (a) lands.
- Accept: no block type is silently lost — either rendered or warned.

### 4. Week fixed to `"00"` — DONE (derived from title), form title never reaches backend
- `buildLegacyConfig:67` hardcodes `week: "00"`; `Input.from_dict` derives `output_file=ICPC_Culto_Dominical_{week}.pptx` and `<$week>` replacement from it.
- Consequence: every download is `ICPC_Culto_Dominical_00.pptx` with `<$week>` → `00`; `FormState.title` (e.g. `18º Domingo`) never sent.
- Do: own week/title explicitly — add week (or date→week) field to form or derive from title; pass through `program[]` canonical payload; remove `"00"` placeholder.
- Accept: filename and `<$week>` reflect real service, no `00` outputs.

## P1 — fidelity vs reference deck

### 5. Verify header-slide inclusion — DONE (lyrics-only, 64+verses) + insertion offsets vs week-18 reference
- `backend/operations/catalog_handler.py` `slide_idxs` now includes the `CÂNTICO Axx/Cxx` header slide (flush + header-index fix). Open question: does reference `ICPC_Culto_Dominical_18.pptx` contain those headers, or lyrics-only?
- `Inserter.insert_song:19` calls `SlideCopier.copy_slide(..., target_slide_index=dst_pos)` in a loop with `dst_pos+=1`; `PresentationEngine._execute_insertions` accumulates `offset`. Confirm `target_slide_index` means insert-before (not overwrite/after) and that multi-song offsets match reference ordering.
- Do: automated diff test — generate week-18 config, compare slide count, order of song groups, and placeholder remnants vs reference deck. Encode expected behavior (skip header vs keep header) from that comparison.
- Accept: week-18 generation matches reference slide count/order; test guards regressions.

### 6. Replacer misses non-text-frame — DONE (tables/groups/notes, run-first) shapes + destroys run formatting
- `backend/operations/replacer.py:10-19` visits only shapes with `has_text_frame`. Tables, charts, grouped shapes, headers/footers, notes are skipped.
- `_replace_in_paragraph_text:46` sets `paragraph.text = replaced_text`, wiping per-run fonts/colors when a placeholder spans runs; run-level pass runs first but paragraph fallback still fires.
- Do: extend traversal to tables (`cell.text_frame`), groups (recursive), headers/footers; prefer run-level replacement only, keep paragraph fallback only when placeholder spans runs and re-apply base formatting.
- Accept: placeholders inside tables/groups replaced; surrounding formatting preserved.

### 7. Stale placeholder slides — DONE (unified sweep) can survive cleanup
- `_discover_placeholders:102` finds music anchors only; read anchors use `_discover_read_placeholders:155`. Cleanup `generate:58-59` re-discovers music placeholders only, so replaced-but-unexpanded `<readN>` slides and supper slides (when `supper=true` but template anchor missing) may survive.
- Do: unified final sweep — rescan music + read + supper anchors post-insertion, assert zero remnants, log what was removed.
- Accept: output contains zero `<$...>`, `<readN>` remnants.

## P2 — robustness / UX / tooling

### 8. Post-generation verification — DONE (X-ICPC-* headers + footer report) report
- `POST /api/generate` returns bare file; no slide count, no warning list (e.g. dropped blocks, missing songs).
- Do: return verification header/body — slide count, songs inserted, placeholders remaining (must be 0), warnings (dropped block types). Footer shows summary; banner shows warnings.
- Accept: every download accompanied by machine-checkable report.

### 9. Offline catalog sync — DONE (make sync-catalog + CI check) tooling
- Mock JSON drifts from real PPTX (242 mock rows vs 69 real songs).
- Do: `backend` script `catalog_to_json.py` regenerating `frontend/public/data/songs.mock.json` shape `{id, title}` from real PPTX; run in CI, commit diff visible. Frontend fallback stays fresh.
- Accept: `make sync-catalog` reproduces mock from `data/` deterministically.

### 10. Error mapping — DONE (422 PT + candidates parity) + validation parity
- Backend raises raw `KeyError`/`ValueError`/`FileNotFoundError`; only `generate()` input parsing maps to 422. `Catalog.get_song` miss during `_resolve_*` → unhandled 500.
- Frontend `validation.ts` can't know backend-side failures (unknown song number, bad bible ref).
- Do: catch domain errors in `POST /api/generate` → 422 `{detail, code}` in Portuguese; `generatePptx.ts` displays code + block. Add parity test: each `collectIssues` case maps to backend behavior.
- Accept: no 500 for user-fixable input; every error names the offending block/value.

### 11. Tests + CI gates — DONE (tests_smoke.py + CI)
- Current CI (`build.yml`): frontend build + `compileall` only. No round-trip, no generation test.
- Do, in order:
  1. Legacy round-trip test: `config.json` → parsed program blocks vs original (`music/child_music/read` match).
  2. Catalog test: 69 songs, `A23`/`C3` resolvable, last song present (flush regression).
  3. Generation test: week-18 payload → valid PPTX, expected slide count, zero placeholder remnants.
  4. Contract test: `shared/schema.json` validates both `buildNewConfig` and `buildLegacyConfig` outputs.
- Accept: `make smoke` + CI run all four; PRs blocked on failure.

## Suggested execution order
1. Items 1 + 4 (catalog wiring, week ownership) — unblock truthful end-to-end.
2. Item 2 (verse insertion) — closes biggest content gap.
3. Item 5 (reference diff test) — locks expected output before deeper engine edits.
4. Items 3 + 6 + 7 (program bridge, replacer, cleanup).
5. Items 8–11 (verification, sync, errors, tests).
