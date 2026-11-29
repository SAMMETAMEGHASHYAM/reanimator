"""Unit tests for reanimator.codegen (T-GEN).

Verifies that generate() produces valid, structurally correct Python
for all three sample programs.
"""

from __future__ import annotations

import pathlib

import pytest

from reanimator.lexer import tokenize
from reanimator.parser import parse
from reanimator.semantic import analyse
from reanimator.codegen import generate

# ---------------------------------------------------------------------------
# Helper: load a sample file and produce generated Python source
# ---------------------------------------------------------------------------

_SAMPLES_DIR = pathlib.Path(__file__).parents[2] / "samples"


def _generate_for_sample(filename: str) -> str:
    source = (_SAMPLES_DIR / filename).read_text()
    tokens = tokenize(source)
    ast = parse(tokens)
    symbols = analyse(ast)
    return generate(ast, symbols)


# ---------------------------------------------------------------------------
# Fixtures: generated code for each sample
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def interest_code() -> str:
    return _generate_for_sample("interest.cob")


@pytest.fixture(scope="module")
def payroll_code() -> str:
    return _generate_for_sample("payroll.cob")


@pytest.fixture(scope="module")
def ledger_code() -> str:
    return _generate_for_sample("ledger.cob")


# ---------------------------------------------------------------------------
# INTEREST tests
# ---------------------------------------------------------------------------


class TestInterest:
    def test_valid_python(self, interest_code: str) -> None:
        """Generated code must compile as valid Python 3."""
        compile(interest_code, "<gen_interest>", "exec")

    def test_data_division_fields(self, interest_code: str) -> None:
        """Every DATA DIVISION item must appear as a CobolField( call."""
        for name in ("principal", "rate", "years", "interest_amt", "total_amt"):
            assert f"{name} = CobolField(" in interest_code, (
                f"Expected '{name} = CobolField(' in interest code"
            )

    def test_paragraph_def(self, interest_code: str) -> None:
        """MAIN-PARA must appear as a def."""
        assert "def main_para():" in interest_code

    def test_stop_run(self, interest_code: str) -> None:
        """STOP RUN must translate to raise SystemExit(0)."""
        assert "raise SystemExit(0)" in interest_code

    def test_compute_rounded(self, interest_code: str) -> None:
        """COMPUTE ROUNDED must use quantize and ROUND_HALF_UP."""
        assert "quantize(" in interest_code
        assert "ROUND_HALF_UP" in interest_code

    def test_entry_point(self, interest_code: str) -> None:
        """The first paragraph must be called at the module level."""
        assert "main_para()" in interest_code


# ---------------------------------------------------------------------------
# PAYROLL tests
# ---------------------------------------------------------------------------


class TestPayroll:
    def test_valid_python(self, payroll_code: str) -> None:
        compile(payroll_code, "<gen_payroll>", "exec")

    def test_data_division_fields(self, payroll_code: str) -> None:
        for name in ("emp_count", "hours", "rate", "gross", "tax", "net", "total_net"):
            assert f"{name} = CobolField(" in payroll_code, (
                f"Expected '{name} = CobolField(' in payroll code"
            )

    def test_paragraph_defs(self, payroll_code: str) -> None:
        assert "def main_para():" in payroll_code
        assert "def payroll_loop():" in payroll_code

    def test_stop_run(self, payroll_code: str) -> None:
        assert "raise SystemExit(0)" in payroll_code

    def test_compute_rounded(self, payroll_code: str) -> None:
        assert "quantize(" in payroll_code
        assert "ROUND_HALF_UP" in payroll_code

    def test_perform_times(self, payroll_code: str) -> None:
        """PERFORM n TIMES must translate to for _ in range(...)."""
        assert "for _ in range(" in payroll_code

    def test_entry_point(self, payroll_code: str) -> None:
        assert "main_para()" in payroll_code


# ---------------------------------------------------------------------------
# LEDGER tests
# ---------------------------------------------------------------------------


class TestLedger:
    def test_valid_python(self, ledger_code: str) -> None:
        compile(ledger_code, "<gen_ledger>", "exec")

    def test_data_division_fields(self, ledger_code: str) -> None:
        for name in ("txn_count", "balance", "amount", "type_flag", "idx"):
            assert f"{name} = CobolField(" in ledger_code, (
                f"Expected '{name} = CobolField(' in ledger code"
            )

    def test_paragraph_defs(self, ledger_code: str) -> None:
        assert "def main_para():" in ledger_code
        assert "def txn_loop():" in ledger_code

    def test_stop_run(self, ledger_code: str) -> None:
        assert "raise SystemExit(0)" in ledger_code

    def test_perform_until(self, ledger_code: str) -> None:
        """PERFORM UNTIL must translate to while not (...)."""
        assert "while not (" in ledger_code

    def test_entry_point(self, ledger_code: str) -> None:
        assert "main_para()" in ledger_code


# ---------------------------------------------------------------------------
# Cross-sample / feature-specific tests
# ---------------------------------------------------------------------------


class TestDivideGiving:
    """DivideGiving must produce a try/except CobolDivisionByZero block."""

    def test_divide_giving_produces_try_except(self) -> None:
        """Generate a minimal program with DIVIDE GIVING and check the output."""
        source = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. DIVTEST.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 DIVIDEND PIC 9(5)V99.
01 DIVISOR  PIC 9(5)V99.
01 RESULT   PIC 9(5)V99.
PROCEDURE DIVISION.
MAIN-PARA.
    DIVIDE DIVIDEND BY DIVISOR GIVING RESULT
    STOP RUN.
"""
        tokens = tokenize(source)
        ast = parse(tokens)
        symbols = analyse(ast)
        code = generate(ast, symbols)

        assert "CobolDivisionByZero" in code
        assert "try:" in code
        assert "except CobolDivisionByZero:" in code


class TestDisplayStringLiteral:
    """Display of a StrLit operand must NOT wrap it in a CobolField."""

    def test_display_string_literal(self) -> None:
        source = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. DISPTEST.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X PIC 9.
PROCEDURE DIVISION.
MAIN-PARA.
    DISPLAY "HELLO"
    STOP RUN.
"""
        tokens = tokenize(source)
        ast = parse(tokens)
        symbols = analyse(ast)
        code = generate(ast, symbols)

        # Must use display("HELLO") not CobolField
        assert 'display("HELLO")' in code
        # Must NOT wrap the literal in as_decimal() or CobolField
        assert "CobolField" not in code.split("display(")[1].split(")")[0]


class TestPerformUntilWhileNot:
    """PERFORM UNTIL condition maps to while not (condition)."""

    def test_perform_until_in_ledger(self, ledger_code: str) -> None:
        assert "while not (" in ledger_code


class TestPerformTimesRange:
    """PERFORM n TIMES maps to for _ in range(int(...))."""

    def test_perform_times_in_payroll(self, payroll_code: str) -> None:
        assert "for _ in range(" in payroll_code
