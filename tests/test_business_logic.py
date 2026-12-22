from __future__ import annotations

import pytest

from watchdog.config import WatchdogConfig
from watchdog.models import PageAuditData, Severity


@pytest.mark.business
def test_product_catalog_lists_all_nine_products(
    audit_cache: dict[str, PageAuditData], cfg: WatchdogConfig, record_finding
):
    target = next(t for t in cfg.targets if t.check_product_catalog)
    data = audit_cache[target.id]
    record_finding(
        category="Lead Flow & Product Parity",
        target=target,
        severity=Severity.HIGH,
        impact="Missing products on the catalog page reduce discoverability across Enjay's 9-product suite.",
        recommendation="Ensure every active Enjay SaaS product is rendered on /products.",
    )
    expected_names = {p.name for p in cfg.expected_products}
    missing = sorted(expected_names - set(data.products_detected))
    assert not missing, f"Products missing from catalog page: {missing}"


@pytest.mark.business
def test_contact_dropdown_synced_with_all_nine_products(
    audit_cache: dict[str, PageAuditData], cfg: WatchdogConfig, record_finding
):
    target = next(t for t in cfg.targets if t.check_contact_form)
    data = audit_cache[target.id]
    record_finding(
        category="Lead Flow & Product Parity",
        target=target,
        severity=Severity.HIGH,
        impact="Leads interested in an unlisted product may drop off or get routed to the wrong sales team.",
        recommendation="Keep the /contact product dropdown synchronized with all 9 products in the catalog.",
    )
    dropdown_joined = " | ".join(data.contact_product_options).lower()
    missing = [
        prod.name
        for prod in cfg.expected_products
        if not any(kw.lower() in dropdown_joined for kw in prod.keywords)
    ]
    assert not missing, (
        f"Products missing from /contact dropdown: {missing}. Live options: {data.contact_product_options}"
    )


@pytest.mark.business
def test_contact_form_core_inputs_present_readonly(
    audit_cache: dict[str, PageAuditData], cfg: WatchdogConfig, record_finding
):
    target = next(t for t in cfg.targets if t.check_contact_form)
    data = audit_cache[target.id]
    record_finding(
        category="Lead Flow & Product Parity",
        target=target,
        severity=Severity.HIGH,
        impact="Broken or missing lead-capture fields prevent inbound sales inquiries.",
        recommendation="Ensure core form fields (name, email, phone, product, message) stay rendered.",
    )
    required_fields = {"name", "email", "phone", "product", "message"}
    present = {f.lower() for f in data.contact_form_fields}
    missing = sorted(required_fields - present)
    assert not missing, f"Core lead-form fields missing: {missing}. Detected: {data.contact_form_fields}"