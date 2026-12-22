from __future__ import annotations

import pytest

from watchdog.config import TargetPage
from watchdog.models import PageAuditData, Severity


@pytest.mark.content
def test_no_customer_facing_typos(
    target: TargetPage, audit_cache: dict[str, PageAuditData], record_finding
):
    data = audit_cache[target.id]
    record_finding(
        category="Content & Brand Kit QA",
        target=target,
        severity=Severity.MEDIUM,
        impact="Visible spelling and spacing errors on customer-facing headlines reduce perceived reliability.",
        recommendation="Fix typos in the CMS/HTML templates ('Busniess' -> 'Business', 'Before Your Grow' -> 'Before You Grow', 'WhatsAppWork' -> 'WhatsApp Work').",
        screenshot=data.screenshots.get("typo"),
    )
    if data.typo_matches:
        formatted = "; ".join(f"'{m.pattern}' in ({m.snippet})" for m in data.typo_matches)
        pytest.fail(f"Found {len(data.typo_matches)} live copy typo(s): {formatted}")


@pytest.mark.content
def test_brand_kit_copy_compliance(
    target: TargetPage, audit_cache: dict[str, PageAuditData], record_finding
):
    data = audit_cache[target.id]
    record_finding(
        category="Content & Brand Kit QA",
        target=target,
        severity=Severity.MEDIUM,
        impact="Copy conflicts with Enjay's own published /brand-kit voice guidelines against generic buzzwords.",
        recommendation="Replace discouraged buzzword phrasing with concrete, outcome-focused copy aligned to enjayworld.com/brand-kit.",
        screenshot=data.screenshots.get("brand_kit"),
    )
    if data.brand_kit_matches:
        formatted = "; ".join(f"'{m.pattern}'" for m in data.brand_kit_matches)
        pytest.fail(f"Brand Kit discouraged phrase detected on live page: {formatted}")


@pytest.mark.content
def test_stat_counters_render_valid_values(
    counter_target: TargetPage, audit_cache: dict[str, PageAuditData], record_finding
):
    data = audit_cache[counter_target.id]
    record_finding(
        category="Content & Brand Kit QA",
        target=counter_target,
        severity=Severity.MEDIUM,
        impact="Stuck or zeroed stat counters mislead visitors and crawlers about Enjay's 27-year track record.",
        recommendation="Render final numeric values in SSR HTML and enhance with CSS/JS animation progressively.",
        screenshot=data.screenshots.get("counters"),
    )
    assert not data.broken_counter_matches, (
        f"Unresolved counter placeholders rendered: {data.broken_counter_matches}"
    )