from __future__ import annotations

import pytest

from watchdog.text import find_copy_matches

pytestmark = pytest.mark.unit


def test_copy_matching_is_case_insensitive():
    matches = find_copy_matches(["Busniess"], "A spelling issue: BUSNIESS software.")
    assert len(matches) == 1
    assert matches[0].pattern == "Busniess"
    assert "BUSNIESS" in matches[0].snippet


def test_copy_patterns_are_treated_as_literal_text():
    matches = find_copy_matches(["A.B"], "The exact phrase A.B appears here.")
    assert len(matches) == 1
    assert matches[0].pattern == "A.B"


def test_copy_matching_returns_no_false_positive():
    assert find_copy_matches(["Before Your Grow"], "Before you grow your business") == []
