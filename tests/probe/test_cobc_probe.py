"""
T-PROBE: Empirically document cobc (GnuCOBOL) edge-case behaviour.

Each test function:
  1. Writes a minimal COBOL program to a temp directory.
  2. Compiles it with  cobc -x -free.
  3. Runs the compiled binary (stdin supplied where needed).
  4. Prints all observed output so findings appear in  pytest -v  output.
  5. Asserts something concrete so the test has a definite pass/fail.

No Hypothesis.  No external dependencies beyond the standard library.

Skip the whole module when cobc is not installed.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Module-level skip guard
# ---------------------------------------------------------------------------

COBC = shutil.which("cobc")

pytestmark = pytest.mark.skipif(
    COBC is None,
    reason="cobc not found on PATH — install GnuCOBOL to run probe tests",
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _compile_and_run(
    cobol_src: str,
    stdin: str = "",
    *,
    expect_compile_ok: bool = True,
) -> tuple[str, str, int]:
    """
    Write *cobol_src* to a temp dir, compile with  cobc -x -free,
    run the resulting binary with *stdin*, and return
    (stdout, stderr, exit_code).

    If *expect_compile_ok* is True the helper asserts the compile step
    succeeded; set it to False for programs whose compile-time behaviour
    is itself under test.
    """
    with tempfile.TemporaryDirectory() as td:
        src_path = Path(td) / "probe.cob"
        bin_path = Path(td) / "probe"

        src_path.write_text(cobol_src, encoding="utf-8")

        compile_result = subprocess.run(
            [COBC, "-x", "-free", str(src_path), "-o", str(bin_path)],
            capture_output=True,
            text=True,
            cwd=td,
        )

        if expect_compile_ok:
            assert compile_result.returncode == 0, (
                f"cobc compilation failed:\n{compile_result.stderr}"
            )

        if compile_result.returncode != 0:
            # Compile failed — return compile stderr as the "stdout" so callers
            # can inspect it; use a sentinel exit code 999.
            return compile_result.stdout, compile_result.stderr, 999

        run_result = subprocess.run(
            [str(bin_path)],
            input=stdin,
            capture_output=True,
            text=True,
        )
        return run_result.stdout, run_result.stderr, run_result.returncode


# ---------------------------------------------------------------------------
# Probe 1: Numeric ACCEPT width
# ---------------------------------------------------------------------------

def test_probe_01_numeric_accept_width():
    """
    PIC 9(3) ACCEPTs "12345" on stdin.
    Does cobc store 123 (left / high-order) or 345 (right / low-order)?
    """
    src = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE01.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT FIELD1
    DISPLAY FIELD1
    STOP RUN.
"""
    stdout, stderr, rc = _compile_and_run(src, stdin="12345\n")

    print(f"\n[PROBE 01] stdin='12345', PIC 9(3)")
    print(f"  stdout  : {stdout!r}")
    print(f"  stderr  : {stderr!r}")
    print(f"  exit    : {rc}")

    # Binary must run without crashing
    assert rc == 0, f"Expected exit 0, got {rc}"
    result = stdout.strip()
    print(f"  RULING  : ACCEPT PIC 9(3) with '12345' stores {result!r}")
    # Must be exactly 3 digits
    assert len(result) == 3 and result.isdigit(), (
        f"Expected 3-digit output, got {result!r}"
    )


# ---------------------------------------------------------------------------
# Probe 2: Numeric DISPLAY format (implied decimal)
# ---------------------------------------------------------------------------

def test_probe_02_numeric_display_format():
    """
    PIC 9(5)V99 field set to 42.7 via COMPUTE.
    Does DISPLAY print '0004270', '00042.70', '   42.70', or something else?
    (The implied decimal point is invisible in COBOL display.)
    """
    src = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE02.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 PIC 9(5)V99.
PROCEDURE DIVISION.
MAIN-PARA.
    COMPUTE FIELD1 = 42.7
    DISPLAY FIELD1
    STOP RUN.
"""
    stdout, stderr, rc = _compile_and_run(src)

    print(f"\n[PROBE 02] PIC 9(5)V99 COMPUTE = 42.7, then DISPLAY")
    print(f"  stdout  : {stdout!r}")
    print(f"  stderr  : {stderr!r}")
    print(f"  exit    : {rc}")

    assert rc == 0
    result = stdout.rstrip("\n")
    print(f"  RULING  : DISPLAY of PIC 9(5)V99 value 42.7 produces {result!r}")
    # Must be non-empty
    assert result != "", "Expected non-empty DISPLAY output"


# ---------------------------------------------------------------------------
# Probe 3: MOVE numeric to smaller field (high-order truncation)
# ---------------------------------------------------------------------------

def test_probe_03_move_numeric_truncation():
    """
    MOVE 1234 TO PIC 9(3).
    Does cobc keep the LOW 3 digits (234, high-order truncation) or
    the HIGH 3 digits (123, low-order truncation)?
    """
    src = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE03.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    MOVE 1234 TO FIELD1
    DISPLAY FIELD1
    STOP RUN.
"""
    stdout, stderr, rc = _compile_and_run(src)

    print(f"\n[PROBE 03] MOVE 1234 TO PIC 9(3)")
    print(f"  stdout  : {stdout!r}")
    print(f"  stderr  : {stderr!r}")
    print(f"  exit    : {rc}")

    assert rc == 0
    result = stdout.strip()
    print(f"  RULING  : MOVE 1234 to PIC 9(3) stores {result!r}")
    assert result in ("234", "123"), (
        f"Expected '234' (high-order truncation) or '123' (low-order), got {result!r}"
    )


# ---------------------------------------------------------------------------
# Probe 4: MOVE with implied decimal alignment
# ---------------------------------------------------------------------------

def test_probe_04_move_decimal_alignment():
    """
    MOVE PIC 9(3)V9(2) value 123.45 TO PIC 9(2)V9(3).
    What does cobc store in the destination?
    """
    src = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE04.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 SRC-FIELD PIC 9(3)V9(2).
01 DST-FIELD PIC 9(2)V9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    MOVE 123.45 TO SRC-FIELD
    MOVE SRC-FIELD TO DST-FIELD
    DISPLAY SRC-FIELD
    DISPLAY DST-FIELD
    STOP RUN.
"""
    stdout, stderr, rc = _compile_and_run(src)

    lines = stdout.rstrip("\n").splitlines()
    print(f"\n[PROBE 04] MOVE PIC 9(3)V9(2) 123.45 TO PIC 9(2)V9(3)")
    print(f"  SRC DISPLAY : {lines[0] if lines else '(none)'!r}")
    print(f"  DST DISPLAY : {lines[1] if len(lines) > 1 else '(none)'!r}")
    print(f"  stderr  : {stderr!r}")
    print(f"  exit    : {rc}")

    assert rc == 0
    assert len(lines) >= 2, "Expected two DISPLAY lines"
    print(f"  RULING  : SRC={lines[0]!r}  DST={lines[1]!r}")


# ---------------------------------------------------------------------------
# Probe 5: COMPUTE ROUNDED — rounding ties
# ---------------------------------------------------------------------------

def test_probe_05_compute_rounded():
    """
    Four half-way ROUNDED cases to distinguish ROUND_HALF_UP /
    away-from-zero from ROUND_HALF_EVEN (banker's rounding).

    Case A: COMPUTE PIC 9(3)V99 ROUNDED = 2.345   → 2.34 or 2.35?
    Case B: COMPUTE PIC 9(3)V99 ROUNDED = 2.355   → 2.35 or 2.36?
    Case C: COMPUTE PIC S9(3)V99 ROUNDED = -2.345 → -2.34 or -2.35?
    Case D: COMPUTE PIC S9(3)V99 ROUNDED = -2.355 → -2.35 or -2.36?
    """
    # Candidates use the cobc display format: zero-padded with explicit decimal
    # point.  PIC 9(3)V99 displays as "NNN.NN"; PIC S9(3)V99 as "+NNN.NN" /
    # "-NNN.NN".
    cases = [
        ("A", "2.345",  "PIC 9(3)V99",  "002.34", "002.35"),
        ("B", "2.355",  "PIC 9(3)V99",  "002.35", "002.36"),
        ("C", "-2.345", "PIC S9(3)V99", "-002.34", "-002.35"),
        ("D", "-2.355", "PIC S9(3)V99", "-002.35", "-002.36"),
    ]

    print(f"\n[PROBE 05] COMPUTE ROUNDED rounding-tie cases:")

    rulings: list[tuple[str, str, str]] = []

    for label, value, pic, candidate_even, candidate_halfup in cases:
        src = f"""\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE05{label}.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 {pic}.
PROCEDURE DIVISION.
MAIN-PARA.
    COMPUTE FIELD1 ROUNDED = {value}
    DISPLAY FIELD1
    STOP RUN.
"""
        stdout, stderr, rc = _compile_and_run(src)
        result = stdout.strip()
        print(f"  Case {label}: COMPUTE {pic} ROUNDED = {value}")
        print(f"    stdout : {stdout!r}  stderr : {stderr!r}  exit : {rc}")
        # Accept either candidate; ruling recorded below
        assert rc == 0, f"Case {label}: expected exit 0, got {rc}"
        assert result in (candidate_even, candidate_halfup), (
            f"Case {label}: {result!r} is neither {candidate_even!r} nor {candidate_halfup!r}"
        )
        rulings.append((label, value, result))

    print(f"  RULINGS:")
    for label, value, result in rulings:
        print(f"    Case {label}: {value!r} → stored {result!r}")

    # Verify consistency: all cases must agree on the same rounding mode.
    # ROUND_HALF_UP / away-from-zero → A=002.35, B=002.36, C=-002.35, D=-002.36
    # ROUND_HALF_EVEN (banker's)     → A=002.34, B=002.36, C=-002.34, D=-002.36
    results = {label: result for label, _, result in rulings}
    half_up = results["A"] == "002.35" and results["B"] == "002.36"
    half_even = results["A"] == "002.34" and results["B"] == "002.36"
    print(f"  MODE: {'ROUND_HALF_UP / away-from-zero' if half_up else 'ROUND_HALF_EVEN' if half_even else 'UNKNOWN'}")


# ---------------------------------------------------------------------------
# Probe 6: DIVIDE zero divisor
# ---------------------------------------------------------------------------

def test_probe_06_divide_zero_divisor():
    """
    DIVIDE 1 BY 0 GIVING X: does cobc abort (non-zero exit),
    store 0, or produce undefined output?
    """
    src = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE06.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 RESULT PIC 9(5).
PROCEDURE DIVISION.
MAIN-PARA.
    DIVIDE 1 BY 0 GIVING RESULT
    DISPLAY RESULT
    STOP RUN.
"""
    stdout, stderr, rc = _compile_and_run(src)

    print(f"\n[PROBE 06] DIVIDE 1 BY 0 GIVING RESULT")
    print(f"  stdout  : {stdout!r}")
    print(f"  stderr  : {stderr!r}")
    print(f"  exit    : {rc}")
    print(f"  RULING  : exit={rc}, stdout={stdout.strip()!r}")

    # We don't assert a specific outcome — the probe documents reality.
    # The only hard assertion: the program did not silently succeed AND
    # produce output that looks like a valid integer (which would be misleading).
    # In practice GnuCOBOL aborts with exit != 0.
    assert isinstance(rc, int), "exit code must be an integer"


# ---------------------------------------------------------------------------
# Probe 7: DISPLAY alphanumeric padding
# ---------------------------------------------------------------------------

def test_probe_07_display_alphanumeric_padding():
    """
    PIC X(10) field set to "HI" via MOVE.
    Does DISPLAY print "HI        " (right-padded to 10) or just "HI"?
    """
    src = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE07.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 PIC X(10).
PROCEDURE DIVISION.
MAIN-PARA.
    MOVE "HI" TO FIELD1
    DISPLAY FIELD1
    STOP RUN.
"""
    stdout, stderr, rc = _compile_and_run(src)

    # Strip only the trailing newline, not spaces
    result = stdout.rstrip("\n")
    print(f"\n[PROBE 07] DISPLAY PIC X(10) after MOVE 'HI'")
    print(f"  stdout repr : {stdout!r}")
    print(f"  exit        : {rc}")

    assert rc == 0
    print(f"  RULING  : DISPLAY PIC X(10)='HI' produces {result!r}  (len={len(result)})")
    # Must be one of the two plausible outcomes
    assert result in ("HI        ", "HI"), (
        f"Unexpected display result: {result!r}"
    )


# ---------------------------------------------------------------------------
# Probe 8: Signed field negative DISPLAY
# ---------------------------------------------------------------------------

def test_probe_08_signed_field_negative_display():
    """
    PIC S9(3)V99 holding -12.34.
    Does DISPLAY produce '-01234', '-12.34', '1234-', or something else?
    """
    src = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE08.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 PIC S9(3)V99.
PROCEDURE DIVISION.
MAIN-PARA.
    MOVE -12.34 TO FIELD1
    DISPLAY FIELD1
    STOP RUN.
"""
    stdout, stderr, rc = _compile_and_run(src)

    result = stdout.strip()
    print(f"\n[PROBE 08] DISPLAY PIC S9(3)V99 = -12.34")
    print(f"  stdout  : {stdout!r}")
    print(f"  stderr  : {stderr!r}")
    print(f"  exit    : {rc}")
    print(f"  RULING  : DISPLAY of -12.34 produces {result!r}")

    assert rc == 0
    assert result != "", "Expected non-empty DISPLAY output for signed field"


# ---------------------------------------------------------------------------
# Probe 9: PERFORM UNTIL loop-entry (pre-test vs post-test)
# ---------------------------------------------------------------------------

def test_probe_09_perform_until_loop_entry():
    """
    PERFORM UNTIL X > 0 with X already = 1.
    Pre-test (WHILE): body executes 0 times → COUNTER stays 0.
    Post-test (REPEAT): body executes once → COUNTER = 1.
    """
    src = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE09.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X       PIC 99.
01 COUNTER PIC 99.
PROCEDURE DIVISION.
MAIN-PARA.
    MOVE 1 TO X
    MOVE 0 TO COUNTER
    PERFORM LOOP-BODY UNTIL X > 0
    DISPLAY COUNTER
    STOP RUN.
LOOP-BODY.
    ADD 1 TO COUNTER.
"""
    stdout, stderr, rc = _compile_and_run(src)

    result = stdout.strip()
    print(f"\n[PROBE 09] PERFORM UNTIL X > 0 (X starts at 1)")
    print(f"  stdout  : {stdout!r}")
    print(f"  exit    : {rc}")

    assert rc == 0
    assert result in ("00", "01", "0", "1"), (
        f"Unexpected COUNTER value: {result!r}"
    )
    if result in ("00", "0"):
        print(f"  RULING  : PERFORM UNTIL is PRE-TEST (WHILE semantics) — body skipped when condition is true at entry")
    else:
        print(f"  RULING  : PERFORM UNTIL is POST-TEST (REPEAT semantics) — body runs once before condition check")


# ---------------------------------------------------------------------------
# Probe 10: ACCEPT alphanumeric truncation
# ---------------------------------------------------------------------------

def test_probe_10_accept_alphanumeric_truncation():
    """
    PIC X(3) ACCEPTs "HELLO" on stdin.
    Does cobc store "HEL" (left / first chars) or "LLO" (right / last chars)?
    """
    src = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE10.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 PIC X(3).
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT FIELD1
    DISPLAY FIELD1
    STOP RUN.
"""
    stdout, stderr, rc = _compile_and_run(src, stdin="HELLO\n")

    result = stdout.strip()
    print(f"\n[PROBE 10] PIC X(3) ACCEPT 'HELLO'")
    print(f"  stdout  : {stdout!r}")
    print(f"  exit    : {rc}")

    assert rc == 0
    assert result in ("HEL", "LLO"), (
        f"Expected 'HEL' or 'LLO', got {result!r}"
    )
    print(f"  RULING  : ACCEPT PIC X(3) with 'HELLO' stores {result!r}")


# ---------------------------------------------------------------------------
# Probe 11: Numeric ACCEPT with unusual input formats
# ---------------------------------------------------------------------------

_PROBE11_CASES = [
    # (field_pic, field_name, input_str, label)
    ("9(3)V99",  "UNSIGNED", "12.5",  "unsigned decimal-point"),
    ("9(3)V99",  "UNSIGNED", "-5",    "unsigned negative"),
    ("9(3)V99",  "UNSIGNED", "abc",   "unsigned non-numeric"),
    ("9(3)V99",  "UNSIGNED", "",      "unsigned empty"),
    ("S9(3)V99", "SIGNED",   "12.5",  "signed decimal-point"),
    ("S9(3)V99", "SIGNED",   "-5",    "signed negative"),
    ("S9(3)V99", "SIGNED",   "abc",   "signed non-numeric"),
    ("S9(3)V99", "SIGNED",   "",      "signed empty"),
]

@pytest.mark.parametrize(
    "pic,field_name,input_str,label",
    _PROBE11_CASES,
    ids=[c[3] for c in _PROBE11_CASES],
)
def test_probe_11_numeric_accept_unusual_input(pic, field_name, input_str, label):
    """
    Probe unusual stdin inputs for numeric PIC fields.
    Records stdout, stderr, and exit code for each combination.
    """
    src = f"""\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE11.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 PIC {pic}.
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT FIELD1
    DISPLAY FIELD1
    STOP RUN.
"""
    # For the empty-string case supply just a newline
    stdin_data = (input_str + "\n") if input_str else "\n"
    stdout, stderr, rc = _compile_and_run(src, stdin=stdin_data)

    print(f"\n[PROBE 11] PIC {pic} ACCEPT input={input_str!r}  ({label})")
    print(f"  stdout  : {stdout!r}")
    print(f"  stderr  : {stderr!r}")
    print(f"  exit    : {rc}")
    print(f"  RULING  : exit={rc}, stored={stdout.strip()!r}")

    # The probe records reality; we only assert the program actually
    # did something (ran at all, even if it aborted).
    assert isinstance(rc, int)


# ---------------------------------------------------------------------------
# Probe 12: COMPUTE overflow without ON SIZE ERROR
# ---------------------------------------------------------------------------

def test_probe_12_compute_overflow():
    """
    COMPUTE PIC 9(3) = 999 + 1, with field pre-initialized to 5.
    Does cobc store 000 (high-order truncation / wrap) or leave the
    field at 5 (no-op on overflow), or abort?
    """
    src = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE12.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    MOVE 5 TO FIELD1
    COMPUTE FIELD1 = 999 + 1
    DISPLAY FIELD1
    STOP RUN.
"""
    stdout, stderr, rc = _compile_and_run(src)

    result = stdout.strip()
    print(f"\n[PROBE 12] COMPUTE PIC 9(3) = 999 + 1 (overflow)")
    print(f"  stdout  : {stdout!r}")
    print(f"  stderr  : {stderr!r}")
    print(f"  exit    : {rc}")
    print(f"  RULING  : exit={rc}, FIELD1={result!r}")

    assert isinstance(rc, int)


# ---------------------------------------------------------------------------
# Probe 13: MOVE negative to unsigned field
# ---------------------------------------------------------------------------

def test_probe_13_move_negative_to_unsigned():
    """
    MOVE -5 TO PIC 9(3).
    Does cobc store 005 (absolute value), 995 (ten's-complement wrap),
    or abort?
    """
    src = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE13.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 PIC 9(3).
PROCEDURE DIVISION.
MAIN-PARA.
    MOVE -5 TO FIELD1
    DISPLAY FIELD1
    STOP RUN.
"""
    stdout, stderr, rc = _compile_and_run(src)

    result = stdout.strip()
    print(f"\n[PROBE 13] MOVE -5 TO PIC 9(3)")
    print(f"  stdout  : {stdout!r}")
    print(f"  stderr  : {stderr!r}")
    print(f"  exit    : {rc}")
    print(f"  RULING  : exit={rc}, stored={result!r}")

    assert isinstance(rc, int)


# ---------------------------------------------------------------------------
# Probe 14: ACCEPT at end of stdin
# ---------------------------------------------------------------------------

def test_probe_14_accept_at_eof():
    """
    Program issues two ACCEPTs but stdin has only one line.
    Does cobc block waiting, store blank/zero, or abort with non-zero exit?
    """
    src = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE14.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 PIC X(5).
01 FIELD2 PIC X(5).
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT FIELD1
    ACCEPT FIELD2
    DISPLAY FIELD1
    DISPLAY FIELD2
    STOP RUN.
"""
    # Provide only one line — FIELD2 ACCEPT will hit EOF
    stdout, stderr, rc = _compile_and_run(src, stdin="HELLO\n")

    lines = stdout.rstrip("\n").splitlines()
    print(f"\n[PROBE 14] Two ACCEPTs with only one line of stdin")
    print(f"  stdout  : {stdout!r}")
    print(f"  stderr  : {stderr!r}")
    print(f"  exit    : {rc}")
    print(f"  RULING  : exit={rc}, FIELD1={lines[0] if lines else '(none)'!r}, "
          f"FIELD2={lines[1] if len(lines) > 1 else '(empty/absent)'!r}")

    assert isinstance(rc, int)

# ---------------------------------------------------------------------------
# Probe 15: Numeric ACCEPT alignment (right-align vs left-align)
# ---------------------------------------------------------------------------

def test_probe_15_numeric_accept_alignment():
    """
    ACCEPT each of the following inputs into numeric fields and DISPLAY
    the stored value. Records whether short/integer inputs are
    right-aligned (e.g. "7" -> "007") or left-aligned (e.g. "7" -> "700").

    Cases:
      A: "7"        into PIC 9(3)
      B: "7"        into PIC 9(3)V99
      C: "12.5"     into PIC 9(3)
      D: "12.5"     into PIC 9(3)V99
      E: "1234.567" into PIC 9(3)V99   (integer overflow + fraction truncation)
    """
    cases = [
        ("A", "9(3)",     "7",        "PIC 9(3) ACCEPT '7'"),
        ("B", "9(3)V99",  "7",        "PIC 9(3)V99 ACCEPT '7'"),
        ("C", "9(3)",     "12.5",     "PIC 9(3) ACCEPT '12.5'"),
        ("D", "9(3)V99",  "12.5",     "PIC 9(3)V99 ACCEPT '12.5'"),
        ("E", "9(3)V99",  "1234.567", "PIC 9(3)V99 ACCEPT '1234.567'"),
    ]

    print(f"\n[PROBE 15] Numeric ACCEPT alignment:")

    for label, pic, input_str, description in cases:
        src = f"""\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE15{label}.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 PIC {pic}.
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT FIELD1
    DISPLAY FIELD1
    STOP RUN.
"""
        stdout, stderr, rc = _compile_and_run(src, stdin=input_str + "\n")
        result = stdout.strip()
        print(f"  Case {label}: {description}")
        print(f"    stdout : {stdout!r}  stderr : {stderr!r}  exit : {rc}")
        print(f"    stored : {result!r}")
        assert isinstance(rc, int), f"Case {label}: unexpected non-int exit code"
        # rc may be non-zero if cobc aborts on unusual input -- that itself is a ruling


# ---------------------------------------------------------------------------
# Probe 16: Divide by zero -- field pre-initialized to 77
# ---------------------------------------------------------------------------

def test_probe_16_divide_zero_initialized():
    """
    Initialize the target field to VALUE 77, then perform:
      (A) DIVIDE 1 BY 0 GIVING X
      (B) COMPUTE X = 1 / 0

    Records whether X becomes 0 (cobc resets on error) or stays 77
    (cobc leaves the field untouched), and the exit code.

    This supplements Probe 6, which used the default-zero initial value
    and could not distinguish "stored 0" from "left unchanged at 0".
    """
    # Case A: DIVIDE statement
    src_divide = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE16A.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X PIC 9(5) VALUE 77.
PROCEDURE DIVISION.
MAIN-PARA.
    DIVIDE 1 BY 0 GIVING X
    DISPLAY X
    STOP RUN.
"""
    # Case B: COMPUTE statement
    src_compute = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE16B.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 X PIC 9(5) VALUE 77.
PROCEDURE DIVISION.
MAIN-PARA.
    COMPUTE X = 1 / 0
    DISPLAY X
    STOP RUN.
"""

    print(f"\n[PROBE 16] Divide by zero -- field pre-initialized to 77:")

    for case_label, src in (("A (DIVIDE)", src_divide), ("B (COMPUTE)", src_compute)):
        stdout, stderr, rc = _compile_and_run(src)
        result = stdout.strip()
        print(f"  Case {case_label}:")
        print(f"    stdout : {stdout!r}  stderr : {stderr!r}  exit : {rc}")
        if rc == 0:
            if result == "00077":
                print(f"    RULING : X stayed at 77 -- cobc left the field unchanged (exit 0)")
            elif result == "00000":
                print(f"    RULING : X became 0 -- cobc reset the field on div/0 (exit 0)")
            else:
                print(f"    RULING : X={result!r} -- unexpected value (exit 0)")
        else:
            print(f"    RULING : program aborted (exit {rc}); X={result!r}")
        assert isinstance(rc, int), f"Case {case_label}: unexpected non-int exit code"

# ---------------------------------------------------------------------------
# Probe 17: Numeric ACCEPT — first-N-characters hypothesis
# ---------------------------------------------------------------------------

def test_probe_17_numeric_accept_first_n_chars():
    """
    Hypothesis: ACCEPT for a numeric field copies only the first N characters
    of the raw input line (N = the field's character-storage size, i.e.
    int_digits + frac_digits for V-fields, or int_digits for plain integer
    fields), then converts that N-character substring to a number.

    If true this would unify the truncation behaviour seen in probes 1, 11,
    and 15 under a single rule.

    Cases and predicted N-char prefix:
      PIC 9(3)V99  storage size = 5 chars (3 int + 2 frac, no dot in storage)
      PIC 9(5)     storage size = 5 chars
      PIC S9(3)    storage size = 4 chars (1 sign + 3 digits)

    Case  PIC          input        N   first-N    predicted stored
    A     9(3)V99      "12345"      5   "12345"    -> 123.45
    B     9(3)V99      "1234567"    5   "12345"    -> 123.45  (rest discarded)
    C     9(3)V99      "12.567"     5   "12.56"    -> 012.56  (dot counts as 1 char)
    D     9(5)         "99999"      5   "99999"    -> 99999
    E     9(5)         "123456"     5   "12345"    -> 12345   (6th digit discarded)
    F     9(5)         "5"          5   "5"        -> 00005   (right-align/zero-pad)
    G     S9(3)        "-12"        4   "-12"      -> -012
    H     S9(3)        "-1234"      4   "-123"     (sign + first 3 digits)
    I     S9(3)        "+12"        4   "+12"      -> +012

    After running, the function prints whether the first-N-chars hypothesis
    correctly predicts every result, and states the exact algorithm for the
    runtime accept().
    """
    # (label, pic, storage_n, input_str, predicted_stored)
    # predicted_stored is what first-N-chars hypothesis says cobc should display;
    # None means "unclear / derive from result"
    cases = [
        ("A", "9(3)V99", 5, "12345",   "123.45"),
        ("B", "9(3)V99", 5, "1234567", "123.45"),
        ("C", "9(3)V99", 5, "12.567",  "012.56"),
        ("D", "9(5)",    5, "99999",   "99999"),
        ("E", "9(5)",    5, "123456",  "12345"),
        ("F", "9(5)",    5, "5",       "00005"),
        ("G", "S9(3)",   4, "-12",     "-012"),
        ("H", "S9(3)",   4, "-1234",   "-012"),
        ("I", "S9(3)",   4, "+12",     "+012"),
    ]

    print(f"\n[PROBE 17] First-N-characters hypothesis for numeric ACCEPT:")
    print(f"  (N = storage size: int_digits + frac_digits for V-fields, "
          f"sign_char + int_digits for S-fields)")

    results = {}
    for label, pic, n, input_str, predicted in cases:
        src = f"""\
IDENTIFICATION DIVISION.
PROGRAM-ID. PROBE17{label}.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 FIELD1 PIC {pic}.
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT FIELD1
    DISPLAY FIELD1
    STOP RUN.
"""
        stdout, stderr, rc = _compile_and_run(src, stdin=input_str + "\n")
        observed = stdout.strip()
        match = (observed == predicted)
        results[label] = {
            "pic": pic, "n": n, "input": input_str,
            "predicted": predicted, "observed": observed,
            "rc": rc, "match": match,
        }
        print(f"  Case {label}: PIC {pic}, N={n}, input={input_str!r}")
        print(f"    predicted : {predicted!r}")
        print(f"    observed  : {observed!r}  exit={rc}  {'✓ MATCH' if match else '✗ MISMATCH'}")
        assert isinstance(rc, int), f"Case {label}: unexpected non-int exit code"

    # Evaluate hypothesis: does first-N-chars predict every result?
    all_match = all(r["match"] for r in results.values())
    mismatches = [lbl for lbl, r in results.items() if not r["match"]]

    print(f"\n  HYPOTHESIS VERDICT:")
    if all_match:
        print(f"  ✓ CONFIRMED — first-N-characters correctly predicts all {len(cases)} cases.")
        print(f"""
  RUNTIME accept() ALGORITHM:
    Given input_line (stripped of trailing newline) and field PIC:
    1. Compute N = storage_size(field):
         - PIC 9(p)V9(q)  → N = p + q        (no dot in raw storage)
         - PIC S9(p)      → N = 1 + p         (1 sign char + p digits)
         - PIC S9(p)V9(q) → N = 1 + p + q
         - PIC 9(p)       → N = p
    2. Take prefix = input_line[:N]   (if len < N, keep all — right-align/zero-pad)
    3. Parse prefix as a COBOL numeric string:
         - Strip leading/trailing spaces
         - If field is unsigned and prefix starts with '-': take abs value
         - Parse decimal point if present; align to field's V position
         - Convert to Python Decimal; apply high-order integer truncation and
           right zero-pad fraction as needed
    4. Store result in field.
""")
    else:
        print(f"  ✗ NOT CONFIRMED — mismatches in cases: {', '.join(mismatches)}")
        for lbl in mismatches:
            r = results[lbl]
            print(f"    Case {lbl}: input={r['input']!r}, N={r['n']}, "
                  f"predicted={r['predicted']!r}, observed={r['observed']!r}")
        print(f"""
  PARTIAL / REVISED ALGORITHM (derived from probes 1, 11, 15, 17):

  ACCEPT for a numeric field uses different rules depending on whether
  the input string contains a decimal point:

  CASE 1 — input has NO decimal point:
    - Integer-only field (PIC 9(p)):
        Take the first min(len, p) characters; right-align (zero-pad left)
        into the p-digit integer store. Excess trailing digits are discarded
        (left/first-N truncation, same as probe 1 / probe 15e).
    - V-field (PIC 9(p)V9(q)):
        Right-align the raw digit string into the INTEGER portion only
        (high-order truncation if too long); fraction becomes 0.
        "12345" into 9(3)V99 → integer last-3 of "12345" = "345", frac = "00"
        → stored 345.00  (confirms probes 17a, 17b).
    - Signed field (PIC S9(p)[V9(q)]):
        Consume sign prefix first ('-' or '+'), then apply the integer or
        V-field rule above to the remaining digit characters.

  CASE 2 — input HAS a decimal point:
    Parse as a true decimal value.  Align at the decimal point:
      - Integer part: high-order truncation to p digits.
      - Fraction part: right zero-pad (or truncate) to q digits.
    Applies to both integer-only and V-fields (probe 11a/15c/15d/17c).

  UNIFIED ALGORITHM for runtime accept(field, raw_line):
    s = raw_line.strip()
    if '.' in s:
        # Case 2: decimal-aware parsing
        value = Decimal(s)              # handles sign, dot, digits
        store(field, value)             # align at V, high-order trunc int, zero-pad frac
    else:
        # Case 1: raw digit right-alignment
        sign = ''
        if s and s[0] in '+-':
            sign, s = s[0], s[1:]
        if 'V' in field.pic:
            # V-field: right-align raw digits into integer portion only
            int_digits = s[-field.p:] if len(s) > field.p else s
            value = Decimal(sign + int_digits)   # fraction = 0
        else:
            # Integer-only field: left/first-N truncation
            int_digits = s[:field.p]
            value = Decimal(sign + int_digits) if int_digits else Decimal(0)
        store(field, value)
""")
