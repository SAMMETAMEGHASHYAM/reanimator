"""Regression tests for PIC A (alphabetic) field support.

This test suite addresses the issue where PIC A fields were incorrectly
treated as numeric instead of alphanumeric, causing them to be initialized
with Decimal(0) instead of an empty string.
"""

import pytest
from decimal import Decimal

from reanimator.lexer import tokenize
from reanimator.parser import parse
from reanimator.semantic import analyse, decode_pic, PicField
from reanimator.codegen import generate


class TestPicADecoding:
    """Test that PIC A fields are correctly decoded as alphanumeric."""

    def test_pic_a_simple(self):
        """PIC A should be decoded as alphanumeric with 1 char."""
        pic = decode_pic("A")
        assert pic.category == "alphanumeric"
        assert pic.max_chars == 1
        assert pic.digits == 0
        assert pic.decimals == 0

    def test_pic_a_with_count(self):
        """PIC A(25) should be decoded as alphanumeric with 25 chars."""
        pic = decode_pic("A(25)")
        assert pic.category == "alphanumeric"
        assert pic.max_chars == 25
        assert pic.digits == 0
        assert pic.decimals == 0

    def test_pic_a_various_counts(self):
        """Test various PIC A counts."""
        for count in [1, 5, 10, 25, 50, 100]:
            pic = decode_pic(f"A({count})")
            assert pic.category == "alphanumeric", f"A({count}) should be alphanumeric"
            assert pic.max_chars == count, f"A({count}) should have {count} chars"

    def test_pic_x_still_works(self):
        """PIC X should still work as before."""
        pic = decode_pic("X(25)")
        assert pic.category == "alphanumeric"
        assert pic.max_chars == 25

    def test_pic_9_still_numeric(self):
        """PIC 9 should still be numeric."""
        pic = decode_pic("9(5)")
        assert pic.category == "numeric"
        assert pic.digits == 5
        assert pic.decimals == 0


class TestPicACodeGeneration:
    """Test that PIC A fields generate correct Python initialization."""

    def test_pic_a_initialized_to_empty_string(self):
        """PIC A fields should initialize to empty string, not Decimal(0)."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
            DATA DIVISION.
            WORKING-STORAGE SECTION.
            01 WS-NAME PIC A(25).
            PROCEDURE DIVISION.
            MAIN-PARA.
                STOP RUN.
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        symbols = analyse(ast)
        python_code = generate(ast, symbols)

        # Check symbol table
        assert "WS-NAME" in symbols
        assert symbols["WS-NAME"].category == "alphanumeric"
        assert symbols["WS-NAME"].max_chars == 25

        # Check generated code
        assert 'ws_name = CobolField(PicField(\'alphanumeric\', 0, 0, False, 25), "")' in python_code
        assert 'Decimal(0)' not in python_code.split('\n')[python_code.find('ws_name')][:100]

    def test_mixed_pic_types(self):
        """Test program with mixed PIC A, X, and 9 fields."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
            DATA DIVISION.
            WORKING-STORAGE SECTION.
            01 WS-ALPHA-NAME  PIC A(25).
            01 WS-ALNUM-CODE  PIC X(10).
            01 WS-NUM-AGE     PIC 99.
            PROCEDURE DIVISION.
            MAIN-PARA.
                STOP RUN.
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        symbols = analyse(ast)
        python_code = generate(ast, symbols)

        # Check symbol table
        assert symbols["WS-ALPHA-NAME"].category == "alphanumeric"
        assert symbols["WS-ALPHA-NAME"].max_chars == 25

        assert symbols["WS-ALNUM-CODE"].category == "alphanumeric"
        assert symbols["WS-ALNUM-CODE"].max_chars == 10

        assert symbols["WS-NUM-AGE"].category == "numeric"
        assert symbols["WS-NUM-AGE"].digits == 2

        # Check generated code has correct initializations
        assert 'ws_alpha_name = CobolField(PicField(\'alphanumeric\', 0, 0, False, 25), "")' in python_code
        assert 'ws_alnum_code = CobolField(PicField(\'alphanumeric\', 0, 0, False, 10), "")' in python_code
        assert 'ws_num_age = CobolField(PicField(\'numeric\', 2, 0, False, 2), Decimal(0))' in python_code


class TestPicNumericPrecision:
    """Test that PIC 9 V positions are correctly handled."""

    def test_pic_9_2_v_99(self):
        """PIC 9(2)V99 should have 4 total digits, 2 decimal places."""
        pic = decode_pic("9(2)V99")
        assert pic.category == "numeric"
        assert pic.digits == 4
        assert pic.decimals == 2

    def test_pic_9_3_v_99(self):
        """PIC 9(3)V99 should have 5 total digits, 2 decimal places."""
        pic = decode_pic("9(3)V99")
        assert pic.category == "numeric"
        assert pic.digits == 5
        assert pic.decimals == 2

    def test_pic_9_5_v_99(self):
        """PIC 9(5)V99 should have 7 total digits, 2 decimal places."""
        pic = decode_pic("9(5)V99")
        assert pic.category == "numeric"
        assert pic.digits == 7
        assert pic.decimals == 2

    def test_pic_9_4_v_99(self):
        """PIC 9(4)V99 should have 6 total digits, 2 decimal places."""
        pic = decode_pic("9(4)V99")
        assert pic.category == "numeric"
        assert pic.digits == 6
        assert pic.decimals == 2

    def test_pic_99_v_9(self):
        """PIC 99V9 should have 3 total digits, 1 decimal place."""
        pic = decode_pic("99V9")
        assert pic.category == "numeric"
        assert pic.digits == 3
        assert pic.decimals == 1


class TestPayrollSample:
    """Test the complete payroll COBOL program compiles correctly."""

    def test_payroll_compiles(self):
        """The payroll sample should compile without errors."""
        with open("samples/payroll.cob", "r") as f:
            cobol = f.read()

        tokens = tokenize(cobol)
        ast = parse(tokens)
        symbols = analyse(ast)
        python_code = generate(ast, symbols)

        # Verify all expected symbols exist
        expected_symbols = [
            ("EMP-COUNT", 2, 0),
            ("HOURS", 3, 1),
            ("RATE", 6, 2),
            ("GROSS", 8, 2),
            ("TAX", 7, 2),
            ("NET", 8, 2),
            ("TOTAL-NET", 10, 2),
        ]

        for name, expected_digits, expected_decimals in expected_symbols:
            assert name in symbols, f"Symbol {name} not found"
            assert symbols[name].category == "numeric"
            assert symbols[name].digits == expected_digits, \
                f"{name} should have {expected_digits} digits, got {symbols[name].digits}"
            assert symbols[name].decimals == expected_decimals, \
                f"{name} should have {expected_decimals} decimals, got {symbols[name].decimals}"

        # Verify python code contains the entry point
        assert "def main_para():" in python_code
        assert "def payroll_loop():" in python_code
        assert "main_para()" in python_code

    def test_payroll_contains_expected_operations(self):
        """The payroll sample should contain expected COBOL operations."""
        with open("samples/payroll.cob", "r") as f:
            cobol = f.read()

        tokens = tokenize(cobol)
        ast = parse(tokens)
        symbols = analyse(ast)
        python_code = generate(ast, symbols)

        # Check that generated code contains expected operations
        assert "accept(emp_count" in python_code  # ACCEPT EMP-COUNT
        assert "MOVE 0 TO TOTAL-NET" in cobol.upper()
        assert "total_net.assign" in python_code  # MOVE generates assign
        assert "PERFORM PAYROLL-LOOP" in cobol.upper()
        assert "for _ in range(int(emp_count" in python_code  # PERFORM N TIMES
        assert "COMPUTE GROSS ROUNDED" in cobol.upper()
        assert "quantize" in python_code  # ROUNDED generates quantize
        assert "display" in python_code  # DISPLAY


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
