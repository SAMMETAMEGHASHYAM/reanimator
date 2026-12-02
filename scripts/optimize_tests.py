#!/usr/bin/env python3
"""
Performance optimization script for REANIMATOR test suite.

This script analyzes test performance and provides recommendations
for improving Hypothesis property-based test execution time.
"""

import subprocess
import time
from pathlib import Path
from typing import Dict, List, Tuple

def run_test_with_timing(test_path: str) -> Tuple[float, bool]:
    """Run a single test file and measure execution time."""
    start = time.time()
    result = subprocess.run(
        ["pytest", test_path, "-v", "--tb=short"],
        capture_output=True,
        text=True,
        timeout=60
    )
    elapsed = time.time() - start
    return elapsed, result.returncode == 0

def analyze_test_suite() -> Dict[str, float]:
    """Analyze all test files and measure their execution time."""
    test_dir = Path("tests")
    results = {}
    
    print("🔍 Analyzing test suite performance...\n")
    
    for test_file in test_dir.rglob("test_*.py"):
        test_path = str(test_file)
        print(f"⏱️  Running {test_file.name}...", end=" ", flush=True)
        
        try:
            elapsed, passed = run_test_with_timing(test_path)
            status = "✅" if passed else "❌"
            print(f"{status} {elapsed:.2f}s")
            results[test_path] = elapsed
        except subprocess.TimeoutExpired:
            print("⏰ TIMEOUT (>60s)")
            results[test_path] = 60.0
        except Exception as e:
            print(f"💥 ERROR: {e}")
            results[test_path] = -1.0
    
    return results

def print_recommendations(results: Dict[str, float]) -> None:
    """Print performance recommendations based on test timings."""
    print("\n" + "="*70)
    print("📊 TEST SUITE PERFORMANCE ANALYSIS")
    print("="*70 + "\n")
    
    # Sort by execution time
    sorted_results = sorted(results.items(), key=lambda x: x[1], reverse=True)
    
    fast_tests = []
    slow_tests = []
    
    for test_path, elapsed in sorted_results:
        if elapsed < 1.0:
            fast_tests.append((test_path, elapsed))
        else:
            slow_tests.append((test_path, elapsed))
    
    print("🚀 FAST TESTS (<1s):")
    for test_path, elapsed in fast_tests:
        print(f"   {Path(test_path).name:40s} {elapsed:6.2f}s")
    
    print(f"\n🐌 SLOW TESTS (≥1s):")
    for test_path, elapsed in slow_tests:
        print(f"   {Path(test_path).name:40s} {elapsed:6.2f}s")
    
    total_time = sum(results.values())
    fast_time = sum(elapsed for _, elapsed in fast_tests)
    slow_time = sum(elapsed for _, elapsed in slow_tests)
    
    print(f"\n📈 SUMMARY:")
    print(f"   Total tests: {len(results)}")
    print(f"   Fast tests: {len(fast_tests)} ({fast_time:.1f}s total)")
    print(f"   Slow tests: {len(slow_tests)} ({slow_time:.1f}s total)")
    print(f"   Total time: {total_time:.1f}s")
    
    print(f"\n💡 RECOMMENDATIONS:\n")
    
    if slow_tests:
        print("1. For CI/CD pipelines, run only fast tests:")
        fast_paths = " ".join(f"tests/{Path(p).relative_to('tests')}" 
                              for p, _ in fast_tests)
        print(f"   pytest {fast_paths}\n")
        
        print("2. Run slow property-based tests separately with timeout:")
        for test_path, elapsed in slow_tests:
            if 'properties' in test_path:
                print(f"   timeout 300 pytest {test_path} || true")
        
        print("\n3. Consider reducing Hypothesis example count:")
        print("   @given(...)")
        print("   @settings(max_examples=100)  # Default is 100")
        print("   def test_something(...):")
        
        print("\n4. Use Hypothesis profiles for different environments:")
        print("   # In tests/conftest.py:")
        print("   settings.register_profile('ci', max_examples=20)")
        print("   settings.register_profile('dev', max_examples=100)")
        print("   settings.load_profile(os.getenv('HYPOTHESIS_PROFILE', 'dev'))")

if __name__ == "__main__":
    results = analyze_test_suite()
    print_recommendations(results)
