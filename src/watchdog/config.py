from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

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
    check_internal_links: bool = False


@dataclass(frozen=True)
class WatchdogConfig:
    project_name: str
    version: str
    user_agent: str
    timeout_ms: int
    request_delay_sec: float
    max_load_time_ms: int
    max_ttfb_ms: int
    max_internal_links_per_page: int
    desktop_viewport: Viewport
    mobile_viewport: Viewport
    expected_products: list[ProductSpec]
    targets: list[TargetPage]
    known_typos: list[str]
    brand_kit_discouraged: list[str]
    broken_counter_patterns: list[str]
    required_headers: list[str]
    recommended_headers: list[str] = field(default_factory=list)


def validate_config(cfg: WatchdogConfig) -> None:
    """Fail early when configuration is ambiguous or unsafe to execute."""
    errors: list[str] = []

    if not cfg.project_name.strip():
        errors.append("project.name must not be empty")
    if cfg.timeout_ms <= 0:
        errors.append("project.timeout_ms must be greater than zero")
    if cfg.request_delay_sec < 0:
        errors.append("project.request_delay_sec must not be negative")
    if cfg.max_load_time_ms <= 0 or cfg.max_ttfb_ms <= 0:
        errors.append("performance budgets must be greater than zero")
    if cfg.max_internal_links_per_page < 0:
        errors.append("project.max_internal_links_per_page must not be negative")

    for label, viewport in (
        ("desktop", cfg.desktop_viewport),
        ("mobile", cfg.mobile_viewport),
    ):
        if viewport.width <= 0 or viewport.height <= 0:
            errors.append(f"{label} viewport dimensions must be positive")

    target_ids: set[str] = set()
    for target in cfg.targets:
        if target.id in target_ids:
            errors.append(f"duplicate target id: {target.id}")
        target_ids.add(target.id)
        parsed = urlparse(target.url)
        if parsed.scheme != "https" or not parsed.netloc:
            errors.append(f"target {target.id} must use an absolute HTTPS URL")
        if not target.id.strip() or not target.name.strip():
            errors.append("target ids and names must not be empty")

    product_names: set[str] = set()
    for product in cfg.expected_products:
        normalized = product.name.casefold()
        if normalized in product_names:
            errors.append(f"duplicate expected product: {product.name}")
        product_names.add(normalized)
        if not product.name.strip() or not product.keywords:
            errors.append(f"product {product.name!r} must have a name and keywords")

    if errors:
        raise ValueError("Invalid watchdog configuration:\n- " + "\n- ".join(errors))


def load_config(path: Path = DEFAULT_CONFIG_PATH) -> WatchdogConfig:
    """Load YAML into typed configuration and validate it before any browser starts."""
    try:
        raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"Unable to read configuration file {path}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML in configuration file {path}: {exc}") from exc

    if not isinstance(raw, dict):
        raise ValueError("Configuration root must be a YAML mapping")

    required_sections = {"project", "viewports", "copy_rules", "security_headers", "targets"}
    missing = sorted(required_sections - raw.keys())
    if missing:
        raise ValueError(f"Configuration is missing required section(s): {', '.join(missing)}")

    proj = raw["project"]
    vp = raw["viewports"]
    copy = raw["copy_rules"]
    sec = raw["security_headers"]

    try:
        cfg = WatchdogConfig(
            project_name=str(proj["name"]),
            version=str(proj["version"]),
            user_agent=str(proj["user_agent"]),
            timeout_ms=int(proj["timeout_ms"]),
            request_delay_sec=float(proj["request_delay_sec"]),
            max_load_time_ms=int(proj["max_load_time_ms"]),
            max_ttfb_ms=int(proj["max_ttfb_ms"]),
            max_internal_links_per_page=int(proj.get("max_internal_links_per_page", 0)),
            desktop_viewport=Viewport(**vp["desktop"]),
            mobile_viewport=Viewport(**vp["mobile"]),
            expected_products=[ProductSpec(**p) for p in raw.get("expected_products", [])],
            targets=[TargetPage(**t) for t in raw["targets"]],
            known_typos=list(copy["known_typos"]),
            brand_kit_discouraged=list(copy["brand_kit_discouraged"]),
            broken_counter_patterns=list(copy["broken_counter_patterns"]),
            required_headers=list(sec["required"]),
            recommended_headers=list(sec.get("recommended", [])),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Malformed watchdog configuration: {exc}") from exc

    validate_config(cfg)
    return cfg
