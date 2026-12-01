"""T-API integration tests using FastAPI's TestClient.

Tests run entirely in-process via HTTPX AsyncClient / TestClient — no server
is started.  The /check tests that actually invoke cobc are skipped when cobc
is not installed.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from reanimator.api import app

ROOT = Path(__file__).resolve().parents[2]
COBC = shutil.which("cobc")

client = TestClient(app, raise_server_exceptions=True)

# ---------------------------------------------------------------------------
# Fixtures: COBOL source snippets
# ---------------------------------------------------------------------------

CONST_COBOL = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. CONST.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    MOVE 42 TO X.
    DISPLAY X.
    STOP RUN.
"""

ADD_COBOL = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. ADD-TEST.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 A PIC 9(3).
01 B PIC 9(3).
01 C PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT A.
    ACCEPT B.
    ADD A TO B GIVING C.
    DISPLAY C.
    STOP RUN.
"""

UNSUPPORTED_COBOL = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. BAD.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    CALL "extprog" USING X.
    STOP RUN.
"""

INTEREST_SRC = (ROOT / "samples" / "interest.cob").read_text()


# ---------------------------------------------------------------------------
# POST /translate — happy path
# ---------------------------------------------------------------------------

class TestTranslateHappyPath:
    def test_returns_200(self):
        resp = client.post("/translate", json={"source": CONST_COBOL})
        assert resp.status_code == 200

    def test_response_has_python_key(self):
        resp = client.post("/translate", json={"source": CONST_COBOL})
        assert "python" in resp.json()

    def test_returned_python_is_valid(self):
        resp = client.post("/translate", json={"source": CONST_COBOL})
        py = resp.json()["python"]
        compile(py, "<api-generated>", "exec")  # must not raise

    def test_returned_python_contains_cobol_field(self):
        resp = client.post("/translate", json={"source": CONST_COBOL})
        py = resp.json()["python"]
        assert "CobolField" in py

    def test_returned_python_contains_stop_run(self):
        resp = client.post("/translate", json={"source": CONST_COBOL})
        py = resp.json()["python"]
        assert "raise SystemExit(0)" in py

    def test_translate_interest(self):
        resp = client.post("/translate", json={"source": INTEREST_SRC})
        assert resp.status_code == 200
        py = resp.json()["python"]
        compile(py, "<interest>", "exec")


# ---------------------------------------------------------------------------
# POST /translate — error path
# ---------------------------------------------------------------------------

class TestTranslateErrors:
    def test_unsupported_feature_returns_422(self):
        resp = client.post("/translate", json={"source": UNSUPPORTED_COBOL})
        assert resp.status_code == 422

    def test_unsupported_feature_has_error_key(self):
        resp = client.post("/translate", json={"source": UNSUPPORTED_COBOL})
        body = resp.json()
        assert "error" in body
        assert len(body["error"]) > 0

    def test_unsupported_feature_error_mentions_call(self):
        resp = client.post("/translate", json={"source": UNSUPPORTED_COBOL})
        assert "CALL" in resp.json()["error"] or "call" in resp.json()["error"].lower()

    def test_empty_source_returns_422(self):
        resp = client.post("/translate", json={"source": ""})
        assert resp.status_code == 422

    def test_missing_source_field_returns_422(self):
        # Pydantic validation — source is required
        resp = client.post("/translate", json={})
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# POST /check — validation
# ---------------------------------------------------------------------------

class TestCheckValidation:
    def test_max_examples_zero_rejected(self):
        resp = client.post("/check", json={"source": CONST_COBOL, "max_examples": 0})
        assert resp.status_code == 422

    def test_max_examples_over_500_rejected(self):
        resp = client.post("/check", json={"source": CONST_COBOL, "max_examples": 501})
        assert resp.status_code == 422

    def test_max_examples_500_accepted(self):
        # Validation only — we don't want to run cobc here, so use
        # an unsupported COBOL that returns 422 from ParseFailure before cobc.
        resp = client.post(
            "/check", json={"source": UNSUPPORTED_COBOL, "max_examples": 500}
        )
        # 422 from ParseFailure, NOT from Pydantic (which would mean > 500 is rejected)
        assert resp.status_code == 422
        assert "error" in resp.json()

    def test_unsupported_feature_returns_422_before_cobc(self):
        resp = client.post("/check", json={"source": UNSUPPORTED_COBOL})
        assert resp.status_code == 422
        assert "error" in resp.json()


# ---------------------------------------------------------------------------
# POST /check — cobc-dependent tests
# ---------------------------------------------------------------------------

@pytest.mark.skipif(COBC is None, reason="cobc not installed")
class TestCheckWithCobc:
    def test_const_program_returns_ok(self):
        resp = client.post(
            "/check", json={"source": CONST_COBOL, "max_examples": 10}
        )
        assert resp.status_code == 200
        assert resp.json() == {"result": "ok"}

    def test_add_program_returns_ok(self):
        resp = client.post(
            "/check", json={"source": ADD_COBOL, "max_examples": 10}
        )
        assert resp.status_code == 200
        assert resp.json() == {"result": "ok"}

    def test_interest_returns_ok(self):
        resp = client.post(
            "/check", json={"source": INTEREST_SRC, "max_examples": 20}
        )
        assert resp.status_code == 200
        assert resp.json() == {"result": "ok"}

    def test_mismatch_detected(self):
        """Patched codegen generates wrong Python → endpoint returns mismatch.

        We patch generate() inside reanimator.equivalence (where check() calls
        it) so the compiled COBOL binary and the Python module diverge.
        """
        import unittest.mock as mock
        import reanimator.equivalence as eq_module

        # Return python that always prints "WRONG" regardless of input
        def _bad_generate(ast, symbols):
            return (
                "import sys\n"
                "_ = sys.stdin.read()\n"  # consume input so cobc binary doesn't hang
                'sys.stdout.write("WRONG\\n")\n'
            )

        with mock.patch.object(eq_module, "generate", _bad_generate):
            resp = client.post(
                "/check", json={"source": CONST_COBOL, "max_examples": 5}
            )

        assert resp.status_code == 200
        body = resp.json()
        assert body["result"] == "mismatch"
        assert "inputs" in body
        assert "cobc_stdout" in body
        assert "python_stdout" in body


# ---------------------------------------------------------------------------
# GET /healthz
# ---------------------------------------------------------------------------

class TestHealthz:
    def test_returns_200(self):
        resp = client.get("/healthz")
        assert resp.status_code == 200

    def test_returns_ok_body(self):
        resp = client.get("/healthz")
        assert resp.json() == {"status": "ok"}
