"""Reanimator Runtime Library (R-RT).

Implements COBOL field semantics for the generated Python programs:
- CobolField: wraps a PicField, handles MOVE/COMPUTE assignment rules,
  DISPLAY formatting, and ACCEPT parsing.
- display(): writes a field's display representation (or a plain string)
  to stdout.
- accept(): reads a raw input line into a CobolField.

No float is used anywhere; all arithmetic uses decimal.Decimal.

Key probe rulings applied (from tests/probe/probe_findings.md):
  Probe 1  — Numeric ACCEPT for integer-only PIC: left-truncation.
  Probe 2  — Numeric DISPLAY: zero-padded, explicit decimal point.
  Probe 3  — MOVE integer overflow: high-order truncation (keep low digits).
  Probe 4  — MOVE decimal alignment.
  Probe 5  — ROUNDED: decimal.ROUND_HALF_UP.
  Probe 7  — Alphanumeric DISPLAY: right-padded with spaces.
  Probe 8  — Signed numeric DISPLAY: leading +/-.
  Probe 10 — Alphanumeric ACCEPT: left-truncation (keep first max_chars).
  Probe 11a/b/c/d — Numeric ACCEPT: decimal-point input, negative (abs),
                    non-numeric/empty to 0.
  Probe 12 — COMPUTE overflow: high-order truncation, no error.
  Probe 13 — MOVE negative to unsigned: absolute value.
  Probe 15a/b — Numeric ACCEPT short input: right-aligned / zero-padded.
  Probe 16a/b — DIVIDE/COMPUTE by zero: field left unchanged,
                CobolDivisionByZero raised for caller to catch.
  Probe 17a-g — Numeric ACCEPT algorithm:
                - Integer-only fields: left-truncation of raw digits.
                - V-fields, no dot in input: right-align integer digits,
                  fraction = 0.
                - V-fields, dot in input: parse as decimal, align at dot.
"""

from __future__ import annotations

import sys
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import Union

from reanimator.errors import CobolDivisionByZero
from reanimator.semantic import PicField


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _align_numeric(value: Decimal, pic: PicField) -> Decimal:
    """Align *value* to the integer/decimal widths defined by *pic*.

    Rules:
    - Integer part: keep only the rightmost `int_digits` digits
      (high-order truncation).
    - Fractional part: truncate or zero-pad to exactly `dec_digits` digits.
    - For unsigned fields: use absolute value.
    """
    int_digits = pic.digits - pic.decimals
    dec_digits = pic.decimals

    # Unsigned fields: strip sign.
    if not pic.signed:
        value = abs(value)

    # Quantize to the correct number of decimal places (truncate, no rounding).
    if dec_digits > 0:
        quant = Decimal(10) ** -dec_digits
        # Use ROUND_DOWN so we truncate rather than round during assignment.
        value = value.quantize(quant, rounding="ROUND_DOWN")
    else:
        # Integer field: truncate any fractional part.
        value = value.to_integral_value(rounding="ROUND_DOWN")

    # High-order truncation of the integer part.
    # Reconstruct: separate sign, integer digits, and fractional digits.
    is_negative = value < 0
    abs_value = abs(value)

    # Express as a plain decimal string to manipulate digits directly.
    plain = format(abs_value, "f")  # avoids scientific notation

    if "." in plain:
        int_str, frac_str = plain.split(".")
    else:
        int_str = plain
        frac_str = ""

    # Truncate integer part to int_digits (keep rightmost digits).
    int_str = int_str.zfill(int_digits)[-int_digits:] if int_digits > 0 else ""

    # Build the resulting Decimal.
    frac_str = frac_str.ljust(dec_digits, "0")[:dec_digits]

    if dec_digits > 0:
        result_str = f"{int_str}.{frac_str}"
    else:
        result_str = int_str if int_str else "0"

    result = Decimal(result_str)
    if is_negative and pic.signed:
        result = -result

    return result


# ---------------------------------------------------------------------------
# CobolField
# ---------------------------------------------------------------------------


class CobolField:
    """A runtime COBOL field backed by a :class:`~reanimator.semantic.PicField`."""

    def __init__(
        self,
        pic: PicField,
        initial: Union[Decimal, str] = Decimal(0),
    ) -> None:
        self._pic = pic
        # Assign through the normal rules so the initial value is normalised.
        self.assign(initial)

    # ------------------------------------------------------------------
    # assign — MOVE / arithmetic result store
    # ------------------------------------------------------------------

    def assign(self, value: Union[Decimal, str, int]) -> None:
        """Store *value* into this field, applying PIC alignment rules."""
        pic = self._pic

        if pic.category == "alphanumeric":
            # Convert to str, left-truncate to max_chars, right-pad with spaces.
            s = str(value)
            s = s[: pic.max_chars]
            self._value: Union[Decimal, str] = s
            return

        # Numeric field — coerce value to Decimal.
        if isinstance(value, str):
            value = value.strip()
            try:
                dec = Decimal(value)
            except InvalidOperation:
                dec = Decimal(0)
        elif isinstance(value, int):
            dec = Decimal(value)
        else:
            dec = value  # already Decimal

        self._value = _align_numeric(dec, pic)

    # ------------------------------------------------------------------
    # as_decimal — numeric access
    # ------------------------------------------------------------------

    def as_decimal(self) -> Decimal:
        """Return the stored value as a :class:`~decimal.Decimal`.

        For alphanumeric fields, attempt conversion; return 0 on failure.
        """
        if self._pic.category == "alphanumeric":
            try:
                return Decimal(str(self._value).strip())
            except InvalidOperation:
                return Decimal(0)
        assert isinstance(self._value, Decimal)
        return self._value

    # ------------------------------------------------------------------
    # display_str — DISPLAY formatting
    # ------------------------------------------------------------------

    def display_str(self) -> str:
        """Return the string that DISPLAY would emit for this field.

        Probe 2:  Unsigned numeric 9(p)V9(q) — zero-padded, explicit '.'.
        Probe 7:  Alphanumeric X(n)          — right-padded with spaces.
        Probe 8:  Signed numeric S9(p)V9(q)  — leading +/-, zero-padded, '.'.
        """
        pic = self._pic

        if pic.category == "alphanumeric":
            s = str(self._value)
            return s.ljust(pic.max_chars)

        # Numeric
        assert isinstance(self._value, Decimal)
        dec = self._value
        int_digits = pic.digits - pic.decimals
        dec_digits = pic.decimals

        is_negative = dec < 0
        abs_dec = abs(dec)

        # Format absolute value as a fixed-point string.
        if dec_digits > 0:
            quant = Decimal(10) ** -dec_digits
            abs_dec = abs_dec.quantize(quant, rounding=ROUND_HALF_UP)
            plain = format(abs_dec, "f")
            if "." in plain:
                int_str, frac_str = plain.split(".")
            else:
                int_str = plain
                frac_str = ""
            int_str = int_str.zfill(int_digits)
            frac_str = frac_str.ljust(dec_digits, "0")[:dec_digits]
            numeric_str = f"{int_str}.{frac_str}"
        else:
            abs_dec = abs_dec.to_integral_value(rounding=ROUND_HALF_UP)
            int_str = format(abs_dec, "f").split(".")[0]
            int_str = int_str.zfill(int_digits)
            numeric_str = int_str

        if pic.signed:
            sign_char = "-" if is_negative else "+"
            return f"{sign_char}{numeric_str}"

        return numeric_str

    # ------------------------------------------------------------------
    # value property — read-only access to the raw stored value
    # ------------------------------------------------------------------

    @property
    def value(self) -> Union[Decimal, str]:
        """The raw stored value (Decimal for numeric, str for alphanumeric)."""
        return self._value


# ---------------------------------------------------------------------------
# display()
# ---------------------------------------------------------------------------


def display(field: "CobolField | str") -> None:
    """Write the display string of *field* followed by a newline to stdout."""
    if isinstance(field, CobolField):
        sys.stdout.write(field.display_str() + "\n")
    else:
        sys.stdout.write(str(field) + "\n")


# ---------------------------------------------------------------------------
# accept()
# ---------------------------------------------------------------------------


def accept(field: CobolField, raw: str) -> None:
    """Parse *raw* (newline already stripped) into *field*.

    Implements the full set of probe rulings for ACCEPT:

    Alphanumeric (Probe 10):
        Left-truncation — keep first max_chars characters.

    Numeric — integer-only field, no dot in input (Probes 1, 15a):
        Left-truncate to integer_digits chars, right-align (zero-pad left).

    Numeric — V-field, no dot in input (Probes 17a/b):
        Right-align the raw digit string into the integer portion; fraction=0.

    Numeric — any field, dot in input (Probes 11a, 15c/d, 17c):
        Parse as a decimal value, align on the decimal point.

    Negative input into unsigned field (Probe 11b):
        Take absolute value.

    Non-numeric / empty input (Probes 11c/d):
        Store 0.

    Signed fields (Probes 11e/f, 17g/h/i):
        Consume leading sign prefix first, then apply digit rules.
    """
    pic = field._pic

    # ---- Alphanumeric -------------------------------------------------
    if pic.category == "alphanumeric":
        s = raw[: pic.max_chars]
        field._value = s
        return

    # ---- Numeric ------------------------------------------------------
    int_digits = pic.digits - pic.decimals   # digits left of implied decimal
    dec_digits = pic.decimals

    # Determine sign from the input prefix.
    s = raw.strip()
    if not s:
        field.assign(Decimal(0))
        return

    is_negative = False
    if s.startswith("-"):
        is_negative = True
        s = s[1:]
    elif s.startswith("+"):
        s = s[1:]

    if not s:
        field.assign(Decimal(0))
        return

    if "." in s:
        # Input contains a decimal point — parse as a true decimal value.
        try:
            dec = Decimal(s)
        except InvalidOperation:
            field.assign(Decimal(0))
            return

        if is_negative:
            dec = -dec

        # For unsigned fields, take absolute value.
        if not pic.signed:
            dec = abs(dec)

        field.assign(dec)
        return

    # No decimal point in input — only digits (and maybe spaces).
    digits_only = "".join(c for c in s if c.isdigit())

    if not digits_only:
        field.assign(Decimal(0))
        return

    if dec_digits == 0:
        # Integer-only field: left-truncation (keep first int_digits chars).
        # Probe 1, 15a, 17d/e/f
        truncated = digits_only[:int_digits]
        int_val = int(truncated) if truncated else 0
        dec = Decimal(int_val)
    else:
        # V-field, no dot: right-align integer digits, fraction = 0.
        # Probe 17a/b: cobc takes the rightmost int_digits from the raw string.
        truncated = digits_only[-int_digits:] if len(digits_only) >= int_digits else digits_only
        int_val = int(truncated) if truncated else 0
        dec = Decimal(int_val)

    if is_negative:
        dec = -dec

    if not pic.signed:
        dec = abs(dec)

    field.assign(dec)


def read_line() -> str:
    """Read one stdin line; at end of input return "" like GnuCOBOL's ACCEPT."""
    try:
        return input()
    except EOFError:
        return ""
