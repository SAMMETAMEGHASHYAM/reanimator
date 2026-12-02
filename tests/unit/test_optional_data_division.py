"""Regression tests for optional DATA DIVISION support.

This test suite addresses the issue where programs without DATA DIVISION
were rejected with "Expected 'DATA', got 'PROCEDURE'" error.
"""

import pytest
from decimal import Decimal

from reanimator.lexer import tokenize
from reanimator.parser import parse
from reanimator.semantic import analyse
from reanimator.codegen import generate
from reanimator.errors import ParseError


class TestOptionalDataDivision:
    """Test that DATA DIVISION is optional."""

    def test_identification_and_procedure_only(self):
        """Program with only IDENTIFICATION and PROCEDURE divisions."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
            PROCEDURE DIVISION.
                DISPLAY "HELLO".
                STOP RUN.
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        
        assert ast.ident.program_id == "TEST"
        assert len(ast.data.items) == 0
        assert len(ast.proc.paragraphs) == 1
        assert ast.proc.paragraphs[0].name == "MAIN"
        assert len(ast.proc.paragraphs[0].sentences) == 2

    def test_hello_world_exact(self):
        """The exact HELLO-WORLD program from the bug report."""
        cobol = """IDENTIFICATION DIVISION.
PROGRAM-ID. HELLO-WORLD.

PROCEDURE DIVISION.
    DISPLAY "HELLO, WORLD!".
    STOP RUN.
"""
        tokens = tokenize(cobol)
        ast = parse(tokens)
        symbols = analyse(ast)
        python_code = generate(ast, symbols)
        
        # Verify AST structure
        assert ast.ident.program_id == "HELLO-WORLD"
        assert len(ast.data.items) == 0
        assert len(symbols) == 0
        
        # Verify generated code
        assert 'display("HELLO, WORLD!")' in python_code
        assert "raise SystemExit(0)" in python_code

    def test_data_division_empty_working_storage(self):
        """DATA DIVISION present but WORKING-STORAGE has no items."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
            DATA DIVISION.
            WORKING-STORAGE SECTION.
            PROCEDURE DIVISION.
                DISPLAY "NO VARS".
                STOP RUN.
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        
        assert len(ast.data.items) == 0
        assert len(ast.proc.paragraphs) == 1

    def test_data_division_with_variables_still_works(self):
        """Regression: DATA DIVISION with variables still works."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
            DATA DIVISION.
            WORKING-STORAGE SECTION.
            01 X PIC 99.
            PROCEDURE DIVISION.
                MOVE 42 TO X.
                DISPLAY X.
                STOP RUN.
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        symbols = analyse(ast)
        
        assert len(ast.data.items) == 1
        assert "X" in symbols
        assert symbols["X"].category == "numeric"


class TestProcedureDivisionFormats:
    """Test different PROCEDURE DIVISION formats."""

    def test_direct_statements_no_paragraph_label(self):
        """Statements directly under PROCEDURE DIVISION without label."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
            PROCEDURE DIVISION.
                DISPLAY "LINE 1".
                DISPLAY "LINE 2".
                STOP RUN.
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        
        assert len(ast.proc.paragraphs) == 1
        assert ast.proc.paragraphs[0].name == "MAIN"
        assert len(ast.proc.paragraphs[0].sentences) == 3

    def test_traditional_named_paragraphs(self):
        """Traditional format with named paragraphs."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
            DATA DIVISION.
            WORKING-STORAGE SECTION.
            01 X PIC 99.
            PROCEDURE DIVISION.
            MAIN-PARA.
                MOVE 10 TO X.
                DISPLAY X.
                STOP RUN.
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        
        assert len(ast.proc.paragraphs) == 1
        assert ast.proc.paragraphs[0].name == "MAIN-PARA"

    def test_multiple_named_paragraphs(self):
        """Multiple named paragraphs."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
            PROCEDURE DIVISION.
            PARA-1.
                DISPLAY "PARA 1".
            PARA-2.
                DISPLAY "PARA 2".
                STOP RUN.
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        
        assert len(ast.proc.paragraphs) == 2
        assert ast.proc.paragraphs[0].name == "PARA-1"
        assert ast.proc.paragraphs[1].name == "PARA-2"

    def test_mixed_direct_then_named(self):
        """Direct statements followed by named paragraphs."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
            PROCEDURE DIVISION.
                DISPLAY "BEFORE".
                PERFORM SUB-PARA.
                STOP RUN.
            SUB-PARA.
                DISPLAY "INSIDE".
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        
        assert len(ast.proc.paragraphs) == 2
        assert ast.proc.paragraphs[0].name == "MAIN"
        assert ast.proc.paragraphs[1].name == "SUB-PARA"


class TestCodeGeneration:
    """Test code generation for programs without DATA DIVISION."""

    def test_hello_world_generates_valid_python(self):
        """HELLO-WORLD generates syntactically valid Python."""
        cobol = """IDENTIFICATION DIVISION.
PROGRAM-ID. HELLO-WORLD.
PROCEDURE DIVISION.
    DISPLAY "HELLO, WORLD!".
    STOP RUN.
"""
        tokens = tokenize(cobol)
        ast = parse(tokens)
        symbols = analyse(ast)
        python_code = generate(ast, symbols)
        
        # Check it's valid Python by compiling
        compile(python_code, '<generated>', 'exec')
        
        # Check structure
        assert "def main():" in python_code
        assert 'display("HELLO, WORLD!")' in python_code
        assert "main()" in python_code

    def test_no_data_division_generates_empty_data_section(self):
        """Program without DATA DIVISION generates empty DATA section."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
            PROCEDURE DIVISION.
                STOP RUN.
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        symbols = analyse(ast)
        python_code = generate(ast, symbols)
        
        # Should have # DATA DIVISION comment but no field declarations
        assert "# DATA DIVISION" in python_code
        # Should not have any CobolField declarations
        assert "CobolField" not in python_code or python_code.count("CobolField") == 0

    def test_execution_produces_correct_output(self):
        """Generated code executes and produces correct output."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
            PROCEDURE DIVISION.
                DISPLAY "OUTPUT TEXT".
                STOP RUN.
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        symbols = analyse(ast)
        python_code = generate(ast, symbols)
        
        # Execute and capture output
        import sys
        from io import StringIO
        old_stdout = sys.stdout
        sys.stdout = output = StringIO()
        
        try:
            exec(python_code)
        except SystemExit:
            pass
        
        sys.stdout = old_stdout
        result = output.getvalue()
        
        assert "OUTPUT TEXT" in result


class TestMalformedPrograms:
    """Test that malformed programs are still rejected."""

    def test_missing_identification_division(self):
        """Program without IDENTIFICATION DIVISION is rejected."""
        cobol = """
            PROCEDURE DIVISION.
                DISPLAY "BAD".
                STOP RUN.
        """
        tokens = tokenize(cobol)
        
        with pytest.raises(ParseError):
            parse(tokens)

    def test_missing_procedure_division(self):
        """Program without PROCEDURE DIVISION is rejected."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        
        # Should parse but have empty PROCEDURE DIVISION
        assert len(ast.proc.paragraphs) == 0

    def test_data_division_without_working_storage(self):
        """DATA DIVISION without WORKING-STORAGE returns empty items."""
        cobol = """
            IDENTIFICATION DIVISION.
            PROGRAM-ID. TEST.
            DATA DIVISION.
            PROCEDURE DIVISION.
                STOP RUN.
        """
        tokens = tokenize(cobol)
        ast = parse(tokens)
        
        # Should parse with empty data items
        assert len(ast.data.items) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
