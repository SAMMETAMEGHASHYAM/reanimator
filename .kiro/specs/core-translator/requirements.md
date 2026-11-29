# Requirements: Reanimator Core Translator & Equivalence Engine

#[[file:.kiro/steering/product.md]]
#[[file:.kiro/steering/tech.md]]
#[[file:.kiro/steering/quality.md]]

---

## R-LEX: Lexer

- R-LEX-01  The lexer must tokenise free-format COBOL source (compiled with
            `cobc -free`). No column constraints apply.
- R-LEX-02  It must recognise all keywords in the supported subset
            (see product.md) case-insensitively.
- R-LEX-03  It must produce `UNKNOWN_TOKEN` for any character sequence that
            is not a keyword, identifier, numeric literal, string literal, or
            punctuation. Unknown tokens must not silently disappear.
- R-LEX-04  Lines whose first non-whitespace character is `*>` are inline
            comments and must be ignored entirely.
- R-LEX-05  The lexer must expose `tokenize(source: str) -> list[Token]`.
            `Token` carries `(type, value, line, col)`.

---

## R-PAR: Parser

- R-PAR-01  The parser must accept the four standard COBOL divisions:
            IDENTIFICATION, ENVIRONMENT, DATA, PROCEDURE.
- R-PAR-02  ENVIRONMENT DIVISION may be absent or empty; it must be accepted
            and silently ignored.
- R-PAR-03  DATA DIVISION / WORKING-STORAGE SECTION must parse level-01 and
            level-77 items and their subordinate level-02–49 group items.
- R-PAR-04  Every elementary item must carry a PIC clause; group items have
            subordinate children instead.
- R-PAR-05  PROCEDURE DIVISION must parse paragraphs: a name followed by a
            period, then one or more sentences each ending with a period.
- R-PAR-06  The parser must produce a typed AST; every node must be a Python
            dataclass with type-annotated fields.
- R-PAR-07  Any source construct outside the supported subset must raise
            `UnsupportedFeatureError(feature, line)` with a friendly message.
- R-PAR-08  Any syntax error must raise `ParseError(message, line, col)`.
- R-PAR-09  The parser must expose `parse(tokens: list[Token]) -> Program`.

---

## R-SEM: Semantic Analysis & PIC Model

- R-SEM-01  Every name referenced in PROCEDURE DIVISION must be declared in
            DATA DIVISION; undeclared names raise `SemanticError`.
- R-SEM-02  PIC strings must be decoded into a `PicField` descriptor
            `(category, digits, decimals, signed, max_chars)`:

  | PIC string   | category      | digits | decimals | signed |
  |--------------|---------------|--------|----------|--------|
  | `9(n)`       | numeric       | n      | 0        | false  |
  | `S9(n)`      | numeric       | n      | 0        | true   |
  | `9(n)V9(m)`  | numeric       | n+m    | m        | false  |
  | `S9(n)V9(m)` | numeric       | n+m    | m        | true   |
  | `X(n)`       | alphanumeric  | —      | —        | false  |

- R-SEM-03  COMPUTE ROUNDED and all arithmetic verbs must be type-checked:
            every operand must be a numeric PIC field or a numeric literal.
            Using an alphanumeric field as an arithmetic operand raises
            `SemanticError`.
- R-SEM-04  MOVE from numeric to alphanumeric (or vice versa) must be flagged
            as a warning but must not be an error.
- R-SEM-05  Semantic analysis must produce a `SymbolTable` mapping names to
            `PicField` descriptors, used by the code generator.
- R-SEM-06  Semantic analysis must expose
            `analyse(ast: Program) -> SymbolTable`.

---

## R-RT: Runtime Library

- R-RT-01   The runtime is a pure-Python module (`reanimator/runtime.py`)
            imported by every generated program. It has no dependencies outside
            the standard library.
- R-RT-02   All arithmetic must use `decimal.Decimal`. `float` is forbidden
            throughout the runtime and in all generated code.
- R-RT-03   `CobolField` wraps a `Decimal` or `str` value together with its
            `PicField` descriptor. All reads and writes go through it.
- R-RT-04   Assignment (`MOVE`, arithmetic result store) must call
            `CobolField.assign(value)`, which truncates or pads according to
            the PIC descriptor and the rules recorded in `probe_findings.md`.
- R-RT-05   ROUNDED must use the rounding mode observed in T-PROBE. If T-PROBE
            confirms `ROUND_HALF_UP`, use that; the probe finding is
            authoritative over any default assumption.
- R-RT-06   DIVIDE GIVING with a zero divisor must behave exactly as T-PROBE
            documents (abort, wrap, or return zero).
- R-RT-07   DISPLAY must write to stdout exactly as cobc does (trailing spaces,
            newline behaviour) per T-PROBE findings.
- R-RT-08   ACCEPT must read one line from stdin and coerce it to the target
            field type per T-PROBE findings.
- R-RT-09   The runtime must expose:
            `display(value: CobolField) -> None`
            `accept(field: CobolField, raw: str) -> None`

---

## R-GEN: Code Generator

- R-GEN-01  The generator emits a single self-contained Python 3.12 module
            that imports only `reanimator.runtime` and the standard library.
- R-GEN-02  Each COBOL paragraph maps to a Python function of the same name
            (lowercased, hyphens replaced with underscores).
- R-GEN-03  Each DATA DIVISION elementary item maps to a module-level
            `CobolField` instance constructed with its `PicField`.
- R-GEN-04  PERFORM `<paragraph>` maps to a Python function call.
- R-GEN-05  PERFORM UNTIL maps to a `while` loop.
            PERFORM `n` TIMES maps to `for _ in range(n)`.
- R-GEN-06  IF/ELSE maps to `if`/`else`.
- R-GEN-07  COMPUTE (with optional ROUNDED) maps to a `Decimal` expression;
            when ROUNDED is present, a `quantize` call with the probe-confirmed
            rounding mode is emitted.
- R-GEN-08  ADD, SUBTRACT, MULTIPLY, DIVIDE GIVING map to explicit `Decimal`
            arithmetic. GIVING stores the result into the named field.
- R-GEN-09  DISPLAY maps to `display(field)` or `display(literal)`.
- R-GEN-10  ACCEPT maps to `accept(field, input())`.
- R-GEN-11  STOP RUN maps to `raise SystemExit(0)`.
- R-GEN-12  Generated code must be PEP-8 indented and human-readable.
- R-GEN-13  The generator must expose
            `generate(ast: Program, symbols: SymbolTable) -> str`
            returning the Python source as a string.

---

## R-EQ: Equivalence Engine

- R-EQ-01   The engine accepts COBOL source text and produces a `CheckResult`.
- R-EQ-02   Before any compilation or execution, the source must pass the
            parser and semantic analyser. If either fails, the engine returns
            `ParseFailure`; it must never pass unparseable code to `cobc`.
- R-EQ-03   The engine compiles the COBOL source **once** to a native binary
            using `cobc -x -free` in a temporary directory.
- R-EQ-04   For each input vector the engine must:
            a. Run the already-compiled cobc binary with the vector on stdin,
               capture stdout.
            b. Run the generated Python module with the vector on stdin,
               capture stdout.
            c. Compare outputs line by line.
- R-EQ-05   On a mismatch the engine returns a `Mismatch` record:
            `(input_vector, cobc_stdout, python_stdout)`.
- R-EQ-06   The engine integrates with Hypothesis via
            `cobol_inputs(symbol_table, accept_order)`, a custom strategy that
            generates valid input vectors for the program's ACCEPT fields
            (respecting PIC widths and categories).
- R-EQ-07   Default run counts:
            - Full test suite: `max_examples=2000`.
            - Live UI / API calls: `max_examples` defaults to `300`; callers
              may set any value between 1 and 5000.
- R-EQ-08   On a Hypothesis-found mismatch, Hypothesis's built-in shrinking
            produces the minimal counterexample; the engine surfaces the shrunk
            inputs in the `Mismatch` record.
- R-EQ-09   The engine must expose:
            `check(source: str, *, max_examples: int = 300) -> CheckResult`
            where `CheckResult` is `Ok | Mismatch`.
            Test-suite callers pass `max_examples=2000` explicitly.
- R-EQ-10   Temporary directories must be cleaned up after each run regardless
            of outcome.

---

## R-SAMPLE: Sample Programs

Three sample programs are defined in `samples/`. They serve as integration
fixtures: each must translate without error, and the equivalence engine must
report `Ok` for all three.

- `samples/interest.cob` — simple fixed-rate interest (see design.md)
- `samples/payroll.cob`  — PERFORM n TIMES loop over employees (see design.md)
- `samples/ledger.cob`   — running balance with signed fields and IF/ELSE
                           (see design.md)
