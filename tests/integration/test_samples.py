from pathlib import Path

import pytest

from reanimator.equivalence import Ok, check

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


@pytest.mark.parametrize("name", ["interest", "payroll", "ledger"])
def test_sample_is_equivalent_to_cobc(name):
    source = (SAMPLES / f"{name}.cob").read_text()
    result = check(source, max_examples=1000)
    assert isinstance(result, Ok), f"{name}: {result!r}"
