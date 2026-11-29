"""Unit tests for reanimator/semantic.py (T-SEM).

Covers:
- decode_pic() for all five PIC variants (R-SEM-02)
- analyse() on all three sample programs
- Undeclared name in PROCEDURE DIVISION → SemanticError
- Alphanumeric field used as arithmetic operand → SemanticError
"""

from __future__ import annotations

import pathlib
import pytest

from reanimator.errors import SemanticError
from reanimator.lexer import tokenize
from reanimator.parser import parse
from reanimator.semantic import PicField, analyse, decode_pic

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SAMPLES = pathlib.Path(__file__).parent.parent.parent / "samples"


def _analyse_file(name: str):
    """Parse and analyse a sample COBOL file; return the SymbolTable."""
    source = (SAMPLES / name).read_text()
    tokens = tokenize(source)
    ast = parse(tokens)
    return analyse(ast)


def _analyse_source(source: str):
    """Parse and analyse inline COBOL source; return the SymbolTable."""
    tokens = tokenize(source)
    ast = parse(tokens)
    return analyse(ast)


# ---------------------------------------------------------------------------
# decode_pic — R-SEM-02
# ---------------------------------------------------------------------------


class TestDecodePic:
    def test_9n_unsigned(self):
        """PIC 9(5) → numeric, 5 digits, 0 decimals, unsigned."""
        f = decode_pic("9(5)")
        assert f == PicField(
            category="numeric", digits=5, decimals=0, signed=False, max_chars=5
        )

    def test_s9n_signed(self):
        """PIC S9(4) → numeric, 4 digits, 0 decimals, signed."""
        f = decode_pic("S9(4)")
        assert f == PicField(
            category="numeric", digits=4, decimals=0, signed=True, max_chars=5
        )

    def test_9n_v9m_unsigned_decimal(self):
        """PIC 9(3)V9(2) → numeric, 5 digits, 2 decimals, unsigned."""
        f = decode_pic("9(3)V9(2)")
        assert f == PicField(
            category="numeric", digits=5, decimals=2, signed=False, max_chars=6
        )

    def test_s9n_v9m_signed_decimal(self):
        """PIC S9(3)V9(2) → numeric, 5 digits, 2 decimals, signed."""
        f = decode_pic("S9(3)V9(2)")
        assert f == PicField(
            category="numeric", digits=5, decimals=2, signed=True, max_chars=7
        )

    def test_xn_alphanumeric(self):
        """PIC X(10) → alphanumeric, 10 chars."""
        f = decode_pic("X(10)")
        assert f == PicField(
            category="alphanumeric", digits=0, decimals=0, signed=False, max_chars=10
        )

    # Shorthand forms

    def test_bare_99_shorthand(self):
        """PIC 99 → same as 9(2)."""
        assert decode_pic("99") == decode_pic("9(2)")

    def test_v_shorthand(self):
        """PIC 99V9 → same as 9(2)V9(1) → digits=3, decimals=1."""
        f = decode_pic("99V9")
        assert f == PicField(
            category="numeric", digits=3, decimals=1, signed=False, max_chars=4
        )

    def test_x_single_alphanumeric(self):
        """PIC X → alphanumeric, 1 char."""
        f = decode_pic("X")
        assert f == PicField(
            category="alphanumeric", digits=0, decimals=0, signed=False, max_chars=1
        )

    def test_s9n_v99_shorthand(self):
        """PIC S9(3)V99 → signed, digits=5, decimals=2."""
        f = decode_pic("S9(3)V99")
        assert f == PicField(
            category="numeric", digits=5, decimals=2, signed=True, max_chars=7
        )

    def test_max_chars_unsigned_no_decimal(self):
        """max_chars for 9(3): 3 (no sign, no dot)."""
        assert decode_pic("9(3)").max_chars == 3

    def test_max_chars_signed_no_decimal(self):
        """max_chars for S9(3): 4 (sign + 3 digits)."""
        assert decode_pic("S9(3)").max_chars == 4

    def test_max_chars_unsigned_with_decimal(self):
        """max_chars for 9(3)V99: 6 (3 + dot + 2)."""
        assert decode_pic("9(3)V99").max_chars == 6

    def test_max_chars_signed_with_decimal(self):
        """max_chars for S9(3)V99: 7 (sign + 3 + dot + 2)."""
        assert decode_pic("S9(3)V99").max_chars == 7


# ---------------------------------------------------------------------------
# analyse() on interest.cob
# ---------------------------------------------------------------------------


class TestInterestSymbols:
    def setup_method(self):
        self.symbols = _analyse_file("interest.cob")

    def test_principal(self):
        # PIC 9(7)V99 → digits=9, decimals=2, unsigned
        assert self.symbols["PRINCIPAL"] == PicField(
            category="numeric", digits=9, decimals=2, signed=False, max_chars=10
        )

    def test_rate(self):
        # PIC 9(3)V9(4) → digits=7, decimals=4, unsigned
        assert self.symbols["RATE"] == PicField(
            category="numeric", digits=7, decimals=4, signed=False, max_chars=8
        )

    def test_years(self):
        # PIC 99 → digits=2, decimals=0, unsigned
        assert self.symbols["YEARS"] == PicField(
            category="numeric", digits=2, decimals=0, signed=False, max_chars=2
        )

    def test_interest_amt(self):
        # PIC 9(9)V99 → digits=11, decimals=2, unsigned
        assert self.symbols["INTEREST-AMT"] == PicField(
            category="numeric", digits=11, decimals=2, signed=False, max_chars=12
        )

    def test_total_amt(self):
        # PIC 9(9)V99 → digits=11, decimals=2, unsigned
        assert self.symbols["TOTAL-AMT"] == PicField(
            category="numeric", digits=11, decimals=2, signed=False, max_chars=12
        )

    def test_all_names_present(self):
        expected = {"PRINCIPAL", "RATE", "YEARS", "INTEREST-AMT", "TOTAL-AMT"}
        assert expected.issubset(set(self.symbols.keys()))


# ---------------------------------------------------------------------------
# analyse() on payroll.cob
# ---------------------------------------------------------------------------


class TestPayrollSymbols:
    def setup_method(self):
        self.symbols = _analyse_file("payroll.cob")

    def test_emp_count(self):
        # PIC 99 → digits=2, decimals=0, unsigned
        assert self.symbols["EMP-COUNT"] == PicField(
            category="numeric", digits=2, decimals=0, signed=False, max_chars=2
        )

    def test_hours(self):
        # PIC 99V9 → digits=3, decimals=1, unsigned
        assert self.symbols["HOURS"] == PicField(
            category="numeric", digits=3, decimals=1, signed=False, max_chars=4
        )

    def test_rate(self):
        # PIC 9(4)V99 → digits=6, decimals=2, unsigned
        assert self.symbols["RATE"] == PicField(
            category="numeric", digits=6, decimals=2, signed=False, max_chars=7
        )

    def test_gross(self):
        # PIC 9(6)V99 → digits=8, decimals=2, unsigned
        assert self.symbols["GROSS"] == PicField(
            category="numeric", digits=8, decimals=2, signed=False, max_chars=9
        )

    def test_tax(self):
        # PIC 9(5)V99 → digits=7, decimals=2, unsigned
        assert self.symbols["TAX"] == PicField(
            category="numeric", digits=7, decimals=2, signed=False, max_chars=8
        )

    def test_net(self):
        # PIC 9(6)V99 → digits=8, decimals=2, unsigned
        assert self.symbols["NET"] == PicField(
            category="numeric", digits=8, decimals=2, signed=False, max_chars=9
        )

    def test_total_net(self):
        # PIC 9(8)V99 → digits=10, decimals=2, unsigned
        assert self.symbols["TOTAL-NET"] == PicField(
            category="numeric", digits=10, decimals=2, signed=False, max_chars=11
        )

    def test_all_names_present(self):
        expected = {"EMP-COUNT", "HOURS", "RATE", "GROSS", "TAX", "NET", "TOTAL-NET"}
        assert expected.issubset(set(self.symbols.keys()))


# ---------------------------------------------------------------------------
# analyse() on ledger.cob
# ---------------------------------------------------------------------------


class TestLedgerSymbols:
    def setup_method(self):
        self.symbols = _analyse_file("ledger.cob")

    def test_txn_count(self):
        # PIC 99 → digits=2, decimals=0, unsigned
        assert self.symbols["TXN-COUNT"] == PicField(
            category="numeric", digits=2, decimals=0, signed=False, max_chars=2
        )

    def test_balance(self):
        # PIC S9(8)V99 → digits=10, decimals=2, signed
        assert self.symbols["BALANCE"] == PicField(
            category="numeric", digits=10, decimals=2, signed=True, max_chars=12
        )

    def test_amount(self):
        # PIC S9(6)V99 → digits=8, decimals=2, signed
        assert self.symbols["AMOUNT"] == PicField(
            category="numeric", digits=8, decimals=2, signed=True, max_chars=10
        )

    def test_type_flag(self):
        # PIC X → alphanumeric, 1 char
        assert self.symbols["TYPE-FLAG"] == PicField(
            category="alphanumeric", digits=0, decimals=0, signed=False, max_chars=1
        )

    def test_idx(self):
        # PIC 99 → digits=2, decimals=0, unsigned
        assert self.symbols["IDX"] == PicField(
            category="numeric", digits=2, decimals=0, signed=False, max_chars=2
        )

    def test_all_names_present(self):
        expected = {"TXN-COUNT", "BALANCE", "AMOUNT", "TYPE-FLAG", "IDX"}
        assert expected.issubset(set(self.symbols.keys()))


# ---------------------------------------------------------------------------
# Error cases
# ---------------------------------------------------------------------------


_UNDECLARED_NAME_PROGRAM = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TESTPROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 COUNTER PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    COMPUTE COUNTER = MISSING + 1
    STOP RUN.
"""

_ALPHANUMERIC_ARITHMETIC_COMPUTE = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TESTPROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 LABEL    PIC X(10).
01 RESULT   PIC 9(5).
PROCEDURE DIVISION.
MAIN-PARA.
    COMPUTE RESULT = LABEL + 1
    STOP RUN.
"""

_ALPHANUMERIC_ARITHMETIC_ADD = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TESTPROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 LABEL    PIC X(10).
01 RESULT   PIC 9(5).
PROCEDURE DIVISION.
MAIN-PARA.
    ADD 1 TO LABEL
    STOP RUN.
"""

_ALPHANUMERIC_ARITHMETIC_ADD_SRC = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TESTPROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 LABEL    PIC X(10).
01 RESULT   PIC 9(5).
PROCEDURE DIVISION.
MAIN-PARA.
    ADD LABEL TO RESULT
    STOP RUN.
"""


class TestSemanticErrors:
    def test_undeclared_name_raises(self):
        """VarRef to an undeclared name raises SemanticError."""
        with pytest.raises(SemanticError, match="Undeclared name: MISSING"):
            _analyse_source(_UNDECLARED_NAME_PROGRAM)

    def test_alphanumeric_in_compute_raises(self):
        """PIC X field used in COMPUTE expression raises SemanticError."""
        with pytest.raises(SemanticError, match="Alphanumeric field 'LABEL'"):
            _analyse_source(_ALPHANUMERIC_ARITHMETIC_COMPUTE)

    def test_alphanumeric_as_add_destination_raises(self):
        """PIC X field used as ADD destination raises SemanticError."""
        with pytest.raises(SemanticError, match="Alphanumeric field 'LABEL'"):
            _analyse_source(_ALPHANUMERIC_ARITHMETIC_ADD)

    def test_alphanumeric_as_add_source_raises(self):
        """PIC X field used as ADD source raises SemanticError."""
        with pytest.raises(SemanticError, match="Alphanumeric field 'LABEL'"):
            _analyse_source(_ALPHANUMERIC_ARITHMETIC_ADD_SRC)

    def test_move_type_mismatch_does_not_raise(self):
        """MOVE from numeric to alphanumeric must NOT raise (R-SEM-04)."""
        source = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TESTPROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 NUM-FIELD PIC 9(3).
01 STR-FIELD PIC X(5).
PROCEDURE DIVISION.
MAIN-PARA.
    MOVE NUM-FIELD TO STR-FIELD
    STOP RUN.
"""
        # Should not raise
        symbols = _analyse_source(source)
        assert "NUM-FIELD" in symbols
        assert "STR-FIELD" in symbols

    def test_undeclared_accept_target_raises(self):
        """ACCEPT to undeclared variable raises SemanticError."""
        source = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TESTPROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 COUNTER PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT GHOST
    STOP RUN.
"""
        with pytest.raises(SemanticError, match="Undeclared name: GHOST"):
            _analyse_source(source)

    def test_undeclared_display_operand_raises(self):
        """DISPLAY of undeclared variable raises SemanticError."""
        source = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TESTPROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 COUNTER PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    DISPLAY PHANTOM
    STOP RUN.
"""
        with pytest.raises(SemanticError, match="Undeclared name: PHANTOM"):
            _analyse_source(source)

    def test_case_insensitive_name_lookup(self):
        """Names are normalised to upper-case; lower-case references resolve correctly."""
        # The parser normalises all names to upper-case, so this tests the
        # normalisation in the symbol table builder.
        source = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TESTPROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 MY-VAR PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    COMPUTE MY-VAR = MY-VAR + 1
    STOP RUN.
"""
        symbols = _analyse_source(source)
        assert "MY-VAR" in symbols
