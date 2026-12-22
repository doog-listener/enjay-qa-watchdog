from __future__ import annotations

import pytest

from watchdog.models import LinkCheckResult, PageAuditData

pytestmark = pytest.mark.unit


def test_page_audit_data_serializes_nested_link_results():
    data = PageAuditData(
        target_id="sample",
        target_name="Sample",
        requested_url="https://example.com",
        internal_link_checks=[
            LinkCheckResult(
                url="https://example.com/about",
                method="HEAD",
                status_code=200,
                ok=True,
            )
        ],
    )
    serialized = data.to_dict()
    assert serialized["target_id"] == "sample"
    assert serialized["internal_link_checks"][0]["status_code"] == 200
    assert serialized["internal_link_checks"][0]["ok"] is True
