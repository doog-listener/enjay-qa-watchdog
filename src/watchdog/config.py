from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "targets.yaml"


@dataclass(frozen=True)
class Viewport:
    width: int
    height: int


@dataclass(frozen=True)
class ProductSpec:
    name: str
    keywords: list[str]


@dataclass(frozen=True)
class TargetPage:
    id: str
    name: str
    url: str
    check_counters: bool = False
    check_product_catalog: bool = False
    check_contact_form: bool = False
    check_copy: bool = False


@dataclass(frozen=True)
class WatchdogConfig:
    project_name: str
    version: str
    user_agent: str
    timeout_ms: int
    request_delay_sec: float
    max_load_time_ms: int
    max_ttfb_ms: int
    desktop_viewport: Viewport
    mobile_viewport: Viewport
    expected_products: list[ProductSpec]
    targets: list[TargetPage]
    known_typos: list[str]
    brand_kit_discouraged: list[str]
    broken_counter_patterns: list[str]
    required_headers: list[str]
    recommended_headers: list[str] = field(default_factory=list)


def load_config(path: Path = DEFAULT_CONFIG_PATH) -> WatchdogConfig:
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    proj = raw["project"]
    vp = raw["viewports"]
    copy = raw["copy_rules"]
    sec = raw["security_headers"]

    return WatchdogConfig(
        project_name=proj["name"],
        version=proj["version"],
        user_agent=proj["user_agent"],
        timeout_ms=int(proj["timeout_ms"]),
        request_delay_sec=float(proj["request_delay_sec"]),
        max_load_time_ms=int(proj["max_load_time_ms"]),
        max_ttfb_ms=int(proj["max_ttfb_ms"]),
        desktop_viewport=Viewport(**vp["desktop"]),
        mobile_viewport=Viewport(**vp["mobile"]),
        expected_products=[ProductSpec(**p) for p in raw["expected_products"]],
        targets=[TargetPage(**t) for t in raw["targets"]],
        known_typos=list(copy["known_typos"]),
        brand_kit_discouraged=list(copy["brand_kit_discouraged"]),
        broken_counter_patterns=list(copy["broken_counter_patterns"]),
        required_headers=list(sec["required"]),
        recommended_headers=list(sec.get("recommended", [])),
    )