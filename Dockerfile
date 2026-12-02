# syntax=docker/dockerfile:1
# ──────────────────────────────────────────────────────────────────────────
# Reanimator — COBOL-to-Python translator + equivalence prover
# Multi-stage build: backend + frontend
# ──────────────────────────────────────────────────────────────────────────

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

# Install system dependencies
RUN apt-get update -qq \
    && apt-get install -y --no-install-recommends gnucobol3 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Verify GnuCOBOL installation
RUN cobc --version

# Create non-root user
RUN useradd --create-home --shell /bin/bash app

# Set working directory
WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY reanimator/ reanimator/
COPY samples/ samples/

# Copy frontend dist from frontend-build stage
COPY --from=frontend-build /build/dist /app/frontend-dist

# Set ownership
RUN chown -R app:app /app

# Switch to non-root user
USER app

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TMPDIR=/tmp

# Expose default port (Render will override with PORT env var)
EXPOSE 8000

# Health check - uses PORT if set, otherwise 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import urllib.request, os; urllib.request.urlopen(f'http://localhost:{os.getenv(\"PORT\", \"8000\")}/healthz')"

# Start command using PORT environment variable (Render provides this)
# Using shell form to allow environment variable expansion
CMD sh -c "uvicorn reanimator.api:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --timeout-keep-alive 300"
