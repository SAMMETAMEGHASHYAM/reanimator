"""Integration test for samples/ledger.cob equivalence checking."""

from pathlib import Path

from reanimator.equivalence import Ok, check


def test_ledger_sample_equivalence() -> None:
    """Verify that samples/ledger.cob passes equivalence checking with 2000 examples."""
    samples_dir = Path(__file__).parent.parent.parent / "samples"
    ledger_path = samples_dir / "ledger.cob"
    
    source = ledger_path.read_text(encoding="utf-8")
    result = check(source, max_examples=2000)
    
    assert isinstance(result, Ok), f"Expected Ok, got {result}"
