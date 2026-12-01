"""Reanimator Code Generator (R-GEN).

Public API
----------
generate(ast: Program, symbols: SymbolTable) -> str
    Returns a self-contained Python 3.12 module string that faithfully
    reproduces the behaviour of the input COBOL program.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Sequence

from reanimator.ast_nodes import (
    Accept,
    Add,
    AddGiving,
    AndCondition,
    BinOp,
    Compare,
    Compute,
    Condition,
    Display,
    DivideGiving,
    Expr,
    IfStmt,
    Move,
    Multiply,
    NotCondition,
    NumLit,
    Operand,
    OrCondition,
    PerformParagraph,
    PerformTimes,
    PerformUntil,
    Program,
    Statement,
    StopRun,
    StrLit,
    Subtract,
    SubtractGiving,
    UnaryMinus,
    VarRef,
)
from reanimator.semantic import PicField, SymbolTable


# ---------------------------------------------------------------------------
# Name helpers
# ---------------------------------------------------------------------------


def _mangle(name: str) -> str:
    """Convert a COBOL name to a valid Python identifier.

    Rules: lowercase, hyphens to underscores.
    """
    return name.lower().replace("-", "_")


# ---------------------------------------------------------------------------
# Decimal quantize format string for ROUNDED
# ---------------------------------------------------------------------------


def _quant_str(decimals: int) -> str:
    """Return the Decimal quantize format string for *decimals* decimal places.

    0 → '1', 1 → '0.1', 2 → '0.01', …
    """
    if decimals == 0:
        return "1"
    return "0." + "0" * (decimals - 1) + "1"


# ---------------------------------------------------------------------------
# Expression code generation
# ---------------------------------------------------------------------------


def _gen_expr(expr: Expr) -> str:
    """Return a Python expression string for *expr*."""
    if isinstance(expr, VarRef):
        return f"{_mangle(expr.name)}.as_decimal()"
    if isinstance(expr, NumLit):
        # Always emit as Decimal('<value>') to avoid float contamination.
        return f"Decimal('{expr.value}')"
    if isinstance(expr, StrLit):
        # Escape any single-quotes in the string value.
        escaped = expr.value.replace("\\", "\\\\").replace("'", "\\'")
        return f"'{escaped}'"
    if isinstance(expr, BinOp):
        left = _gen_expr(expr.left)
        right = _gen_expr(expr.right)
        return f"({left} {expr.op} {right})"
    if isinstance(expr, UnaryMinus):
        inner = _gen_expr(expr.expr)
        return f"(-{inner})"
    raise TypeError(f"Unknown Expr type: {type(expr)}")


def _gen_operand(operand: Operand) -> str:
    """Return a Python expression string for an operand.

    For Display purposes, StrLit stays as a plain Python string.
    For arithmetic, all operand types go through _gen_expr which produces
    Decimal() calls for numeric literals.
    """
    return _gen_expr(operand)


# ---------------------------------------------------------------------------
# Condition code generation
# ---------------------------------------------------------------------------

_OP_MAP: dict[str, str] = {
    ">":  ">",
    "<":  "<",
    ">=": ">=",
    "<=": "<=",
    "=":  "==",
    "<>": "!=",
}


def _gen_cond_operand(operand: Operand) -> str:
    """Return a Python expression for an operand used in a condition.

    For VarRef we use .value (which returns the raw Decimal or str) so that
    alphanumeric comparisons such as TYPE-FLAG = "C" work correctly.
    For literals we use their natural Python representations.
    """
    if isinstance(operand, VarRef):
        return f"{_mangle(operand.name)}.value"
    # NumLit: emit as Decimal so numeric comparisons stay exact.
    if isinstance(operand, NumLit):
        return f"Decimal('{operand.value}')"
    # StrLit: plain Python string
    escaped = operand.value.replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def _gen_condition(cond: Condition) -> str:
    """Return a Python boolean expression string for *cond*."""
    if isinstance(cond, Compare):
        left = _gen_cond_operand(cond.left)
        right = _gen_cond_operand(cond.right)
        op = _OP_MAP[cond.op]
        return f"{left} {op} {right}"
    if isinstance(cond, NotCondition):
        inner = _gen_condition(cond.inner)
        return f"not ({inner})"
    if isinstance(cond, AndCondition):
        left = _gen_condition(cond.left)
        right = _gen_condition(cond.right)
        return f"({left} and {right})"
    if isinstance(cond, OrCondition):
        left = _gen_condition(cond.left)
        right = _gen_condition(cond.right)
        return f"({left} or {right})"
    raise TypeError(f"Unknown Condition type: {type(cond)}")


# ---------------------------------------------------------------------------
# Statement code generation
# ---------------------------------------------------------------------------


def _gen_statements(
    stmts: Sequence[Statement],
    symbols: SymbolTable,
    indent: int,
) -> list[str]:
    """Return lines (without trailing newlines) for each statement."""
    lines: list[str] = []
    pad = "    " * indent

    for stmt in stmts:
        if isinstance(stmt, Move):
            dst = _mangle(stmt.dst)
            src_expr = _gen_operand(stmt.src)
            lines.append(f"{pad}{dst}.assign({src_expr})")

        elif isinstance(stmt, Compute):
            dst = _mangle(stmt.dst)
            expr_str = _gen_expr(stmt.expr)
            if stmt.rounded:
                upper_name = stmt.dst.upper()
                decimals = symbols[upper_name].decimals if upper_name in symbols else 0
                qs = _quant_str(decimals)
                lines.append(f"{pad}_tmp = {expr_str}")
                lines.append(
                    f"{pad}_tmp = _tmp.quantize(Decimal('{qs}'), rounding=ROUND_HALF_UP)"
                )
                lines.append(f"{pad}{dst}.assign(_tmp)")
            else:
                lines.append(f"{pad}{dst}.assign({expr_str})")

        elif isinstance(stmt, Add):
            dst = _mangle(stmt.dst)
            src_expr = _gen_operand(stmt.src)
            lines.append(f"{pad}{dst}.assign({dst}.as_decimal() + {src_expr})")

        elif isinstance(stmt, AddGiving):
            dst = _mangle(stmt.dst)
            a_expr = _gen_operand(stmt.a)
            b_expr = _gen_operand(stmt.b)
            lines.append(f"{pad}{dst}.assign({a_expr} + {b_expr})")

        elif isinstance(stmt, Subtract):
            dst = _mangle(stmt.dst)
            src_expr = _gen_operand(stmt.src)
            lines.append(f"{pad}{dst}.assign({dst}.as_decimal() - {src_expr})")

        elif isinstance(stmt, SubtractGiving):
            dst = _mangle(stmt.dst)
            a_expr = _gen_operand(stmt.a)
            b_expr = _gen_operand(stmt.b)
            lines.append(f"{pad}{dst}.assign({a_expr} - {b_expr})")

        elif isinstance(stmt, Multiply):
            dst = _mangle(stmt.dst)
            a_expr = _gen_operand(stmt.a)
            b_expr = _gen_operand(stmt.b)
            lines.append(f"{pad}{dst}.assign({a_expr} * {b_expr})")

        elif isinstance(stmt, DivideGiving):
            dst = _mangle(stmt.dst)
            dividend_expr = _gen_operand(stmt.dividend)
            divisor_expr = _gen_operand(stmt.divisor)
            lines.append(f"{pad}try:")
            lines.append(f"{pad}    if {divisor_expr} == Decimal('0'):")
            lines.append(f"{pad}        raise CobolDivisionByZero()")
            lines.append(f"{pad}    {dst}.assign({dividend_expr} / {divisor_expr})")
            lines.append(f"{pad}except CobolDivisionByZero:")
            lines.append(f"{pad}    pass  # field left unchanged per probe 16a/16b")

        elif isinstance(stmt, IfStmt):
            cond_str = _gen_condition(stmt.condition)
            lines.append(f"{pad}if {cond_str}:")
            then_lines = _gen_statements(stmt.then_stmts, symbols, indent + 1)
            if then_lines:
                lines.extend(then_lines)
            else:
                lines.append(f"{pad}    pass")
            if stmt.else_stmts:
                lines.append(f"{pad}else:")
                else_lines = _gen_statements(stmt.else_stmts, symbols, indent + 1)
                if else_lines:
                    lines.extend(else_lines)
                else:
                    lines.append(f"{pad}    pass")

        elif isinstance(stmt, PerformParagraph):
            lines.append(f"{pad}{_mangle(stmt.name)}()")

        elif isinstance(stmt, PerformUntil):
            cond_str = _gen_condition(stmt.condition)
            lines.append(f"{pad}while not ({cond_str}):")
            body_lines = _gen_statements(stmt.body, symbols, indent + 1)
            if body_lines:
                lines.extend(body_lines)
            else:
                lines.append(f"{pad}    pass")

        elif isinstance(stmt, PerformTimes):
            count_expr = _gen_operand(stmt.count)
            lines.append(f"{pad}for _ in range(int({count_expr})):")
            body_lines = _gen_statements(stmt.body, symbols, indent + 1)
            if body_lines:
                lines.extend(body_lines)
            else:
                lines.append(f"{pad}    pass")

        elif isinstance(stmt, Display):
            for op in stmt.operands:
                if isinstance(op, StrLit):
                    # Emit the string value directly (not via CobolField)
                    escaped = op.value.replace("\\", "\\\\").replace('"', '\\"')
                    lines.append(f'{pad}display("{escaped}")')
                elif isinstance(op, VarRef):
                    # Pass the CobolField object itself, not .as_decimal()
                    lines.append(f"{pad}display({_mangle(op.name)})")
                else:
                    # NumLit — emit as Decimal
                    lines.append(f"{pad}display({_gen_operand(op)})")

        elif isinstance(stmt, Accept):
            target = _mangle(stmt.target)
            lines.append(f"{pad}accept({target}, read_line())")

        elif isinstance(stmt, StopRun):
            lines.append(f"{pad}raise SystemExit(0)")

        else:
            raise TypeError(f"Unknown Statement type: {type(stmt)}")

    return lines


# ---------------------------------------------------------------------------
# Data division code generation
# ---------------------------------------------------------------------------


def _gen_data_division(symbols: SymbolTable) -> list[str]:
    """Return lines declaring one CobolField per elementary symbol."""
    lines: list[str] = []
    for name_upper, pic in symbols.items():
        py_name = _mangle(name_upper)
        cat = repr(pic.category)
        args = (
            f"PicField({cat}, {pic.digits}, {pic.decimals}, "
            f"{pic.signed}, {pic.max_chars})"
        )
        # Choose initial value: 0 for numeric, empty string for alphanumeric.
        if pic.category == "numeric":
            lines.append(f"{py_name} = CobolField({args}, Decimal(0))")
        else:
            lines.append(f'{py_name} = CobolField({args}, "")')
    return lines


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def generate(ast: Program, symbols: SymbolTable) -> str:
    """Generate a self-contained Python 3.12 module from *ast*.

    Args:
        ast:     Parsed and semantically analysed COBOL program.
        symbols: Symbol table produced by :func:`reanimator.semantic.analyse`.

    Returns:
        A string containing the complete Python module source.
    """
    out: list[str] = []

    # --- Module header ---
    out.append("# Generated by reanimator — do not edit")
    out.append("from decimal import Decimal, ROUND_HALF_UP")
    out.append("from reanimator.runtime import CobolField, display, accept, read_line")
    out.append("from reanimator.semantic import PicField")
    out.append("from reanimator.errors import CobolDivisionByZero")
    out.append("")

    # --- DATA DIVISION ---
    out.append("# DATA DIVISION")
    data_lines = _gen_data_division(symbols)
    out.extend(data_lines)
    out.append("")

    # --- PROCEDURE DIVISION ---
    out.append("# PROCEDURE DIVISION")
    for paragraph in ast.proc.paragraphs:
        para_name = _mangle(paragraph.name)
        out.append(f"def {para_name}():")
        body_lines = _gen_statements(paragraph.sentences, symbols, indent=1)
        if body_lines:
            out.extend(body_lines)
        else:
            out.append("    pass")
        out.append("")

    # --- Entry point: call the first paragraph ---
    if ast.proc.paragraphs:
        first_para = _mangle(ast.proc.paragraphs[0].name)
        out.append("# Entry point")
        out.append(f"{first_para}()")
        out.append("")

    return "\n".join(out)
