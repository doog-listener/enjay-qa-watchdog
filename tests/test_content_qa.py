from __future__ import annotations

import pytest

from tests.helpers import require_audit_data
from watchdog.config import TargetPage
from watchdog.models import PageAuditData, Severity

pytestmark = pytest.mark.live


@pytest.mark.content
def test_no_customer_facing_typos(
    copy_target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    record_finding,
):
    data = audit_cache[copy_target.id]
    record_finding(
        category="Content & Brand Kit QA",
        target=copy_target,
        severity=Severity.MEDIUM,
        impact="Visible spelling and spacing errors can reduce confidence in customer-facing content.",
        recommendation="Correct spelling and spacing issues in the source CMS or page templates.",
        screenshot=data.screenshots.get("typo"),
    )
    require_audit_data(data)
    if data.typo_matches:
        formatted = "; ".join(
            f"'{match.pattern}' in ({match.snippet})" for match in data.typo_matches
        )
        pytest.fail(f"Found {len(data.typo_matches)} configured copy issue(s): {formatted}")


@pytest.mark.content
def test_brand_kit_copy_compliance(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    record_finding,
):
    data = audit_cache[target.id]
    record_finding(
        category="Content & Brand Kit QA",
        target=target,
        severity=Severity.MEDIUM,
        impact="Public copy may conflict with the site's published brand-voice guidance.",
        recommendation="Use specific, outcome-focused language consistent with published brand guidance.",
        screenshot=data.screenshots.get("brand_kit"),
    )
    require_audit_data(data)
    if data.brand_kit_matches:
        phrases = "; ".join(f"'{match.pattern}'" for match in data.brand_kit_matches)
        pytest.fail(f"Discouraged brand phrase detected: {phrases}")


@pytest.mark.content
def test_stat_counters_render_valid_values(
    counter_target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    record_finding,
):
    data = audit_cache[counter_target.id]
    record_finding(
        category="Content & Brand Kit QA",
        target=counter_target,
        severity=Severity.MEDIUM,
        impact="Unresolved counters can make published company metrics appear incomplete.",
        recommendation="Ensure final counter values are available after client-side animation settles.",
        screenshot=data.screenshots.get("counters"),
    )
    require_audit_data(data)
    assert not data.broken_counter_matches, (
        f"Unresolved counter values detected: {data.broken_counter_matches}"
    )
