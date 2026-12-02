# Security Policy

## Supported Versions

REANIMATOR is currently in active development. Security updates are provided for the latest version on the `main` branch.

| Version | Supported          |
| ------- | ------------------ |
| main    | :white_check_mark: |
| < 1.0   | :x:                |

## Security Model

### Threat Model

REANIMATOR processes user-provided COBOL source code and:
1. Parses it into an Abstract Syntax Tree (AST)
2. Generates Python code
3. Optionally compiles the COBOL with GnuCOBOL and runs equivalence tests

### Known Security Considerations

#### 🔴 HIGH RISK: Arbitrary Code Execution via Generated Python

**Risk**: Generated Python code is returned to the user but NOT automatically executed by the system. However, users who run the generated Python in their own environments should treat it as potentially unsafe.

**Mitigation**:
- Generated Python is NOT executed by the backend
- Users should review generated code before running it
- Consider running generated code in sandboxed environments
- Generated code should only perform COBOL-equivalent operations (arithmetic, I/O)

**Future Enhancement**: Add Python AST validation to ensure generated code only uses whitelisted operations.

#### 🟡 MEDIUM RISK: GnuCOBOL Compilation Security

**Risk**: When users request equivalence checking, the backend compiles user-provided COBOL with `cobc`. Malicious COBOL code could potentially exploit:
- Buffer overflows in COBOL compiler
- File system operations in COBOL programs
- Resource exhaustion (infinite loops, memory allocation)

**Current Mitigations**:
- Only parser-accepted COBOL is compiled (grammar validation first)
- Compilation runs with 60-second timeout
- COBOL file I/O statements (READ, WRITE, OPEN, CLOSE) are not supported by the parser
- CALL statements (external program invocation) are not supported

**Additional Recommendations**:
- Run equivalence checking in isolated containers or VMs
- Implement resource limits (CPU, memory, disk)
- Consider sandboxing `cobc` execution (e.g., using `bubblewrap`, `firejail`, or Docker)

#### 🟢 LOW RISK: Denial of Service via Parser

**Risk**: Maliciously crafted COBOL input could cause the parser to hang or consume excessive resources.

**Current Mitigations**:
- Parser uses recursive descent with explicit token consumption
- FastAPI enforces request timeouts
- No known exponential-time parsing behaviors

**Monitoring**: Track parser execution time and reject requests exceeding threshold.

#### 🟢 LOW RISK: Dependency Vulnerabilities

**Risk**: Python dependencies (FastAPI, Hypothesis, etc.) may have security vulnerabilities.

**Current Mitigations**:
- Dependencies pinned in `pyproject.toml`
- GitHub Dependabot enabled for automated vulnerability alerts
- CI pipeline runs `safety check` on every push

**Recommendation**: Run `pip-audit` or `safety check` regularly.

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub issues.**

Instead, please report them via:
- **Email**: [Add maintainer email here]
- **GitHub Security Advisories**: https://github.com/SAMMETAMEGHASHYAM/reanimator/security/advisories/new

Please include:
1. **Description**: Clear description of the vulnerability
2. **Impact**: What could an attacker achieve?
3. **Reproduction**: Step-by-step instructions to reproduce
4. **Suggested Fix**: If you have ideas for mitigation

### Response Timeline

- **Initial Response**: Within 48 hours
- **Status Update**: Within 7 days
- **Fix Timeline**: Depends on severity
  - Critical: 1-7 days
  - High: 7-30 days
  - Medium: 30-90 days
  - Low: Best effort

## Security Best Practices for Users

### For Production Deployments

1. **Sandbox Equivalence Checking**:
   ```bash
   # Run equivalence checking in Docker container
   docker run --rm --network none --cpus 1 --memory 512m \
     reanimator:latest python -m reanimator.verifier input.cob
   ```

2. **Review Generated Code**:
   ```python
   # Always inspect generated Python before running
   result = requests.post("/translate", json={"cobol_code": cobol_src})
   python_code = result.json()["python_code"]
   print(python_code)  # REVIEW THIS
   # exec(python_code)  # Only after manual review
   ```

3. **Input Validation**:
   ```python
   # Limit input size
   MAX_COBOL_SIZE = 100_000  # 100KB
   if len(cobol_code) > MAX_COBOL_SIZE:
       raise ValueError("COBOL input too large")
   ```

4. **Rate Limiting**:
   - Implement rate limiting on the `/translate` and `/check` endpoints
   - Consider per-user quotas for equivalence checking

5. **Monitoring**:
   - Log all translation and equivalence check requests
   - Monitor for unusual patterns (large inputs, repeated failures, timing attacks)

### For Development

1. **Never commit secrets**:
   ```bash
   # Use environment variables
   export DATABASE_URL="postgresql://..."
   
   # Add .env to .gitignore
   echo ".env" >> .gitignore
   ```

2. **Keep dependencies updated**:
   ```bash
   pip install --upgrade pip
   pip-audit  # Check for known vulnerabilities
   ```

3. **Run security scans**:
   ```bash
   bandit -r reanimator  # Static analysis for Python
   safety check          # Check dependencies
   ```

## Security Checklist for Contributors

- [ ] Does this PR introduce any new dependencies?
  - [ ] Are they from trusted sources?
  - [ ] Are they actively maintained?
  - [ ] Do they have known vulnerabilities?

- [ ] Does this PR handle user input?
  - [ ] Is input validated?
  - [ ] Are error messages safe (no stack traces leaking sensitive info)?
  - [ ] Are there limits on input size?

- [ ] Does this PR execute external commands?
  - [ ] Is command injection prevented?
  - [ ] Are there timeouts?
  - [ ] Are there resource limits?

- [ ] Does this PR handle secrets?
  - [ ] Are secrets never logged?
  - [ ] Are secrets never returned in API responses?
  - [ ] Are secrets never committed to git?

## Acknowledgments

We appreciate responsible disclosure from security researchers. Contributors who report valid security vulnerabilities will be acknowledged in our security advisories (unless they prefer to remain anonymous).

---

**Last Updated**: 2024-01-XX
**Version**: 1.0
