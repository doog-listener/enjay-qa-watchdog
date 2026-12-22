from __future__ import annotations

import pytest

from tests.helpers import require_audit_data
from watchdog.config import TargetPage
from watchdog.models import PageAuditData, Severity

pytestmark = pytest.mark.live


@pytest.mark.hygiene
def test_internal_links_return_successful_statuses(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    record_finding,
):
    data = audit_cache[target.id]
    record_finding(
        category="Navigation & Link Integrity",
        target=target,
        severity=Severity.MEDIUM,
        impact="Broken internal links can interrupt navigation and prevent visitors reaching key information.",
        recommendation="Repair missing routes, update stale links, or correct server redirect behavior.",
    )
    require_audit_data(data)
    checks = data.internal_link_checks
    if not checks:
        pytest.skip("No eligible same-origin links were found within the configured cap.")

    failures = [check for check in checks if not check.ok]
    assert not failures, (
        f"{len(failures)} of {len(checks)} checked internal links failed: "
        f"{[(item.url, item.status_code, item.error) for item in failures[:5]]}"
    )
