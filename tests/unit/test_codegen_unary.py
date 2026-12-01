"""Regression tests for UnaryMinus and read_line in generated code."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

import pytest

from reanimator.ast_nodes import (
    Compute,
    NumLit,
    Paragraph,
    Program,
    DataDivision,
    DataItem,
    IdentDivision,
    ProcDivision,
    Display,
    StopRun,
    UnaryMinus,
    VarRef,
)
from reanimator.codegen import _gen_expr, generate
from reanimator.lexer import tokenize
from reanimator.parser import parse
from reanimator.semantic import PicField, SymbolTable, analyse


ROOT = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------------------
# 1. UnaryMinus in _gen_expr
# ---------------------------------------------------------------------------

class TestUnaryMinusExpr:
    def test_unary_minus_literal(self):
        result = _gen_expr(UnaryMinus(NumLit(Decimal("5"))))
        assert result == "(-Decimal('5'))"

    def test_unary_minus_varref(self):
        result = _gen_expr(UnaryMinus(VarRef("MY-FIELD")))
        assert result == "(-my_field.as_decimal())"

    def test_unary_minus_nested(self):
        # -(-5) => double negation
        result = _gen_expr(UnaryMinus(UnaryMinus(NumLit(Decimal("3")))))
        assert result == "(-(-Decimal('3')))"


# ---------------------------------------------------------------------------
# 2. UnaryMinus in a full program: COMPUTE X = -1 * Y
# ---------------------------------------------------------------------------

UNARY_COBOL = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. UNARY-TEST.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X PIC S9(3).
01 Y PIC S9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    MOVE 5 TO Y
    COMPUTE X = -1 * Y
    DISPLAY X
    STOP RUN.
"""


class TestUnaryMinusInProgram:
    def test_generates_valid_python(self):
        ast = parse(tokenize(UNARY_COBOL))
        symbols = analyse(ast)
        py = generate(ast, symbols)
        # Must compile without error
        compile(py, "<generated>", "exec")

    def test_unary_minus_expression_in_output(self):
        ast = parse(tokenize(UNARY_COBOL))
        symbols = analyse(ast)
        py = generate(ast, symbols)
        # The generated code must contain a unary negation expression
        assert "(-" in py

    @pytest.mark.skipif(
        not __import__("shutil").which("cobc"),
        reason="cobc not installed",
    )
    def test_unary_minus_matches_cobc(self):
        """Generated Python output matches cobc for COMPUTE X = -1 * Y."""
        ast = parse(tokenize(UNARY_COBOL))
        py = generate(ast, analyse(ast))

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "prog.cob").write_text(UNARY_COBOL)
            (d / "prog.py").write_text(py)

            subprocess.run(
                ["cobc", "-x", "-free", "prog.cob", "-o", "prog"],
                cwd=d, check=True, capture_output=True,
            )
            cobc_out = subprocess.run(
                [str(d / "prog")], capture_output=True, text=True
            ).stdout
            py_out = subprocess.run(
                ["python3", str(d / "prog.py")],
                capture_output=True, text=True,
                env=dict(os.environ, PYTHONPATH=str(ROOT)),
            ).stdout

        assert cobc_out == py_out, f"cobc={cobc_out!r}  py={py_out!r}"


# ---------------------------------------------------------------------------
# 3. read_line() — EOF returns empty string
# ---------------------------------------------------------------------------

class TestReadLine:
    def test_read_line_at_eof_returns_empty(self):
        """read_line() must return '' when stdin is exhausted, not raise."""
        from reanimator.runtime import read_line
        import io
        old_stdin = sys.stdin
        try:
            sys.stdin = io.StringIO("")   # immediately at EOF
            result = read_line()
        finally:
            sys.stdin = old_stdin
        assert result == ""

    def test_read_line_returns_stripped_line(self):
        """read_line() returns the line without its trailing newline."""
        from reanimator.runtime import read_line
        import io
        old_stdin = sys.stdin
        try:
            sys.stdin = io.StringIO("hello\n")
            result = read_line()
        finally:
            sys.stdin = old_stdin
        assert result == "hello"


# ---------------------------------------------------------------------------
# 4. Generated ACCEPT uses read_line(), not input()
# ---------------------------------------------------------------------------

class TestGeneratedAcceptUsesReadLine:
    def test_accept_calls_read_line(self):
        from pathlib import Path
        src = (ROOT / "samples" / "interest.cob").read_text()
        ast = parse(tokenize(src))
        py = generate(ast, analyse(ast))
        assert "read_line()" in py, "Generated code must use read_line()"
        assert "input()" not in py, "Generated code must NOT use bare input()"

    def test_read_line_imported_in_generated_code(self):
        from pathlib import Path
        src = (ROOT / "samples" / "ledger.cob").read_text()
        ast = parse(tokenize(src))
        py = generate(ast, analyse(ast))
        assert "from reanimator.runtime import" in py
        assert "read_line" in py.split("from reanimator.runtime import")[1].split("\n")[0]
