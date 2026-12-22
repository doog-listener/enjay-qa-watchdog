from __future__ import annotations

import time
from pathlib import Path

from playwright.sync_api import BrowserContext

from watchdog.config import TargetPage, WatchdogConfig
from watchdog.models import PageAuditData
from watchdog.pages import BasePage, ContactPage, ProductsPage


def audit_target(
    context: BrowserContext,
    target: TargetPage,
    cfg: WatchdogConfig,
    screenshots_dir: Path,
) -> PageAuditData:
    """Execute a complete, single-pass non-destructive audit of one target URL."""
    raw_page = context.new_page()
    data = PageAuditData(
        target_id=target.id,
        target_name=target.name,
        requested_url=target.url,
    )

    try:
        if target.check_product_catalog:
            pom: BasePage = ProductsPage(raw_page, timeout_ms=cfg.timeout_ms)
        elif target.check_contact_form:
            pom = ContactPage(raw_page, timeout_ms=cfg.timeout_ms)
        else:
            pom = BasePage(raw_page, timeout_ms=cfg.timeout_ms)

        response, wall_ms, raw_html = pom.navigate(target.url, cfg.desktop_viewport)
        data.final_url = raw_page.url
        data.wall_time_ms = wall_ms

        if response:
            data.status_code = response.status
            headers = {k.lower(): v for k, v in response.headers.items()}
            for h in cfg.required_headers + cfg.recommended_headers:
                data.security_headers[h] = headers.get(h)

        timings = pom.get_navigation_timings()
        data.ttfb_ms = timings.get("ttfb_ms")
        data.dom_content_loaded_ms = timings.get("dom_content_loaded_ms")
        data.load_event_ms = timings.get("load_event_ms")

        # Scroll down to load lazy assets accurately before checking images
        pom.scroll_to_load_lazy_assets()

        seo = pom.get_seo_metadata()
        data.title = seo["title"]
        data.meta_description = seo["meta_description"]
        data.canonical_url = seo["canonical_url"]
        data.h1_texts = seo["h1_texts"]

        data.broken_images = pom.get_broken_visible_images()
        data.images_missing_alt = pom.get_meaningful_images_missing_alt()

        # Desktop layout check + evidence screenshot if overflow detected
        d_overflow, d_culprits = pom.detect_horizontal_overflow()
        data.desktop_overflow = d_overflow
        data.desktop_overflow_elements = d_culprits
        if d_overflow:
            data.screenshots["desktop_overflow"] = pom.capture_evidence_screenshot(
                screenshots_dir / f"{target.id}_desktop_overflow.png",
                highlight_overflow=True,
            )

        # Business logic checks (Product catalog & Contact dropdown)
        rendered_text = raw_page.inner_text("body")
        if isinstance(pom, ProductsPage):
            data.products_detected = pom.detect_products(cfg.expected_products)

        if isinstance(pom, ContactPage):
            data.contact_product_options = pom.get_product_dropdown_options()
            fields, honeypot = pom.inspect_form_fields()
            data.contact_form_fields = fields
            data.honeypot_detected = honeypot

        # Content QA (typos, Brand Kit compliance, counter regression guard)
        surface = f"{data.title}\n{rendered_text}"
        data.typo_matches = pom.find_copy_matches(cfg.known_typos, surface)
        if data.typo_matches:
            data.screenshots["typo"] = pom.capture_evidence_screenshot(
                screenshots_dir / f"{target.id}_typo.png",
                highlight_text=data.typo_matches[0].pattern,
            )

        data.brand_kit_matches = pom.find_copy_matches(cfg.brand_kit_discouraged, surface)
        if data.brand_kit_matches:
            data.screenshots["brand_kit"] = pom.capture_evidence_screenshot(
                screenshots_dir / f"{target.id}_brand_kit.png",
                highlight_text=data.brand_kit_matches[0].pattern,
            )

        if target.check_counters:
            data.broken_counter_matches = [
                pat
                for pat in cfg.broken_counter_patterns
                if pat.lower() in rendered_text.lower()
            ]
            if data.broken_counter_matches:
                data.screenshots["counters"] = pom.capture_evidence_screenshot(
                    screenshots_dir / f"{target.id}_counters.png",
                    highlight_text=data.broken_counter_matches[0],
                )

        # Mobile viewport layout check
        raw_page.set_viewport_size(
            {"width": cfg.mobile_viewport.width, "height": cfg.mobile_viewport.height}
        )
        raw_page.wait_for_timeout(400)
        m_overflow, m_culprits = pom.detect_horizontal_overflow()
        data.mobile_overflow = m_overflow
        data.mobile_overflow_elements = m_culprits
        if m_overflow:
            data.screenshots["mobile_overflow"] = pom.capture_evidence_screenshot(
                screenshots_dir / f"{target.id}_mobile_overflow.png",
                highlight_overflow=True,
            )

        data.console_errors = pom.console_errors[:15]
        data.failed_requests = pom.failed_requests[:15]

    except Exception as exc:
        data.error = str(exc)
    finally:
        raw_page.close()
        time.sleep(cfg.request_delay_sec)

    return data