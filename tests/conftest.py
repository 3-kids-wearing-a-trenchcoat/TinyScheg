"""The test suite's set-up: never test compiled scoring modules older than their sources (ADR 0064)."""
import pytest

import build_scoring


def pytest_report_header() -> str:
    """Whether the scoring under test is compiled, in the header of every run."""
    return f"scoring: {build_scoring.describe()}"


def pytest_configure() -> None:
    """Stop before any test if the compiled scoring doesn't match its sources."""
    reason = build_scoring.stale_reason()
    if reason is not None:
        raise pytest.UsageError(f"The compiled scoring is out of date ({reason}). Run python tools/build_scoring.py "
                                "to recompile it, or python tools/build_scoring.py --clean to test the plain Python.")
