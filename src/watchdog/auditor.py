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
            page_object: BasePage = ProductsPage(raw_page, timeout_ms=cfg.timeout_ms)
        elif target.check_contact_form:
            page_object = ContactPage(raw_page, timeout_ms=cfg.timeout_ms)
        else:
            page_object = BasePage(raw_page, timeout_ms=cfg.timeout_ms)

        response, wall_ms = page_object.navigate(target.url, cfg.desktop_viewport)
        data.final_url = raw_page.url
        data.wall_time_ms = wall_ms

        if response:
            data.status_code = response.status
            headers = {key.lower(): value for key, value in response.headers.items()}
            for header in cfg.required_headers + cfg.recommended_headers:
                data.security_headers[header] = headers.get(header)

        timings = page_object.get_navigation_timings()
        data.ttfb_ms = timings.get("ttfb_ms")
        data.dom_content_loaded_ms = timings.get("dom_content_loaded_ms")
        data.load_event_ms = timings.get("load_event_ms")

        page_object.scroll_to_load_lazy_assets()

        seo = page_object.get_seo_metadata()
        data.title = seo["title"]
        data.meta_description = seo["meta_description"]
        data.canonical_url = seo["canonical_url"]
        data.h1_texts = seo["h1_texts"]

        data.broken_images = page_object.get_broken_visible_images()
        data.images_missing_alt = page_object.get_meaningful_images_missing_alt()

        desktop_overflow, desktop_culprits = page_object.detect_horizontal_overflow()
        data.desktop_overflow = desktop_overflow
        data.desktop_overflow_elements = desktop_culprits
        if desktop_overflow:
            data.screenshots["desktop_overflow"] = page_object.capture_evidence_screenshot(
                screenshots_dir / f"{target.id}_desktop_overflow.png",
                highlight_overflow=True,
            )

        rendered_text = raw_page.inner_text("body")
        if isinstance(page_object, ProductsPage):
            data.products_detected = page_object.detect_products(cfg.expected_products)

        if isinstance(page_object, ContactPage):
            data.contact_product_options = page_object.get_product_dropdown_options()
            fields, honeypot = page_object.inspect_form_fields()
            data.contact_form_fields = fields
            data.honeypot_detected = honeypot

        surface = f"{data.title}\n{rendered_text}"
        data.typo_matches = page_object.find_copy_matches(cfg.known_typos, surface)
        if data.typo_matches:
            data.screenshots["typo"] = page_object.capture_evidence_screenshot(
                screenshots_dir / f"{target.id}_typo.png",
                highlight_text=data.typo_matches[0].pattern,
            )

        data.brand_kit_matches = page_object.find_copy_matches(
            cfg.brand_kit_discouraged, surface
        )
        if data.brand_kit_matches:
            data.screenshots["brand_kit"] = page_object.capture_evidence_screenshot(
                screenshots_dir / f"{target.id}_brand_kit.png",
                highlight_text=data.brand_kit_matches[0].pattern,
            )

        if target.check_counters:
            data.broken_counter_matches = [
                pattern
                for pattern in cfg.broken_counter_patterns
                if pattern.casefold() in rendered_text.casefold()
            ]
            if data.broken_counter_matches:
                data.screenshots["counters"] = page_object.capture_evidence_screenshot(
                    screenshots_dir / f"{target.id}_counters.png",
                    highlight_text=data.broken_counter_matches[0],
                )

        if target.check_internal_links:
            data.internal_link_checks = page_object.check_internal_links(
                cfg.max_internal_links_per_page
            )

        raw_page.set_viewport_size(
            {"width": cfg.mobile_viewport.width, "height": cfg.mobile_viewport.height}
        )
        raw_page.wait_for_timeout(400)
        mobile_overflow, mobile_culprits = page_object.detect_horizontal_overflow()
        data.mobile_overflow = mobile_overflow
        data.mobile_overflow_elements = mobile_culprits
        if mobile_overflow:
            data.screenshots["mobile_overflow"] = page_object.capture_evidence_screenshot(
                screenshots_dir / f"{target.id}_mobile_overflow.png",
                highlight_overflow=True,
            )

        data.console_errors = page_object.console_errors[:15]
        data.failed_requests = page_object.failed_requests[:15]

    except Exception as exc:
        data.error = f"{type(exc).__name__}: {exc}"
    finally:
        raw_page.close()
        time.sleep(cfg.request_delay_sec)

    return data
