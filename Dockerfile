# syntax=docker/dockerfile:1
# ──────────────────────────────────────────────────────────────────────────
# Reanimator — COBOL-to-Python translator + equivalence prover
# Multi-stage build: backend + frontend
# ──────────────────────────────────────────────────────────────────────────

# ---------------------------------------------------------------------------
# Backend build stage
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS backend-build

RUN apt-get update -qq \
    && apt-get install -y --no-install-recommends gnucobol3 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

RUN cobc --version
RUN useradd --create-home --shell /bin/bash app

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY reanimator/ reanimator/
COPY samples/ samples/

# ---------------------------------------------------------------------------
# Frontend build stage
# ---------------------------------------------------------------------------
FROM node:24-alpine AS frontend-build

WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci --prefer-offline --no-audit
COPY frontend/ ./
RUN npm run build

# ---------------------------------------------------------------------------
# Final production stage
# ---------------------------------------------------------------------------
FROM python:3.12-slim

RUN apt-get update -qq \
    && apt-get install -y --no-install-recommends gnucobol3 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --shell /bin/bash app
WORKDIR /app

# Copy backend from backend-build stage
COPY --from=backend-build /app /app

# Copy frontend dist from frontend-build stage
COPY --from=frontend-build /build/dist /app/frontend-dist

RUN chown -R app:app /app
USER app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TMPDIR=/tmp

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c \
        "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz')"

CMD ["uvicorn", "reanimator.api:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1", \
     "--timeout-keep-alive", "30"]
