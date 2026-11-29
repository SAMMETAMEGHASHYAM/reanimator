"""Unit tests for reanimator.strategies (R-EQ-06)."""

from __future__ import annotations

import string

import pytest
from hypothesis import given, settings, find

from reanimator.semantic import PicField, SymbolTable, decode_pic
from reanimator.strategies import cobol_inputs, _SAFE_ALPHA


# ---------------------------------------------------------------------------
# Helper: build a minimal SymbolTable from a single PIC string
# ---------------------------------------------------------------------------

def _sym(pic_str: str, name: str = "FIELD") -> SymbolTable:
    """Return a SymbolTable with one entry decoded from *pic_str*."""
    return {name.upper(): decode_pic(pic_str)}


# ---------------------------------------------------------------------------
# PIC 9(3) — unsigned numeric, up to 3 integer digits
# ---------------------------------------------------------------------------

@given(cobol_inputs(_sym("9(3)"), ["FIELD"]))
@settings(max_examples=200)
def test_pic_9_3_digit_only(values: list[str]) -> None:
    """All generated values for PIC 9(3) are digit-only and length ≤ 3."""
    assert len(values) == 1
    v = values[0]
    assert len(v) >= 1, "Must not be empty"
    assert len(v) <= 3, f"Length {len(v)} exceeds max 3"
    assert v.isdigit(), f"Non-digit chars in {v!r}"


# ---------------------------------------------------------------------------
# PIC X(5) — alphanumeric, length 1..5, safe chars only
# ---------------------------------------------------------------------------

@given(cobol_inputs(_sym("X(5)"), ["FIELD"]))
@settings(max_examples=200)
def test_pic_x_5_safe_chars(values: list[str]) -> None:
    """All generated values for PIC X(5) have length ≤ 5 and only safe chars."""
    assert len(values) == 1
    v = values[0]
    assert 1 <= len(v) <= 5, f"Length {len(v)} out of range [1,5]"
    for ch in v:
        assert ch in _SAFE_ALPHA, f"Unsafe character {ch!r} found in {v!r}"


# ---------------------------------------------------------------------------
# PIC S9(3)V99 — signed, 3 integer digits, 2 decimal digits
# Negative values (strings starting with '-') must be generated.
# ---------------------------------------------------------------------------

def test_pic_s9_3_v99_generates_negatives() -> None:
    """find() should locate a negative value within the first 200 examples."""
    sym = _sym("S9(3)V99")
    # find() raises Unsatisfied if the predicate is never met in many tries
    result = find(
        cobol_inputs(sym, ["FIELD"]),
        lambda vals: vals[0].startswith("-"),
    )
    assert result[0].startswith("-")


@given(cobol_inputs(_sym("S9(3)V99"), ["FIELD"]))
@settings(max_examples=200)
def test_pic_s9_3_v99_constraints(values: list[str]) -> None:
    """Signed values are either plain digits or '-' + digits, length ≤ 3 (int part)."""
    assert len(values) == 1
    v = values[0]
    assert len(v) >= 1

    if v.startswith("-"):
        body = v[1:]
        assert len(body) >= 1, "Negative value must have at least one digit"
        assert len(body) <= 3, f"Integer part length {len(body)} exceeds 3"
        assert body.isdigit(), f"Non-digit chars in body {body!r}"
    else:
        assert len(v) <= 3, f"Length {len(v)} exceeds 3"
        assert v.isdigit(), f"Non-digit chars in {v!r}"


# ---------------------------------------------------------------------------
# PIC 9(3)V99 — unsigned with decimals; NO '.' in generated strings
# ---------------------------------------------------------------------------

@given(cobol_inputs(_sym("9(3)V99"), ["FIELD"]))
@settings(max_examples=200)
def test_pic_9_3_v99_no_decimal_point(values: list[str]) -> None:
    """PIC 9(3)V99 must not produce strings containing a decimal point."""
    assert len(values) == 1
    v = values[0]
    assert "." not in v, f"Unexpected '.' in {v!r}"
    assert len(v) <= 3, f"Integer-digit length {len(v)} exceeds 3"
    assert v.isdigit(), f"Non-digit chars in {v!r}"


# ---------------------------------------------------------------------------
# Integration smoke: strategy works with @given
# ---------------------------------------------------------------------------

@given(cobol_inputs({"A": decode_pic("9(3)"), "B": decode_pic("X(5)")}, ["A", "B"]))
def test_multi_field_strategy(values: list[str]) -> None:
    """cobol_inputs with multiple fields returns a list of the right length."""
    assert len(values) == 2
    # Field A: numeric
    assert values[0].lstrip("-").isdigit() or values[0].isdigit()
    # Field B: safe alpha
    assert 1 <= len(values[1]) <= 5


# ---------------------------------------------------------------------------
# Empty accept_order returns empty list
# ---------------------------------------------------------------------------

@given(cobol_inputs({}, []))
def test_empty_accept_order(values: list[str]) -> None:
    """Empty accept_order generates an empty list."""
    assert values == []
