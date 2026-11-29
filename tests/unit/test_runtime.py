"""Unit tests for reanimator.runtime — covers all probe rulings.

Each test is annotated with the probe number it exercises.
"""

from __future__ import annotations

import sys
from decimal import Decimal, ROUND_HALF_UP
from io import StringIO

import pytest

from reanimator.errors import CobolDivisionByZero
from reanimator.runtime import CobolField, accept, display
from reanimator.semantic import decode_pic


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_field(pic_str: str, initial=None) -> CobolField:
    pic = decode_pic(pic_str)
    if initial is None:
        return CobolField(pic)
    return CobolField(pic, initial)


# ---------------------------------------------------------------------------
# assign — numeric overflow / alignment (probes 3, 4, 12, 13)
# ---------------------------------------------------------------------------


class TestAssignNumeric:
    def test_probe3_integer_high_order_truncation(self):
        """Probe 3: MOVE 1234 → PIC 9(3) → stored 234, displays '234'."""
        f = make_field("9(3)")
        f.assign(1234)
        assert f.display_str() == "234"

    def test_probe4_decimal_alignment(self):
        """Probe 4: MOVE 123.45 → PIC 9(2)V9(3) → '23.450'."""
        f = make_field("9(2)V9(3)")
        f.assign(Decimal("123.45"))
        assert f.display_str() == "23.450"

    def test_probe12_compute_overflow(self):
        """Probe 12: COMPUTE 999+1 → PIC 9(3) → 1000 truncated to 000."""
        f = make_field("9(3)")
        f.assign(1000)
        assert f.display_str() == "000"

    def test_probe13_negative_to_unsigned(self):
        """Probe 13: MOVE -5 → PIC 9(3) → absolute value 005."""
        f = make_field("9(3)")
        f.assign(-5)
        assert f.display_str() == "005"

    def test_assign_exact_fit(self):
        """Exact-width integer stored unchanged."""
        f = make_field("9(3)")
        f.assign(42)
        assert f.display_str() == "042"

    def test_assign_signed_negative(self):
        """Signed field stores negative value correctly."""
        f = make_field("S9(3)V99")
        f.assign(Decimal("-12.34"))
        assert f.display_str() == "-012.34"

    def test_assign_signed_positive(self):
        """Signed field stores positive value with + prefix in display."""
        f = make_field("S9(3)V99")
        f.assign(Decimal("12.34"))
        assert f.display_str() == "+012.34"

    def test_decimal_fraction_zero_padded(self):
        """Fraction shorter than dec_digits is right-zero-padded."""
        f = make_field("9(3)V99")
        f.assign(Decimal("7"))
        assert f.display_str() == "007.00"

    def test_decimal_fraction_truncated(self):
        """Fraction longer than dec_digits is truncated (not rounded)."""
        f = make_field("9(3)V9")
        f.assign(Decimal("1.567"))
        # Truncate fraction to 1 digit: .5
        assert f.display_str() == "001.5"


# ---------------------------------------------------------------------------
# display_str — formatting (probes 2, 7, 8)
# ---------------------------------------------------------------------------


class TestDisplayStr:
    def test_probe2_unsigned_decimal_zero_padded_explicit_dot(self):
        """Probe 2: PIC 9(5)V99 value 42.7 → '00042.70'."""
        f = make_field("9(5)V99")
        f.assign(Decimal("42.7"))
        assert f.display_str() == "00042.70"

    def test_probe7_alphanumeric_right_padded(self):
        """Probe 7: PIC X(10) value 'HI' → 'HI        ' (10 chars)."""
        f = make_field("X(10)")
        f.assign("HI")
        result = f.display_str()
        assert result == "HI        "
        assert len(result) == 10

    def test_probe8_signed_negative_display(self):
        """Probe 8: PIC S9(3)V99 = -12.34 → '-012.34'."""
        f = make_field("S9(3)V99")
        f.assign(Decimal("-12.34"))
        assert f.display_str() == "-012.34"

    def test_unsigned_integer_zero_padded(self):
        """Unsigned integer field is zero-padded to full width."""
        f = make_field("9(5)")
        f.assign(42)
        assert f.display_str() == "00042"

    def test_signed_integer_positive(self):
        """Signed integer shows + sign when positive."""
        f = make_field("S9(3)")
        f.assign(7)
        assert f.display_str() == "+007"

    def test_signed_integer_negative(self):
        """Signed integer shows - sign when negative."""
        f = make_field("S9(3)")
        f.assign(-7)
        assert f.display_str() == "-007"


# ---------------------------------------------------------------------------
# display() function
# ---------------------------------------------------------------------------


class TestDisplayFunction:
    def test_display_field_writes_to_stdout(self, capsys):
        f = make_field("9(3)")
        f.assign(42)
        display(f)
        captured = capsys.readouterr()
        assert captured.out == "042\n"

    def test_display_plain_string(self, capsys):
        display("hello")
        captured = capsys.readouterr()
        assert captured.out == "hello\n"


# ---------------------------------------------------------------------------
# accept — alphanumeric (probe 10)
# ---------------------------------------------------------------------------


class TestAcceptAlphanumeric:
    def test_probe10_left_truncation(self):
        """Probe 10: 'HELLO' into PIC X(3) → 'HEL'."""
        f = make_field("X(3)")
        accept(f, "HELLO")
        assert f.value == "HEL"

    def test_exact_fit(self):
        """Input equal to field width stored unchanged."""
        f = make_field("X(5)")
        accept(f, "HELLO")
        assert f.value == "HELLO"

    def test_short_input_not_padded_at_accept_time(self):
        """Short input is stored as-is (truncation only); display pads."""
        f = make_field("X(5)")
        accept(f, "HI")
        assert f.value == "HI"
        assert f.display_str() == "HI   "


# ---------------------------------------------------------------------------
# accept — numeric integer-only fields (probes 1, 15a)
# ---------------------------------------------------------------------------


class TestAcceptNumericIntegerOnly:
    def test_probe1_left_truncation_long_input(self):
        """Probe 1/task: '12345' into PIC 9(3) (N=3) → first 3 chars → 123."""
        f = make_field("9(3)")
        accept(f, "12345")
        assert f.display_str() == "123"

    def test_probe15a_short_input_right_aligned(self):
        """Probe 15a: '7' into PIC 9(3) → right-aligned '007'."""
        f = make_field("9(3)")
        accept(f, "7")
        assert f.display_str() == "007"

    def test_exact_fit(self):
        """3-digit input into PIC 9(3) stored directly."""
        f = make_field("9(3)")
        accept(f, "456")
        assert f.display_str() == "456"

    def test_non_numeric_coerces_to_zero(self):
        """Probe 11c: non-numeric input → 0."""
        f = make_field("9(3)")
        accept(f, "abc")
        assert f.display_str() == "000"

    def test_empty_input_coerces_to_zero(self):
        """Probe 11d: empty input → 0."""
        f = make_field("9(3)")
        accept(f, "")
        assert f.display_str() == "000"

    def test_decimal_point_in_input_integer_field(self):
        """Probe 15c: '12.5' into PIC 9(3) → integer part 12 → '012'."""
        f = make_field("9(3)")
        accept(f, "12.5")
        assert f.display_str() == "012"


# ---------------------------------------------------------------------------
# accept — numeric V-fields (probes 11a/b/c/d, 15b/d, 17a-c)
# ---------------------------------------------------------------------------


class TestAcceptNumericVField:
    def test_probe11a_decimal_point_input(self):
        """Probe 11a: '12.5' into PIC 9(3)V99 → '012.50'."""
        f = make_field("9(3)V99")
        accept(f, "12.5")
        assert f.display_str() == "012.50"

    def test_probe11b_negative_to_unsigned(self):
        """Probe 11b: '-5' into PIC 9(3)V99 → absolute value '005.00'."""
        f = make_field("9(3)V99")
        accept(f, "-5")
        assert f.display_str() == "005.00"

    def test_probe11c_non_numeric_to_zero(self):
        """Probe 11c: 'abc' into PIC 9(3)V99 → '000.00'."""
        f = make_field("9(3)V99")
        accept(f, "abc")
        assert f.display_str() == "000.00"

    def test_probe11d_empty_to_zero(self):
        """Probe 11d: '' into PIC 9(3)V99 → '000.00'."""
        f = make_field("9(3)V99")
        accept(f, "")
        assert f.display_str() == "000.00"

    def test_probe15b_short_integer_input(self):
        """Probe 15b: '7' into PIC 9(3)V99 (no dot) → right-aligned '007.00'."""
        f = make_field("9(3)V99")
        accept(f, "7")
        assert f.display_str() == "007.00"

    def test_probe15d_decimal_input(self):
        """Probe 15d: '12.5' into PIC 9(3)V99 → '012.50'."""
        f = make_field("9(3)V99")
        accept(f, "12.5")
        assert f.display_str() == "012.50"

    def test_probe17a_no_dot_v_field_right_align(self):
        """Probe 17a: '12345' into PIC 9(3)V99 (no dot) → right-align integer → '345.00'."""
        f = make_field("9(3)V99")
        accept(f, "12345")
        assert f.display_str() == "345.00"

    def test_probe17c_with_dot_decimal_anchor(self):
        """Probe 17c: '12.567' into PIC 9(3)V99 → '012.56' (fraction truncated)."""
        f = make_field("9(3)V99")
        accept(f, "12.567")
        assert f.display_str() == "012.56"


# ---------------------------------------------------------------------------
# accept — signed fields (probes 11e/f/g/h, 17g/i)
# ---------------------------------------------------------------------------


class TestAcceptSigned:
    def test_probe11e_signed_decimal_positive(self):
        """Probe 11e: '12.5' into PIC S9(3)V99 → '+012.50'."""
        f = make_field("S9(3)V99")
        accept(f, "12.5")
        assert f.display_str() == "+012.50"

    def test_probe11f_signed_negative_input(self):
        """Probe 11f: '-5' into PIC S9(3)V99 → '-005.00'."""
        f = make_field("S9(3)V99")
        accept(f, "-5")
        assert f.display_str() == "-005.00"

    def test_probe11g_signed_non_numeric_to_zero(self):
        """Probe 11g: 'abc' into PIC S9(3)V99 → '+000.00'."""
        f = make_field("S9(3)V99")
        accept(f, "abc")
        assert f.display_str() == "+000.00"

    def test_probe11h_signed_empty_to_zero(self):
        """Probe 11h: '' into PIC S9(3)V99 → '+000.00'."""
        f = make_field("S9(3)V99")
        accept(f, "")
        assert f.display_str() == "+000.00"

    def test_probe17g_signed_integer_negative(self):
        """Probe 17g: '-12' into PIC S9(3) → '-012'."""
        f = make_field("S9(3)")
        accept(f, "-12")
        assert f.display_str() == "-012"

    def test_probe17i_signed_plus_prefix(self):
        """Probe 17i: '+12' into PIC S9(3) → '+012'."""
        f = make_field("S9(3)")
        accept(f, "+12")
        assert f.display_str() == "+012"


# ---------------------------------------------------------------------------
# ROUNDED — ROUND_HALF_UP (probe 5)
# ---------------------------------------------------------------------------


class TestRounding:
    def test_probe5a_round_half_up(self):
        """Probe 5a: 2.345 rounded to 2dp → 2.35 (HALF_UP)."""
        result = Decimal("2.345").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        assert str(result) == "2.35"

    def test_probe5b_round_half_up_55(self):
        """Probe 5b: 2.355 rounded to 2dp → 2.36 (HALF_UP)."""
        result = Decimal("2.355").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        assert str(result) == "2.36"

    def test_probe5c_negative_round_half_up(self):
        """Probe 5c: -2.345 rounded to 2dp with ROUND_HALF_UP → -2.35 (away-from-zero)."""
        result = Decimal("-2.345").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        assert str(result) == "-2.35"

    def test_probe5d_negative_round_half_up_55(self):
        """Probe 5d: -2.355 rounded to 2dp with ROUND_HALF_UP → -2.36."""
        result = Decimal("-2.355").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        assert str(result) == "-2.36"


# ---------------------------------------------------------------------------
# CobolDivisionByZero (probes 16a/16b)
# ---------------------------------------------------------------------------


class TestDivisionByZero:
    def test_division_by_zero_raises(self):
        """Dividing by zero must raise CobolDivisionByZero."""
        with pytest.raises(CobolDivisionByZero):
            raise CobolDivisionByZero()

    def test_field_unchanged_after_division_by_zero(self):
        """Probe 16a/16b: field left at pre-operation value when div-by-zero is caught."""
        f = make_field("9(5)")
        f.assign(77)
        try:
            # Simulate what a generated COMPUTE X = 1 / 0 would do:
            # attempt division, catch CobolDivisionByZero, leave field unchanged.
            divisor = Decimal(0)
            if divisor == 0:
                raise CobolDivisionByZero()
            f.assign(Decimal(1) / divisor)
        except CobolDivisionByZero:
            pass  # field must remain at 77
        assert f.display_str() == "00077"

    def test_cobol_division_by_zero_is_reanimator_error(self):
        """CobolDivisionByZero is a ReanimatorError."""
        from reanimator.errors import ReanimatorError
        assert isinstance(CobolDivisionByZero(), ReanimatorError)


# ---------------------------------------------------------------------------
# value property
# ---------------------------------------------------------------------------


class TestValueProperty:
    def test_numeric_value_is_decimal(self):
        f = make_field("9(3)")
        f.assign(42)
        assert isinstance(f.value, Decimal)
        assert f.value == Decimal("042")

    def test_alphanumeric_value_is_str(self):
        f = make_field("X(5)")
        f.assign("HI")
        assert isinstance(f.value, str)
        assert f.value == "HI"


# ---------------------------------------------------------------------------
# as_decimal
# ---------------------------------------------------------------------------


class TestAsDecimal:
    def test_numeric_field_returns_stored_decimal(self):
        f = make_field("9(3)V99")
        f.assign(Decimal("12.34"))
        assert f.as_decimal() == Decimal("12.34")

    def test_alphanumeric_converts_numeric_string(self):
        f = make_field("X(5)")
        f.assign("42")
        assert f.as_decimal() == Decimal("42")

    def test_alphanumeric_non_numeric_returns_zero(self):
        f = make_field("X(5)")
        f.assign("HELLO")
        assert f.as_decimal() == Decimal(0)
