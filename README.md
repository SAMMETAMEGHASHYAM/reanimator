# REANIMATOR

[![CI Pipeline](https://github.com/SAMMETAMEGHASHYAM/reanimator/actions/workflows/ci.yml/badge.svg)](https://github.com/SAMMETAMEGHASHYAM/reanimator/actions/workflows/ci.yml)
[![Deploy](https://github.com/SAMMETAMEGHASHYAM/reanimator/actions/workflows/deploy.yml/badge.svg)](https://github.com/SAMMETAMEGHASHYAM/reanimator/actions/workflows/deploy.yml)
[![Production](https://img.shields.io/badge/production-live-brightgreen)](https://reanimator-x95m.onrender.com)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**COBOL to Python Translator with Automated Equivalence Verification**

Reanimator translates a defined subset of COBOL into readable, maintainable Python code and proves equivalence by running both implementations against thousands of property-based test inputs, using GnuCOBOL (`cobc`) as the ground truth reference.

🌐 **[Try it live](https://reanimator-x95m.onrender.com)** | 📊 **[Audit Report](MASTER_AUDIT_REPORT.md)** | 🚀 **Production Ready**

---

**COBOL to Python Translator with Automated Equivalence Verification**

Reanimator translates a defined subset of COBOL into readable, maintainable Python code and proves equivalence by running both implementations against thousands of property-based test inputs, using GnuCOBOL (`cobc`) as the ground truth reference.

---

## 🎯 Problem Statement

Legacy COBOL systems power critical infrastructure in finance, government, and enterprise, but:

- **Talent shortage**: COBOL expertise is rapidly declining
- **Modernization risk**: Manual rewrites introduce bugs and behavioral drift
- **Testing gaps**: Traditional test suites cannot guarantee equivalence across all edge cases
- **Business continuity**: Organizations need to migrate without disrupting operations

Reanimator addresses these challenges by:

1. **Automated translation** from COBOL to Python with deterministic output
2. **Property-based equivalence verification** using Hypothesis to generate thousands of test cases
3. **GnuCOBOL reference**: All behavior is validated against the actual COBOL compiler, not a specification
4. **Counterexample-driven debugging**: When mismatches occur, Hypothesis shrinks inputs to minimal failing cases

---

## ✨ Features

### Core Translation Engine
- **Lexical analysis** with COBOL-specific tokenization (free-format source)
- **Recursive descent parser** producing a typed AST
- **Semantic analysis** with symbol table and type checking
- **Code generation** to idiomatic Python using `decimal.Decimal` for COBOL numeric semantics
- **Runtime library** implementing COBOL field behaviors (truncation, rounding, alignment)

### Equivalence Verification
- **Property-based testing** with Hypothesis generating input vectors
- **Automatic shrinking** to minimal counterexamples on failure
- **Empirical probe suite** documenting 17 edge-case behaviors of GnuCOBOL 3.2
- **Compile-once optimization**: COBOL binary is compiled once and reused across all test examples
- **Result types**: `Ok` (zero mismatches across N examples) or `Mismatch` (with shrunk counterexample)

### Web Interface
- **React + TypeScript** frontend with real-time translation
- **FastAPI** backend with `/translate` and `/check` endpoints
- **Sample programs**: Three demonstration programs (interest calculator, payroll, ledger)
- **Live equivalence checking** with configurable example counts (1–500)
- **Mismatch visualization**: Side-by-side comparison of COBOL vs Python outputs

### Supported COBOL Subset

**Data Division**:
- `PIC 9`, `PIC S9`, `PIC X` (integers, signed integers, alphanumeric)
- `PIC V` (implied decimal point)
- Example: `PIC 9(5)V99` = 5 integer digits, 2 fractional digits

**Procedure Division**:
- `MOVE` (with decimal alignment and truncation)
- `COMPUTE` (with `ROUNDED` modifier)
- `ADD`, `SUBTRACT`, `MULTIPLY`, `DIVIDE GIVING`
- `IF` / `ELSE` / `END-IF`
- `PERFORM UNTIL` (pre-test loop)
- `PERFORM n TIMES`
- `PERFORM <paragraph>`
- `ACCEPT` (stdin input)
- `DISPLAY` (stdout output)
- `STOP RUN`

**Unsupported** (rejected with friendly errors):
- File I/O (`READ`, `WRITE`, `OPEN`, `CLOSE`)
- `CALL` (external program invocation)
- Tables / arrays (`OCCURS`)
- String manipulation (`STRING`, `UNSTRING`, `INSPECT`)

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         REANIMATOR                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  COBOL Source                                                   │
│       │                                                         │
│       ▼                                                         │
│  ┌─────────┐    ┌─────────┐    ┌──────────┐    ┌──────────┐  │
│  │  Lexer  │───▶│ Parser  │───▶│ Semantic │───▶│ Codegen  │  │
│  └─────────┘    └─────────┘    └──────────┘    └──────────┘  │
│       │              │               │                │        │
│    Tokens          AST         Symbol Table      Python Code   │
│                                                                 │
│  ┌────────────────────────────────────────────────────────┐   │
│  │          Equivalence Engine (Hypothesis)               │   │
│  ├────────────────────────────────────────────────────────┤   │
│  │  1. Compile COBOL with cobc -x (once)                  │   │
│  │  2. Generate N input vectors (Hypothesis strategy)     │   │
│  │  3. Run COBOL binary and Python module in parallel     │   │
│  │  4. Compare stdout outputs                             │   │
│  │  5. Result: Ok | Mismatch(counterexample)              │   │
│  └────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌────────────────────────────────────────────────────────┐   │
│  │            FastAPI Backend + React Frontend            │   │
│  │  POST /translate    POST /check    GET /healthz        │   │
│  └────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

**Pipeline Flow**:
1. **Lexer** (`reanimator/lexer.py`) tokenizes COBOL source
2. **Parser** (`reanimator/parser.py`) builds AST with typed nodes (`ast_nodes.py`)
3. **Semantic Analyzer** (`reanimator/semantic.py`) validates references and types
4. **Code Generator** (`reanimator/codegen.py`) emits Python using runtime library
5. **Runtime** (`reanimator/runtime.py`) implements `CobolField` with `Decimal` precision
6. **Equivalence Engine** (`reanimator/equivalence.py`) orchestrates Hypothesis testing
7. **Strategies** (`reanimator/strategies.py`) generate COBOL-compatible inputs

---

## 🛠️ Technology Stack

**Backend**:
- Python 3.12
- FastAPI (async HTTP API)
- pytest + Hypothesis (testing + property-based verification)
- GnuCOBOL 3.2 (`cobc` compiler)
- `decimal.Decimal` (COBOL numeric semantics, no floats)

**Frontend**:
- React 18
- TypeScript
- Vite (build tool)

**Deployment**:
- Docker (multi-stage build)
- Render (production hosting)

---

## 📦 Installation

### Prerequisites

- **Python 3.12+**
- **GnuCOBOL 3.2+** (`cobc` command available on PATH)
- **Node.js 18+** (for frontend development)
- **Docker** (optional, for containerized deployment)

### macOS (Homebrew)

```bash
brew install gnucobol
brew install python@3.12
brew install node
```

### Ubuntu/Debian

```bash
sudo apt-get update
sudo apt-get install -y gnucobol python3.12 python3-pip nodejs npm
```

### Verify GnuCOBOL

```bash
cobc --version
# Expected: cobc (GnuCOBOL) 3.2.0 or higher
```

---

## 🚀 Local Setup

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/reanimator.git
cd reanimator
```

### 2. Backend Setup

```bash
# Install Python dependencies
pip install -r requirements.txt

# Run tests
pytest tests/ -v

# Start the API server
uvicorn reanimator.api:app --reload --port 8000
```

The API will be available at `http://localhost:8000`.

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start dev server (proxies API requests to localhost:8000)
npm run dev
```

The frontend will be available at `http://localhost:5173`.

---

## 🐳 Docker

### Build and Run

```bash
# Build and start the container (serves both frontend and backend)
docker compose up --build

# Run in detached mode
docker compose up --build -d

# View logs
docker compose logs -f

# Stop
docker compose down
```

The application will be available at `http://localhost:8000`.

### Docker Architecture

The `Dockerfile` uses a **multi-stage build**:

1. **Backend stage**: Installs GnuCOBOL, Python dependencies, and copies reanimator module
2. **Frontend stage**: Node.js Alpine image builds the React app with Vite
3. **Final stage**: Python 3.12 slim with GnuCOBOL, copies compiled backend and frontend dist

The final image is ~400MB and runs as a non-root user (`app`).

---

## 🧪 Testing

### Run All Tests

```bash
pytest tests/ -v
```

**Test suite**:
- **Unit tests** (`tests/unit/`): 180+ tests covering lexer, parser, semantic, codegen, runtime, strategies
- **Integration tests** (`tests/integration/`): API, equivalence engine, sample programs
- **Probe tests** (`tests/probe/`): 17 tests documenting GnuCOBOL edge-case behaviors

### Run Specific Test Suites

```bash
# Unit tests only
pytest tests/unit/ -v

# Integration tests (requires cobc)
pytest tests/integration/ -v

# Probe tests (empirical GnuCOBOL behavior)
pytest tests/probe/ -v

# Skip slow integration tests
pytest tests/ -v --ignore=tests/integration/test_samples.py
```

### Test a Sample Program

```bash
# Translate interest.cob to Python
python3 -c "
from pathlib import Path
from reanimator.lexer import tokenize
from reanimator.parser import parse
from reanimator.semantic import analyse
from reanimator.codegen import generate

src = Path('samples/interest.cob').read_text()
tokens = tokenize(src)
ast = parse(tokens)
symbols = analyse(ast)
python = generate(ast, symbols)
print(python)
"

# Check equivalence (2000 examples)
python3 -c "
from pathlib import Path
from reanimator.equivalence import check

src = Path('samples/interest.cob').read_text()
result = check(src, max_examples=2000)
print(result)
"
```

---

## 📡 API Reference

### `POST /translate`

Translate COBOL source to Python.

**Request**:
```json
{
  "source": "IDENTIFICATION DIVISION.\nPROGRAM-ID. HELLO.\n..."
}
```

**Response** (200):
```json
{
  "python": "import sys\nfrom decimal import Decimal\n..."
}
```

**Error** (422):
```json
{
  "error": "Unsupported feature: CALL statement at line 12"
}
```

### `POST /check`

Verify equivalence between COBOL and Python.

**Request**:
```json
{
  "source": "...",
  "max_examples": 300
}
```

**Response** (200, success):
```json
{
  "result": "ok"
}
```

**Response** (200, mismatch):
```json
{
  "result": "mismatch",
  "inputs": ["5", "10"],
  "cobc_stdout": "015\n",
  "python_stdout": "15\n"
}
```

**Error** (422):
```json
{
  "error": "Parse error: unexpected token at line 7"
}
```

### `GET /healthz`

Health check endpoint (used by Docker HEALTHCHECK and load balancers).

**Response** (200):
```json
{
  "status": "ok"
}
```

---

## 🌐 Deployment

### Render (Production)

1. **Push to GitHub**: Ensure your repository is on GitHub
2. **Connect to Render**:
   - Go to https://render.com
   - Create a new **Web Service**
   - Connect your GitHub repository
   - Render will auto-detect `render.yaml`
3. **Deploy**: Render will build the Docker image and deploy automatically

**Environment Variables** (optional):
- `FRONTEND_ORIGIN`: Set to your frontend domain if deploying frontend separately

**Health Check**: Render uses `/healthz` endpoint (configured in `render.yaml`)

### Manual Deployment

For other platforms (Heroku, Railway, Fly.io):

1. Build the Docker image:
   ```bash
   docker build -t reanimator .
   ```

2. Run the container:
   ```bash
   docker run -p 8000:8000 reanimator
   ```

3. Configure the platform to:
   - Use the Docker image
   - Expose port 8000
   - Set health check to `/healthz`

---

## ⚠️ Limitations

### Language Subset
- Only a **subset of COBOL** is supported (see "Supported COBOL Subset" above)
- File I/O, tables, and string manipulation are not implemented
- Nested programs and subprograms are not supported

### Numeric Precision
- Uses Python `Decimal` for COBOL numeric types
- Matches GnuCOBOL 3.2 behavior as documented in `tests/probe/probe_findings.md`
- May diverge from other COBOL compilers (IBM, Micro Focus)

### Performance
- **Translation**: Near-instant for programs < 1000 lines
- **Equivalence checking**: 2000 examples takes ~60–90 seconds (depends on program complexity)
- Not optimized for production-scale workloads

### Security
- **No input sanitization for COBOL source**: Only parser-validated COBOL reaches `cobc`
- **Subprocess execution**: `cobc` and compiled binaries run in temporary directories
- **No authentication**: API endpoints are public (suitable for demo/proof-of-concept)

---

## 🔮 Future Improvements

### Language Features
- [ ] File I/O (`READ`, `WRITE`, `OPEN`, `CLOSE`)
- [ ] Tables and arrays (`OCCURS`, subscripting)
- [ ] String manipulation (`STRING`, `UNSTRING`, `INSPECT`)
- [ ] `CALL` with parameter marshalling
- [ ] Nested programs (`END PROGRAM`)
- [ ] `EVALUATE` (COBOL's switch/case)

### Equivalence Engine
- [ ] Parallel execution of test examples
- [ ] Stateful testing (multi-step programs)
- [ ] Trace visualization (step-by-step comparison)
- [ ] Custom Hypothesis strategies per program

### Tooling
- [ ] CLI tool (`reanimator translate input.cob -o output.py`)
- [ ] VSCode extension with syntax highlighting
- [ ] Batch translation of entire codebases
- [ ] Migration report generation

### Production Readiness
- [ ] Authentication and rate limiting
- [ ] Caching of translation results
- [ ] Streaming output for long-running checks
- [ ] Kubernetes deployment configuration

---

## 📚 Documentation

- **[KIRO_USAGE.md](KIRO_USAGE.md)**: AI-assisted development methodology
- **[tasks.md](.kiro/specs/core-translator/tasks.md)**: Complete implementation task list (27 tasks)
- **[probe_findings.md](tests/probe/probe_findings.md)**: GnuCOBOL edge-case behavior documentation

---

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Write tests for new functionality
4. Ensure all tests pass (`pytest tests/ -v`)
5. Commit changes (`git commit -m 'Add amazing feature'`)
6. Push to the branch (`git push origin feature/amazing-feature`)
7. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgments

- **GnuCOBOL Project**: Open-source COBOL compiler used as the reference implementation
- **Hypothesis**: Property-based testing framework powering equivalence verification
- **FastAPI**: Modern Python web framework
- **React Team**: Frontend framework

---

## 📧 Contact

- **GitHub**: [https://github.com/YOUR_USERNAME/reanimator](https://github.com/YOUR_USERNAME/reanimator)
- **Issues**: [https://github.com/YOUR_USERNAME/reanimator/issues](https://github.com/YOUR_USERNAME/reanimator/issues)

---

**Built with ❤️ and property-based testing**
