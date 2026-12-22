from __future__ import annotations

import json
import re
import shutil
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
_PHASE_REPORTS_KEY: pytest.StashKey[dict[str, pytest.TestReport]] = pytest.StashKey()


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    """Generate test cases from the single YAML source of truth."""
    if "target" in metafunc.fixturenames:
        metafunc.parametrize("target", _CFG.targets, ids=[page.id for page in _CFG.targets])
    if "counter_target" in metafunc.fixturenames:
        pages = [page for page in _CFG.targets if page.check_counters]
        metafunc.parametrize("counter_target", pages, ids=[page.id for page in pages])
    if "copy_target" in metafunc.fixturenames:
        pages = [page for page in _CFG.targets if page.check_copy]
        metafunc.parametrize("copy_target", pages, ids=[page.id for page in pages])


@pytest.fixture(scope="session")
def cfg() -> WatchdogConfig:
    return _CFG


@pytest.fixture(scope="session")
def audit_cache(cfg: WatchdogConfig) -> dict[str, PageAuditData]:
    """Visit each configured target once and reuse its audit snapshot for all assertions."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if SCREENSHOTS_DIR.exists():
        shutil.rmtree(SCREENSHOTS_DIR)
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

    cache: dict[str, PageAuditData] = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            context = browser.new_context(user_agent=cfg.user_agent)
            try:
                for target in cfg.targets:
                    result = audit_target(context, target, cfg, SCREENSHOTS_DIR)
                    cache[target.id] = result
                    _AUDIT_SNAPSHOTS[target.id] = result.to_dict()
            finally:
                context.close()
        finally:
            browser.close()

    return cache


def require_audit_data(data: PageAuditData) -> None:
    """Skip dependent assertions when navigation failed; availability still reports the error."""
    if data.error:
        pytest.skip(f"Page audit did not complete: {data.error}")


@pytest.fixture
def record_finding(request: pytest.FixtureRequest):
    """Attach human-readable QA context to the current test result."""

    def attach(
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

    return attach


def _failure_detail(report: pytest.TestReport) -> str:
    """Extract the useful failure message without pytest's verbose object repr."""
    longrepr = getattr(report, "longreprtext", "") or ""
    for line in longrepr.splitlines():
        match = re.match(r"^\s*E\s+(?:AssertionError|Failed):\s*(.*)$", line)
        if match:
            return match.group(1).strip() or line.strip()

    useful_lines = [
        line.strip()[2:].strip()
        for line in longrepr.splitlines()
        if re.match(r"^\s*E\s+", line)
        and "where " not in line
        and " = " not in line
    ]
    if useful_lines:
        return useful_lines[-1][:500]
    return longrepr.strip().splitlines()[-1][:500] if longrepr.strip() else "Test failed"


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    """Record one combined result per test, including fixture setup/teardown failures."""
    outcome = yield
    report = outcome.get_result()
    phase_reports = item.stash.setdefault(_PHASE_REPORTS_KEY, {})
    phase_reports[report.when] = report

    if report.when != "teardown":
        return

    reports = [phase_reports[key] for key in ("setup", "call", "teardown") if key in phase_reports]
    failed_reports = [phase for phase in reports if phase.failed]
    skipped_reports = [phase for phase in reports if phase.skipped]

    if failed_reports:
        test_outcome = "failed"
        failure_detail = _failure_detail(failed_reports[0])
    elif skipped_reports:
        test_outcome = "skipped"
        failure_detail = ""
    else:
        test_outcome = "passed"
        failure_detail = ""

    meta = getattr(item, "_qa_meta", {})
    _TEST_RECORDS.append(
        {
            "test_id": item.nodeid,
            "test_name": item.name,
            "outcome": test_outcome,
            "duration_ms": round(sum(phase.duration for phase in reports) * 1000, 1),
            "category": meta.get("category", "General"),
            "target_id": meta.get("target_id", ""),
            "target_name": meta.get("target_name", ""),
            "target_url": meta.get("target_url", ""),
            "severity": meta.get("severity", Severity.INFO.value),
            "business_impact": meta.get("business_impact", ""),
            "recommendation": meta.get("recommendation", ""),
            "screenshot": meta.get("screenshot") if test_outcome == "failed" else None,
            "failure_detail": failure_detail,
        }
    )


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Write a complete, atomic JSON report even when tests have failures or skips."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    total = len(_TEST_RECORDS)
    passed = sum(record["outcome"] == "passed" for record in _TEST_RECORDS)
    failed = sum(record["outcome"] == "failed" for record in _TEST_RECORDS)
    skipped = sum(record["outcome"] == "skipped" for record in _TEST_RECORDS)
    executed = passed + failed
    health_score = round((passed / executed) * 100, 1) if executed else 0.0

    payload = {
        "project": _CFG.project_name,
        "version": _CFG.version,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "pytest_exit_status": int(exitstatus),
        "summary": {
            "total": total,
            "executed": executed,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "health_score": health_score,
            "high_severity_failures": sum(
                record["outcome"] == "failed" and record["severity"] == "HIGH"
                for record in _TEST_RECORDS
            ),
            "medium_severity_failures": sum(
                record["outcome"] == "failed" and record["severity"] == "MEDIUM"
                for record in _TEST_RECORDS
            ),
            "low_severity_failures": sum(
                record["outcome"] == "failed" and record["severity"] == "LOW"
                for record in _TEST_RECORDS
            ),
        },
        "pages": _AUDIT_SNAPSHOTS,
        "tests": _TEST_RECORDS,
    }

    temp_path = RESULTS_JSON.with_suffix(".json.tmp")
    temp_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    temp_path.replace(RESULTS_JSON)
