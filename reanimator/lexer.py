"""Reanimator COBOL Lexer (R-LEX).

Tokenises free-format COBOL source (cobc -free).  No column constraints apply.

Public API
----------
tokenize(source: str) -> list[Token]
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


# ---------------------------------------------------------------------------
# Token types
# ---------------------------------------------------------------------------


class TokenType(Enum):
    KEYWORD = "KEYWORD"
    IDENTIFIER = "IDENTIFIER"
    INT_LITERAL = "INT_LITERAL"
    DECIMAL_LITERAL = "DECIMAL_LITERAL"
    STRING_LITERAL = "STRING_LITERAL"
    LPAREN = "LPAREN"
    RPAREN = "RPAREN"
    COMMA = "COMMA"
    PERIOD = "PERIOD"
    GT = "GT"
    LT = "LT"
    GE = "GE"
    LE = "LE"
    EQ = "EQ"
    NE = "NE"
    PLUS = "PLUS"
    MINUS = "MINUS"
    STAR = "STAR"
    SLASH = "SLASH"
    UNKNOWN_TOKEN = "UNKNOWN_TOKEN"


# ---------------------------------------------------------------------------
# Keyword set  (R-LEX-02)
# ---------------------------------------------------------------------------
# Covers the supported-subset verbs, division/section names, and clauses.

_KEYWORDS: frozenset[str] = frozenset(
    {
        # Verbs
        "MOVE",
        "COMPUTE",
        "ROUNDED",
        "ADD",
        "SUBTRACT",
        "MULTIPLY",
        "DIVIDE",
        "IF",
        "ELSE",
        "END-IF",
        "PERFORM",
        "DISPLAY",
        "ACCEPT",
        "STOP",
        "RUN",
        # Division / section names
        "IDENTIFICATION",
        "ENVIRONMENT",
        "DATA",
        "PROCEDURE",
        "DIVISION",
        "WORKING-STORAGE",
        "SECTION",
        # Common clauses / modifiers
        "PROGRAM-ID",
        "PIC",
        "PICTURE",
        "VALUE",
        "GIVING",
        "TO",
        "FROM",
        "BY",
        "UNTIL",
        "TIMES",
        "NOT",
        "AND",
        "OR",
    }
)


# ---------------------------------------------------------------------------
# Token dataclass
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Token:
    """A single lexeme produced by the lexer."""

    type: TokenType
    value: str
    line: int
    col: int


# ---------------------------------------------------------------------------
# Lexer implementation
# ---------------------------------------------------------------------------

# Multi-char operators come before single-char ones so that `>=` is matched
# before `>` or `=`.
_TOKEN_SPEC: list[tuple[str, str]] = [
    ("GE", r">="),
    ("LE", r"<="),
    ("NE", r"<>"),
    ("GT", r">"),
    ("LT", r"<"),
    ("EQ", r"="),
    ("PLUS", r"\+"),
    ("MINUS", r"-"),
    ("STAR", r"\*"),
    ("SLASH", r"/"),
    ("LPAREN", r"\("),
    ("RPAREN", r"\)"),
    ("COMMA", r","),
    ("PERIOD", r"\."),
    # Numeric literals: decimal before integer so `0.2` doesn't become INT + PERIOD + INT
    ("DECIMAL_LITERAL", r"\d+\.\d+"),
    ("INT_LITERAL", r"\d+"),
    # String literals: double-quoted
    ("STRING_LITERAL", r'"[^"]*"'),
    # Word: letters, digits, hyphens (COBOL identifiers and keywords may contain hyphens)
    ("WORD", r"[A-Za-z][A-Za-z0-9\-]*"),
    # Whitespace: skip
    ("SKIP", r"[ \t\r]+"),
    # Anything else
    ("MISMATCH", r"."),
]

_MASTER_RE: re.Pattern[str] = re.compile(
    "|".join(f"(?P<{name}>{pattern})" for name, pattern in _TOKEN_SPEC)
)

_OP_MAP: dict[str, TokenType] = {
    "GE": TokenType.GE,
    "LE": TokenType.LE,
    "NE": TokenType.NE,
    "GT": TokenType.GT,
    "LT": TokenType.LT,
    "EQ": TokenType.EQ,
    "PLUS": TokenType.PLUS,
    "MINUS": TokenType.MINUS,
    "STAR": TokenType.STAR,
    "SLASH": TokenType.SLASH,
    "LPAREN": TokenType.LPAREN,
    "RPAREN": TokenType.RPAREN,
    "COMMA": TokenType.COMMA,
    "PERIOD": TokenType.PERIOD,
    "DECIMAL_LITERAL": TokenType.DECIMAL_LITERAL,
    "INT_LITERAL": TokenType.INT_LITERAL,
    "STRING_LITERAL": TokenType.STRING_LITERAL,
}


def tokenize(source: str) -> list[Token]:
    """Tokenise *source* and return a list of :class:`Token` objects.

    Comment lines (first non-whitespace chars are ``*>``) produce no tokens
    (R-LEX-04).  Unknown characters produce :attr:`TokenType.UNKNOWN_TOKEN`
    rather than raising an exception (R-LEX-03).
    """
    tokens: list[Token] = []
    lines = source.splitlines()

    for line_no, line_text in enumerate(lines, start=1):
        # R-LEX-04: skip comment lines
        stripped = line_text.lstrip()
        if stripped.startswith("*>"):
            continue

        col_offset = 0  # tracks the column offset for this line in the full line string

        for mo in _MASTER_RE.finditer(line_text):
            kind = mo.lastgroup
            value = mo.group()
            # column is 1-indexed
            col = mo.start() + 1

            if kind == "SKIP":
                continue

            if kind == "WORD":
                upper = value.upper()
                if upper in _KEYWORDS:
                    tokens.append(Token(TokenType.KEYWORD, upper, line_no, col))
                else:
                    tokens.append(Token(TokenType.IDENTIFIER, value, line_no, col))

            elif kind == "MISMATCH":
                tokens.append(Token(TokenType.UNKNOWN_TOKEN, value, line_no, col))

            else:
                token_type = _OP_MAP[kind]  # type: ignore[index]
                # For string literals, preserve the raw value (quotes included)
                tokens.append(Token(token_type, value, line_no, col))

    return tokens
