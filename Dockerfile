# Stage 1: Build React + Vite frontend
FROM node:24-slim AS frontend-builder
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Lightweight Python 3.15 runtime with uv
FROM python:3.15-slim AS runtime
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /uvx /usr/local/bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=python3.15 \
    PORT=8080 \
    HOST=0.0.0.0 \
    DATABASE_PATH=/data/times-over.db \
    STATIC_DIR=/app/static \
    CORS_ORIGINS=""

WORKDIR /app

COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN uv sync --frozen --no-dev --no-install-project

COPY backend/src ./src
RUN uv sync --frozen --no-dev --no-editable

COPY --from=frontend-builder /src/frontend/dist /app/static

RUN mkdir -p /data

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8080\")}/api/health')"

CMD ["sh", "-c", "exec /app/.venv/bin/uvicorn times_over.main:app --host ${HOST:-0.0.0.0} --port ${PORT:-8080} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
