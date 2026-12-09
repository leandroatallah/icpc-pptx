.PHONY: install dev dev-backend dev-frontend build start cli smoke clean help pdf-to-prompt

VENV ?= backend/.venv
VENV_ABS := $(CURDIR)/$(VENV)
PY := $(VENV_ABS)/bin/python
UVICORN := $(VENV_ABS)/bin/uvicorn
PORT ?= 8000
CONFIG ?= config.json

help: ## Show targets
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | sort | awk -F':.*?## ' '{printf "  %-12s %s\n", $$1, $$2}'

install: ## Install frontend + backend deps
	pnpm --dir frontend install
	python3 -m venv $(VENV)
	$(VENV_ABS)/bin/pip install -r backend/requirements.txt

dev-backend: ## Run FastAPI only (:8000)
	$(UVICORN) backend.api:app --port $(PORT) --reload --reload-dir backend

dev-frontend: ## Run Vite only (:5173, proxies /api -> :8000)
	pnpm --dir frontend dev

dev: ## Run backend + frontend together (Ctrl-C stops both)
	@trap 'kill 0' INT TERM; \
	$(UVICORN) backend.api:app --port $(PORT) --reload --reload-dir backend & \
	pnpm --dir frontend dev & \
	wait

build: ## Production SPA bundle -> frontend/dist
	pnpm --dir frontend build

start: build ## Single-URL prod: FastAPI serves frontend/dist (:8000)
	$(UVICORN) backend.api:app --port $(PORT)

cli: ## CLI: make cli CONFIG=config.json
	cd backend && $(VENV_ABS)/bin/python main.py --config ../$(CONFIG)

smoke: ## Backend smoke tests + catalog count (fills SQLite replica from JSON backup first)
	$(PY) -m compileall backend -q
	$(PY) backend/seed_songs.py
	$(PY) backend/tests_smoke.py
	$(PY) backend/tests_contract.py
	$(PY) backend/tests_api.py

sync-catalog: ## Regenerate frontend mock catalog from JSON backup
	$(PY) backend/catalog_to_json.py

seed-songs: ## Fill offline SQLite replica (data/songs.db) from JSON backup
	$(PY) backend/seed_songs.py

export-songs-json: ## Export SQLite replica to git-tracked JSON backup (data + frontend offline copy)
	$(PY) backend/seed_songs.py --export-json

import-songs-json: ## Reseed SQLite replica from JSON backup (no PPTX needed)
	$(PY) backend/seed_songs.py --import-json

check-songs-json: ## CI: fail if JSON backup is stale vs SQLite
	$(PY) backend/seed_songs.py --check-json

clean: ## Remove build outputs + venv
	rm -rf frontend/dist backend/__pycache__ backend/*/__pycache__
	rm -f backend/ICPC_Culto_Dominical_*.pptx

pdf-to-prompt: ## Print the PDF→config prompt (tool-aware, no catalog embedded); copy to macOS clipboard. Use --with-catalog to embed the full catalog instead.
	@$(PY) backend/pdf_to_prompt.py
