"""Integration test for samples/interest.cob equivalence checking."""

from pathlib import Path

from reanimator.equivalence import Ok, check


def test_interest_sample_equivalence() -> None:
    """Verify that samples/interest.cob passes equivalence checking with 2000 examples."""
    samples_dir = Path(__file__).parent.parent.parent / "samples"
    interest_path = samples_dir / "interest.cob"
    
    source = interest_path.read_text(encoding="utf-8")
    result = check(source, max_examples=2000)
    
    assert isinstance(result, Ok), f"Expected Ok, got {result}"
