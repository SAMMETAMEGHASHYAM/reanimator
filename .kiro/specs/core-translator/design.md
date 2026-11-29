# Design: Reanimator Core Translator & Equivalence Engine

#[[file:.kiro/steering/tech.md]]

---

## Overview

The pipeline is a straight left-to-right pass:

```
COBOL source
  → Lexer       tokenize()
  → Parser      parse()
  → Semantic    analyse()
  → Codegen     generate()
  → Python module

Equivalence engine:
  COBOL source → (parse+analyse gate) → cobc compile (once)
                                      → Hypothesis loop
                                           cobc binary run  ┐ compare
                                           Python module run ┘
```

---

## Module Layout

```
reanimator/
  __init__.py
  errors.py         # all exception classes
  lexer.py          # R-LEX
  parser.py         # R-PAR + AST dataclasses (or ast_nodes.py alongside)
  semantic.py       # R-SEM
  runtime.py        # R-RT
  codegen.py        # R-GEN
  equivalence.py    # R-EQ
  strategies.py     # Hypothesis cobol_inputs() strategy

tests/
  probe/
    test_cobc_probe.py    # T-PROBE: empirical cobc behaviour tests
    probe_findings.md     # written findings; updated alongside runtime
  unit/
    test_errors.py
    test_lexer.py
    test_parser.py
    test_semantic.py
    test_runtime.py
    test_codegen.py
    test_strategies.py
  integration/
    test_equivalence.py
    test_interest.py
    test_payroll.py
    test_ledger.py
    test_api.py

samples/
  interest.cob
  payroll.cob
  ledger.cob
```

---

## AST Node Hierarchy

All nodes are frozen Python dataclasses with fully type-annotated fields.

```
Program
  ident : IdentDivision   – program_id: str
  data  : DataDivision    – items: list[DataItem]
  proc  : ProcDivision    – paragraphs: list[Paragraph]

DataItem
  level    : int
  name     : str
  pic_str  : str | None          # None for group items
  children : list[DataItem]      # non-empty for group items

Paragraph
  name      : str
  sentences : list[Statement]

Statement  (sealed union — one of:)
  Move(src: Operand, dst: str)
  Compute(dst: str, expr: Expr, rounded: bool)
  Add(src: Operand, dst: str)                    # ADD src TO dst
  AddGiving(a: Operand, b: Operand, dst: str)    # ADD a TO b GIVING dst
  Subtract(src: Operand, dst: str)               # SUBTRACT src FROM dst
  SubtractGiving(a: Operand, b: Operand, dst: str)
  Multiply(a: Operand, b: Operand, dst: str)     # MULTIPLY a BY b GIVING dst
  DivideGiving(dividend: Operand, divisor: Operand, dst: str)
  IfStmt(condition: Condition, then_stmts: list[Statement],
         else_stmts: list[Statement])
  PerformParagraph(name: str)
  PerformUntil(condition: Condition, body: list[Statement])
  PerformTimes(count: Operand, body: list[Statement])
  Display(operands: list[Operand])
  Accept(target: str)
  StopRun()

Expr  (sealed union — one of:)
  VarRef(name: str)
  NumLit(value: Decimal)
  StrLit(value: str)
  BinOp(op: Literal["+","-","*","/"], left: Expr, right: Expr)
  UnaryMinus(expr: Expr)

Operand = VarRef | NumLit | StrLit   # convenient alias

Condition  (sealed union — one of:)
  Compare(left: Operand, op: Literal[">","<",">=","<=","=","<>"],
          right: Operand)
  NotCondition(inner: Condition)
  AndCondition(left: Condition, right: Condition)
  OrCondition(left: Condition, right: Condition)
```

---

## PicField Descriptor

```python
from dataclasses import dataclass
from typing import Literal

@dataclass(frozen=True)
class PicField:
    category  : Literal["numeric", "alphanumeric"]
    digits    : int    # total significant digits (0 for alphanumeric)
    decimals  : int    # digits after the implied decimal point
    signed    : bool
    max_chars : int    # display/storage width in characters
```

`max_chars` for numeric fields is `digits + (1 if signed else 0)` (the sign
does not add a character in COBOL's internal storage but affects display — the
probe findings settle the exact display format).

---

## CobolField (runtime sketch)

```python
from decimal import Decimal
from reanimator.semantic import PicField

class CobolField:
    def __init__(self, pic: PicField, initial: Decimal | str = ...) -> None: ...

    def assign(self, value: Decimal | str | int) -> None:
        """Truncate / pad / align per PicField and probe_findings.md."""

    def as_decimal(self) -> Decimal:
        """Return current value as Decimal; raises if alphanumeric."""

    def display_str(self) -> str:
        """Return the string cobc would emit for DISPLAY."""
```

The exact truncation, padding, sign display, and implied-decimal alignment rules
are intentionally left as TBD here; they are filled in by T-PROBE and
`probe_findings.md` before T-RT is started.

---

## Equivalence Engine Flow

```
check(source, max_examples)
  │
  ├─ tokenize(source)
  ├─ parse(tokens)          error → ParseFailure(inner=ParseError)
  ├─ analyse(ast)           error → ParseFailure(inner=SemanticError)
  ├─ generate(ast, symbols) → python_src
  │
  ├─ write source.cob to tmpdir
  ├─ cobc -x -free source.cob   error → CompileFailure(stderr)
  │   (compiled ONCE; binary reused for all runs)
  │
  └─ @given(cobol_inputs(symbols, accept_order))
       max_examples=max_examples
       │
       ├─ run binary   < input_vector →  stdout_cobc
       ├─ run py module< input_vector →  stdout_py
       └─ assert stdout_cobc == stdout_py
            mismatch → Hypothesis shrinks → return Mismatch(shrunk, ...)
            all pass → return Ok()
  │
  └─ cleanup tmpdir (always)
```

The compile-once / run-many design means cobc's compilation overhead is paid
exactly once per `check()` call, regardless of `max_examples`.

---

## Sample Programs

### INTEREST — simple fixed-rate interest

```cobol
IDENTIFICATION DIVISION.
PROGRAM-ID. INTEREST.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 PRINCIPAL     PIC 9(7)V99.
01 RATE          PIC 9(3)V9(4).
01 YEARS         PIC 99.
01 INTEREST-AMT  PIC 9(9)V99.
01 TOTAL-AMT     PIC 9(9)V99.
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT PRINCIPAL
    ACCEPT RATE
    ACCEPT YEARS
    COMPUTE INTEREST-AMT ROUNDED = PRINCIPAL * RATE * YEARS
    COMPUTE TOTAL-AMT = PRINCIPAL + INTEREST-AMT
    DISPLAY TOTAL-AMT
    STOP RUN.
```

### PAYROLL — PERFORM n TIMES with ACCEPT inside the loop

```cobol
IDENTIFICATION DIVISION.
PROGRAM-ID. PAYROLL.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 EMP-COUNT     PIC 99.
01 HOURS         PIC 99V9.
01 RATE          PIC 9(4)V99.
01 GROSS         PIC 9(6)V99.
01 TAX           PIC 9(5)V99.
01 NET           PIC 9(6)V99.
01 TOTAL-NET     PIC 9(8)V99.
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT EMP-COUNT
    MOVE 0 TO TOTAL-NET
    PERFORM PAYROLL-LOOP EMP-COUNT TIMES
    DISPLAY TOTAL-NET
    STOP RUN.
PAYROLL-LOOP.
    ACCEPT HOURS
    ACCEPT RATE
    COMPUTE GROSS ROUNDED = HOURS * RATE
    COMPUTE TAX   ROUNDED = GROSS * 0.2
    SUBTRACT TAX FROM GROSS GIVING NET
    ADD NET TO TOTAL-NET.
```

PAYROLL uses `PERFORM n TIMES` so no index variable is needed. This keeps the
program inside the supported subset and removes the previous `IDX` field that
caused confusion with PERFORM UNTIL.

### LEDGER — running balance with signed fields and IF/ELSE

```cobol
IDENTIFICATION DIVISION.
PROGRAM-ID. LEDGER.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 TXN-COUNT     PIC 99.
01 BALANCE       PIC S9(8)V99.
01 AMOUNT        PIC S9(6)V99.
01 TYPE-FLAG     PIC X.
01 IDX           PIC 99.
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT TXN-COUNT
    MOVE 0 TO BALANCE
    MOVE 1 TO IDX
    PERFORM TXN-LOOP UNTIL IDX > TXN-COUNT
    DISPLAY BALANCE
    STOP RUN.
TXN-LOOP.
    ACCEPT TYPE-FLAG
    ACCEPT AMOUNT
    IF TYPE-FLAG = "C"
        ADD AMOUNT TO BALANCE
    ELSE
        SUBTRACT AMOUNT FROM BALANCE
    END-IF
    ADD 1 TO IDX.
```

LEDGER deliberately retains `PERFORM UNTIL` (with an explicit IDX counter) to
exercise the signed-field and conditional-branch code paths.

---

## Acceptance Criteria

| Criterion | Verification |
|---|---|
| All three samples translate without error | `pytest tests/integration/` |
| Equivalence engine reports Ok for all three samples | `pytest tests/integration/` |
| Unsupported features produce friendly errors | `pytest tests/unit/test_parser.py` |
| Runtime matches cobc rounding and truncation rules | `probe_findings.md` exists; `pytest tests/unit/test_runtime.py` |
| No `float` in production source code | `grep -rn --include="*.py" "float" reanimator/` returns no matches |
| All public functions carry type hints | `mypy reanimator/` exits 0 |
| Generated Python is PEP-8 indented | `black --check` on generated output |
| Full test suite passes | `pytest` exits 0 |

**Float-ban scope:** the check runs only over `reanimator/` (production source).
Tests, docs, and comments are excluded.
