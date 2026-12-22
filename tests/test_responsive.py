from __future__ import annotations

import pytest

from watchdog.config import TargetPage
from watchdog.models import PageAuditData, Severity


@pytest.mark.responsive
def test_no_desktop_horizontal_overflow(
    target: TargetPage, audit_cache: dict[str, PageAuditData], record_finding
):
    data = audit_cache[target.id]
    culprit_summary = ", ".join(
        f"{el.selector} (+{el.overflow_px}px)" for el in data.desktop_overflow_elements[:3]
    )
    record_finding(
        category="Responsive Layout",
        target=target,
        severity=Severity.HIGH,
        impact="Elements extending past the 1440px desktop viewport create unwanted horizontal scrollbars and clipped UI.",
        recommendation=f"Inspect overflowing container(s) [{culprit_summary or 'check wide section'}] and constrain width with max-width: 100% or overflow-x: clip.",
        screenshot=data.screenshots.get("desktop_overflow"),
    )
    assert not data.desktop_overflow, (
        f"Desktop horizontal overflow detected at 1440x900. Offending element(s): {culprit_summary}"
    )


@pytest.mark.responsive
def test_no_mobile_horizontal_overflow(
    target: TargetPage, audit_cache: dict[str, PageAuditData], record_finding
):
    data = audit_cache[target.id]
    culprit_summary = ", ".join(
        f"{el.selector} (+{el.overflow_px}px)" for el in data.mobile_overflow_elements[:3]
    )
    record_finding(
        category="Responsive Layout",
        target=target,
        severity=Severity.HIGH,
        impact="Horizontal scrolling on 390px mobile screens degrades usability for mobile leads and job applicants.",
        recommendation=f"Wrap wide tables/sections responsively and inspect [{culprit_summary or 'mobile container'}].",
        screenshot=data.screenshots.get("mobile_overflow"),
    )
    assert not data.mobile_overflow, (
        f"Mobile horizontal overflow detected at 390x844. Offending element(s): {culprit_summary}"
    )