from __future__ import annotations

import pytest

from tests.helpers import require_audit_data
from watchdog.config import WatchdogConfig
from watchdog.models import PageAuditData, Severity

pytestmark = pytest.mark.live


@pytest.mark.business
def test_product_catalog_lists_all_nine_products(
    audit_cache: dict[str, PageAuditData],
    cfg: WatchdogConfig,
    record_finding,
):
    target = next(page for page in cfg.targets if page.check_product_catalog)
    data = audit_cache[target.id]
    record_finding(
        category="Lead Flow & Product Parity",
        target=target,
        severity=Severity.HIGH,
        impact="Missing products reduce discoverability across the published product portfolio.",
        recommendation="Ensure every active product is represented on the public catalogue.",
    )
    require_audit_data(data)
    expected_names = {product.name for product in cfg.expected_products}
    missing = sorted(expected_names - set(data.products_detected))
    assert not missing, f"Products missing from catalogue: {missing}"


@pytest.mark.business
def test_contact_dropdown_synced_with_all_products(
    audit_cache: dict[str, PageAuditData],
    cfg: WatchdogConfig,
    record_finding,
):
    target = next(page for page in cfg.targets if page.check_contact_form)
    data = audit_cache[target.id]
    record_finding(
        category="Lead Flow & Product Parity",
        target=target,
        severity=Severity.HIGH,
        impact="An incomplete product selector can route prospective enquiries incorrectly.",
        recommendation="Keep the contact-page selector synchronized with the published catalogue.",
    )
    require_audit_data(data)
    options = " | ".join(data.contact_product_options).casefold()
    missing = [
        product.name
        for product in cfg.expected_products
        if not any(keyword.casefold() in options for keyword in product.keywords)
    ]
    assert not missing, (
        f"Products missing from contact selector: {missing}. "
        f"Live options: {data.contact_product_options}"
    )


@pytest.mark.business
def test_contact_form_core_inputs_present_readonly(
    audit_cache: dict[str, PageAuditData],
    cfg: WatchdogConfig,
    record_finding,
):
    target = next(page for page in cfg.targets if page.check_contact_form)
    data = audit_cache[target.id]
    record_finding(
        category="Lead Flow & Product Parity",
        target=target,
        severity=Severity.HIGH,
        impact="Missing lead-capture fields can prevent visitors from sending complete enquiries.",
        recommendation="Keep the expected name, email, phone, product, and message fields available.",
    )
    require_audit_data(data)
    required_fields = {"name", "email", "phone", "product", "message"}
    present = {field.casefold() for field in data.contact_form_fields}
    missing = sorted(required_fields - present)
    assert not missing, f"Core contact fields missing: {missing}; detected: {data.contact_form_fields}"
