"""Reanimator FastAPI application (T-API).

Endpoints
---------
POST /translate
    body:  { "source": "<cobol>" }
    200:   { "python": "<generated python>" }
    422:   { "error": "<friendly message>" }

POST /check
    body:  { "source": "<cobol>", "max_examples": 300 }
    200:   { "result": "ok" }
     or    { "result": "mismatch", "inputs": [...],
             "cobc_stdout": "...", "python_stdout": "..." }
    422:   { "error": "<friendly message>" }

Both endpoints parse and analyse the source before touching cobc, so
unparseable COBOL never reaches the compiler.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from reanimator.codegen import generate
from reanimator.errors import (
    CompileFailure,
    EquivalenceError,
    LexError,
    ParseError,
    ParseFailure,
    ReanimatorError,
    SemanticError,
    UnsupportedFeatureError,
)
from reanimator.equivalence import CheckResult, Mismatch, Ok, check
from reanimator.lexer import tokenize
from reanimator.parser import parse
from reanimator.semantic import analyse

app = FastAPI(
    title="Reanimator",
    description="COBOL → Python translator and equivalence prover.",
    version="0.1.0",
)

# CORS — allow the React dev server and any configured FRONTEND_ORIGIN.
# In production the frontend is served from the same origin, but Render
# may put them on different subdomains.
import os as _os
_allowed_origins = [
    "http://localhost:5173",   # Vite dev server
    "http://localhost:3000",   # alternative dev
    "http://localhost:4173",   # vite preview
]
_frontend_origin = _os.environ.get("FRONTEND_ORIGIN", "")
if _frontend_origin:
    _allowed_origins.append(_frontend_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------

_MAX_EXAMPLES_LIMIT = 500


class TranslateRequest(BaseModel):
    source: str = Field(..., description="COBOL source text to translate.")


class TranslateResponse(BaseModel):
    python: str = Field(..., description="Generated Python source.")


class CheckRequest(BaseModel):
    source: str = Field(..., description="COBOL source text to check.")
    max_examples: Annotated[int, Field(ge=1, le=_MAX_EXAMPLES_LIMIT)] = Field(
        300, description="Hypothesis example count (1–500)."
    )


class CheckOkResponse(BaseModel):
    result: str = "ok"


class CheckMismatchResponse(BaseModel):
    result: str = "mismatch"
    inputs: list[str]
    cobc_stdout: str
    python_stdout: str


class ErrorResponse(BaseModel):
    error: str


# ---------------------------------------------------------------------------
# Shared helper: parse + analyse, raise HTTPException on failure
# ---------------------------------------------------------------------------

def _gate(source: str) -> tuple:
    """Run lex → parse → analyse.

    Returns (ast, symbols) on success.
    Raises ParseFailure (which the endpoint catches and turns into a 422).
    """
    try:
        tokens = tokenize(source)
        ast = parse(tokens)
        symbols = analyse(ast)
    except (LexError, ParseError, UnsupportedFeatureError, SemanticError) as exc:
        raise ParseFailure(inner=exc)
    return ast, symbols



# ---------------------------------------------------------------------------
# GET /healthz — lightweight liveness probe (no cobc invoked)
# ---------------------------------------------------------------------------

@app.get("/healthz", include_in_schema=False)
async def healthz():
    """Liveness probe used by Docker HEALTHCHECK and load balancers."""
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# POST /translate
# ---------------------------------------------------------------------------

@app.post(
    "/translate",
    response_model=TranslateResponse,
    responses={422: {"model": ErrorResponse}},
)
async def translate(req: TranslateRequest):
    """Translate COBOL source to Python.

    Returns 422 with a friendly error message if the source cannot be parsed
    or uses unsupported features.
    """
    from fastapi import Response
    from fastapi.responses import JSONResponse

    try:
        ast, symbols = _gate(req.source)
    except ParseFailure as exc:
        return JSONResponse(
            status_code=422,
            content={"error": exc.friendly()},
        )

    python_src = generate(ast, symbols)
    return TranslateResponse(python=python_src)


# ---------------------------------------------------------------------------
# POST /check
# ---------------------------------------------------------------------------

@app.post(
    "/check",
    responses={
        200: {"model": CheckOkResponse},
        422: {"model": ErrorResponse},
    },
)
async def check_equivalence(req: CheckRequest):
    """Check equivalence between COBOL and its generated Python translation.

    Returns ``{"result": "ok"}`` when all Hypothesis examples pass, or
    ``{"result": "mismatch", ...}`` with the shrunk counterexample.

    Returns 422 if the source cannot be parsed or compiled.

    ``check()`` uses Hypothesis internally, which must run in a plain OS
    thread (not inside the asyncio event loop).  We offload it via
    ``asyncio.to_thread`` so the event loop stays free and Hypothesis's
    internal state machinery is satisfied.
    """
    import asyncio
    from fastapi.responses import JSONResponse

    def _run_check() -> CheckResult:
        return check(req.source, max_examples=req.max_examples)

    try:
        result = await asyncio.to_thread(_run_check)
    except ParseFailure as exc:
        return JSONResponse(
            status_code=422,
            content={"error": exc.friendly()},
        )
    except CompileFailure as exc:
        return JSONResponse(
            status_code=422,
            content={"error": exc.friendly()},
        )

    if isinstance(result, Ok):
        return JSONResponse(content={"result": "ok"})

    assert isinstance(result, Mismatch)
    return JSONResponse(
        content={
            "result": "mismatch",
            "inputs": result.input_vector,
            "cobc_stdout": result.cobc_stdout,
            "python_stdout": result.python_stdout,
        }
    )

# ---------------------------------------------------------------------------
# Frontend — serve React app from /app/frontend-dist if it exists
# ---------------------------------------------------------------------------
import os
from pathlib import Path

_frontend_dist = Path("/app/frontend-dist")
if _frontend_dist.exists():
    # Serve the built frontend from / (root)
    app.mount("/", StaticFiles(directory=str(_frontend_dist), html=True), name="frontend")
