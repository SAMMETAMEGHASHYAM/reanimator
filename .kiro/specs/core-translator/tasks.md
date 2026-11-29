# Tasks: Reanimator Core Translator & Equivalence Engine

Tasks are ordered by dependency. **Only T-PROBE may be executed first.**
After T-PROBE completes, stop and wait for review before proceeding to any
other task.

---

## T-PROBE: Empirically document cobc edge-case behaviour

- [x] Write `tests/probe/test_cobc_probe.py` — a standalone pytest module
      (no Hypothesis) that compiles and runs small, targeted COBOL programs
      with `cobc -free` and records observed output.
- [~] Cover the following questions, one test function per question:
      1. **Numeric ACCEPT width** — PIC 9(3) ACCEPTs "12345": truncate to
         123 (left), 345 (right), or error?
      2. **Numeric DISPLAY format** — DISPLAY of PIC 9(5)V99 field value 42.7:
         prints `0004270`, `00042.70`, `   42.70`, or other?
         (Implied decimal point is invisible in COBOL display.)
      3. **MOVE numeric to smaller field** — MOVE 1234 TO PIC 9(3): store 234
         (high-order truncation, keep low digits) or 123 (low-order
         truncation, keep high digits)?
      4. **MOVE with implied decimal alignment** — MOVE PIC 9(3)V9(2) value
         123.45 TO PIC 9(2)V9(3): what does cobc store?
      5. **COMPUTE ROUNDED — rounding ties** — use true half-way values to
         distinguish ROUND_HALF_UP / away-from-zero from ROUND_HALF_EVEN:
         - COMPUTE PIC 9(3)V99 ROUNDED = 2.345: stores 2.34 or 2.35?
         - COMPUTE PIC 9(3)V99 ROUNDED = 2.355: stores 2.35 or 2.36?
         - COMPUTE PIC S9(3)V99 ROUNDED = -2.345: stores -2.34 or -2.35?
           (away-from-zero rounds to -2.35; half-even rounds to -2.34)
         - COMPUTE PIC S9(3)V99 ROUNDED = -2.355: stores -2.35 or -2.36?
         All four cases must be run; the ruling must be consistent across
         them.
      6. **DIVIDE zero divisor** — DIVIDE 1 BY 0 GIVING X: cobc aborts, stores
         0, or undefined?
      7. **DISPLAY alphanumeric padding** — PIC X(10) field holding "HI" via
         MOVE: DISPLAY prints "HI        " (right-padded) or "HI"?
      8. **Signed field negative DISPLAY** — PIC S9(3)V99 holding -12.34:
         prints `-01234`, `-12.34`, `1234-`, or other?
      9. **PERFORM UNTIL loop-entry** — PERFORM UNTIL X > 0 with X=1: body
         executes zero times (pre-test / WHILE) or once (post-test / REPEAT)?
      10. **ACCEPT alphanumeric truncation** — PIC X(3) ACCEPTs "HELLO":
          stores "HEL" (left) or "LLO" (right)?
      11. **Numeric ACCEPT with unusual input formats** — test both PIC 9(3)V99
          and PIC S9(3)V99 with each of these inputs fed via stdin:
          - "12.5"  — does cobc parse the decimal point or treat the whole
            string as an integer-like sequence?
          - "-5"    — does the unsigned field reject it, wrap it, or store 5?
            Does the signed field accept it cleanly?
          - "abc"   — non-numeric: does cobc abort, store 0, or store garbage?
          - ""      (empty line) — does cobc abort, store 0, or leave the
            field unchanged?
          Record observed stdout/stderr and exit code for every combination.
      12. **COMPUTE overflow without ON SIZE ERROR** — COMPUTE PIC 9(3) = 999
          + 1: does cobc store 000 (wrap/truncate high order) or leave the
          field at its previous value?
      13. **MOVE negative to unsigned field** — MOVE -5 TO PIC 9(3): does cobc
          store 005 (absolute value), 995 (ten's-complement wrap), or abort?
      14. **ACCEPT at end of stdin** — program issues more ACCEPTs than there
          are lines of input: does cobc block, store a blank/zero, or abort
          with a non-zero exit code?
- [~] Write `tests/probe/probe_findings.md` after running the probes.
      Format: a table with columns
      `Question | Input | Candidates | Observed cobc output | Ruling for runtime`.
- [~] The probe suite must pass with `pytest tests/probe/ -v` on any machine
      where `cobc` is installed.

**Stop here and wait for review before starting any other task.**

---

## T-ERRORS: Error types

- [x] Implement `reanimator/errors.py` with these classes, all extending
      `ReanimatorError(Exception)`:
      - `LexError(message, line, col)`
      - `ParseError(message, line, col)`
      - `UnsupportedFeatureError(feature: str, line: int)`
      - `SemanticError(message, line)`
      - `CobolDivisionByZero()`
      - `EquivalenceError` — base for engine failures
      - `CompileFailure(stderr: str)`
      - `ParseFailure(inner: ReanimatorError)`
- [x] Every class must implement `friendly() -> str` returning a non-empty,
      human-readable message containing the relevant detail.
- [x] Write `tests/unit/test_errors.py`: instantiate each class, call
      `friendly()`, assert non-empty and contains the key detail field.

---

## T-LEX: Lexer

- [x] Implement `reanimator/lexer.py` satisfying R-LEX.
      Token types: `KEYWORD IDENTIFIER INT_LITERAL DECIMAL_LITERAL
      STRING_LITERAL LPAREN RPAREN COMMA PERIOD GT LT GE LE EQ NE PLUS
      MINUS STAR SLASH UNKNOWN_TOKEN`.
- [x] The keyword set covers exactly the supported-subset verbs and
      division/section names; any non-keyword identifier is `IDENTIFIER`.
- [x] Write `tests/unit/test_lexer.py`:
      - Happy-path: tokenise a complete WORKING-STORAGE + PROCEDURE snippet.
      - Comment lines (`*>`) produce no tokens.
      - Unknown token (`@`) produces `UNKNOWN_TOKEN`, not an exception.
      - Keywords are case-insensitive: `MOVE`, `move`, `Move` all → `KEYWORD`.

---

## T-PAR: Parser & AST

- [x] Implement `reanimator/parser.py` satisfying R-PAR, with AST dataclasses
      defined in the same file or a co-located `reanimator/ast_nodes.py`.
- [x] Write `tests/unit/test_parser.py`:
      - Parse each of the three sample programs; assert paragraph count and
        statement types.
      - Parse a PERFORM UNTIL; assert loop node type and condition.
      - Parse a PERFORM n TIMES; assert the count operand.
      - Parse a COMPUTE ROUNDED; assert `rounded=True`.
      - Parse a DIVIDE GIVING; assert dividend, divisor, destination.
      - `CALL` statement triggers `UnsupportedFeatureError`.
      - Malformed sentence triggers `ParseError`.

---

## T-SEM: Semantic Analysis

- [x] Implement `reanimator/semantic.py` satisfying R-SEM.
- [x] Write `tests/unit/test_semantic.py`:
      - Run analysis on all three sample programs; assert SymbolTable has the
        correct `PicField` for every named field.
      - PIC decode: cover all five variants from R-SEM-02 individually.
      - Undeclared name → `SemanticError`.
      - Alphanumeric field used as arithmetic operand → `SemanticError`.

---

## T-RT: Runtime Library

- [x] Implement `reanimator/runtime.py` satisfying R-RT.
      Apply all rulings from `tests/probe/probe_findings.md`.
- [x] Write `tests/unit/test_runtime.py`:
      - `CobolField.assign` truncates/pads per PIC width (numeric and
        alphanumeric), matching probe findings #1, #3, #4, #7, #10.
      - ROUNDED uses the probe-confirmed rounding mode (finding #5).
      - Division by zero raises `CobolDivisionByZero` (finding #6).
      - `display_str()` matches cobc format (findings #2, #8).
      - `accept()` truncates/pads exactly as cobc (findings #1, #10).

---

## T-GEN: Code Generator

- [x] Implement `reanimator/codegen.py` satisfying R-GEN.
- [x] Write `tests/unit/test_codegen.py`:
      - Generate Python for all three sample programs; for each assert:
        - Output is valid Python (`compile()` builtin succeeds).
        - Each paragraph name appears as a `def`.
        - Each DATA DIVISION item appears as `CobolField(...)`.
        - `STOP RUN` → `raise SystemExit(0)`.
        - `COMPUTE ROUNDED` → `quantize(...)` call present.
      - `PERFORM UNTIL` → `while` loop.
      - `PERFORM n TIMES` → `for _ in range(` loop.

---

## T-STRAT: Hypothesis Input Strategies

- [x] Implement `reanimator/strategies.py` satisfying R-EQ-06.
      `cobol_inputs(symbol_table, accept_order) -> SearchStrategy[list[str]]`
      generates one string per ACCEPT in program order. Input strings must
      only use formats that probe findings 1, 10, 11, and 14 show cobc
      handles identically to the runtime — specifically:
      - Numeric PIC (unsigned): non-negative integers only, no decimal point,
        no sign prefix; length within the field's digit capacity. (Probe 11
        determines whether decimal-point and sign inputs are safe; until the
        ruling says yes, exclude them.)
      - Numeric PIC (signed): integers with optional leading `-`; length
        within capacity. Only generate negative values if probe 13 confirms
        cobc and the runtime agree on signed ACCEPT behaviour.
      - Alphanumeric PIC: strings up to `max_chars` from printable ASCII minus
        shell-special characters; probe 10 confirms left-truncation so
        generated strings never exceed `max_chars`.
      - Never generate an empty string for any ACCEPT field unless probe 14
        confirms both cobc and the runtime handle EOF/empty input the same way.
- [x] Write `tests/unit/test_strategies.py`:
      - PIC 9(3): all generated strings are numeric and length ≤ 3.
      - PIC X(5): all generated strings have length ≤ 5.
      - PIC S9(3)V99: negative values are generated.
      - Strategy is usable with `@given(cobol_inputs(...))`.

---

## T-EQ: Equivalence Engine

- [x] Implement `reanimator/equivalence.py` satisfying R-EQ.
      - Compile COBOL **once** per `check()` call; reuse the binary.
      - Default `max_examples=300`; test-suite callers pass `max_examples=2000`.
- [x] Write `tests/integration/test_equivalence.py`:
      - Constant-DISPLAY program → `Ok`.
      - Patched codegen (wrong arithmetic) → `Mismatch` with non-empty
        `input_vector`.
      - Unsupported-feature program → `ParseFailure` (cobc never called).
      - Temp directories removed after both Ok and Mismatch runs.

---

## T-INT: Integration tests for sample programs

- [-] Write `tests/integration/test_interest.py`: load `samples/interest.cob`,
      call `check(source, max_examples=2000)`, assert `Ok`.
- [-] Write `tests/integration/test_payroll.py`: same for `samples/payroll.cob`.
- [ ] Write `tests/integration/test_ledger.py`: same for `samples/ledger.cob`.

---

## T-API: FastAPI endpoints

- [~] Implement `reanimator/api.py` with:

      ```
      POST /translate
        body:     { "source": "<cobol>" }
        200:      { "python": "<generated python>" }
        422:      { "error": "<friendly message>" }

      POST /check
        body:     { "source": "<cobol>", "max_examples": 300 }
        200 ok:   { "result": "ok" }
        200 diff: { "result": "mismatch", "inputs": [...],
                    "cobc_stdout": "...", "python_stdout": "..." }
        422:      { "error": "..." }
      ```

      `/check` defaults to `max_examples=300`; callers may set 1–500.
      Both endpoints reject unparseable source before touching `cobc`.

- [~] Write `tests/integration/test_api.py` using FastAPI's `TestClient`:
      - `/translate` happy path returns Python source.
      - `/translate` with unsupported feature returns 422 with friendly error.
      - `/check` on INTEREST returns `{"result": "ok"}`.
      - `/check` on patched source returns mismatch JSON.
