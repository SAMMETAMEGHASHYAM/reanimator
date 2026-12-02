"""Command-line interface for REANIMATOR COBOL-to-Python translator."""

from __future__ import annotations

import sys
from pathlib import Path

from reanimator.codegen import generate
from reanimator.lexer import tokenize
from reanimator.parser import parse
from reanimator.semantic import analyse


def main() -> None:
    """Translate COBOL source file to Python."""
    if len(sys.argv) != 2:
        print("Usage: python -m reanimator <cobol_file>", file=sys.stderr)
        print("", file=sys.stderr)
        print("Example:", file=sys.stderr)
        print("  python -m reanimator samples/HELLO-WORLD.cob", file=sys.stderr)
        sys.exit(1)
    
    cobol_path = Path(sys.argv[1])
    
    if not cobol_path.exists():
        print(f"Error: File not found: {cobol_path}", file=sys.stderr)
        sys.exit(1)
    
    try:
        # Read COBOL source
        cobol_source = cobol_path.read_text()
        
        # Lexical analysis
        tokens = tokenize(cobol_source)
        
        # Parsing
        ast = parse(tokens)
        
        # Semantic analysis
        symbols = analyse(ast)
        
        # Code generation
        python_code = generate(ast, symbols)
        
        # Output to stdout
        print(python_code)
    
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
