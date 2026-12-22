from __future__ import annotations

import pytest

from tests.helpers import require_audit_data
from watchdog.config import TargetPage, WatchdogConfig
from watchdog.models import PageAuditData, Severity

pytestmark = pytest.mark.live


@pytest.mark.hygiene
def test_https_enforced(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    record_finding,
):
    data = audit_cache[target.id]
    record_finding(
        category="Security & SEO Hygiene",
        target=target,
        severity=Severity.HIGH,
        impact="Public pages should not leave visitors on an unencrypted HTTP route.",
        recommendation="Configure the edge or web server to redirect HTTP requests to HTTPS.",
    )
    require_audit_data(data)
    assert data.final_url.startswith("https://"), (
        f"Expected HTTPS URL, landed on: {data.final_url}"
    )


@pytest.mark.hygiene
def test_required_security_headers(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    cfg: WatchdogConfig,
    record_finding,
):
    data = audit_cache[target.id]
    missing = [header for header in cfg.required_headers if not data.security_headers.get(header)]
    record_finding(
        category="Security & SEO Hygiene",
        target=target,
        severity=Severity.HIGH,
        impact="Missing baseline response headers weaken browser-side security protections.",
        recommendation=(
            "Configure the web server or CDN to send missing headers: "
            f"{', '.join(missing) if missing else ', '.join(cfg.required_headers)}."
        ),
    )
    require_audit_data(data)
    assert not missing, f"Missing required security headers: {missing}"


@pytest.mark.hygiene
def test_seo_metadata_present(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    record_finding,
):
    data = audit_cache[target.id]
    record_finding(
        category="Security & SEO Hygiene",
        target=target,
        severity=Severity.LOW,
        impact="Missing page metadata can weaken search presentation and document structure.",
        recommendation="Provide a meaningful title, meta description, and primary H1 for each public page.",
    )
    require_audit_data(data)
    issues = []
    if not data.title:
        issues.append("missing <title>")
    if not data.meta_description:
        issues.append("missing meta description")
    if not data.h1_texts:
        issues.append("missing <h1>")
    assert not issues, f"SEO metadata gaps: {', '.join(issues)}"


@pytest.mark.hygiene
def test_meaningful_images_have_alt_text(
    target: TargetPage,
    audit_cache: dict[str, PageAuditData],
    record_finding,
):
    data = audit_cache[target.id]
    record_finding(
        category="Security & SEO Hygiene",
        target=target,
        severity=Severity.LOW,
        impact="Meaningful images without text alternatives are less accessible to assistive technology.",
        recommendation="Add descriptive alt text or mark genuinely decorative images appropriately.",
    )
    require_audit_data(data)
    assert not data.images_missing_alt, (
        f"{len(data.images_missing_alt)} visible image(s) missing alt text; "
        f"samples: {data.images_missing_alt[:3]}"
    )
