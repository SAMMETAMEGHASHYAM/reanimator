"""Reanimator error hierarchy.

All public error classes extend ReanimatorError and provide a friendly()
method that returns a non-empty, human-readable description containing the
key detail field(s).
"""

from __future__ import annotations


class ReanimatorError(Exception):
    """Base class for all Reanimator errors."""

    def friendly(self) -> str:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Source-level errors (produced by the lexer / parser / semantic analyser)
# ---------------------------------------------------------------------------


class LexError(ReanimatorError):
    """Raised when the lexer encounters an unrecognisable character sequence."""

    def __init__(self, message: str, line: int, col: int) -> None:
        super().__init__(message)
        self.message = message
        self.line = line
        self.col = col

    def friendly(self) -> str:
        return f"Lex error at line {self.line}, col {self.col}: {self.message}"


class ParseError(ReanimatorError):
    """Raised when the parser encounters unexpected token structure."""

    def __init__(self, message: str, line: int, col: int) -> None:
        super().__init__(message)
        self.message = message
        self.line = line
        self.col = col

    def friendly(self) -> str:
        return f"Parse error at line {self.line}, col {self.col}: {self.message}"


class UnsupportedFeatureError(ReanimatorError):
    """Raised when the source uses a COBOL feature outside the supported subset."""

    def __init__(self, feature: str, line: int) -> None:
        super().__init__(f"Unsupported feature '{feature}' at line {line}")
        self.feature = feature
        self.line = line

    def friendly(self) -> str:
        return (
            f"Unsupported COBOL feature '{self.feature}' encountered at line {self.line}. "
            "This feature is outside the supported translation subset."
        )


class SemanticError(ReanimatorError):
    """Raised when semantic analysis fails (e.g. undeclared name, type mismatch)."""

    def __init__(self, message: str, line: int) -> None:
        super().__init__(message)
        self.message = message
        self.line = line

    def friendly(self) -> str:
        return f"Semantic error at line {self.line}: {self.message}"


# ---------------------------------------------------------------------------
# Runtime errors
# ---------------------------------------------------------------------------


class CobolDivisionByZero(ReanimatorError):
    """Raised when a DIVIDE or COMPUTE statement divides by zero at runtime."""

    def __init__(self) -> None:
        super().__init__("Division by zero in COBOL program")

    def friendly(self) -> str:
        return "Division by zero: a COBOL DIVIDE or COMPUTE statement attempted to divide by zero."


# ---------------------------------------------------------------------------
# Equivalence-engine errors
# ---------------------------------------------------------------------------


class EquivalenceError(ReanimatorError):
    """Base class for errors that occur inside the equivalence engine."""

    def friendly(self) -> str:
        return "An equivalence-engine error occurred."


class CompileFailure(EquivalenceError):
    """Raised when cobc compilation of the COBOL source fails."""

    def __init__(self, stderr: str) -> None:
        super().__init__(f"cobc compilation failed: {stderr}")
        self.stderr = stderr

    def friendly(self) -> str:
        return f"COBOL compilation failed. Compiler output:\n{self.stderr}"


class ParseFailure(EquivalenceError):
    """Raised when the Reanimator parser/translator fails before cobc is invoked."""

    def __init__(self, inner: ReanimatorError) -> None:
        super().__init__(f"Translation failed: {inner}")
        self.inner = inner

    def friendly(self) -> str:
        return f"Translation failed before compilation: {self.inner.friendly()}"
