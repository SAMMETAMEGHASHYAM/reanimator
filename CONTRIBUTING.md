# Contributing to REANIMATOR

Thank you for your interest in contributing to REANIMATOR! This document provides guidelines and instructions for contributing to the project.

## 🏗️ Architecture Overview

REANIMATOR is a COBOL-to-Python translator with automated equivalence verification:

```
┌─────────────┐
│ COBOL Source│
└──────┬──────┘
       │
       ├─► Lexer ──► Tokens
       │
       ├─► Parser ──► AST
       │
       ├─► Semantic Analyzer ──► Symbol Table + Type Checking
       │
       ├─► Code Generator ──► Python Code
       │
       └─► Equivalence Verifier ──► Property-Based Testing vs GnuCOBOL
```

### Key Components

- **`reanimator/lexer.py`**: Tokenizes COBOL source code
- **`reanimator/parser.py`**: Builds Abstract Syntax Tree (AST)
- **`reanimator/semantic.py`**: Type checking and symbol resolution
- **`reanimator/codegen.py`**: Generates Python code from AST
- **`reanimator/runtime.py`**: COBOL field behaviors in Python
- **`reanimator/verifier.py`**: Property-based equivalence testing
- **`reanimator/api.py`**: FastAPI backend
- **`frontend/`**: React + TypeScript UI

## 🛠️ Development Setup

### Prerequisites

- Python 3.12+
- GnuCOBOL 3.2+ (`cobc` compiler)
- Node.js 18+ (for frontend)
- Docker (optional)

### Local Setup

```bash
# Clone repository
git clone https://github.com/SAMMETAMEGHASHYAM/reanimator.git
cd reanimator

# Install Python dependencies
pip install -e ".[dev]"

# Install GnuCOBOL (Ubuntu/Debian)
sudo apt-get install gnucobol

# Install GnuCOBOL (macOS)
brew install gnu-cobol

# Verify installation
cobc --version
pytest tests/unit/test_lexer.py -v
```

### Frontend Setup

```bash
cd frontend
npm install
npm run dev  # Development server on http://localhost:5173
npm run build  # Production build
```

## 🧪 Testing

### Test Structure

```
tests/
├── unit/                    # Fast unit tests (~0.2s total)
│   ├── test_lexer.py       # Tokenization tests
│   ├── test_parser.py      # AST construction tests
│   ├── test_semantic.py    # Type checking tests
│   ├── test_errors.py      # Error handling tests
│   └── test_properties.py  # Hypothesis property tests (slow)
├── integration/            # API and end-to-end tests
│   └── test_api.py        # FastAPI endpoint tests
└── probes/                # GnuCOBOL behavior documentation
    └── PROBE_*.cob        # Edge case examples
```

### Running Tests

```bash
# Fast core tests (recommended for development)
pytest tests/unit/test_lexer.py \
       tests/unit/test_parser.py \
       tests/unit/test_semantic.py \
       tests/unit/test_errors.py

# API tests
pytest tests/integration/test_api.py

# Property-based tests (slow - use sparingly)
pytest tests/unit/test_properties.py --hypothesis-seed=0

# Run all tests (may timeout on slow machines)
pytest
```

### Writing Tests

**Unit tests** should be fast (<10ms per test):

```python
def test_pic_9_field() -> None:
    """Test that PIC 9(3) creates a 3-digit numeric field."""
    code = """
        IDENTIFICATION DIVISION.
        PROGRAM-ID. TEST.
        DATA DIVISION.
        WORKING-STORAGE SECTION.
        01 NUM PIC 9(3).
    """
    ast = parse(code)
    # Assertions...
```

**Property-based tests** use Hypothesis:

```python
from hypothesis import given, strategies as st

@given(st.integers(min_value=0, max_value=999))
def test_pic_9_range(value: int) -> None:
    """Property: PIC 9(3) accepts 0-999."""
    # Generate COBOL code
    # Compile with GnuCOBOL
    # Compare Python output
```

## 🔍 Code Quality Standards

### Type Hints

All functions must have complete type annotations:

```python
# ✅ Good
def parse(source: str) -> ProgramNode:
    """Parse COBOL source into an AST."""
    ...

# ❌ Bad
def parse(source):
    ...
```

### Decimal Precision

**NEVER use `float`** for numeric operations. Always use `decimal.Decimal`:

```python
from decimal import Decimal

# ✅ Good
result = Decimal("123.45") + Decimal("67.89")

# ❌ Bad
result = 123.45 + 67.89  # Float precision issues!
```

### Function Size

Keep functions small and single-purpose:

```python
# ✅ Good - single responsibility
def _parse_move_statement() -> MoveNode:
    """Parse a MOVE statement."""
    ...

# ❌ Bad - does too much
def parse_statement():
    """Parse any statement."""
    if self.current == "MOVE":
        # 50 lines...
    elif self.current == "ADD":
        # 50 lines...
    # 500 lines total...
```

### Error Handling

Provide clear, actionable error messages:

```python
# ✅ Good
if pic_string[0] not in "9SXA":
    raise ParseError(
        f"Invalid PIC character '{pic_string[0]}' at line {line}. "
        f"Expected 9 (numeric), S (signed), X (alphanumeric), or A (alphabetic)."
    )

# ❌ Bad
if pic_string[0] not in "9SXA":
    raise Exception("Invalid PIC")
```

## 🚀 Contribution Workflow

### 1. Create a Feature Branch

```bash
git checkout -b feature/your-feature-name
```

### 2. Make Changes

- Follow the coding standards above
- Add tests for new functionality
- Update documentation if needed

### 3. Run Tests Locally

```bash
# Fast smoke test
pytest tests/unit/test_lexer.py tests/unit/test_parser.py

# Full test suite (if you have time)
pytest
```

### 4. Commit with Clear Messages

```bash
git add <files>
git commit -m "Add support for DIVIDE BY statement

- Implement _parse_divide_statement() in parser
- Add code generation for DIVIDE GIVING
- Add 15 unit tests covering edge cases
- Update COBOL_SUBSET.md with DIVIDE syntax"
```

### 5. Push and Create Pull Request

```bash
git push origin feature/your-feature-name
```

Then create a PR on GitHub with:
- **Title**: Brief summary (<70 chars)
- **Description**: 
  - What problem does this solve?
  - What approach did you take?
  - What testing did you perform?
  - Any known limitations?

### 6. Code Review

- Address reviewer feedback promptly
- Keep commits focused and logical
- Rebase on main if needed: `git rebase main`

## 📐 Extending COBOL Support

### Adding a New Statement

Example: Adding `INSPECT` statement support

**1. Update the grammar** (`parser.py`):

```python
def _parse_inspect_statement(self) -> InspectNode:
    """Parse: INSPECT field REPLACING ALL 'x' BY 'y'."""
    self._consume("INSPECT")
    field = self._consume("IDENTIFIER")
    self._consume("REPLACING")
    self._consume("ALL")
    old_char = self._consume("STRING")
    self._consume("BY")
    new_char = self._consume("STRING")
    return InspectNode(field, old_char, new_char)
```

**2. Add AST node** (`parser.py`):

```python
@dataclass
class InspectNode:
    field: str
    old_value: str
    new_value: str
```

**3. Add semantic checks** (`semantic.py`):

```python
def visit_InspectNode(self, node: InspectNode) -> None:
    # Verify field exists
    if node.field not in self.symbol_table:
        raise SemanticError(f"Undefined field: {node.field}")
    # Verify field is alphanumeric
    field_type = self.symbol_table[node.field]
    if not isinstance(field_type, AlphanumericType):
        raise SemanticError("INSPECT requires alphanumeric field")
```

**4. Add code generation** (`codegen.py`):

```python
def visit_InspectNode(self, node: InspectNode) -> str:
    return (
        f"{node.field}.value = "
        f"{node.field}.value.replace({node.old_value}, {node.new_value})"
    )
```

**5. Add tests** (`tests/unit/test_parser.py`, etc.):

```python
def test_inspect_statement() -> None:
    code = """
        IDENTIFICATION DIVISION.
        PROGRAM-ID. TEST.
        DATA DIVISION.
        WORKING-STORAGE SECTION.
        01 NAME PIC X(10).
        PROCEDURE DIVISION.
            INSPECT NAME REPLACING ALL 'A' BY 'B'.
    """
    ast = parse(code)
    assert isinstance(ast.procedure.statements[0], InspectNode)
```

**6. Update documentation** (`COBOL_SUBSET.md`):

```markdown
### INSPECT Statement

**Syntax**: `INSPECT field REPLACING ALL 'old' BY 'new'`

**Example**:
\`\`\`cobol
INSPECT NAME REPLACING ALL 'A' BY 'B'.
\`\`\`

**Limitations**: Only `REPLACING ALL` supported. `TALLYING` not yet implemented.
```

## 🐛 Debugging Tips

### Parser Issues

```bash
# Add debug prints to parser
python -m pdb -m reanimator samples/broken.cob

# Or use logging
export REANIMATOR_DEBUG=1
python -m reanimator samples/broken.cob
```

### Equivalence Mismatches

When property tests fail:

```python
# Hypothesis will shrink to minimal example
# Example output:
# Falsifying example: test_add_statement(
#     x=100,  # Minimal values that trigger the bug
#     y=200
# )
```

### Performance Profiling

```bash
python -m cProfile -o profile.stats -m reanimator samples/large.cob
python -m pstats profile.stats
# (Pstats) sort cumtime
# (Pstats) stats 10
```

## 📚 Resources

- **GnuCOBOL Manual**: https://gnucobol.sourceforge.io/doc/gnucobol.html
- **COBOL 85 Standard**: ANSI X3.23-1985
- **Hypothesis Documentation**: https://hypothesis.readthedocs.io/
- **FastAPI Documentation**: https://fastapi.tiangolo.com/
- **React Documentation**: https://react.dev/

## 📋 Checklist Before Submitting PR

- [ ] All tests pass locally
- [ ] New code has type hints
- [ ] New features have tests
- [ ] No `float` usage (only `Decimal`)
- [ ] Error messages are clear and actionable
- [ ] Documentation updated (if needed)
- [ ] Commit messages are descriptive
- [ ] Code follows existing style
- [ ] No security issues (checked with `bandit`)

## 🤝 Getting Help

- **GitHub Issues**: Report bugs or request features
- **GitHub Discussions**: Ask questions or propose ideas
- **Email**: maintainer contact (add if available)

## 📜 License

By contributing, you agree that your contributions will be licensed under the same license as the project (see LICENSE file).

---

**Thank you for contributing to REANIMATOR!** 🎉
