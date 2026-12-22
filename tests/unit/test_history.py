from __future__ import annotations

import pytest

from watchdog.history import update_history

pytestmark = pytest.mark.unit


def test_history_appends_and_keeps_only_latest_days():
    previous = {
        "runs": [
            {
                "date": f"2026-12-{day:02d}",
                "health_score": 90.0,
                "total": 10,
                "passed": 9,
                "failed": 1,
                "skipped": 0,
            }
            for day in range(1, 15)
        ]
    }
    report = {
        "generated_at_utc": "2026-12-15T03:00:00+00:00",
        "summary": {
            "health_score": 95.0,
            "total": 20,
            "passed": 19,
            "failed": 1,
            "skipped": 0,
            "high_severity_failures": 1,
        },
    }
    history = update_history(report, previous, limit=14)
    assert len(history["runs"]) == 14
    assert history["runs"][0]["date"] == "2026-12-02"
    assert history["runs"][-1]["health_score"] == 95.0


def test_history_replaces_same_day_instead_of_duplicating():
    previous = {
        "runs": [
            {
                "date": "2026-12-15",
                "health_score": 80.0,
                "total": 10,
                "passed": 8,
                "failed": 2,
                "skipped": 0,
            }
        ]
    }
    report = {
        "generated_at_utc": "2026-12-15T10:00:00+00:00",
        "summary": {"health_score": 90, "total": 10, "passed": 9, "failed": 1},
    }
    history = update_history(report, previous)
    assert len(history["runs"]) == 1
    assert history["runs"][0]["health_score"] == 90.0
