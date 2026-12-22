from __future__ import annotations

import pytest

from watchdog.config import TargetPage, WatchdogConfig
from watchdog.models import PageAuditData, Severity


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
    assert data.error is None, f"Navigation failed with error: {data.error}"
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
        impact="Slow page responses increase bounce rate and hurt search rankings.",
        recommendation="Optimize image compression, caching headers, and render-blocking scripts.",
    )
    assert data.ttfb_ms is not None and data.ttfb_ms <= cfg.max_ttfb_ms, (
        f"TTFB {data.ttfb_ms}ms exceeded budget of {cfg.max_ttfb_ms}ms"
    )
    assert data.wall_time_ms is not None and data.wall_time_ms <= cfg.max_load_time_ms, (
        f"Total load time {data.wall_time_ms}ms exceeded budget of {cfg.max_load_time_ms}ms"
    )


@pytest.mark.smoke
def test_zero_console_errors(target: TargetPage, audit_cache: dict[str, PageAuditData], record_finding):
    data = audit_cache[target.id]
    record_finding(
        category="Availability & Health",
        target=target,
        severity=Severity.MEDIUM,
        impact="Unhandled frontend JS errors can silently break interactive menus or forms.",
        recommendation="Inspect browser DevTools console and resolve uncaught runtime exceptions.",
    )
    assert not data.console_errors, f"Found {len(data.console_errors)} console error(s): {data.console_errors[:3]}"


@pytest.mark.smoke
def test_zero_failed_network_requests(
    target: TargetPage, audit_cache: dict[str, PageAuditData], record_finding
):
    data = audit_cache[target.id]
    record_finding(
        category="Availability & Health",
        target=target,
        severity=Severity.MEDIUM,
        impact="Broken scripts, fonts, or API assets degrade UI reliability.",
        recommendation="Fix or remove 4xx/5xx asset references in the page bundle.",
    )
    assert not data.failed_requests, (
        f"Found {len(data.failed_requests)} failed sub-request(s): {data.failed_requests[:3]}"
    )


@pytest.mark.smoke
def test_zero_broken_visible_images(
    target: TargetPage, audit_cache: dict[str, PageAuditData], record_finding
):
    data = audit_cache[target.id]
    record_finding(
        category="Availability & Health",
        target=target,
        severity=Severity.MEDIUM,
        impact="Broken product screenshots or icons hurt visual credibility.",
        recommendation="Verify image CDN URLs and ensure valid fallback assets are deployed.",
    )
    assert not data.broken_images, (
        f"Found {len(data.broken_images)} broken visible image(s) post-scroll: {data.broken_images[:3]}"
    )