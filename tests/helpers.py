from __future__ import annotations

import pytest

from watchdog.models import PageAuditData


def require_audit_data(data: PageAuditData) -> None:
    """Skip dependent checks when navigation failed; availability reports the cause."""
    if data.error:
        pytest.skip(f"Page audit did not complete: {data.error}")
