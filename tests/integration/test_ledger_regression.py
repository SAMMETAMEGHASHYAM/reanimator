"""Regression: ledger with TXN-COUNT=10 but short input must match cobc.

Found by property-based equivalence testing: cobc's ACCEPT continues with
blank data at end of input, while the translated Python once raised EOFError.
"""

import os
import subprocess
import tempfile
from pathlib import Path

from reanimator.codegen import generate
from reanimator.lexer import tokenize
from reanimator.parser import parse
from reanimator.semantic import analyse

ROOT = Path(__file__).resolve().parents[2]


def test_ledger_exhausted_input_matches_cobc():
    src = (ROOT / "samples" / "ledger.cob").read_text()
    ast = parse(tokenize(src))
    py = generate(ast, analyse(ast))

    stdin = "10\n" + "0\n" * 8

    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "ledger.cob").write_text(src)
        (d / "ledger.py").write_text(py)

        subprocess.run(["cobc", "-x", "-free", "ledger.cob", "-o", "ledger"],
                       cwd=d, check=True, timeout=60)

        c = subprocess.run([str(d / "ledger")], input=stdin,
                           capture_output=True, text=True, timeout=10)

        p = subprocess.run(["python3", str(d / "ledger.py")], input=stdin,
                           capture_output=True, text=True, timeout=10,
                           env=dict(os.environ, PYTHONPATH=str(ROOT)))

    assert p.returncode == 0, p.stderr
    assert c.stdout == p.stdout
