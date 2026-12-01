"""Explicit roots shared by test constructors and documentation checks."""

from pathlib import Path

TEST_ROOT = Path(__file__).resolve().parents[1]
COMPONENT = TEST_ROOT.parent
REPOSITORY_ROOT = COMPONENT.parent.parent
FIXTURES = TEST_ROOT / "fixtures"
