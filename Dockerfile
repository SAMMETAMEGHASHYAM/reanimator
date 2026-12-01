# syntax=docker/dockerfile:1
# ──────────────────────────────────────────────────────────────────────────
# Reanimator — COBOL-to-Python translator + equivalence prover
# Base: Python 3.12 slim (Debian Bookworm)
# ──────────────────────────────────────────────────────────────────────────

FROM python:3.12-slim

# --------------------------------------------------------------------------
# 1. System packages
#    gnucobol3 → installs cobc 3.2 and its C-runtime dependency (libcob4)
#    gcc is pulled in as a dependency of gnucobol3 (needed to link COBOL
#    objects); we keep it because equivalence.py calls `cobc -x` which must
#    link.
#    libgmp10, libdb5.3 are runtime libs for cobc; they come via gnucobol3
#    deps so we don't need to list them explicitly.
# --------------------------------------------------------------------------
RUN apt-get update -qq \
    && apt-get install -y --no-install-recommends \
         gnucobol3 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Verify cobc is on PATH
RUN cobc --version

# --------------------------------------------------------------------------
# 2. Create a non-root application user
#    Running as root inside a container is an unnecessary risk.
#    The user gets a home directory so Hypothesis can write its database.
# --------------------------------------------------------------------------
RUN useradd --create-home --shell /bin/bash app

# --------------------------------------------------------------------------
# 3. Python dependencies
#    Copy only requirements.txt first so this layer is cached when only
#    source files change.
# --------------------------------------------------------------------------
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --------------------------------------------------------------------------
# 4. Application source
#    Copy the whole project so tests can be run inside the container too.
# --------------------------------------------------------------------------
COPY . .

# Give the app user ownership of everything (including /app/samples for
# test reads and /tmp for cobc temp compilations).
RUN chown -R app:app /app

# --------------------------------------------------------------------------
# 5. Runtime configuration
# --------------------------------------------------------------------------
USER app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    # cobc writes temp files to /tmp which is always writable.
    TMPDIR=/tmp

EXPOSE 8000

# --------------------------------------------------------------------------
# 6. Health check
#    /healthz is a lightweight endpoint that does not invoke cobc.
# --------------------------------------------------------------------------
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c \
        "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz')"

# --------------------------------------------------------------------------
# 7. Start the API server
#    --workers 1: equivalence.check() spawns subprocesses per Hypothesis
#    example; multiple workers would multiply that pressure with no benefit
#    for a demo/proof-of-concept.
#    --timeout-keep-alive 30: long /check calls can run for tens of seconds.
# --------------------------------------------------------------------------
CMD ["uvicorn", "reanimator.api:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1", \
     "--timeout-keep-alive", "30"]
