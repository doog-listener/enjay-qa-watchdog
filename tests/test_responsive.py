from __future__ import annotations

import pytest

from tests.helpers import require_audit_data
from watchdog.config import TargetPage
from watchdog.models import PageAuditData, Severity

pytestmark = pytest.mark.live


@pytest.mark.responsive
def test_no_desktop_horizontal_overflow(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    record_finding,
):
    data = audit_cache[target.id]
    culprit_summary = ", ".join(
        f"{element.selector} (+{element.overflow_px}px)"
        for element in data.desktop_overflow_elements[:3]
    )
    record_finding(
        category="Responsive Layout",
        target=target,
        severity=Severity.HIGH,
        impact="Content extending past the desktop viewport can create unwanted horizontal scrolling.",
        recommendation=(
            f"Inspect the reported elements [{culprit_summary or 'page containers'}] "
            "and constrain their layout at the tested viewport."
        ),
        screenshot=data.screenshots.get("desktop_overflow"),
    )
    require_audit_data(data)
    assert not data.desktop_overflow, (
        f"Desktop overflow detected at 1440px. Offenders: {culprit_summary}"
    )


@pytest.mark.responsive
def test_no_mobile_horizontal_overflow(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    record_finding,
):
    data = audit_cache[target.id]
    culprit_summary = ", ".join(
        f"{element.selector} (+{element.overflow_px}px)"
        for element in data.mobile_overflow_elements[:3]
    )
    record_finding(
        category="Responsive Layout",
        target=target,
        severity=Severity.HIGH,
        impact="Horizontal scrolling on mobile can hide content and make navigation harder.",
        recommendation=(
            f"Inspect the reported elements [{culprit_summary or 'mobile containers'}] "
            "and correct their responsive sizing."
        ),
        screenshot=data.screenshots.get("mobile_overflow"),
    )
    require_audit_data(data)
    assert not data.mobile_overflow, (
        f"Mobile overflow detected at 390px. Offenders: {culprit_summary}"
    )
