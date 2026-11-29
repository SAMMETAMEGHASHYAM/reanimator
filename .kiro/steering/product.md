# Product

Reanimator resurrects legacy COBOL: it translates a defined subset of COBOL into readable Python and proves equivalence by running both on thousands of generated inputs against the GnuCOBOL (`cobc`) reference, showing zero mismatches or a minimal counterexample.

## Supported Subset

- **Data types:** `PIC 9`, `S9`, `V`, `X` fields
- **Statements:** `MOVE`, `COMPUTE` (with `ROUNDED`), `ADD`, `SUBTRACT`, `MULTIPLY`, `DIVIDE GIVING`
- **Control flow:** `IF`/`ELSE`, `PERFORM UNTIL`, `PERFORM n TIMES`, `PERFORM <paragraph>`
- **I/O:** `DISPLAY`, `ACCEPT`
- **Termination:** `STOP RUN`

## Unsupported Features

Any COBOL construct outside the subset above must be rejected with a friendly, descriptive error message. The user should never see a silent failure or a cryptic crash.

## Non-Goals

- Full COBOL language support
- File I/O (`READ`, `WRITE`, `OPEN`, `CLOSE`)
- `CALL` (external program invocation)
