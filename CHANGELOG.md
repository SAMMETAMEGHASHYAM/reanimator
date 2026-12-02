# Changelog

All notable changes to REANIMATOR will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Comprehensive CI/CD pipeline with GitHub Actions
- Automated testing on every push and pull request
- Production deployment smoke tests
- Performance monitoring scheduled every 6 hours
- Comprehensive CONTRIBUTING.md guide
- Pull request template
- Bug report and feature request issue templates
- Development Makefile with common tasks
- Test performance analysis script
- Enhanced .gitignore and .gitattributes
- README badges showing CI status and production deployment
- Master engineering audit report

### Fixed
- Made DATA DIVISION optional (supports programs with only PROCEDURE DIVISION)
- PIC A field handling (treats as alphanumeric, not numeric)
- Production timeout issues with fast test suite configuration

### Changed
- Updated README with CI/CD badges and production links
- Optimized test suite for CI/CD (fast tests run in ~5s total)

## [1.0.0] - 2024-01-XX

### Added
- Initial release of REANIMATOR
- COBOL lexer with tokenization
- Recursive descent parser producing typed AST
- Semantic analysis with symbol table
- Python code generation with Decimal precision
- Property-based equivalence verification using Hypothesis
- FastAPI backend with /translate and /check endpoints
- React + TypeScript frontend
- Docker deployment configuration
- Production deployment on Render
- Sample COBOL programs (HELLO-WORLD, interest, payroll, ledger)

### Supported COBOL Subset
- Data types: PIC 9, S9, V, X, A
- Statements: MOVE, COMPUTE (with ROUNDED), ADD, SUBTRACT, MULTIPLY, DIVIDE GIVING
- Control flow: IF/ELSE, PERFORM UNTIL, PERFORM n TIMES, PERFORM paragraph
- I/O: DISPLAY, ACCEPT
- Termination: STOP RUN

### Known Limitations
- No file I/O support (READ, WRITE, OPEN, CLOSE)
- No external program calls (CALL)
- No EVALUATE statement
- No table operations (OCCURS, INDEXED BY)
- Property-based tests have high execution time overhead

---

## Release Process

1. Update version in `pyproject.toml`
2. Update this CHANGELOG.md
3. Create git tag: `git tag -a v1.0.0 -m "Release v1.0.0"`
4. Push tag: `git push origin v1.0.0`
5. GitHub Actions will automatically deploy to production
6. Verify deployment at https://reanimator-x95m.onrender.com

## Version Numbering

- **Major** (1.x.x): Breaking changes to API or supported COBOL subset
- **Minor** (x.1.x): New features, new COBOL statements supported
- **Patch** (x.x.1): Bug fixes, performance improvements, documentation
