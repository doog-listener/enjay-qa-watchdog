from __future__ import annotations

import pytest

from tests.helpers import require_audit_data
from watchdog.config import TargetPage, WatchdogConfig
from watchdog.models import PageAuditData, Severity

pytestmark = pytest.mark.live


@pytest.mark.smoke
def test_http_availability(target: TargetPage, audit_cache: dict[str, PageAuditData], record_finding):
    data = audit_cache[target.id]
    record_finding(
        category="Availability & Health",
        target=target,
        severity=Severity.HIGH,
        impact="Visitors and prospective leads cannot reach this page.",
        recommendation="Verify web server routing, SSL certificate, and CDN availability.",
    )
    assert data.error is None, f"Navigation failed: {data.error}"
    assert data.status_code == 200, f"Expected HTTP 200, received {data.status_code}"


@pytest.mark.smoke
def test_performance_budget(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    cfg: WatchdogConfig,
    record_finding,
):
    data = audit_cache[target.id]
    record_finding(
        category="Availability & Health",
        target=target,
        severity=Severity.MEDIUM,
        impact="Slow responses can increase bounce rate and reduce journey reliability.",
        recommendation="Review server response time, image delivery, caching, and render-blocking resources.",
    )
    require_audit_data(data)
    assert data.ttfb_ms is not None and data.ttfb_ms <= cfg.max_ttfb_ms, (
        f"TTFB {data.ttfb_ms}ms exceeded budget of {cfg.max_ttfb_ms}ms"
    )
    assert data.load_event_ms is not None and data.load_event_ms <= cfg.max_load_time_ms, (
        f"Browser load event {data.load_event_ms}ms exceeded "
        f"budget of {cfg.max_load_time_ms}ms"
    )


@pytest.mark.smoke
def test_zero_console_errors(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    record_finding,
):
    data = audit_cache[target.id]
    record_finding(
        category="Availability & Health",
        target=target,
        severity=Severity.MEDIUM,
        impact="Unhandled frontend errors can silently break navigation, content, or form interactions.",
        recommendation="Inspect browser console traces and resolve uncaught application exceptions.",
    )
    require_audit_data(data)
    assert not data.console_errors, (
        f"Found {len(data.console_errors)} console error(s): {data.console_errors[:3]}"
    )


@pytest.mark.smoke
def test_zero_failed_network_requests(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    record_finding,
):
    data = audit_cache[target.id]
    record_finding(
        category="Availability & Health",
        target=target,
        severity=Severity.MEDIUM,
        impact="Failed scripts, fonts, or API assets can degrade page reliability.",
        recommendation="Review failing first-party requests and repair invalid asset references.",
    )
    require_audit_data(data)
    assert not data.failed_requests, (
        f"Found {len(data.failed_requests)} failed sub-request(s): {data.failed_requests[:3]}"
    )


@pytest.mark.smoke
def test_zero_broken_visible_images(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    record_finding,
):
    data = audit_cache[target.id]
    record_finding(
        category="Availability & Health",
        target=target,
        severity=Severity.MEDIUM,
        impact="Broken product imagery or interface assets weaken the visitor experience.",
        recommendation="Verify image URLs, CDN delivery, and fallback assets.",
    )
    require_audit_data(data)
    assert not data.broken_images, (
        f"Found {len(data.broken_images)} broken visible image(s): {data.broken_images[:3]}"
    )
