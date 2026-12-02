"""Reanimator Semantic Analyser (R-SEM).

Public API
----------
decode_pic(pic_str: str) -> PicField
analyse(ast: Program) -> SymbolTable
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from reanimator.ast_nodes import (
    Accept,
    Add,
    AddGiving,
    BinOp,
    Compare,
    Compute,
    DataItem,
    Display,
    DivideGiving,
    Expr,
    IfStmt,
    Move,
    Multiply,
    NumLit,
    Operand,
    Paragraph,
    PerformParagraph,
    PerformTimes,
    PerformUntil,
    Program,
    Statement,
    StopRun,
    StrLit,
    Subtract,
    SubtractGiving,
    VarRef,
)
from reanimator.errors import SemanticError


# ---------------------------------------------------------------------------
# PicField descriptor (R-SEM-01)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PicField:
    """Decoded descriptor for a COBOL PIC clause."""

    category: Literal["numeric", "alphanumeric"]
    digits: int     # total significant digits (0 for alphanumeric)
    decimals: int   # digits after the implied decimal point
    signed: bool
    max_chars: int  # display/storage width in characters


# SymbolTable maps upper-cased variable names to their PicField.
SymbolTable = dict[str, PicField]


# ---------------------------------------------------------------------------
# PIC string decoder (R-SEM-02)
# ---------------------------------------------------------------------------

# Pattern for a repeated symbol: 9(n), X(n), or bare 9/X sequences
_REPEAT_PATTERN = re.compile(r"([9X])\((\d+)\)|([9X]+)")


def _expand_pic(raw: str) -> str:
    """Expand shorthand PIC notation to a normalised form.

    ``99V9``  → ``999V9``  (all consecutive 9s/Xs/As expanded)
    ``9(3)``  → ``999``
    ``A(5)``  → ``AAAAA``
    ``X``     → ``X``      (already normalised)
    Returns the expanded string ready for digit counting.
    """
    result: list[str] = []
    i = 0
    upper = raw.upper()
    while i < len(upper):
        ch = upper[i]
        if ch in ("9", "X", "A"):  # Support A (alphabetic) in addition to X (alphanumeric) and 9 (numeric)
            # Look ahead for parenthesised repeat count
            if i + 1 < len(upper) and upper[i + 1] == "(":
                close = upper.index(")", i + 2)
                count = int(upper[i + 2 : close])
                result.append(ch * count)
                i = close + 1
            else:
                result.append(ch)
                i += 1
        elif ch in ("S", "V"):
            result.append(ch)
            i += 1
        else:
            # Unexpected character — skip
            i += 1
    return "".join(result)


def decode_pic(pic_str: str) -> PicField:
    """Decode a COBOL PIC string into a :class:`PicField`.

    Supports:
    - ``9(n)``          → numeric, n digits, 0 decimals, unsigned
    - ``S9(n)``         → numeric, n digits, 0 decimals, signed
    - ``9(n)V9(m)``     → numeric, n+m digits, m decimals, unsigned
    - ``S9(n)V9(m)``    → numeric, n+m digits, m decimals, signed
    - ``A(n)``          → alphanumeric (alphabetic), n chars
    - ``X(n)``          → alphanumeric, n chars
    - Shorthand forms: ``99``, ``99V9``, ``A``, ``X``
    """
    stripped = pic_str.strip().upper()

    # Determine sign (only valid for numeric)
    signed = stripped.startswith("S")
    if signed:
        stripped = stripped[1:]

    # Expand to normalised form (all repeat counts resolved)
    expanded = _expand_pic(stripped)

    # Alphanumeric check: if the expanded form contains X or A, it's alphanumeric
    # (In COBOL, A is alphabetic and X is alphanumeric, but Python treats both as strings)
    if "X" in expanded or "A" in expanded:
        char_count = expanded.count("X") + expanded.count("A")
        return PicField(
            category="alphanumeric",
            digits=0,
            decimals=0,
            signed=False,
            max_chars=char_count,
        )

    # Numeric: split on V (implied decimal point)
    if "V" in expanded:
        int_part, dec_part = expanded.split("V", 1)
    else:
        int_part = expanded
        dec_part = ""

    int_digits = int_part.count("9")
    dec_digits = dec_part.count("9")
    total_digits = int_digits + dec_digits

    # max_chars = digits + sign_char + decimal_point_char
    max_chars = total_digits
    if signed:
        max_chars += 1          # leading sign character
    if dec_digits > 0:
        max_chars += 1          # explicit decimal point in display

    return PicField(
        category="numeric",
        digits=total_digits,
        decimals=dec_digits,
        signed=signed,
        max_chars=max_chars,
    )


# ---------------------------------------------------------------------------
# Symbol table builder
# ---------------------------------------------------------------------------


def _build_symbol_table(items: tuple[DataItem, ...]) -> SymbolTable:
    """Walk DataDivision items, decode each PIC string, return SymbolTable."""
    table: SymbolTable = {}
    for item in items:
        name = item.name.upper()
        if item.pic_str is not None:
            table[name] = decode_pic(item.pic_str)
        # Recurse into group items (children)
        if item.children:
            table.update(_build_symbol_table(item.children))
    return table


# ---------------------------------------------------------------------------
# Procedure division walker
# ---------------------------------------------------------------------------


def _collect_varrefs_in_expr(expr: Expr) -> list[str]:
    """Return all VarRef names (upper-cased) appearing in an expression."""
    if isinstance(expr, VarRef):
        return [expr.name.upper()]
    if isinstance(expr, (NumLit, StrLit)):
        return []
    if isinstance(expr, BinOp):
        return _collect_varrefs_in_expr(expr.left) + _collect_varrefs_in_expr(expr.right)
    # UnaryMinus
    return _collect_varrefs_in_expr(expr.expr)  # type: ignore[union-attr]


def _operand_varref(operand: Operand) -> str | None:
    """Return the VarRef name if the operand is a variable reference."""
    if isinstance(operand, VarRef):
        return operand.name.upper()
    return None


def _check_declared(name: str, symbols: SymbolTable) -> None:
    if name.upper() not in symbols:
        raise SemanticError(f"Undeclared name: {name}", line=0)


def _check_numeric(name: str, symbols: SymbolTable) -> None:
    """Raise SemanticError if *name* refers to an alphanumeric field."""
    upper = name.upper()
    _check_declared(upper, symbols)
    if symbols[upper].category == "alphanumeric":
        raise SemanticError(
            f"Alphanumeric field '{upper}' used as arithmetic operand",
            line=0,
        )


def _check_operand_numeric(operand: Operand, symbols: SymbolTable) -> None:
    name = _operand_varref(operand)
    if name is not None:
        _check_numeric(name, symbols)


def _check_expr_numeric(expr: Expr, symbols: SymbolTable) -> None:
    """Ensure every VarRef in *expr* refers to a numeric field."""
    for name in _collect_varrefs_in_expr(expr):
        _check_numeric(name, symbols)


def _check_statements(
    stmts: tuple[Statement, ...], symbols: SymbolTable
) -> None:
    for stmt in stmts:
        _check_statement(stmt, symbols)


def _check_statement(stmt: Statement, symbols: SymbolTable) -> None:  # noqa: C901 (complexity OK)
    if isinstance(stmt, Accept):
        _check_declared(stmt.target, symbols)

    elif isinstance(stmt, Move):
        # VarRef src must be declared
        src_name = _operand_varref(stmt.src)
        if src_name is not None:
            _check_declared(src_name, symbols)
        _check_declared(stmt.dst, symbols)
        # R-SEM-04: numeric↔alphanumeric MOVE → warn only (no error)

    elif isinstance(stmt, Compute):
        _check_declared(stmt.dst, symbols)
        _check_expr_numeric(stmt.expr, symbols)

    elif isinstance(stmt, Add):
        _check_operand_numeric(stmt.src, symbols)
        _check_declared(stmt.dst, symbols)
        _check_numeric(stmt.dst, symbols)

    elif isinstance(stmt, AddGiving):
        _check_operand_numeric(stmt.a, symbols)
        _check_operand_numeric(stmt.b, symbols)
        _check_declared(stmt.dst, symbols)

    elif isinstance(stmt, Subtract):
        _check_operand_numeric(stmt.src, symbols)
        _check_declared(stmt.dst, symbols)
        _check_numeric(stmt.dst, symbols)

    elif isinstance(stmt, SubtractGiving):
        _check_operand_numeric(stmt.a, symbols)
        _check_operand_numeric(stmt.b, symbols)
        _check_declared(stmt.dst, symbols)

    elif isinstance(stmt, Multiply):
        _check_operand_numeric(stmt.a, symbols)
        _check_operand_numeric(stmt.b, symbols)
        _check_declared(stmt.dst, symbols)

    elif isinstance(stmt, DivideGiving):
        _check_operand_numeric(stmt.dividend, symbols)
        _check_operand_numeric(stmt.divisor, symbols)
        _check_declared(stmt.dst, symbols)

    elif isinstance(stmt, Display):
        for op in stmt.operands:
            name = _operand_varref(op)
            if name is not None:
                _check_declared(name, symbols)

    elif isinstance(stmt, PerformParagraph):
        # Paragraph names are not in the symbol table; skip
        pass

    elif isinstance(stmt, PerformUntil):
        _check_condition_operands(stmt.condition, symbols)
        _check_statements(stmt.body, symbols)

    elif isinstance(stmt, PerformTimes):
        count_name = _operand_varref(stmt.count)
        if count_name is not None:
            _check_declared(count_name, symbols)
        _check_statements(stmt.body, symbols)

    elif isinstance(stmt, IfStmt):
        _check_condition_operands(stmt.condition, symbols)
        _check_statements(stmt.then_stmts, symbols)
        _check_statements(stmt.else_stmts, symbols)

    elif isinstance(stmt, StopRun):
        pass


def _check_condition_operands(condition: object, symbols: SymbolTable) -> None:
    """Recursively check VarRefs in a Condition are declared."""
    from reanimator.ast_nodes import AndCondition, Compare, NotCondition, OrCondition

    if isinstance(condition, Compare):
        for op in (condition.left, condition.right):
            name = _operand_varref(op)  # type: ignore[arg-type]
            if name is not None:
                _check_declared(name, symbols)
    elif isinstance(condition, NotCondition):
        _check_condition_operands(condition.inner, symbols)
    elif isinstance(condition, (AndCondition, OrCondition)):
        _check_condition_operands(condition.left, symbols)
        _check_condition_operands(condition.right, symbols)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def analyse(ast: Program) -> SymbolTable:
    """Perform semantic analysis on *ast* and return a :class:`SymbolTable`.

    1. Builds a SymbolTable from the DATA DIVISION (R-SEM-01, R-SEM-02).
    2. Checks all PROCEDURE DIVISION references:
       - Every VarRef must be declared (R-SEM-03).
       - Arithmetic operands must be numeric fields (R-SEM-05).
       - MOVE type mismatches are warned but not errored (R-SEM-04).

    Returns the populated :class:`SymbolTable` on success.
    Raises :class:`~reanimator.errors.SemanticError` on violations.
    """
    symbols = _build_symbol_table(ast.data.items)

    for paragraph in ast.proc.paragraphs:
        _check_statements(paragraph.sentences, symbols)

    return symbols
