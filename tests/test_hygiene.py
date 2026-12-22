from __future__ import annotations

import pytest

from watchdog.config import TargetPage, WatchdogConfig
from watchdog.models import PageAuditData, Severity


@pytest.mark.hygiene
def test_https_enforced(target: TargetPage, audit_cache: dict[str, PageAuditData], record_finding):
    data = audit_cache[target.id]
    record_finding(
        category="Security & SEO Hygiene",
        target=target,
        severity=Severity.HIGH,
        impact="Unencrypted HTTP exposes user form inputs and triggers browser 'Not Secure' warnings.",
        recommendation="Enforce 301 HTTP-to-HTTPS redirection at the edge/CDN.",
    )
    assert data.final_url.startswith("https://"), f"Expected HTTPS URL, landed on: {data.final_url}"


@pytest.mark.hygiene
def test_required_security_headers(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    cfg: WatchdogConfig,
    record_finding,
):
    data = audit_cache[target.id]
    missing = [h for h in cfg.required_headers if not data.security_headers.get(h)]
    record_finding(
        category="Security & SEO Hygiene",
        target=target,
        severity=Severity.HIGH,
        impact="Missing transport and clickjacking headers leave product sites below the security baseline already enforced on enjayworld.com.",
        recommendation=f"Configure web server/CDN to send: {', '.join(missing) if missing else 'HSTS, X-Content-Type-Options, X-Frame-Options'}.",
    )
    assert not missing, f"Missing required security header(s): {missing}"


@pytest.mark.hygiene
def test_seo_metadata_present(
    target: TargetPage, audit_cache: dict[str, PageAuditData], record_finding
):
    data = audit_cache[target.id]
    record_finding(
        category="Security & SEO Hygiene",
        target=target,
        severity=Severity.LOW,
        impact="Missing title, meta description, or H1 weakens organic search click-through rates.",
        recommendation="Ensure every public route defines a unique <title>, meta description, and primary <h1>.",
    )
    issues = []
    if not data.title:
        issues.append("missing <title>")
    if not data.meta_description:
        issues.append("missing meta description")
    if not data.h1_texts:
        issues.append("missing <h1>")
    assert not issues, f"SEO metadata gap(s): {', '.join(issues)}"


@pytest.mark.hygiene
def test_meaningful_images_have_alt_text(
    target: TargetPage, audit_cache: dict[str, PageAuditData], record_finding
):
    data = audit_cache[target.id]
    record_finding(
        category="Security & SEO Hygiene",
        target=target,
        severity=Severity.LOW,
        impact="Visible images without alt text hurt accessibility (WCAG 1.1.1) and image SEO.",
        recommendation="Add concise descriptive alt attributes to meaningful images, or mark decorative icons with alt='' and aria-hidden='true'.",
    )
    count = len(data.images_missing_alt)
    assert count == 0, (
        f"{count} visible non-decorative image(s) missing alt text (samples: {data.images_missing_alt[:3]})"
    )