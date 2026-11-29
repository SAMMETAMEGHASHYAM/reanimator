"""Unit tests for reanimator.errors — every error class is instantiated and
its friendly() output is verified to be non-empty and to contain the key
detail field(s)."""

import pytest

from reanimator.errors import (
    ReanimatorError,
    LexError,
    ParseError,
    UnsupportedFeatureError,
    SemanticError,
    CobolDivisionByZero,
    EquivalenceError,
    CompileFailure,
    ParseFailure,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def assert_friendly_non_empty(err: ReanimatorError) -> str:
    """Call friendly(), assert it is a non-empty string, and return it."""
    msg = err.friendly()
    assert isinstance(msg, str), "friendly() must return a str"
    assert msg.strip(), "friendly() must return a non-empty string"
    return msg


# ---------------------------------------------------------------------------
# LexError
# ---------------------------------------------------------------------------


class TestLexError:
    def test_friendly_contains_message(self) -> None:
        err = LexError("unexpected character '$'", line=3, col=12)
        msg = assert_friendly_non_empty(err)
        assert "unexpected character '$'" in msg

    def test_friendly_contains_line(self) -> None:
        err = LexError("bad token", line=7, col=1)
        msg = assert_friendly_non_empty(err)
        assert "7" in msg

    def test_friendly_contains_col(self) -> None:
        err = LexError("bad token", line=7, col=42)
        msg = assert_friendly_non_empty(err)
        assert "42" in msg

    def test_is_reanimator_error(self) -> None:
        assert isinstance(LexError("x", 1, 1), ReanimatorError)

    def test_is_exception(self) -> None:
        with pytest.raises(LexError):
            raise LexError("boom", 1, 1)


# ---------------------------------------------------------------------------
# ParseError
# ---------------------------------------------------------------------------


class TestParseError:
    def test_friendly_contains_message(self) -> None:
        err = ParseError("expected PERIOD", line=10, col=5)
        msg = assert_friendly_non_empty(err)
        assert "expected PERIOD" in msg

    def test_friendly_contains_line(self) -> None:
        err = ParseError("unexpected END", line=20, col=0)
        msg = assert_friendly_non_empty(err)
        assert "20" in msg

    def test_friendly_contains_col(self) -> None:
        err = ParseError("unexpected END", line=20, col=99)
        msg = assert_friendly_non_empty(err)
        assert "99" in msg

    def test_is_reanimator_error(self) -> None:
        assert isinstance(ParseError("x", 1, 1), ReanimatorError)


# ---------------------------------------------------------------------------
# UnsupportedFeatureError
# ---------------------------------------------------------------------------


class TestUnsupportedFeatureError:
    def test_friendly_contains_feature(self) -> None:
        err = UnsupportedFeatureError(feature="CALL", line=5)
        msg = assert_friendly_non_empty(err)
        assert "CALL" in msg

    def test_friendly_contains_line(self) -> None:
        err = UnsupportedFeatureError(feature="EXEC SQL", line=88)
        msg = assert_friendly_non_empty(err)
        assert "88" in msg

    def test_is_reanimator_error(self) -> None:
        assert isinstance(UnsupportedFeatureError("X", 1), ReanimatorError)


# ---------------------------------------------------------------------------
# SemanticError
# ---------------------------------------------------------------------------


class TestSemanticError:
    def test_friendly_contains_message(self) -> None:
        err = SemanticError("undeclared identifier WS-TOTAL", line=14)
        msg = assert_friendly_non_empty(err)
        assert "undeclared identifier WS-TOTAL" in msg

    def test_friendly_contains_line(self) -> None:
        err = SemanticError("type mismatch", line=55)
        msg = assert_friendly_non_empty(err)
        assert "55" in msg

    def test_is_reanimator_error(self) -> None:
        assert isinstance(SemanticError("x", 1), ReanimatorError)


# ---------------------------------------------------------------------------
# CobolDivisionByZero
# ---------------------------------------------------------------------------


class TestCobolDivisionByZero:
    def test_friendly_non_empty(self) -> None:
        err = CobolDivisionByZero()
        msg = assert_friendly_non_empty(err)
        # Must mention the concept of division by zero
        assert "zero" in msg.lower() or "div" in msg.lower()

    def test_is_reanimator_error(self) -> None:
        assert isinstance(CobolDivisionByZero(), ReanimatorError)

    def test_no_args_required(self) -> None:
        # Must be constructable with zero arguments
        err = CobolDivisionByZero()
        assert err is not None


# ---------------------------------------------------------------------------
# EquivalenceError (base)
# ---------------------------------------------------------------------------


class TestEquivalenceError:
    def test_friendly_non_empty(self) -> None:
        err = EquivalenceError("something went wrong in the engine")
        msg = assert_friendly_non_empty(err)
        assert len(msg) > 0

    def test_is_reanimator_error(self) -> None:
        assert isinstance(EquivalenceError(), ReanimatorError)


# ---------------------------------------------------------------------------
# CompileFailure
# ---------------------------------------------------------------------------


class TestCompileFailure:
    def test_friendly_contains_stderr(self) -> None:
        stderr_text = "prog.cob:12: error: syntax error, unexpected IDENTIFIER"
        err = CompileFailure(stderr=stderr_text)
        msg = assert_friendly_non_empty(err)
        assert stderr_text in msg

    def test_friendly_non_empty_with_empty_stderr(self) -> None:
        err = CompileFailure(stderr="")
        msg = assert_friendly_non_empty(err)
        assert len(msg) > 0

    def test_is_equivalence_error(self) -> None:
        assert isinstance(CompileFailure("x"), EquivalenceError)

    def test_is_reanimator_error(self) -> None:
        assert isinstance(CompileFailure("x"), ReanimatorError)


# ---------------------------------------------------------------------------
# ParseFailure
# ---------------------------------------------------------------------------


class TestParseFailure:
    def test_friendly_contains_inner_message(self) -> None:
        inner = UnsupportedFeatureError(feature="CALL", line=3)
        err = ParseFailure(inner=inner)
        msg = assert_friendly_non_empty(err)
        # ParseFailure.friendly() must contain something from the inner error
        assert "CALL" in msg or inner.friendly() in msg

    def test_friendly_contains_inner_lex_error(self) -> None:
        inner = LexError("bad char", line=1, col=1)
        err = ParseFailure(inner=inner)
        msg = assert_friendly_non_empty(err)
        assert "bad char" in msg or "Lex error" in msg

    def test_is_equivalence_error(self) -> None:
        inner = SemanticError("oops", 1)
        assert isinstance(ParseFailure(inner), EquivalenceError)

    def test_is_reanimator_error(self) -> None:
        inner = SemanticError("oops", 1)
        assert isinstance(ParseFailure(inner), ReanimatorError)
