"""AST node dataclasses for Reanimator's COBOL parser (R-PAR).

All nodes are frozen dataclasses with fully type-annotated fields.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal, Union


# ---------------------------------------------------------------------------
# Expressions
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class VarRef:
    """Reference to a COBOL working-storage variable."""

    name: str


@dataclass(frozen=True)
class NumLit:
    """Numeric literal."""

    value: Decimal


@dataclass(frozen=True)
class StrLit:
    """String literal (double-quoted in COBOL source)."""

    value: str


@dataclass(frozen=True)
class BinOp:
    """Binary arithmetic expression."""

    op: Literal["+", "-", "*", "/"]
    left: "Expr"
    right: "Expr"


@dataclass(frozen=True)
class UnaryMinus:
    """Unary negation."""

    expr: "Expr"


Expr = Union[VarRef, NumLit, StrLit, BinOp, UnaryMinus]

# Operand is the subset of Expr that may appear as a data reference
Operand = Union[VarRef, NumLit, StrLit]


# ---------------------------------------------------------------------------
# Conditions
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Compare:
    """Simple relational comparison."""

    left: Operand
    op: Literal[">", "<", ">=", "<=", "=", "<>"]
    right: Operand


@dataclass(frozen=True)
class NotCondition:
    """Logical NOT of an inner condition."""

    inner: "Condition"


@dataclass(frozen=True)
class AndCondition:
    """Logical AND of two conditions."""

    left: "Condition"
    right: "Condition"


@dataclass(frozen=True)
class OrCondition:
    """Logical OR of two conditions."""

    left: "Condition"
    right: "Condition"


Condition = Union[Compare, NotCondition, AndCondition, OrCondition]


# ---------------------------------------------------------------------------
# Statements
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Move:
    src: Operand
    dst: str


@dataclass(frozen=True)
class Compute:
    dst: str
    expr: Expr
    rounded: bool


@dataclass(frozen=True)
class Add:
    """ADD src TO dst"""

    src: Operand
    dst: str


@dataclass(frozen=True)
class AddGiving:
    """ADD a TO b GIVING dst"""

    a: Operand
    b: Operand
    dst: str


@dataclass(frozen=True)
class Subtract:
    """SUBTRACT src FROM dst"""

    src: Operand
    dst: str


@dataclass(frozen=True)
class SubtractGiving:
    """SUBTRACT a FROM b GIVING dst"""

    a: Operand
    b: Operand
    dst: str


@dataclass(frozen=True)
class Multiply:
    """MULTIPLY a BY b GIVING dst"""

    a: Operand
    b: Operand
    dst: str


@dataclass(frozen=True)
class DivideGiving:
    """DIVIDE dividend BY divisor GIVING dst"""

    dividend: Operand
    divisor: Operand
    dst: str


@dataclass(frozen=True)
class IfStmt:
    condition: Condition
    then_stmts: tuple["Statement", ...]
    else_stmts: tuple["Statement", ...]


@dataclass(frozen=True)
class PerformParagraph:
    name: str


@dataclass(frozen=True)
class PerformUntil:
    condition: Condition
    body: tuple["Statement", ...]


@dataclass(frozen=True)
class PerformTimes:
    count: Operand
    body: tuple["Statement", ...]


@dataclass(frozen=True)
class Display:
    operands: tuple[Operand, ...]


@dataclass(frozen=True)
class Accept:
    target: str


@dataclass(frozen=True)
class StopRun:
    pass


Statement = Union[
    Move,
    Compute,
    Add,
    AddGiving,
    Subtract,
    SubtractGiving,
    Multiply,
    DivideGiving,
    IfStmt,
    PerformParagraph,
    PerformUntil,
    PerformTimes,
    Display,
    Accept,
    StopRun,
]


# ---------------------------------------------------------------------------
# Data division
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DataItem:
    level: int
    name: str
    pic_str: str | None
    children: tuple["DataItem", ...]


# ---------------------------------------------------------------------------
# Divisions
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class IdentDivision:
    program_id: str


@dataclass(frozen=True)
class Paragraph:
    name: str
    sentences: tuple[Statement, ...]


@dataclass(frozen=True)
class DataDivision:
    items: tuple[DataItem, ...]


@dataclass(frozen=True)
class ProcDivision:
    paragraphs: tuple[Paragraph, ...]


@dataclass(frozen=True)
class Program:
    ident: IdentDivision
    data: DataDivision
    proc: ProcDivision
