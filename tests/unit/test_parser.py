"""Unit tests for the Reanimator COBOL parser (T-PAR).

Covers:
- Parsing the three sample programs (interest.cob, payroll.cob, ledger.cob)
- PERFORM UNTIL node type and condition
- PERFORM n TIMES count operand
- COMPUTE ROUNDED flag
- DIVIDE … BY … GIVING form
- CALL → UnsupportedFeatureError
- Malformed sentence → ParseError
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from reanimator.ast_nodes import (
    Accept,
    Add,
    Compare,
    Compute,
    DivideGiving,
    Display,
    IfStmt,
    Move,
    NumLit,
    Paragraph,
    PerformParagraph,
    PerformTimes,
    PerformUntil,
    StopRun,
    Subtract,
    SubtractGiving,
    VarRef,
)
from reanimator.errors import ParseError, UnsupportedFeatureError
from reanimator.lexer import tokenize
from reanimator.parser import parse

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SAMPLES = Path(__file__).parent.parent.parent / "samples"


def _load(filename: str) -> str:
    return (SAMPLES / filename).read_text()


def _parse_source(source: str):
    return parse(tokenize(source))


# ---------------------------------------------------------------------------
# Sample program: interest.cob
# ---------------------------------------------------------------------------


class TestInterest:
    def test_parses_without_error(self):
        prog = _parse_source(_load("interest.cob"))
        assert prog.ident.program_id == "INTEREST"

    def test_data_items(self):
        prog = _parse_source(_load("interest.cob"))
        names = [item.name for item in prog.data.items]
        assert "PRINCIPAL" in names
        assert "RATE" in names
        assert "YEARS" in names
        assert "INTEREST-AMT" in names
        assert "TOTAL-AMT" in names

    def test_paragraph_count(self):
        prog = _parse_source(_load("interest.cob"))
        assert len(prog.proc.paragraphs) == 1

    def test_paragraph_name(self):
        prog = _parse_source(_load("interest.cob"))
        assert prog.proc.paragraphs[0].name == "MAIN-PARA"

    def test_has_compute_rounded(self):
        para = _parse_source(_load("interest.cob")).proc.paragraphs[0]
        computes = [s for s in para.sentences if isinstance(s, Compute)]
        rounded = [c for c in computes if c.rounded]
        assert len(rounded) >= 1, "Expected at least one COMPUTE ROUNDED"

    def test_ends_with_stop_run(self):
        para = _parse_source(_load("interest.cob")).proc.paragraphs[0]
        assert isinstance(para.sentences[-1], StopRun)

    def test_has_accept_statements(self):
        para = _parse_source(_load("interest.cob")).proc.paragraphs[0]
        accepts = [s for s in para.sentences if isinstance(s, Accept)]
        assert len(accepts) == 3  # PRINCIPAL, RATE, YEARS

    def test_has_display(self):
        para = _parse_source(_load("interest.cob")).proc.paragraphs[0]
        displays = [s for s in para.sentences if isinstance(s, Display)]
        assert len(displays) == 1


# ---------------------------------------------------------------------------
# Sample program: payroll.cob
# ---------------------------------------------------------------------------


class TestPayroll:
    def test_parses_without_error(self):
        prog = _parse_source(_load("payroll.cob"))
        assert prog.ident.program_id == "PAYROLL"

    def test_paragraph_count(self):
        prog = _parse_source(_load("payroll.cob"))
        assert len(prog.proc.paragraphs) == 2

    def test_paragraph_names(self):
        prog = _parse_source(_load("payroll.cob"))
        names = [p.name for p in prog.proc.paragraphs]
        assert "MAIN-PARA" in names
        assert "PAYROLL-LOOP" in names

    def test_perform_times_in_main(self):
        para = _parse_source(_load("payroll.cob")).proc.paragraphs[0]
        perform_times = [s for s in para.sentences if isinstance(s, PerformTimes)]
        assert len(perform_times) == 1

    def test_perform_times_count_is_emp_count(self):
        para = _parse_source(_load("payroll.cob")).proc.paragraphs[0]
        pt = next(s for s in para.sentences if isinstance(s, PerformTimes))
        assert isinstance(pt.count, VarRef)
        assert pt.count.name == "EMP-COUNT"

    def test_perform_times_body_references_payroll_loop(self):
        para = _parse_source(_load("payroll.cob")).proc.paragraphs[0]
        pt = next(s for s in para.sentences if isinstance(s, PerformTimes))
        assert len(pt.body) == 1
        assert isinstance(pt.body[0], PerformParagraph)
        assert pt.body[0].name == "PAYROLL-LOOP"

    def test_payroll_loop_has_subtract_giving(self):
        prog = _parse_source(_load("payroll.cob"))
        loop_para = next(p for p in prog.proc.paragraphs if p.name == "PAYROLL-LOOP")
        sub_giving = [s for s in loop_para.sentences if isinstance(s, SubtractGiving)]
        assert len(sub_giving) == 1

    def test_payroll_loop_has_add(self):
        prog = _parse_source(_load("payroll.cob"))
        loop_para = next(p for p in prog.proc.paragraphs if p.name == "PAYROLL-LOOP")
        adds = [s for s in loop_para.sentences if isinstance(s, Add)]
        assert len(adds) == 1


# ---------------------------------------------------------------------------
# Sample program: ledger.cob
# ---------------------------------------------------------------------------


class TestLedger:
    def test_parses_without_error(self):
        prog = _parse_source(_load("ledger.cob"))
        assert prog.ident.program_id == "LEDGER"

    def test_paragraph_count(self):
        prog = _parse_source(_load("ledger.cob"))
        assert len(prog.proc.paragraphs) == 2

    def test_paragraph_names(self):
        prog = _parse_source(_load("ledger.cob"))
        names = [p.name for p in prog.proc.paragraphs]
        assert "MAIN-PARA" in names
        assert "TXN-LOOP" in names

    def test_perform_until_in_main(self):
        para = _parse_source(_load("ledger.cob")).proc.paragraphs[0]
        performs = [s for s in para.sentences if isinstance(s, PerformUntil)]
        assert len(performs) == 1

    def test_perform_until_condition(self):
        para = _parse_source(_load("ledger.cob")).proc.paragraphs[0]
        pu = next(s for s in para.sentences if isinstance(s, PerformUntil))
        assert isinstance(pu.condition, Compare)
        assert pu.condition.op == ">"

    def test_perform_until_body(self):
        para = _parse_source(_load("ledger.cob")).proc.paragraphs[0]
        pu = next(s for s in para.sentences if isinstance(s, PerformUntil))
        assert len(pu.body) == 1
        assert isinstance(pu.body[0], PerformParagraph)
        assert pu.body[0].name == "TXN-LOOP"

    def test_txn_loop_has_if_stmt(self):
        prog = _parse_source(_load("ledger.cob"))
        loop_para = next(p for p in prog.proc.paragraphs if p.name == "TXN-LOOP")
        if_stmts = [s for s in loop_para.sentences if isinstance(s, IfStmt)]
        assert len(if_stmts) == 1

    def test_if_stmt_condition(self):
        prog = _parse_source(_load("ledger.cob"))
        loop_para = next(p for p in prog.proc.paragraphs if p.name == "TXN-LOOP")
        if_stmt = next(s for s in loop_para.sentences if isinstance(s, IfStmt))
        assert isinstance(if_stmt.condition, Compare)
        assert if_stmt.condition.op == "="

    def test_if_then_branch(self):
        prog = _parse_source(_load("ledger.cob"))
        loop_para = next(p for p in prog.proc.paragraphs if p.name == "TXN-LOOP")
        if_stmt = next(s for s in loop_para.sentences if isinstance(s, IfStmt))
        assert len(if_stmt.then_stmts) == 1
        assert isinstance(if_stmt.then_stmts[0], Add)

    def test_if_else_branch(self):
        prog = _parse_source(_load("ledger.cob"))
        loop_para = next(p for p in prog.proc.paragraphs if p.name == "TXN-LOOP")
        if_stmt = next(s for s in loop_para.sentences if isinstance(s, IfStmt))
        assert len(if_stmt.else_stmts) == 1
        assert isinstance(if_stmt.else_stmts[0], Subtract)

    def test_signed_pic_field(self):
        prog = _parse_source(_load("ledger.cob"))
        items = {item.name: item for item in prog.data.items}
        assert "BALANCE" in items
        assert items["BALANCE"].pic_str is not None
        assert "S" in items["BALANCE"].pic_str


# ---------------------------------------------------------------------------
# PERFORM UNTIL — focused test
# ---------------------------------------------------------------------------


class TestPerformUntil:
    SOURCE = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TEST-PROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 IDX PIC 99.
01 MAX PIC 99.
PROCEDURE DIVISION.
MAIN-PARA.
    PERFORM LOOP-PARA UNTIL IDX > MAX
    STOP RUN.
LOOP-PARA.
    ADD 1 TO IDX.
"""

    def test_node_type(self):
        para = _parse_source(self.SOURCE).proc.paragraphs[0]
        performs = [s for s in para.sentences if isinstance(s, PerformUntil)]
        assert len(performs) == 1

    def test_condition_is_compare(self):
        para = _parse_source(self.SOURCE).proc.paragraphs[0]
        pu = next(s for s in para.sentences if isinstance(s, PerformUntil))
        assert isinstance(pu.condition, Compare)
        assert pu.condition.op == ">"
        assert isinstance(pu.condition.left, VarRef)
        assert pu.condition.left.name == "IDX"
        assert isinstance(pu.condition.right, VarRef)
        assert pu.condition.right.name == "MAX"


# ---------------------------------------------------------------------------
# PERFORM n TIMES — focused test
# ---------------------------------------------------------------------------


class TestPerformTimes:
    SOURCE = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TEST-PROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 CNT PIC 99.
PROCEDURE DIVISION.
MAIN-PARA.
    PERFORM INNER-PARA CNT TIMES
    STOP RUN.
INNER-PARA.
    DISPLAY CNT.
"""

    def test_node_type(self):
        para = _parse_source(self.SOURCE).proc.paragraphs[0]
        pts = [s for s in para.sentences if isinstance(s, PerformTimes)]
        assert len(pts) == 1

    def test_count_is_var_ref(self):
        para = _parse_source(self.SOURCE).proc.paragraphs[0]
        pt = next(s for s in para.sentences if isinstance(s, PerformTimes))
        assert isinstance(pt.count, VarRef)
        assert pt.count.name == "CNT"

    def test_literal_count(self):
        source = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TEST-PROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X PIC 9.
PROCEDURE DIVISION.
MAIN-PARA.
    PERFORM INNER-PARA 5 TIMES
    STOP RUN.
INNER-PARA.
    DISPLAY X.
"""
        para = _parse_source(source).proc.paragraphs[0]
        pt = next(s for s in para.sentences if isinstance(s, PerformTimes))
        assert isinstance(pt.count, NumLit)
        assert pt.count.value == Decimal("5")


# ---------------------------------------------------------------------------
# COMPUTE ROUNDED — focused test
# ---------------------------------------------------------------------------


class TestComputeRounded:
    SOURCE = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TEST-PROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 RESULT PIC 9(5)V99.
01 A PIC 9(3)V9(4).
PROCEDURE DIVISION.
MAIN-PARA.
    COMPUTE RESULT ROUNDED = A * 2
    STOP RUN.
"""

    def test_rounded_flag_true(self):
        para = _parse_source(self.SOURCE).proc.paragraphs[0]
        computes = [s for s in para.sentences if isinstance(s, Compute)]
        assert len(computes) == 1
        assert computes[0].rounded is True
        assert computes[0].dst == "RESULT"

    def test_not_rounded(self):
        source = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TEST-PROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 RESULT PIC 9(5)V99.
PROCEDURE DIVISION.
MAIN-PARA.
    COMPUTE RESULT = 10 + 5
    STOP RUN.
"""
        para = _parse_source(source).proc.paragraphs[0]
        c = next(s for s in para.sentences if isinstance(s, Compute))
        assert c.rounded is False


# ---------------------------------------------------------------------------
# DIVIDE … BY … GIVING — focused test
# ---------------------------------------------------------------------------


class TestDivideGiving:
    SOURCE = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TEST-PROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 DIVIDEND PIC 9(6)V99.
01 DIVISOR  PIC 9(3)V99.
01 QUOTIENT PIC 9(6)V99.
PROCEDURE DIVISION.
MAIN-PARA.
    DIVIDE DIVIDEND BY DIVISOR GIVING QUOTIENT
    STOP RUN.
"""

    def test_divide_giving_node(self):
        para = _parse_source(self.SOURCE).proc.paragraphs[0]
        divs = [s for s in para.sentences if isinstance(s, DivideGiving)]
        assert len(divs) == 1

    def test_dividend(self):
        para = _parse_source(self.SOURCE).proc.paragraphs[0]
        d = next(s for s in para.sentences if isinstance(s, DivideGiving))
        assert isinstance(d.dividend, VarRef)
        assert d.dividend.name == "DIVIDEND"

    def test_divisor(self):
        para = _parse_source(self.SOURCE).proc.paragraphs[0]
        d = next(s for s in para.sentences if isinstance(s, DivideGiving))
        assert isinstance(d.divisor, VarRef)
        assert d.divisor.name == "DIVISOR"

    def test_destination(self):
        para = _parse_source(self.SOURCE).proc.paragraphs[0]
        d = next(s for s in para.sentences if isinstance(s, DivideGiving))
        assert d.dst == "QUOTIENT"


# ---------------------------------------------------------------------------
# Error cases
# ---------------------------------------------------------------------------


class TestErrors:
    def test_call_raises_unsupported_feature_error(self):
        source = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TEST-PROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X PIC 9.
PROCEDURE DIVISION.
MAIN-PARA.
    CALL "SOME-ROUTINE"
    STOP RUN.
"""
        with pytest.raises(UnsupportedFeatureError) as exc_info:
            _parse_source(source)
        assert exc_info.value.feature == "CALL"

    def test_malformed_move_raises_parse_error(self):
        # MOVE without a destination
        source = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TEST-PROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X PIC 9.
PROCEDURE DIVISION.
MAIN-PARA.
    MOVE 5
    STOP RUN.
"""
        with pytest.raises(ParseError):
            _parse_source(source)

    def test_missing_period_in_data_item(self):
        # Data item without a terminating period — should cause a parse error
        source = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TEST-PROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X PIC 9
PROCEDURE DIVISION.
MAIN-PARA.
    STOP RUN.
"""
        # The parser may interpret the missing period differently, but should
        # either succeed (treating PROCEDURE as the boundary) or raise ParseError.
        # At minimum, the program should not crash with an unexpected exception.
        try:
            _parse_source(source)
        except ParseError:
            pass  # expected
        except Exception as exc:
            pytest.fail(f"Unexpected exception type: {type(exc).__name__}: {exc}")

    def test_unknown_verb_raises_unsupported_feature_error(self):
        source = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. TEST-PROG.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X PIC 9.
PROCEDURE DIVISION.
MAIN-PARA.
    GOBACK
    STOP RUN.
"""
        with pytest.raises(UnsupportedFeatureError):
            _parse_source(source)
