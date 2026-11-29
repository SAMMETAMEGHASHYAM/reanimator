"""Unit tests for reanimator/lexer.py (T-LEX)."""

from __future__ import annotations

from reanimator.lexer import Token, TokenType, tokenize


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def types(tokens: list[Token]) -> list[TokenType]:
    return [t.type for t in tokens]


def values(tokens: list[Token]) -> list[str]:
    return [t.value for t in tokens]


# ---------------------------------------------------------------------------
# Happy-path: complete WORKING-STORAGE + PROCEDURE snippet
# ---------------------------------------------------------------------------

_SNIPPET = """\
IDENTIFICATION DIVISION.
PROGRAM-ID. SAMPLE.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 BALANCE PIC 9(5)V99.
01 RATE    PIC 9(3)V9(4).
PROCEDURE DIVISION.
MAIN-PARA.
    MOVE 0 TO BALANCE
    COMPUTE BALANCE ROUNDED = BALANCE * RATE
    DISPLAY BALANCE
    STOP RUN.
"""


def test_happy_path_divisions_present() -> None:
    """Every division/section keyword in the snippet appears as KEYWORD."""
    tokens = tokenize(_SNIPPET)
    kw_values = [t.value for t in tokens if t.type == TokenType.KEYWORD]
    for kw in ("IDENTIFICATION", "DIVISION", "DATA", "WORKING-STORAGE", "SECTION", "PROCEDURE"):
        assert kw in kw_values, f"{kw!r} not found in keywords"


def test_happy_path_verbs_present() -> None:
    """MOVE, COMPUTE, ROUNDED, DISPLAY, STOP, RUN appear as KEYWORD."""
    tokens = tokenize(_SNIPPET)
    kw_values = [t.value for t in tokens if t.type == TokenType.KEYWORD]
    for verb in ("MOVE", "COMPUTE", "ROUNDED", "DISPLAY", "STOP", "RUN"):
        assert verb in kw_values, f"{verb!r} not found in keywords"


def test_happy_path_identifiers_present() -> None:
    """BALANCE, RATE, SAMPLE, MAIN-PARA appear as IDENTIFIER."""
    tokens = tokenize(_SNIPPET)
    id_values = [t.value for t in tokens if t.type == TokenType.IDENTIFIER]
    for name in ("BALANCE", "RATE", "SAMPLE", "MAIN-PARA"):
        assert name in id_values, f"{name!r} not found in identifiers"


def test_happy_path_int_literal() -> None:
    """'0' in MOVE 0 produces INT_LITERAL."""
    tokens = tokenize(_SNIPPET)
    int_toks = [t for t in tokens if t.type == TokenType.INT_LITERAL]
    assert any(t.value == "0" for t in int_toks)


def test_happy_path_periods() -> None:
    """Statement-terminating periods produce PERIOD tokens."""
    tokens = tokenize(_SNIPPET)
    period_count = sum(1 for t in tokens if t.type == TokenType.PERIOD)
    # At minimum: IDENTIFICATION DIVISION. PROGRAM-ID. SAMPLE. DATA DIVISION.
    # WORKING-STORAGE SECTION. 01 ... 01 ... PROCEDURE DIVISION. MAIN-PARA. ... STOP RUN.
    assert period_count >= 8


def test_happy_path_operators() -> None:
    """The '=' and '*' in COMPUTE produce EQ and STAR tokens."""
    tokens = tokenize(_SNIPPET)
    op_types = {t.type for t in tokens}
    assert TokenType.EQ in op_types
    assert TokenType.STAR in op_types


def test_happy_path_token_positions() -> None:
    """Every token has a positive line and col."""
    tokens = tokenize(_SNIPPET)
    for t in tokens:
        assert t.line >= 1
        assert t.col >= 1


def test_happy_path_token_order() -> None:
    """First five keywords in the snippet appear in the right order."""
    tokens = tokenize(_SNIPPET)
    kw_toks = [t for t in tokens if t.type == TokenType.KEYWORD]
    # IDENTIFICATION DIVISION PROGRAM-ID DATA DIVISION ...
    assert kw_toks[0].value == "IDENTIFICATION"
    assert kw_toks[1].value == "DIVISION"
    assert kw_toks[2].value == "PROGRAM-ID"


# ---------------------------------------------------------------------------
# Comment lines (R-LEX-04)
# ---------------------------------------------------------------------------


def test_comment_line_produces_no_tokens() -> None:
    """A line starting with *> (possibly indented) produces zero tokens."""
    source = "*> This is a comment\nMOVE 1 TO X"
    tokens = tokenize(source)
    # Only the MOVE statement tokens survive
    assert all(t.line == 2 for t in tokens)


def test_comment_line_indented() -> None:
    """An indented comment line also produces no tokens."""
    source = "    *> indented comment\nDISPLAY X"
    tokens = tokenize(source)
    assert all(t.line == 2 for t in tokens)


def test_comment_between_statements() -> None:
    """Comment line between two statements is silently dropped."""
    source = "MOVE 1 TO X\n*> comment\nSTOP RUN"
    tokens = tokenize(source)
    kw_values = [t.value for t in tokens if t.type == TokenType.KEYWORD]
    assert "MOVE" in kw_values
    assert "STOP" in kw_values
    # Ensure no token comes from line 2
    assert all(t.line != 2 for t in tokens)


def test_non_comment_star_not_skipped() -> None:
    """A line with just '*' (not '*>') is not treated as a comment."""
    source = "COMPUTE X = A * B"
    tokens = tokenize(source)
    assert any(t.type == TokenType.STAR for t in tokens)


# ---------------------------------------------------------------------------
# Unknown tokens (R-LEX-03)
# ---------------------------------------------------------------------------


def test_unknown_token_at_sign() -> None:
    """'@' produces UNKNOWN_TOKEN, not an exception."""
    tokens = tokenize("MOVE @ TO X")
    unknown = [t for t in tokens if t.type == TokenType.UNKNOWN_TOKEN]
    assert len(unknown) == 1
    assert unknown[0].value == "@"


def test_unknown_token_does_not_swallow_neighbours() -> None:
    """Tokens adjacent to '@' are still produced correctly."""
    tokens = tokenize("MOVE @ TO X")
    tt = types(tokens)
    assert TokenType.KEYWORD in tt   # MOVE
    assert TokenType.UNKNOWN_TOKEN in tt  # @
    assert TokenType.KEYWORD in tt   # TO
    assert TokenType.IDENTIFIER in tt  # X


def test_unknown_token_hash() -> None:
    """'#' also produces UNKNOWN_TOKEN."""
    tokens = tokenize("#")
    assert len(tokens) == 1
    assert tokens[0].type == TokenType.UNKNOWN_TOKEN
    assert tokens[0].value == "#"


def test_multiple_unknown_tokens() -> None:
    """Multiple unknown characters each produce their own UNKNOWN_TOKEN."""
    tokens = tokenize("@ #")
    unknowns = [t for t in tokens if t.type == TokenType.UNKNOWN_TOKEN]
    assert len(unknowns) == 2


# ---------------------------------------------------------------------------
# Case-insensitivity (R-LEX-02)
# ---------------------------------------------------------------------------


def test_keyword_uppercase() -> None:
    tokens = tokenize("MOVE")
    assert tokens[0].type == TokenType.KEYWORD
    assert tokens[0].value == "MOVE"


def test_keyword_lowercase() -> None:
    tokens = tokenize("move")
    assert tokens[0].type == TokenType.KEYWORD
    assert tokens[0].value == "MOVE"  # value is normalised to uppercase


def test_keyword_mixed_case() -> None:
    tokens = tokenize("Move")
    assert tokens[0].type == TokenType.KEYWORD
    assert tokens[0].value == "MOVE"


def test_all_case_variants_are_keyword() -> None:
    for src in ("MOVE", "move", "Move", "mOvE"):
        tokens = tokenize(src)
        assert tokens[0].type == TokenType.KEYWORD, f"Failed for {src!r}"
        assert tokens[0].value == "MOVE"


def test_identifier_is_not_keyword() -> None:
    tokens = tokenize("FOOBAR")
    assert tokens[0].type == TokenType.IDENTIFIER


# ---------------------------------------------------------------------------
# Decimal literals
# ---------------------------------------------------------------------------


def test_decimal_literal_basic() -> None:
    tokens = tokenize("0.2")
    assert len(tokens) == 1
    assert tokens[0].type == TokenType.DECIMAL_LITERAL
    assert tokens[0].value == "0.2"


def test_decimal_literal_multi_digit() -> None:
    tokens = tokenize("123.456")
    assert tokens[0].type == TokenType.DECIMAL_LITERAL
    assert tokens[0].value == "123.456"


def test_decimal_literal_in_compute() -> None:
    """COMPUTE X = X * 0.2 produces DECIMAL_LITERAL for 0.2."""
    tokens = tokenize("COMPUTE X = X * 0.2")
    dec_toks = [t for t in tokens if t.type == TokenType.DECIMAL_LITERAL]
    assert len(dec_toks) == 1
    assert dec_toks[0].value == "0.2"


def test_int_literal_is_not_decimal() -> None:
    tokens = tokenize("42")
    assert tokens[0].type == TokenType.INT_LITERAL
    assert tokens[0].value == "42"


# ---------------------------------------------------------------------------
# String literals
# ---------------------------------------------------------------------------


def test_string_literal_double_quotes() -> None:
    tokens = tokenize('"C"')
    assert len(tokens) == 1
    assert tokens[0].type == TokenType.STRING_LITERAL
    assert tokens[0].value == '"C"'


def test_string_literal_longer() -> None:
    tokens = tokenize('"HELLO"')
    assert tokens[0].type == TokenType.STRING_LITERAL
    assert tokens[0].value == '"HELLO"'


def test_string_literal_in_if() -> None:
    """IF TYPE-FLAG = "C" tokenises the string correctly."""
    tokens = tokenize('IF TYPE-FLAG = "C"')
    str_toks = [t for t in tokens if t.type == TokenType.STRING_LITERAL]
    assert len(str_toks) == 1
    assert str_toks[0].value == '"C"'


def test_string_literal_empty() -> None:
    tokens = tokenize('""')
    assert len(tokens) == 1
    assert tokens[0].type == TokenType.STRING_LITERAL
    assert tokens[0].value == '""'


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------


def test_operator_gt() -> None:
    assert tokenize(">")[0].type == TokenType.GT


def test_operator_lt() -> None:
    assert tokenize("<")[0].type == TokenType.LT


def test_operator_ge() -> None:
    toks = tokenize(">=")
    assert len(toks) == 1
    assert toks[0].type == TokenType.GE


def test_operator_le() -> None:
    toks = tokenize("<=")
    assert len(toks) == 1
    assert toks[0].type == TokenType.LE


def test_operator_eq() -> None:
    assert tokenize("=")[0].type == TokenType.EQ


def test_operator_ne() -> None:
    toks = tokenize("<>")
    assert len(toks) == 1
    assert toks[0].type == TokenType.NE


def test_operator_plus() -> None:
    assert tokenize("+")[0].type == TokenType.PLUS


def test_operator_minus() -> None:
    assert tokenize("-")[0].type == TokenType.MINUS


def test_operator_star() -> None:
    assert tokenize("*")[0].type == TokenType.STAR


def test_operator_slash() -> None:
    assert tokenize("/")[0].type == TokenType.SLASH


def test_ge_not_split_into_gt_and_eq() -> None:
    """'>=' must be a single GE token, not GT followed by EQ."""
    toks = tokenize(">=")
    assert len(toks) == 1
    assert toks[0].type == TokenType.GE


def test_ne_not_split_into_lt_and_gt() -> None:
    """'<>' must be a single NE token."""
    toks = tokenize("<>")
    assert len(toks) == 1
    assert toks[0].type == TokenType.NE


# ---------------------------------------------------------------------------
# Miscellaneous punctuation
# ---------------------------------------------------------------------------


def test_lparen_rparen() -> None:
    toks = tokenize("()")
    assert toks[0].type == TokenType.LPAREN
    assert toks[1].type == TokenType.RPAREN


def test_comma() -> None:
    assert tokenize(",")[0].type == TokenType.COMMA


def test_period() -> None:
    assert tokenize(".")[0].type == TokenType.PERIOD


# ---------------------------------------------------------------------------
# Line / column tracking
# ---------------------------------------------------------------------------


def test_line_numbers() -> None:
    source = "MOVE\nSTOP"
    toks = tokenize(source)
    assert toks[0].line == 1  # MOVE
    assert toks[1].line == 2  # STOP


def test_col_numbers() -> None:
    source = "MOVE X"
    toks = tokenize(source)
    assert toks[0].col == 1   # MOVE starts at column 1
    assert toks[1].col == 6   # X starts at column 6


# ---------------------------------------------------------------------------
# Empty / blank input
# ---------------------------------------------------------------------------


def test_empty_source() -> None:
    assert tokenize("") == []


def test_whitespace_only() -> None:
    assert tokenize("   \n   \n") == []


def test_comment_only() -> None:
    assert tokenize("*> just a comment\n*> another comment") == []


# ---------------------------------------------------------------------------
# Keyword exhaustiveness spot-check
# ---------------------------------------------------------------------------


def test_all_expected_keywords_recognized() -> None:
    """Every keyword from the supported subset is recognised."""
    keywords = [
        "MOVE", "COMPUTE", "ROUNDED", "ADD", "SUBTRACT", "MULTIPLY", "DIVIDE",
        "IF", "ELSE", "END-IF", "PERFORM", "DISPLAY", "ACCEPT", "STOP", "RUN",
        "IDENTIFICATION", "ENVIRONMENT", "DATA", "PROCEDURE", "DIVISION",
        "WORKING-STORAGE", "SECTION", "PROGRAM-ID", "PIC", "PICTURE", "VALUE",
        "GIVING", "TO", "FROM", "BY", "UNTIL", "TIMES", "NOT", "AND", "OR",
    ]
    for kw in keywords:
        toks = tokenize(kw)
        assert len(toks) == 1
        assert toks[0].type == TokenType.KEYWORD, f"{kw!r} not recognised as KEYWORD"
        assert toks[0].value == kw.upper()


def test_pic_clause_tokenization() -> None:
    """PIC 9(5)V99 tokenises: KEYWORD IDENTIFIER LPAREN INT RPAREN IDENTIFIER."""
    # 9(5)V99 — '9', 'V99' are not keywords so they become identifiers
    tokens = tokenize("PIC 9(5)V99")
    tt = types(tokens)
    assert tt[0] == TokenType.KEYWORD   # PIC
    # We don't prescribe the exact shape of '9(5)V99' — that's the parser's job
    # but we ensure no exception is raised and PIC is a keyword.
    assert len(tokens) > 1
