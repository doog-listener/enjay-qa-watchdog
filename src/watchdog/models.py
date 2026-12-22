from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


@dataclass
class OverflowElement:
    selector: str
    right_px: int
    viewport_px: int
    overflow_px: int


@dataclass
class CopyMatch:
    pattern: str
    snippet: str


@dataclass
class LinkCheckResult:
    url: str
    method: str
    status_code: int | None
    ok: bool
    error: str | None = None


@dataclass
class PageAuditData:
    target_id: str
    target_name: str
    requested_url: str
    final_url: str = ""
    status_code: int | None = None
    ttfb_ms: int | None = None
    dom_content_loaded_ms: int | None = None
    load_event_ms: int | None = None
    wall_time_ms: int | None = None
    title: str = ""
    meta_description: str = ""
    h1_texts: list[str] = field(default_factory=list)
    canonical_url: str = ""
    security_headers: dict[str, str | None] = field(default_factory=dict)
    console_errors: list[str] = field(default_factory=list)
    failed_requests: list[dict[str, Any]] = field(default_factory=list)
    broken_images: list[str] = field(default_factory=list)
    images_missing_alt: list[str] = field(default_factory=list)
    desktop_overflow: bool = False
    desktop_overflow_elements: list[OverflowElement] = field(default_factory=list)
    mobile_overflow: bool = False
    mobile_overflow_elements: list[OverflowElement] = field(default_factory=list)
    products_detected: list[str] = field(default_factory=list)
    contact_product_options: list[str] = field(default_factory=list)
    contact_form_fields: list[str] = field(default_factory=list)
    honeypot_detected: bool = False
    internal_link_checks: list[LinkCheckResult] = field(default_factory=list)
    typo_matches: list[CopyMatch] = field(default_factory=list)
    brand_kit_matches: list[CopyMatch] = field(default_factory=list)
    broken_counter_matches: list[str] = field(default_factory=list)
    screenshots: dict[str, str] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
