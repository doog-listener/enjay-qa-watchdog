from __future__ import annotations

import json
from pathlib import Path

import pytest

from reporting import build_dashboard

pytestmark = pytest.mark.unit


def test_dashboard_builds_from_a_synthetic_report_and_escapes_content(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    reports_dir = tmp_path / "reports"
    screenshots_dir = reports_dir / "screenshots"
    site_dir = tmp_path / "site"
    screenshots_dir.mkdir(parents=True)

    report = {
        "project": "<script>alert(1)</script> QA",
        "generated_at_utc": "2026-12-22T03:00:00+00:00",
        "summary": {
            "total": 2,
            "executed": 2,
            "passed": 1,
            "failed": 1,
            "skipped": 0,
            "health_score": 50.0,
            "high_severity_failures": 1,
            "medium_severity_failures": 0,
            "low_severity_failures": 0,
        },
        "pages": {
            "sample": {
                "target_name": "Sample page",
                "requested_url": "https://example.com/",
                "status_code": 200,
                "ttfb_ms": 120,
                "load_event_ms": 850,
                "desktop_overflow": False,
                "mobile_overflow": False,
                "broken_images": [],
                "images_missing_alt": [],
                "internal_link_checks": [{"ok": True}],
            }
        },
        "tests": [
            {
                "test_name": "test_sample_fails",
                "outcome": "failed",
                "severity": "HIGH",
                "category": "Sample",
                "target_name": "Sample page",
                "target_url": "https://example.com/",
                "failure_detail": "<img src=x onerror=alert(1)>",
                "business_impact": "Example impact",
                "recommendation": "Example fix",
                "duration_ms": 12.5,
                "screenshot": None,
            },
            {
                "test_name": "test_sample_passes",
                "outcome": "passed",
                "severity": "INFO",
                "category": "Sample",
                "target_name": "Sample page",
                "target_url": "https://example.com/",
                "duration_ms": 8.0,
            },
        ],
    }

    results_path = reports_dir / "qa_results.json"
    results_path.write_text(json.dumps(report), encoding="utf-8")

    monkeypatch.setattr(build_dashboard, "RESULTS_JSON", results_path)
    monkeypatch.setattr(build_dashboard, "HISTORY_JSON", reports_dir / "history.json")
    monkeypatch.setattr(build_dashboard, "SCREENSHOTS_SRC", screenshots_dir)
    monkeypatch.setattr(build_dashboard, "SITE_DIR", site_dir)
    monkeypatch.setattr(build_dashboard, "SCREENSHOTS_DST", site_dir / "screenshots")

    build_dashboard.main()

    html = (site_dir / "index.html").read_text(encoding="utf-8")
    history = json.loads((site_dir / "history.json").read_text(encoding="utf-8"))

    assert "Print / Export PDF" in html
    assert "14-day health trend" in html
    assert "Sample page" in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html
    assert "<script>alert(1)</script>" not in html
    assert len(history["runs"]) == 1
    assert history["runs"][0]["health_score"] == 50.0
