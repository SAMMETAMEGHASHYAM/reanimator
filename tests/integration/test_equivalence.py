"""Integration tests for the equivalence engine (T-EQ).

These tests require the ``cobc`` GnuCOBOL compiler to be installed.
They are automatically skipped when cobc is absent.
"""

from __future__ import annotations

import shutil

import pytest

from reanimator.equivalence import Mismatch, Ok, check
from reanimator.errors import CompileFailure, ParseFailure

# ---------------------------------------------------------------------------
# cobc availability guard
# ---------------------------------------------------------------------------

_COBC_AVAILABLE: bool = shutil.which("cobc") is not None

pytestmark = pytest.mark.skipif(
    not _COBC_AVAILABLE,
    reason="cobc (GnuCOBOL) compiler not found on PATH",
)

# ---------------------------------------------------------------------------
# Shared test programs
# ---------------------------------------------------------------------------

# A minimal program that accepts no input and always displays "042".
# Each section header and data item is on its own line so the parser
# can detect "01" at column 1.
_CONST_PROGRAM = """\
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

# A minimal program with two ACCEPTs and one DISPLAY — exercises the
# multi-input path end-to-end.
_ADD_PROGRAM = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. ADDTEST.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 A PIC 9(3).
01 B PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT A.
    ACCEPT B.
    ADD A TO B.
    DISPLAY B.
    STOP RUN.
"""

# A program that uses a COBOL feature we don't support (CALL), so the
# parse/analyse gate must catch it and raise ParseFailure before cobc runs.
_UNSUPPORTED_PROGRAM = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. UNSUP.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    CALL "foo".
    STOP RUN.
"""


# ---------------------------------------------------------------------------
# Test 1: constant-display program → Ok
# ---------------------------------------------------------------------------


def test_const_program_returns_ok() -> None:
    """A program with no ACCEPTs and a fixed DISPLAY should always return Ok."""
    result = check(_CONST_PROGRAM, max_examples=10)
    assert isinstance(result, Ok), f"Expected Ok, got {result!r}"


# ---------------------------------------------------------------------------
# Test 2: unsupported feature → ParseFailure (never touches cobc)
# ---------------------------------------------------------------------------


def test_unsupported_feature_raises_parse_failure() -> None:
    """CALL is unsupported; the engine must raise ParseFailure without invoking cobc."""
    with pytest.raises(ParseFailure) as exc_info:
        check(_UNSUPPORTED_PROGRAM, max_examples=5)
    # The inner error should be an UnsupportedFeatureError
    from reanimator.errors import UnsupportedFeatureError

    assert isinstance(exc_info.value.inner, UnsupportedFeatureError)


# ---------------------------------------------------------------------------
# Test 3: simple 2-ACCEPT + ADD program → Ok
# ---------------------------------------------------------------------------


def test_add_program_returns_ok() -> None:
    """A simple two-ACCEPT program should return Ok when the translation is correct."""
    result = check(_ADD_PROGRAM, max_examples=50)
    assert isinstance(result, Ok), f"Expected Ok, got {result!r}"


# ---------------------------------------------------------------------------
# Test 4: tempdir is cleaned up after a successful run
# ---------------------------------------------------------------------------


def test_tempdir_cleaned_up_after_ok() -> None:
    """The equivalence engine must remove its temp directory on success."""
    import tempfile
    from pathlib import Path
    from unittest.mock import patch

    created_tmpdirs: list[Path] = []
    _original_mkdtemp = tempfile.mkdtemp

    def _tracking_mkdtemp(*args: object, **kwargs: object) -> str:
        path = _original_mkdtemp(*args, **kwargs)
        created_tmpdirs.append(Path(path))
        return path

    with patch("reanimator.equivalence.tempfile.mkdtemp", side_effect=_tracking_mkdtemp):
        result = check(_CONST_PROGRAM, max_examples=5)

    assert isinstance(result, Ok)
    assert created_tmpdirs, "mkdtemp was never called"
    for tmpdir in created_tmpdirs:
        assert not tmpdir.exists(), (
            f"Temp directory {tmpdir} was not cleaned up after check() returned Ok"
        )


# ---------------------------------------------------------------------------
# Test 5: Mismatch detection — program intentionally diverges
# ---------------------------------------------------------------------------


def test_mismatch_detected_for_diverging_program() -> None:
    """When cobc and generated Python produce different output, check() returns Mismatch.

    We achieve this by patching the codegen to emit wrong arithmetic so that the
    generated Python no longer matches the compiled COBOL binary.
    """
    from unittest.mock import patch

    def _wrong_generate(ast, symbols):  # type: ignore[no-untyped-def]
        """Generate Python that always displays 999 instead of the real result."""
        # Ignore ast/symbols; return a wholly wrong module so cobc never matches.
        return (
            "from decimal import Decimal, ROUND_HALF_UP\n"
            "from reanimator.runtime import CobolField, display, accept\n"
            "from reanimator.semantic import PicField\n"
            "from reanimator.errors import CobolDivisionByZero\n\n"
            "# DATA DIVISION\n"
            "a = CobolField(PicField('numeric', 3, 0, False, 3), Decimal(0))\n"
            "b = CobolField(PicField('numeric', 3, 0, False, 3), Decimal(0))\n\n"
            "# PROCEDURE DIVISION\n"
            "def main_para():\n"
            "    accept(a, input())\n"
            "    accept(b, input())\n"
            "    b.assign(Decimal('999'))  # intentionally wrong\n"
            "    display(b)\n"
            "    raise SystemExit(0)\n\n"
            "# Entry point\n"
            "main_para()\n"
        )

    with patch("reanimator.equivalence.generate", side_effect=_wrong_generate):
        result = check(_ADD_PROGRAM, max_examples=50)

    assert isinstance(result, Mismatch), (
        f"Expected Mismatch when codegen is wrong, got {result!r}"
    )
    assert len(result.input_vector) > 0, "Mismatch.input_vector should not be empty"
