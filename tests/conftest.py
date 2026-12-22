from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import sync_playwright

from watchdog.auditor import audit_target
from watchdog.config import PROJECT_ROOT, TargetPage, WatchdogConfig, load_config
from watchdog.models import PageAuditData, Severity

REPORTS_DIR = PROJECT_ROOT / "reports"
SCREENSHOTS_DIR = REPORTS_DIR / "screenshots"
RESULTS_JSON = REPORTS_DIR / "qa_results.json"

_CFG = load_config()
_TEST_RECORDS: list[dict[str, Any]] = []
_AUDIT_SNAPSHOTS: dict[str, dict[str, Any]] = {}


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    if "target" in metafunc.fixturenames:
        metafunc.parametrize("target", _CFG.targets, ids=[t.id for t in _CFG.targets])
    if "counter_target" in metafunc.fixturenames:
        counter_targets = [t for t in _CFG.targets if t.check_counters]
        metafunc.parametrize(
            "counter_target", counter_targets, ids=[t.id for t in counter_targets]
        )


@pytest.fixture(scope="session")
def cfg() -> WatchdogConfig:
    return _CFG


@pytest.fixture(scope="session")
def audit_cache(cfg: WatchdogConfig) -> dict[str, PageAuditData]:
    """Visit each target URL once per session for polite, fast, deterministic testing."""
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    cache: dict[str, PageAuditData] = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(user_agent=cfg.user_agent)
        for target in cfg.targets:
            result = audit_target(context, target, cfg, SCREENSHOTS_DIR)
            cache[target.id] = result
            _AUDIT_SNAPSHOTS[target.id] = result.to_dict()
        browser.close()

    return cache


@pytest.fixture
def record_finding(request: pytest.FixtureRequest):
    """Attach structured QA metadata (severity, business impact, fix, screenshot) to a test."""
    def _attach(
        *,
        category: str,
        target: TargetPage,
        severity: Severity,
        impact: str,
        recommendation: str,
        screenshot: str | None = None,
    ) -> None:
        request.node._qa_meta = {
            "category": category,
            "target_id": target.id,
            "target_name": target.name,
            "target_url": target.url,
            "severity": severity.value,
            "business_impact": impact,
            "recommendation": recommendation,
            "screenshot": screenshot,
        }

    return _attach


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call":
        return

    meta = getattr(item, "_qa_meta", {})
    failure_detail = ""
    if report.failed and report.longrepr:
        failure_detail = str(report.longreprtext).splitlines()[-1] if hasattr(report, "longreprtext") else str(report.longrepr)
        # Extract concise AssertionError line when available
        for line in str(report.longrepr).splitlines():
            if line.startswith("E       AssertionError:"):
                failure_detail = line.replace("E       AssertionError:", "").strip()
                break

    _TEST_RECORDS.append(
        {
            "test_id": item.nodeid,
            "test_name": item.name,
            "outcome": report.outcome,
            "duration_ms": round(report.duration * 1000, 1),
            "category": meta.get("category", "General"),
            "target_id": meta.get("target_id", ""),
            "target_name": meta.get("target_name", ""),
            "target_url": meta.get("target_url", ""),
            "severity": meta.get("severity", Severity.INFO.value),
            "business_impact": meta.get("business_impact", ""),
            "recommendation": meta.get("recommendation", ""),
            "screenshot": meta.get("screenshot") if report.failed else None,
            "failure_detail": failure_detail if report.failed else "",
        }
    )


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    total = len(_TEST_RECORDS)
    passed = sum(1 for r in _TEST_RECORDS if r["outcome"] == "passed")
    failed = sum(1 for r in _TEST_RECORDS if r["outcome"] == "failed")
    skipped = sum(1 for r in _TEST_RECORDS if r["outcome"] == "skipped")
    health_score = round((passed / total) * 100, 1) if total else 0.0

    payload = {
        "project": _CFG.project_name,
        "version": _CFG.version,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "health_score": health_score,
            "high_severity_failures": sum(
                1 for r in _TEST_RECORDS if r["outcome"] == "failed" and r["severity"] == "HIGH"
            ),
            "medium_severity_failures": sum(
                1 for r in _TEST_RECORDS if r["outcome"] == "failed" and r["severity"] == "MEDIUM"
            ),
            "low_severity_failures": sum(
                1 for r in _TEST_RECORDS if r["outcome"] == "failed" and r["severity"] == "LOW"
            ),
        },
        "pages": _AUDIT_SNAPSHOTS,
        "tests": _TEST_RECORDS,
    }
    RESULTS_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")