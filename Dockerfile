# syntax=docker/dockerfile:1

# ---- Web build: Vite SPA -> /app/dist -------------------------------------
FROM node:22-slim AS web
WORKDIR /app
RUN corepack enable
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY frontend/ ./
ARG VITE_FIREBASE_API_KEY
ARG VITE_FIREBASE_AUTH_DOMAIN
ARG VITE_FIREBASE_PROJECT_ID
ARG VITE_ENABLE_ADMIN=0
ARG VITE_ENABLE_PDF_IMPORT=0
ENV VITE_FIREBASE_API_KEY=$VITE_FIREBASE_API_KEY \
    VITE_FIREBASE_AUTH_DOMAIN=$VITE_FIREBASE_AUTH_DOMAIN \
    VITE_FIREBASE_PROJECT_ID=$VITE_FIREBASE_PROJECT_ID \
    VITE_ENABLE_ADMIN=$VITE_ENABLE_ADMIN \
    VITE_ENABLE_PDF_IMPORT=$VITE_ENABLE_PDF_IMPORT
RUN pnpm build

# ---- Runtime: FastAPI + frontend/dist on one origin ----------------------
FROM python:3.12-slim AS runtime
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ICPC_DATA_DIR=/tmp/icpc-data \
    ICPC_ENABLE_PDF=0

RUN useradd --create-home --uid 10001 app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend/ /app/backend/
COPY data/ /app/data/
COPY shared/ /app/shared/
COPY --from=web /app/dist /app/frontend/dist/

USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn backend.api:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1"]
