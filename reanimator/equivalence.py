"""Reanimator Equivalence Engine (R-EQ).

Public API
----------
check(source: str, *, max_examples: int = 300) -> CheckResult

CheckResult is either Ok() or Mismatch(input_vector, cobc_stdout, python_stdout).
ParseFailure and CompileFailure are raised as exceptions (not returned).
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Union

from hypothesis import HealthCheck, given, settings

from reanimator.ast_nodes import (
    Accept,
    Compare,
    Condition,
    IfStmt,
    Operand,
    Paragraph,
    PerformParagraph,
    PerformTimes,
    PerformUntil,
    Statement,
    VarRef,
)
from reanimator.codegen import generate
from reanimator.errors import (
    CompileFailure,
    LexError,
    ParseError,
    ParseFailure,
    SemanticError,
    UnsupportedFeatureError,
)
from reanimator.lexer import tokenize
from reanimator.parser import parse
from reanimator.semantic import SymbolTable, analyse
from reanimator.strategies import cobol_inputs

# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Ok:
    """All Hypothesis examples matched between cobc and generated Python."""

    pass


@dataclass(frozen=True)
class Mismatch:
    """A differing example was found and shrunk by Hypothesis."""

    input_vector: list[str]
    cobc_stdout: str
    python_stdout: str


CheckResult = Union[Ok, Mismatch]

# Project root: the directory containing reanimator/ package.
_PROJECT_ROOT: Path = Path(__file__).parent.parent

# Maximum number of loop iterations to statically expand.
_MAX_LOOP_ITERS: int = 3


# ---------------------------------------------------------------------------
# accept_order collector
# ---------------------------------------------------------------------------



def _extract_condition_vars(condition: "Condition", result: set[str]) -> None:
    """Add all VarRef names referenced in *condition* to *result*."""
    from reanimator.ast_nodes import (  # local import avoids circular issues
        AndCondition, NotCondition, OrCondition
    )
    if isinstance(condition, Compare):
        if isinstance(condition.left, VarRef):
            result.add(condition.left.name.upper())
        if isinstance(condition.right, VarRef):
            result.add(condition.right.name.upper())
    elif isinstance(condition, NotCondition):
        _extract_condition_vars(condition.inner, result)
    elif isinstance(condition, (AndCondition, OrCondition)):
        _extract_condition_vars(condition.left, result)
        _extract_condition_vars(condition.right, result)


def _collect_accepts_in_stmts(
    stmts: tuple[Statement, ...],
    para_map: dict[str, Paragraph],
    result: list[str],
    loop_vars: set[str],
) -> None:
    """Recursively collect Accept targets from statements in procedure order.

    For PERFORM n TIMES loops the body is expanded _MAX_LOOP_ITERS times.
    For PERFORM UNTIL loops (index-based) the body is also expanded _MAX_LOOP_ITERS times.
    For PERFORM <paragraph> (non-looping), we recurse into that paragraph.

    *loop_vars* collects field names that drive PERFORM TIMES loops; callers
    use this to restrict the Hypothesis strategy for those fields to 1.._MAX_LOOP_ITERS.
    """
    for stmt in stmts:
        if isinstance(stmt, Accept):
            result.append(stmt.target.upper())

        elif isinstance(stmt, IfStmt):
            # Walk both branches (we need inputs for both paths)
            _collect_accepts_in_stmts(stmt.then_stmts, para_map, result, loop_vars)
            _collect_accepts_in_stmts(stmt.else_stmts, para_map, result, loop_vars)

        elif isinstance(stmt, PerformParagraph):
            # Recurse into the referenced paragraph if it exists.
            target_para = para_map.get(stmt.name.upper())
            if target_para is not None:
                _collect_accepts_in_stmts(
                    target_para.sentences, para_map, result, loop_vars
                )

        elif isinstance(stmt, PerformTimes):
            # Record the loop-driving variable so its strategy can be restricted.
            if isinstance(stmt.count, VarRef):
                loop_vars.add(stmt.count.name.upper())
            # The body is [PerformParagraph(name)] per the parser's output.
            # Expand _MAX_LOOP_ITERS times so we always have enough stdin values.
            body_accepts: list[str] = []
            body_loop_vars: set[str] = set()
            _collect_accepts_in_stmts(stmt.body, para_map, body_accepts, body_loop_vars)
            loop_vars.update(body_loop_vars)
            for _ in range(_MAX_LOOP_ITERS):
                result.extend(body_accepts)

        elif isinstance(stmt, PerformUntil):
            # Extract all VarRefs from the UNTIL condition.
            # These are candidates for the loop-limit variable (e.g. TXN-COUNT).
            # Capping them to 1.._MAX_LOOP_ITERS prevents stdin exhaustion.
            _extract_condition_vars(stmt.condition, loop_vars)
            # Expand the body _MAX_LOOP_ITERS times.
            body_accepts2: list[str] = []
            body_loop_vars2: set[str] = set()
            _collect_accepts_in_stmts(stmt.body, para_map, body_accepts2, body_loop_vars2)
            loop_vars.update(body_loop_vars2)
            for _ in range(_MAX_LOOP_ITERS):
                result.extend(body_accepts2)


def _collect_accept_order(
    paragraphs: tuple[Paragraph, ...],
) -> tuple[list[str], set[str]]:
    """Walk all paragraphs in order and return (accept_order, loop_vars).

    accept_order: field names in the order ACCEPT statements are encountered.
    loop_vars:    field names that control PERFORM TIMES / PERFORM UNTIL loops;
                  their strategies should be restricted to 1.._MAX_LOOP_ITERS.
    """
    para_map: dict[str, Paragraph] = {p.name.upper(): p for p in paragraphs}
    result: list[str] = []
    loop_vars: set[str] = set()

    for para in paragraphs:
        _collect_accepts_in_stmts(para.sentences, para_map, result, loop_vars)

    return result, loop_vars


# ---------------------------------------------------------------------------
# Strategy builder that restricts loop-count fields
# ---------------------------------------------------------------------------


def _build_strategy(
    symbols: SymbolTable,
    accept_order: list[str],
    loop_vars: set[str],
) -> object:
    """Build a Hypothesis strategy, overriding loop-count fields with 1.._MAX_LOOP_ITERS."""
    from hypothesis import strategies as st
    from reanimator.strategies import _strategy_for_field  # type: ignore[attr-defined]

    if not accept_order:
        return st.just([])

    per_field = []
    for name in accept_order:
        upper = name.upper()
        if upper in loop_vars and upper in symbols:
            # Restrict to 1.._MAX_LOOP_ITERS (as string, like a normal ACCEPT)
            strat = st.integers(min_value=1, max_value=_MAX_LOOP_ITERS).map(str)
        else:
            field = symbols.get(upper)
            if field is None:
                # Fallback: single-character safe string
                strat = st.just("1")
            else:
                strat = _strategy_for_field(field)
        per_field.append(strat)

    return st.tuples(*per_field).map(list)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def check(source: str, *, max_examples: int = 300) -> CheckResult:
    """Check whether the COBOL *source* translates to equivalent Python.

    Steps:
    1. Lex → parse → analyse → codegen (gate: return ParseFailure on error).
    2. Write source.cob to a temp dir; compile with cobc (raise CompileFailure on error).
    3. Run Hypothesis: for each drawn input vector, compare cobc binary stdout
       with generated Python stdout.
    4. Return Ok() on success, Mismatch(...) on the first (shrunk) divergence.
    5. Clean up temp dir in a finally block.

    Raises:
        ParseFailure:   The source could not be lexed, parsed, or analysed.
        CompileFailure: cobc rejected the source.
    """
    # -----------------------------------------------------------------
    # Gate: parse + analyse + generate
    # -----------------------------------------------------------------
    try:
        tokens = tokenize(source)
        ast = parse(tokens)
        symbols = analyse(ast)
    except (LexError, ParseError, UnsupportedFeatureError, SemanticError) as exc:
        raise ParseFailure(inner=exc)

    python_src = generate(ast, symbols)

    # -----------------------------------------------------------------
    # Collect accept order and determine loop-driving variables
    # -----------------------------------------------------------------
    accept_order, loop_vars = _collect_accept_order(ast.proc.paragraphs)
    input_strategy = _build_strategy(symbols, accept_order, loop_vars)

    # -----------------------------------------------------------------
    # Compile once; run many
    # -----------------------------------------------------------------
    tmpdir = Path(tempfile.mkdtemp())
    try:
        # Write COBOL source
        cob_path = tmpdir / "source.cob"
        cob_path.write_text(source, encoding="utf-8")

        # Write generated Python
        py_path = tmpdir / "generated.py"
        py_path.write_text(python_src, encoding="utf-8")

        # Compile with cobc
        compile_result = subprocess.run(
            ["cobc", "-x", "-free", "source.cob", "-o", "source"],
            cwd=str(tmpdir),
            capture_output=True,
            text=True,
        )
        if compile_result.returncode != 0:
            raise CompileFailure(compile_result.stderr)

        binary_path = tmpdir / "source"
        project_root = str(_PROJECT_ROOT)

        # -----------------------------------------------------------------
        # Hypothesis inner function
        # -----------------------------------------------------------------
        mismatch_result: Mismatch | None = None

        @given(input_strategy)  # type: ignore[arg-type]
        @settings(
            max_examples=max_examples,
            suppress_health_check=[HealthCheck.too_slow],
            deadline=None,
            database=None,   # no on-disk DB; server processes don't need it
        )
        def _run(input_vector: list[str]) -> None:
            nonlocal mismatch_result

            stdin_str = "\n".join(input_vector) + "\n"

            cobc_out = subprocess.run(
                [str(binary_path)],
                input=stdin_str,
                capture_output=True,
                text=True,
                timeout=10,
            ).stdout

            py_out = subprocess.run(
                ["python3", str(py_path)],
                input=stdin_str,
                capture_output=True,
                text=True,
                env={**os.environ, "PYTHONPATH": project_root},
                timeout=10,
            ).stdout

            if cobc_out != py_out:
                mismatch_result = Mismatch(
                    input_vector=list(input_vector),
                    cobc_stdout=cobc_out,
                    python_stdout=py_out,
                )
                assert False, (
                    f"Output mismatch:\n"
                    f"  cobc   = {cobc_out!r}\n"
                    f"  python = {py_out!r}\n"
                    f"  inputs = {input_vector!r}"
                )

        try:
            _run()
        except Exception:
            if mismatch_result is not None:
                return mismatch_result
            raise

        return Ok()

    finally:
        # Always clean up the temp directory.
        import shutil

        shutil.rmtree(tmpdir, ignore_errors=True)
