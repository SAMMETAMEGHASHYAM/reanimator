"""Hypothesis input strategies for COBOL programs (R-EQ-06).

Public API
----------
cobol_inputs(symbol_table, accept_order) -> SearchStrategy[list[str]]
"""

from __future__ import annotations

import string

from hypothesis import strategies as st
from hypothesis.strategies import SearchStrategy

from reanimator.semantic import PicField, SymbolTable

# ---------------------------------------------------------------------------
# Safe alphabet for alphanumeric (X) fields
# Excludes shell-special characters: $ & | ; < > ( ) { } [ ] \\ ' " ` ! # ~ * ? %
# ---------------------------------------------------------------------------
_SAFE_ALPHA = string.ascii_letters + string.digits + " ._,-+"


def _strategy_for_field(field: PicField) -> SearchStrategy[str]:
    """Return a Hypothesis strategy that generates one valid COBOL input string
    for the given PicField descriptor."""

    if field.category == "alphanumeric":
        # X(n): printable safe chars, length 1..max_chars
        return st.text(alphabet=_SAFE_ALPHA, min_size=1, max_size=field.max_chars)

    # Numeric field
    # Maximum integer-digit count is digits minus decimals
    int_digits = field.digits - field.decimals
    # Build a strategy that generates a digit string of length 1..int_digits
    digit_strat: SearchStrategy[str] = st.text(
        alphabet=string.digits, min_size=1, max_size=int_digits
    )

    if not field.signed:
        return digit_strat

    # Signed: also generate negative variants ("-" + digit string)
    neg_strat: SearchStrategy[str] = st.builds(
        lambda s: "-" + s,
        st.text(alphabet=string.digits, min_size=1, max_size=int_digits),
    )
    return st.one_of(digit_strat, neg_strat)


def cobol_inputs(
    symbol_table: SymbolTable,
    accept_order: list[str],
) -> SearchStrategy[list[str]]:
    """Generate one string per ACCEPT in *accept_order*, respecting PIC widths
    and categories.

    Parameters
    ----------
    symbol_table:
        Mapping of upper-cased field names to their :class:`~reanimator.semantic.PicField`.
    accept_order:
        Field names in the order ACCEPT statements appear in the program.

    Returns
    -------
    SearchStrategy[list[str]]
        A Hypothesis strategy whose drawn values are ``list[str]`` with one
        element per entry in *accept_order*.
    """
    per_field: list[SearchStrategy[str]] = [
        _strategy_for_field(symbol_table[name.upper()])
        for name in accept_order
    ]

    if not per_field:
        return st.just([])

    return st.tuples(*per_field).map(list)
