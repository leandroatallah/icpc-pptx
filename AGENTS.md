# AGENTS.md — ICPC PPTX Config Generator

SPA (Vite + React + TS + Tailwind v4) that builds the JSON config consumed by the PPTX backend. Frontend only, no API. UI language: Portuguese. Code keys: English; user-visible values: Portuguese.

## Commands

- `pnpm dev` / `pnpm build` (build = `tsc -b && vite build`). Package manager: pnpm@10.28.1.

## Constraints (do not break)

- Never modify `config.json`, `ICPC_Culto_Dominical_18.pptx` (ordering reference only, NOT generated from `config.json`).
- `src/lib/buildConfig.ts` is the single output switch point. New format is standard (`files, data{title, supper, program}`); legacy derived for backend compat with key order `files, data, week, music, child_music, read, supper` and fixed `week: "00"`.
- `files.*` is a hidden constant; the form edits `data` only.
- V1 block types only: `song, reading, title, text, supper`. No `image`/`video`/`header`/week field.
- Form starts empty (`emptyForm()`); draft persists in localStorage key `icpc-config-draft-v2`.
- Styling: light UI, olive (`olive-*` theme tokens in `src/index.css`) for highlights/primary actions; no CDN Tailwind.
- Copy/Download emit the legacy format.

## Conventions

- `src/lib/`: `types.ts` (model), `blocks.ts` (labels, `createBlock`, `emptyForm`), `buildConfig.ts`, `importConfig.ts` (paste/upload new + legacy formats), `catalog.ts` (`fold()` makes search accent-insensitive — keep it), `validation.ts` (`collectIssues` → IssuesModal; red rings on invalid fields/cards), `storage.ts`, `download.ts`, `week18Example.ts` (reset button only).
- Song blocks lock after selection (`Trocar` reopens search); blank songs = `customTitle` + `paragraphs[]`.
- UX shape: editor + `Resumo` sidebar + fixed footer (`Pré-visualizar JSON` modal, `Copiar`, `Baixar`); footer pendências open `IssuesModal`; loader always confirms before replacing progress.
- Verify with `pnpm build` + legacy round-trip vs `config.json` (`music/child_music/read` must match; `supper` differs by design).
