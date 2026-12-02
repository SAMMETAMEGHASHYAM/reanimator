"""Reanimator COBOL Parser (R-PAR).

Converts a flat list of :class:`~reanimator.lexer.Token` objects produced by
:func:`~reanimator.lexer.tokenize` into a typed AST.

Public API
----------
parse(tokens: list[Token]) -> Program
"""

from __future__ import annotations

from decimal import Decimal
from typing import Callable, TypeVar

from reanimator.ast_nodes import (
    Accept,
    Add,
    AddGiving,
    AndCondition,
    BinOp,
    Compare,
    Compute,
    Condition,
    DataDivision,
    DataItem,
    Display,
    DivideGiving,
    Expr,
    IdentDivision,
    IfStmt,
    Move,
    Multiply,
    NotCondition,
    NumLit,
    Operand,
    OrCondition,
    Paragraph,
    PerformParagraph,
    PerformTimes,
    PerformUntil,
    ProcDivision,
    Program,
    Statement,
    StopRun,
    StrLit,
    Subtract,
    SubtractGiving,
    UnaryMinus,
    VarRef,
)
from reanimator.errors import ParseError, UnsupportedFeatureError
from reanimator.lexer import Token, TokenType

# ---------------------------------------------------------------------------
# Token-stream cursor
# ---------------------------------------------------------------------------

_COMPARISON_OPS: dict[TokenType, str] = {
    TokenType.GT: ">",
    TokenType.LT: "<",
    TokenType.GE: ">=",
    TokenType.LE: "<=",
    TokenType.EQ: "=",
    TokenType.NE: "<>",
}

_ARITHMETIC_OPS: dict[TokenType, str] = {
    TokenType.PLUS: "+",
    TokenType.MINUS: "-",
    TokenType.STAR: "*",
    TokenType.SLASH: "/",
}


class _Cursor:
    """Wraps a token list and provides look-ahead / consumption helpers."""

    def __init__(self, tokens: list[Token]) -> None:
        self._tokens = tokens
        self._pos = 0

    # ------------------------------------------------------------------
    # Low-level accessors
    # ------------------------------------------------------------------

    def eof(self) -> bool:
        return self._pos >= len(self._tokens)

    def peek(self) -> Token | None:
        if self.eof():
            return None
        return self._tokens[self._pos]

    def peek_value(self) -> str | None:
        t = self.peek()
        return t.value.upper() if t is not None else None

    def peek_type(self) -> TokenType | None:
        t = self.peek()
        return t.type if t is not None else None

    def advance(self) -> Token:
        if self.eof():
            # Report the position of the last token for a decent error location
            last = self._tokens[-1] if self._tokens else Token(TokenType.UNKNOWN_TOKEN, "", 1, 1)
            raise ParseError("Unexpected end of token stream", last.line, last.col)
        tok = self._tokens[self._pos]
        self._pos += 1
        return tok

    # ------------------------------------------------------------------
    # Convenience matchers
    # ------------------------------------------------------------------

    def matches(self, *values: str) -> bool:
        """True if the next token's uppercased value is one of *values*."""
        v = self.peek_value()
        return v in values

    def match_type(self, *types: TokenType) -> bool:
        return self.peek_type() in types

    def expect(self, *values: str) -> Token:
        """Consume and return the next token; raise ParseError if it doesn't match."""
        tok = self.advance()
        if tok.value.upper() not in values:
            raise ParseError(
                f"Expected {' or '.join(values)!r}, got {tok.value!r}",
                tok.line,
                tok.col,
            )
        return tok

    def expect_type(self, *types: TokenType, what: str = "") -> Token:
        tok = self.advance()
        if tok.type not in types:
            desc = what or " or ".join(t.name for t in types)
            raise ParseError(
                f"Expected {desc}, got {tok.type.name} ({tok.value!r})",
                tok.line,
                tok.col,
            )
        return tok

    def expect_identifier(self, what: str = "identifier") -> Token:
        tok = self.advance()
        if tok.type not in (TokenType.IDENTIFIER, TokenType.KEYWORD):
            raise ParseError(
                f"Expected {what}, got {tok.type.name} ({tok.value!r})",
                tok.line,
                tok.col,
            )
        return tok

    def expect_name(self, what: str = "name") -> str:
        """Consume any IDENTIFIER or KEYWORD token and return its uppercased value.

        COBOL names like PROGRAM-ID are stored as KEYWORD tokens; paragraph names
        and variable names are IDENTIFIER. Both are acceptable as names.
        """
        tok = self.advance()
        if tok.type not in (TokenType.IDENTIFIER, TokenType.KEYWORD):
            raise ParseError(
                f"Expected {what}, got {tok.type.name} ({tok.value!r})",
                tok.line,
                tok.col,
            )
        return tok.value.upper()

    def consume_if(self, *values: str) -> bool:
        """Consume the next token if it matches; return True if consumed."""
        if self.matches(*values):
            self.advance()
            return True
        return False

    def consume_period(self) -> None:
        """Consume a PERIOD token or raise ParseError."""
        tok = self.peek()
        if tok is None or tok.type != TokenType.PERIOD:
            line, col = (tok.line, tok.col) if tok else (0, 0)
            got = repr(tok.value) if tok else "EOF"
            raise ParseError(f"Expected '.', got {got}", line, col)
        self.advance()

    def current_location(self) -> tuple[int, int]:
        t = self.peek()
        if t:
            return t.line, t.col
        if self._tokens:
            last = self._tokens[-1]
            return last.line, last.col
        return 1, 1


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def parse(tokens: list[Token]) -> Program:
    """Parse *tokens* into a :class:`Program` AST.

    Raises :class:`~reanimator.errors.ParseError` on structural errors and
    :class:`~reanimator.errors.UnsupportedFeatureError` for unsupported verbs.
    
    DATA DIVISION is optional. If omitted, the program has no data items.
    """
    cur = _Cursor(tokens)
    ident = _parse_identification_division(cur)
    _skip_environment_division(cur)
    data = _parse_data_division_optional(cur)
    proc = _parse_procedure_division(cur)
    return Program(ident=ident, data=data, proc=proc)


# ---------------------------------------------------------------------------
# Division parsers
# ---------------------------------------------------------------------------


def _parse_identification_division(cur: _Cursor) -> IdentDivision:
    cur.expect("IDENTIFICATION")
    cur.expect("DIVISION")
    cur.consume_period()
    cur.expect("PROGRAM-ID")
    cur.consume_period()
    name_tok = cur.advance()
    if name_tok.type not in (TokenType.IDENTIFIER, TokenType.KEYWORD):
        raise ParseError(
            f"Expected program name, got {name_tok.value!r}",
            name_tok.line,
            name_tok.col,
        )
    program_id = name_tok.value.upper()
    cur.consume_period()
    return IdentDivision(program_id=program_id)


def _skip_environment_division(cur: _Cursor) -> None:
    """Silently consume ENVIRONMENT DIVISION and everything up to DATA or PROCEDURE DIVISION."""
    if not cur.matches("ENVIRONMENT"):
        return
    # Consume tokens until we see DATA or PROCEDURE (which begins the next division)
    while not cur.eof():
        if cur.matches("DATA", "PROCEDURE"):
            break
        cur.advance()


def _parse_data_division_optional(cur: _Cursor) -> DataDivision:
    """Parse DATA DIVISION if present, otherwise return empty DataDivision.
    
    DATA DIVISION is optional. If the next token is not DATA, return an empty
    DataDivision with no items.
    """
    if not cur.matches("DATA"):
        # No DATA DIVISION present - return empty DataDivision
        return DataDivision(items=())
    
    # DATA DIVISION is present
    cur.expect("DATA")
    cur.expect("DIVISION")
    cur.consume_period()
    
    # WORKING-STORAGE SECTION is optional within DATA DIVISION
    if not cur.matches("WORKING-STORAGE"):
        # DATA DIVISION with no WORKING-STORAGE SECTION - return empty DataDivision
        return DataDivision(items=())
    
    cur.expect("WORKING-STORAGE")
    cur.expect("SECTION")
    cur.consume_period()

    items: list[DataItem] = []
    while not cur.eof() and not cur.matches("PROCEDURE"):
        item = _parse_data_item(cur)
        if item is not None:
            items.append(item)

    return DataDivision(items=tuple(items))


def _parse_data_division(cur: _Cursor) -> DataDivision:
    """Parse DATA DIVISION (legacy - kept for compatibility).
    
    This function expects DATA DIVISION to be present and raises an error
    if it's not. Use _parse_data_division_optional() for optional parsing.
    """
    cur.expect("DATA")
    cur.expect("DIVISION")
    cur.consume_period()
    cur.expect("WORKING-STORAGE")
    cur.expect("SECTION")
    cur.consume_period()

    items: list[DataItem] = []
    while not cur.eof() and not cur.matches("PROCEDURE"):
        item = _parse_data_item(cur)
        if item is not None:
            items.append(item)

    return DataDivision(items=tuple(items))


def _parse_data_item(cur: _Cursor) -> DataItem | None:
    """Parse a single level-nn data item declaration."""
    # Level number is an INT_LITERAL at column 1
    if not cur.match_type(TokenType.INT_LITERAL):
        return None
    # Only treat it as a level number if it's at column 1 (start of line)
    tok_peek = cur.peek()
    if tok_peek is None or tok_peek.col != 1:
        return None

    level_tok = cur.advance()
    level = int(level_tok.value)

    # Item name
    name_tok = cur.advance()
    if name_tok.type not in (TokenType.IDENTIFIER, TokenType.KEYWORD):
        raise ParseError(
            f"Expected data item name, got {name_tok.value!r}",
            name_tok.line,
            name_tok.col,
        )
    name = name_tok.value.upper()

    pic_str: str | None = None

    # Optional PIC / PICTURE clause
    if cur.matches("PIC", "PICTURE"):
        cur.advance()  # consume PIC / PICTURE
        pic_str = _parse_pic_string(cur)

    # Optional VALUE clause — consume and discard
    if cur.matches("VALUE"):
        cur.advance()
        # Consume whatever comes before the period
        while not cur.eof() and not cur.match_type(TokenType.PERIOD):
            cur.advance()

    cur.consume_period()
    return DataItem(level=level, name=name, pic_str=pic_str, children=())


def _parse_pic_string(cur: _Cursor) -> str:
    """Consume tokens that form a PIC string and return them joined.

    A PIC string ends at:
    - a PERIOD
    - the VALUE keyword
    - a level-number INT_LITERAL at column 1 (start of a new data item line)
    - any other division/section keyword that signals structural boundary
    """
    parts: list[str] = []
    while not cur.eof():
        tok = cur.peek()
        assert tok is not None
        # Stop at period
        if tok.type == TokenType.PERIOD:
            break
        # Stop at VALUE keyword
        if tok.type == TokenType.KEYWORD and tok.value.upper() == "VALUE":
            break
        # Stop at an INT_LITERAL that is a level number (at column 1)
        if tok.type == TokenType.INT_LITERAL and tok.col == 1:
            break
        # Stop at PROCEDURE, DATA, ENVIRONMENT keywords (structural)
        if tok.type == TokenType.KEYWORD and tok.value.upper() in {
            "PROCEDURE", "DATA", "ENVIRONMENT", "IDENTIFICATION",
            "WORKING-STORAGE", "SECTION", "DIVISION",
        }:
            break
        parts.append(tok.value)
        cur.advance()
    return "".join(parts)


def _parse_procedure_division(cur: _Cursor) -> ProcDivision:
    """Parse PROCEDURE DIVISION.
    
    Supports two formats:
    1. Statements directly under PROCEDURE DIVISION (creates implicit main paragraph)
    2. Named paragraphs (traditional COBOL format)
    """
    cur.expect("PROCEDURE")
    cur.expect("DIVISION")
    cur.consume_period()

    paragraphs: list[Paragraph] = []
    
    # Check if next token is a statement verb (direct statements) or paragraph name
    if not cur.eof():
        tok = cur.peek()
        if tok and tok.type in (TokenType.IDENTIFIER, TokenType.KEYWORD):
            # Check if it looks like a paragraph header (name followed by period)
            if _is_paragraph_header(cur):
                # Traditional format with named paragraphs
                while not cur.eof():
                    para = _parse_paragraph(cur)
                    if para is not None:
                        paragraphs.append(para)
            else:
                # Direct statements without paragraph label - create implicit paragraph
                sentences: list[Statement] = []
                while not cur.eof():
                    # If we encounter what looks like a paragraph header, switch modes
                    if _is_paragraph_header(cur):
                        # Save the implicit paragraph and switch to named paragraphs
                        if sentences:
                            paragraphs.append(Paragraph(name="MAIN", sentences=tuple(sentences)))
                        # Parse remaining named paragraphs
                        while not cur.eof():
                            para = _parse_paragraph(cur)
                            if para is not None:
                                paragraphs.append(para)
                        break
                    
                    stmt = _parse_statement(cur)
                    if stmt is not None:
                        sentences.append(stmt)
                    # Consume trailing period
                    if cur.match_type(TokenType.PERIOD):
                        cur.advance()
                
                # If we finished without finding named paragraphs, save the implicit paragraph
                if sentences and not any(p.name != "MAIN" for p in paragraphs):
                    if not paragraphs:  # Only create if we haven't already
                        paragraphs.append(Paragraph(name="MAIN", sentences=tuple(sentences)))

    return ProcDivision(paragraphs=tuple(paragraphs))


def _parse_paragraph(cur: _Cursor) -> Paragraph | None:
    """Parse a paragraph: NAME. followed by statements each ending with '.'"""
    # Paragraph name can be an IDENTIFIER or a KEYWORD (some COBOL names overlap).
    if cur.eof():
        return None

    name_tok = cur.peek()
    assert name_tok is not None
    if name_tok.type not in (TokenType.IDENTIFIER, TokenType.KEYWORD):
        return None

    cur.advance()  # consume the name
    name = name_tok.value.upper()

    cur.consume_period()  # the period that terminates the paragraph header

    sentences: list[Statement] = []
    while not cur.eof():
        # Peek — if the next token is an identifier/keyword followed by a period,
        # it's a new paragraph header; stop.
        if _is_paragraph_header(cur):
            break
        stmt = _parse_statement(cur)
        if stmt is not None:
            sentences.append(stmt)
        # Consume any trailing period that ends a sentence (but NOT if we just
        # consumed the period inside the statement parser)
        if cur.match_type(TokenType.PERIOD):
            cur.advance()

    return Paragraph(name=name, sentences=tuple(sentences))


def _is_paragraph_header(cur: _Cursor) -> bool:
    """Return True if the stream looks like '<name> .' (paragraph header)."""
    tok = cur.peek()
    if tok is None:
        return False
    if tok.type not in (TokenType.IDENTIFIER, TokenType.KEYWORD):
        return False
    # Look one token ahead for a period
    pos = cur._pos
    if pos + 1 < len(cur._tokens):
        next_tok = cur._tokens[pos + 1]
        if next_tok.type == TokenType.PERIOD:
            return True
    return False


# ---------------------------------------------------------------------------
# Statement dispatch
# ---------------------------------------------------------------------------


def _parse_statement(cur: _Cursor) -> Statement | None:
    """Parse one statement.  Expects to be positioned at the verb token."""
    tok = cur.peek()
    if tok is None:
        return None

    verb = tok.value.upper()

    if verb == "MOVE":
        return _parse_move(cur)
    elif verb == "COMPUTE":
        return _parse_compute(cur)
    elif verb == "ADD":
        return _parse_add(cur)
    elif verb == "SUBTRACT":
        return _parse_subtract(cur)
    elif verb == "MULTIPLY":
        return _parse_multiply(cur)
    elif verb == "DIVIDE":
        return _parse_divide(cur)
    elif verb == "IF":
        return _parse_if(cur)
    elif verb == "PERFORM":
        return _parse_perform(cur)
    elif verb == "DISPLAY":
        return _parse_display(cur)
    elif verb == "ACCEPT":
        return _parse_accept(cur)
    elif verb == "STOP":
        return _parse_stop(cur)
    elif verb == "CALL":
        cur.advance()  # consume CALL
        raise UnsupportedFeatureError("CALL", tok.line)
    elif verb == "END-IF":
        # Consumed by _parse_if; if we encounter it here it's a stray token
        return None
    elif verb == "ELSE":
        # Consumed by _parse_if; stray
        return None
    else:
        cur.advance()
        raise UnsupportedFeatureError(verb, tok.line)


# ---------------------------------------------------------------------------
# Individual statement parsers
# ---------------------------------------------------------------------------


def _parse_move(cur: _Cursor) -> Move:
    cur.expect("MOVE")
    src = _parse_operand(cur)
    cur.expect("TO")
    dst = _expect_name(cur)
    return Move(src=src, dst=dst)


def _parse_compute(cur: _Cursor) -> Compute:
    cur.expect("COMPUTE")
    dst = _expect_name(cur)
    rounded = False
    if cur.matches("ROUNDED"):
        cur.advance()
        rounded = True
    cur.expect_type(TokenType.EQ, what="'='")
    expr = _parse_expr(cur)
    return Compute(dst=dst, expr=expr, rounded=rounded)


def _parse_add(cur: _Cursor) -> Add | AddGiving:
    cur.expect("ADD")
    a = _parse_operand(cur)
    cur.expect("TO")
    b = _parse_operand(cur)
    if cur.matches("GIVING"):
        cur.advance()
        dst = _expect_name(cur)
        return AddGiving(a=a, b=b, dst=dst)
    # b must be a VarRef (identifier) for ADD src TO dst
    if not isinstance(b, VarRef):
        line, col = cur.current_location()
        raise ParseError("ADD ... TO destination must be a variable name", line, col)
    return Add(src=a, dst=b.name)


def _parse_subtract(cur: _Cursor) -> Subtract | SubtractGiving:
    cur.expect("SUBTRACT")
    a = _parse_operand(cur)
    cur.expect("FROM")
    b = _parse_operand(cur)
    if cur.matches("GIVING"):
        cur.advance()
        dst = _expect_name(cur)
        return SubtractGiving(a=a, b=b, dst=dst)
    if not isinstance(b, VarRef):
        line, col = cur.current_location()
        raise ParseError("SUBTRACT ... FROM destination must be a variable name", line, col)
    return Subtract(src=a, dst=b.name)


def _parse_multiply(cur: _Cursor) -> Multiply:
    cur.expect("MULTIPLY")
    a = _parse_operand(cur)
    cur.expect("BY")
    b = _parse_operand(cur)
    cur.expect("GIVING")
    dst = _expect_name(cur)
    return Multiply(a=a, b=b, dst=dst)


def _parse_divide(cur: _Cursor) -> DivideGiving:
    cur.expect("DIVIDE")
    dividend = _parse_operand(cur)
    cur.expect("BY")
    divisor = _parse_operand(cur)
    cur.expect("GIVING")
    dst = _expect_name(cur)
    return DivideGiving(dividend=dividend, divisor=divisor, dst=dst)


def _parse_if(cur: _Cursor) -> IfStmt:
    cur.expect("IF")
    condition = _parse_condition(cur)

    then_stmts: list[Statement] = []
    else_stmts: list[Statement] = []

    # Parse then-branch statements
    while not cur.eof():
        v = cur.peek_value()
        if v in ("ELSE", "END-IF"):
            break
        stmt = _parse_statement(cur)
        if stmt is not None:
            then_stmts.append(stmt)
        # Consume period if present (intra-IF sentence delimiter)
        if cur.match_type(TokenType.PERIOD):
            break  # period terminates the whole IF statement in classic COBOL
        # NOTE: we don't consume period here — END-IF handles that

    if cur.matches("ELSE"):
        cur.advance()
        while not cur.eof():
            v = cur.peek_value()
            if v == "END-IF":
                break
            stmt = _parse_statement(cur)
            if stmt is not None:
                else_stmts.append(stmt)
            if cur.match_type(TokenType.PERIOD):
                break

    if cur.matches("END-IF"):
        cur.advance()

    return IfStmt(
        condition=condition,
        then_stmts=tuple(then_stmts),
        else_stmts=tuple(else_stmts),
    )


def _parse_perform(cur: _Cursor) -> PerformParagraph | PerformUntil | PerformTimes:
    cur.expect("PERFORM")

    # Inline PERFORM ... UNTIL / PERFORM ... TIMES needs a paragraph name first
    # Paragraph name is an identifier or keyword
    name_tok = cur.peek()
    if name_tok is None:
        line, col = cur.current_location()
        raise ParseError("Expected paragraph name after PERFORM", line, col)

    if name_tok.type not in (TokenType.IDENTIFIER, TokenType.KEYWORD):
        line, col = name_tok.line, name_tok.col
        raise ParseError(
            f"Expected paragraph name after PERFORM, got {name_tok.value!r}",
            line,
            col,
        )

    para_name = cur.advance().value.upper()

    if cur.matches("UNTIL"):
        cur.advance()
        condition = _parse_condition(cur)
        body: list[Statement] = [PerformParagraph(name=para_name)]
        return PerformUntil(condition=condition, body=tuple(body))

    if cur.matches("TIMES"):
        cur.advance()
        # Already consumed the count token before TIMES; para_name is actually
        # the count in some forms — but in COBOL "PERFORM PARA-NAME N TIMES",
        # para_name is the paragraph and N is next.
        # Wait: "PERFORM PAYROLL-LOOP EMP-COUNT TIMES" — para_name="PAYROLL-LOOP",
        # and EMP-COUNT was already consumed as para_name in the wrong slot.
        # We need to re-interpret: the token we consumed was the paragraph name,
        # but TIMES immediately follows without a count — that means the paragraph
        # was misidentified.  Actually the grammar is:
        #   PERFORM <para> <count> TIMES
        # At this point we've consumed <para> as para_name, and we're seeing TIMES
        # without having consumed <count>.  So we look one step back.
        # Actually when we got here, we consumed para_name and then peeked TIMES.
        # That means <count> was consumed as para_name incorrectly only if the
        # sequence is PERFORM <count> TIMES (without a paragraph name) — but
        # our samples use PERFORM <para> <count> TIMES.
        # Let me re-read: "PERFORM PAYROLL-LOOP EMP-COUNT TIMES"
        #   After PERFORM: next = PAYROLL-LOOP (identifier) → consumed as para_name
        #   Then peek = EMP-COUNT (identifier), not TIMES
        #   Then peek = TIMES → so the flow goes to the count-token branch below.
        # So TIMES immediately after para_name means <count> was actually consumed
        # as para_name (e.g. "PERFORM 3 TIMES" — but 3 is INT_LITERAL so won't
        # reach here). This case is unusual; treat para_name as count.
        count: Operand = VarRef(name=para_name)
        body2: list[Statement] = []
        return PerformTimes(count=count, body=tuple(body2))

    # Check if the NEXT token is an operand followed by TIMES
    # i.e. PERFORM <para> <count> TIMES
    if not cur.eof():
        peek = cur.peek()
        assert peek is not None
        # Is the upcoming sequence <something> TIMES ?
        if _lookahead_is_times(cur):
            count = _parse_operand(cur)
            cur.expect("TIMES")
            body3: list[Statement] = [PerformParagraph(name=para_name)]
            return PerformTimes(count=count, body=tuple(body3))

    # Plain PERFORM <paragraph>
    return PerformParagraph(name=para_name)


def _lookahead_is_times(cur: _Cursor) -> bool:
    """Return True if the next two tokens look like <operand> TIMES."""
    pos = cur._pos
    tokens = cur._tokens
    if pos >= len(tokens):
        return False
    # Acceptable count operands: INT_LITERAL, DECIMAL_LITERAL, IDENTIFIER
    if tokens[pos].type in (TokenType.INT_LITERAL, TokenType.DECIMAL_LITERAL, TokenType.IDENTIFIER):
        if pos + 1 < len(tokens) and tokens[pos + 1].value.upper() == "TIMES":
            return True
    return False


def _parse_display(cur: _Cursor) -> Display:
    cur.expect("DISPLAY")
    operands: list[Operand] = []
    while not cur.eof():
        if _at_statement_boundary(cur):
            break
        operands.append(_parse_operand(cur))
    return Display(operands=tuple(operands))


def _parse_accept(cur: _Cursor) -> Accept:
    cur.expect("ACCEPT")
    target = _expect_name(cur)
    return Accept(target=target)


def _parse_stop(cur: _Cursor) -> StopRun:
    cur.expect("STOP")
    cur.expect("RUN")
    return StopRun()


# ---------------------------------------------------------------------------
# Operand and expression parsers
# ---------------------------------------------------------------------------


def _at_statement_boundary(cur: _Cursor) -> bool:
    """True if the current position looks like the start of a new statement or structural token."""
    tok = cur.peek()
    if tok is None:
        return True
    if tok.type == TokenType.PERIOD:
        return True
    if tok.type == TokenType.KEYWORD:
        v = tok.value.upper()
        # COBOL verbs and structural keywords
        return v in {
            "MOVE", "COMPUTE", "ADD", "SUBTRACT", "MULTIPLY", "DIVIDE",
            "IF", "ELSE", "END-IF", "PERFORM", "DISPLAY", "ACCEPT", "STOP",
            "CALL", "IDENTIFICATION", "DATA", "PROCEDURE", "ENVIRONMENT",
            "WORKING-STORAGE", "SECTION", "DIVISION",
        }
    return False


def _parse_operand(cur: _Cursor) -> Operand:
    """Parse a single operand (VarRef, NumLit, or StrLit)."""
    tok = cur.peek()
    if tok is None:
        line, col = cur.current_location()
        raise ParseError("Expected operand, got EOF", line, col)

    if tok.type == TokenType.INT_LITERAL:
        cur.advance()
        return NumLit(value=Decimal(tok.value))

    if tok.type == TokenType.DECIMAL_LITERAL:
        cur.advance()
        return NumLit(value=Decimal(tok.value))

    if tok.type == TokenType.STRING_LITERAL:
        cur.advance()
        # Strip surrounding double quotes
        return StrLit(value=tok.value[1:-1])

    if tok.type in (TokenType.IDENTIFIER, TokenType.KEYWORD):
        cur.advance()
        return VarRef(name=tok.value.upper())

    raise ParseError(
        f"Expected operand, got {tok.type.name} ({tok.value!r})",
        tok.line,
        tok.col,
    )


def _parse_expr(cur: _Cursor) -> Expr:
    """Parse an arithmetic expression (supports +, -, *, / with left-to-right precedence)."""
    return _parse_additive(cur)


def _parse_additive(cur: _Cursor) -> Expr:
    left = _parse_multiplicative(cur)
    while cur.match_type(TokenType.PLUS, TokenType.MINUS):
        op_tok = cur.advance()
        op = "+" if op_tok.type == TokenType.PLUS else "-"
        right = _parse_multiplicative(cur)
        left = BinOp(op=op, left=left, right=right)  # type: ignore[arg-type]
    return left


def _parse_multiplicative(cur: _Cursor) -> Expr:
    left = _parse_unary(cur)
    while cur.match_type(TokenType.STAR, TokenType.SLASH):
        op_tok = cur.advance()
        op = "*" if op_tok.type == TokenType.STAR else "/"
        right = _parse_unary(cur)
        left = BinOp(op=op, left=left, right=right)  # type: ignore[arg-type]
    return left


def _parse_unary(cur: _Cursor) -> Expr:
    if cur.match_type(TokenType.MINUS):
        cur.advance()
        expr = _parse_primary(cur)
        return UnaryMinus(expr=expr)
    return _parse_primary(cur)


def _parse_primary(cur: _Cursor) -> Expr:
    tok = cur.peek()
    if tok is None:
        line, col = cur.current_location()
        raise ParseError("Expected expression, got EOF", line, col)

    if tok.type == TokenType.LPAREN:
        cur.advance()
        expr = _parse_expr(cur)
        cur.expect_type(TokenType.RPAREN, what="')'")
        return expr

    # Operand-shaped token
    return _parse_operand(cur)


# ---------------------------------------------------------------------------
# Condition parser
# ---------------------------------------------------------------------------


def _parse_condition(cur: _Cursor) -> Condition:
    return _parse_or_condition(cur)


def _parse_or_condition(cur: _Cursor) -> Condition:
    left = _parse_and_condition(cur)
    while cur.matches("OR"):
        cur.advance()
        right = _parse_and_condition(cur)
        left = OrCondition(left=left, right=right)
    return left


def _parse_and_condition(cur: _Cursor) -> Condition:
    left = _parse_not_condition(cur)
    while cur.matches("AND"):
        cur.advance()
        right = _parse_not_condition(cur)
        left = AndCondition(left=left, right=right)
    return left


def _parse_not_condition(cur: _Cursor) -> Condition:
    if cur.matches("NOT"):
        cur.advance()
        inner = _parse_compare(cur)
        return NotCondition(inner=inner)
    return _parse_compare(cur)


def _parse_compare(cur: _Cursor) -> Condition:
    left = _parse_operand(cur)
    op_tok = cur.peek()
    if op_tok is None or op_tok.type not in _COMPARISON_OPS:
        line, col = cur.current_location()
        got_desc = repr(op_tok.value) if op_tok else "EOF"
        raise ParseError(
            f"Expected comparison operator, got {got_desc}",
            line,
            col,
        )
    cur.advance()
    op = _COMPARISON_OPS[op_tok.type]
    right = _parse_operand(cur)
    return Compare(left=left, op=op, right=right)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _expect_name(cur: _Cursor) -> str:
    """Consume an IDENTIFIER or KEYWORD and return its uppercased text."""
    tok = cur.peek()
    if tok is None:
        line, col = cur.current_location()
        raise ParseError("Expected identifier, got EOF", line, col)
    if tok.type not in (TokenType.IDENTIFIER, TokenType.KEYWORD):
        raise ParseError(
            f"Expected identifier, got {tok.type.name} ({tok.value!r})",
            tok.line,
            tok.col,
        )
    cur.advance()
    return tok.value.upper()
