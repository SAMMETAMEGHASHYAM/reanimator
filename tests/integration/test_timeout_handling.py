"""Integration tests for timeout handling and slow verification."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from reanimator.api import app

ROOT = Path(__file__).resolve().parents[2]
client = TestClient(app, raise_server_exceptions=True)


class TestTimeoutConfiguration:
    """Test that the API can handle requests with various example counts."""

    def test_check_with_5_examples_completes_quickly(self):
        """5 examples should complete in under 2 seconds."""
        import time
        
        source = (ROOT / "samples" / "interest.cob").read_text()
        
        start = time.time()
        resp = client.post("/check", json={"source": source, "max_examples": 5})
        elapsed = time.time() - start
        
        assert resp.status_code == 200
        assert resp.json() == {"result": "ok"}
        assert elapsed < 2.0, f"5 examples took {elapsed:.2f}s, expected < 2.0s"
    
    def test_check_with_10_examples_completes_reasonably(self):
        """10 examples should complete in under 3 seconds."""
        import time
        
        source = (ROOT / "samples" / "interest.cob").read_text()
        
        start = time.time()
        resp = client.post("/check", json={"source": source, "max_examples": 10})
        elapsed = time.time() - start
        
        assert resp.status_code == 200
        assert resp.json() == {"result": "ok"}
        assert elapsed < 3.0, f"10 examples took {elapsed:.2f}s, expected < 3.0s"
    
    def test_check_with_50_examples_completes_acceptably(self):
        """50 examples should complete in under 10 seconds."""
        import time
        
        source = (ROOT / "samples" / "interest.cob").read_text()
        
        start = time.time()
        resp = client.post("/check", json={"source": source, "max_examples": 50})
        elapsed = time.time() - start
        
        assert resp.status_code == 200
        assert resp.json() == {"result": "ok"}
        assert elapsed < 10.0, f"50 examples took {elapsed:.2f}s, expected < 10.0s"
    
    def test_check_response_format_unchanged(self):
        """Verify the response format hasn't changed."""
        source = (ROOT / "samples" / "interest.cob").read_text()
        
        resp = client.post("/check", json={"source": source, "max_examples": 5})
        
        assert resp.status_code == 200
        data = resp.json()
        assert "result" in data
        assert data["result"] in ("ok", "mismatch")
        
        if data["result"] == "ok":
            assert data == {"result": "ok"}
        else:
            assert "inputs" in data
            assert "cobc_stdout" in data
            assert "python_stdout" in data


class TestErrorMessages:
    """Test that error messages are helpful and don't mask timeouts."""
    
    def test_parse_error_has_friendly_message(self):
        """Parse errors should have helpful messages."""
        resp = client.post("/check", json={"source": "INVALID COBOL", "max_examples": 5})
        
        assert resp.status_code == 422
        data = resp.json()
        assert "error" in data
        assert len(data["error"]) > 0
        assert "timeout" not in data["error"].lower()  # Should not be a timeout error
    
