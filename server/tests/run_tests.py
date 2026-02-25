"""
Test Runner for RevitMCP
=========================
Run all tests or specific test categories.

Usage:
    python tests/run_tests.py              # Run all tests
    python tests/run_tests.py hybrid       # Run hybrid matcher tests
    python tests/run_tests.py hf           # Run HF orchestrator tests
    python tests/run_tests.py e2e          # Run E2E tests
    python tests/run_tests.py --cov        # Run with coverage
"""

import sys
import os
import subprocess
import argparse

# Test categories
TEST_CATEGORIES = {
    "hybrid": "tests/test_hybrid_matcher.py",
    "hf": "tests/test_hf_orchestrator.py",
    "e2e": "tests/test_integration_e2e.py",
    "all": "tests/"
}


def run_tests(category="all", coverage=False, verbose=True, failfast=False):
    """
    Run tests with specified options.
    
    Args:
        category: Test category (all, hybrid, hf, e2e)
        coverage: Whether to generate coverage report
        verbose: Verbose output
        failfast: Stop on first failure
    """
    # Change to server directory
    server_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(server_dir)
    
    # Build pytest command
    cmd = ["python", "-m", "pytest"]
    
    # Add verbosity
    if verbose:
        cmd.append("-v")
    
    # Add failfast
    if failfast:
        cmd.append("-x")
    
    # Add coverage
    if coverage:
        cmd.extend(["--cov=.", "--cov-report=term-missing", "--cov-report=html:htmlcov"])
    
    # Add test path
    test_path = TEST_CATEGORIES.get(category, category)
    cmd.append(test_path)
    
    # Print info
    print("=" * 70)
    print(f"Running tests: {category}")
    print(f"Command: {' '.join(cmd)}")
    print("=" * 70)
    print()
    
    # Run tests
    result = subprocess.run(cmd)
    
    return result.returncode


def check_dependencies():
    """Check if test dependencies are installed."""
    try:
        import pytest
        print("✓ pytest installed")
    except ImportError:
        print("✗ pytest not installed. Install with: pip install pytest pytest-asyncio")
        return False
    
    try:
        import pytest_asyncio
        print("✓ pytest-asyncio installed")
    except ImportError:
        print("⚠ pytest-asyncio not installed (needed for async tests)")
        print("  Install with: pip install pytest-asyncio")
    
    return True


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Run RevitMCP tests",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python tests/run_tests.py              # Run all tests
  python tests/run_tests.py hybrid       # Run hybrid matcher tests only
  python tests/run_tests.py hf --cov     # Run HF tests with coverage
  python tests/run_tests.py e2e -x       # Run E2E tests, stop on first failure
        """
    )
    
    parser.add_argument(
        "category",
        nargs="?",
        default="all",
        choices=["all", "hybrid", "hf", "e2e"],
        help="Test category to run (default: all)"
    )
    
    parser.add_argument(
        "--cov",
        action="store_true",
        help="Generate coverage report"
    )
    
    parser.add_argument(
        "-x", "--failfast",
        action="store_true",
        help="Stop on first failure"
    )
    
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="Quiet output (less verbose)"
    )
    
    args = parser.parse_args()
    
    # Check dependencies
    print("Checking dependencies...")
    if not check_dependencies():
        print("\nInstall test dependencies:")
        print("  pip install pytest pytest-asyncio")
        return 1
    
    print()
    
    # Run tests
    return_code = run_tests(
        category=args.category,
        coverage=args.cov,
        verbose=not args.quiet,
        failfast=args.failfast
    )
    
    # Summary
    print()
    print("=" * 70)
    if return_code == 0:
        print("✓ All tests passed!")
    else:
        print(f"✗ Tests failed with exit code: {return_code}")
    print("=" * 70)
    
    return return_code


if __name__ == "__main__":
    sys.exit(main())
