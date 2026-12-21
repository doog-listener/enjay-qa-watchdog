"""
Phase 1: Non-destructive live reconnaissance across Enjay's public pages.
Captures verified DOM state, form structures, timing metrics, headers, and live copy
so Phase 2 Pytest assertions are grounded in real selectors.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from playwright.sync_api import sync_playwright  # noqa: E402
from watchdog.config import TargetPage, WatchdogConfig, load_config  # noqa: E402

OUT_PATH = ROOT / "reports" / "recon_snapshot.json"


def inspect_target(context, target: TargetPage, cfg: WatchdogConfig) -> dict:
    page = context.new_page()
    console_errors: list[str] = []
    failed_requests: list[dict] = []

    page.on(
        "console",
        lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
    )
    page.on("pageerror", lambda err: console_errors.append(str(err)))
    page.on(
        "response",
        lambda res: failed_requests.append({"url": res.url, "status": res.status})
        if res.status >= 400
        else None,
    )

    record: dict = {
        "id": target.id,
        "name": target.name,
        "requested_url": target.url,
        "final_url": None,
        "status": None,
        "timings_ms": {},
        "title": None,
        "meta_description": None,
        "h1_texts": [],
        "security_headers": {},
        "console_errors": [],
        "failed_requests": [],
        "broken_images": [],
        "images_missing_alt": 0,
        "desktop_overflow": False,
        "mobile_overflow": False,
        "select_dropdowns": [],
        "form_inputs": [],
        "products_detected_on_page": [],
        "matched_typos": [],
        "matched_brand_kit_flags": [],
        "matched_counters_raw_html": [],
        "matched_counters_rendered": [],
        "error": None,
    }

    try:
        page.set_viewport_size(
            {"width": cfg.desktop_viewport.width, "height": cfg.desktop_viewport.height}
        )

        start = time.perf_counter()
        response = page.goto(target.url, wait_until="domcontentloaded", timeout=cfg.timeout_ms)
        raw_html = page.content()

        try:
            page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            pass

        wall_ms = round((time.perf_counter() - start) * 1000)
        record["final_url"] = page.url

        nav_timing = page.evaluate(
            """() => {
                const nav = performance.getEntriesByType('navigation')[0];
                if (!nav) return {};
                return {
                    ttfb_ms: Math.round(nav.responseStart - nav.requestStart),
                    dom_content_loaded_ms: Math.round(nav.domContentLoadedEventEnd - nav.startTime),
                    load_event_ms: Math.round(nav.loadEventEnd - nav.startTime)
                };
            }"""
        )
        nav_timing["wall_ms"] = wall_ms
        record["timings_ms"] = nav_timing

        if response:
            record["status"] = response.status
            headers = {k.lower(): v for k, v in response.headers.items()}
            for h in cfg.required_headers + cfg.recommended_headers:
                record["security_headers"][h] = headers.get(h)

        record["title"] = page.title()
        meta_loc = page.locator('meta[name="description"]')
        if meta_loc.count() > 0:
            record["meta_description"] = meta_loc.first.get_attribute("content")

        record["h1_texts"] = [
            t.strip() for t in page.locator("h1").all_inner_texts() if t.strip()
        ]

        rendered_text = page.inner_text("body")

        record["broken_images"] = page.evaluate(
            """() => Array.from(document.images)
                .filter(img => !img.complete || img.naturalWidth === 0)
                .map(img => img.getAttribute('src') || img.alt || 'unknown')"""
        )
        record["images_missing_alt"] = page.evaluate(
            """() => Array.from(document.images)
                .filter(img => !img.hasAttribute('alt') || img.getAttribute('alt').trim() === '')
                .length"""
        )

        record["desktop_overflow"] = page.evaluate(
            "() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2"
        )

        # Read-only form & dropdown inspection (never clicks submit)
        record["select_dropdowns"] = page.evaluate(
            """() => Array.from(document.querySelectorAll('select')).map(sel => ({
                name: sel.name || sel.id || sel.getAttribute('aria-label') || 'unnamed-select',
                options: Array.from(sel.options).map(o => o.textContent.trim()).filter(Boolean)
            }))"""
        )

        if target.check_contact_form:
            record["form_inputs"] = page.evaluate(
                """() => Array.from(document.querySelectorAll('form input, form textarea, form select, form button[role="combobox"]')).map(el => ({
                    tag: el.tagName.toLowerCase(),
                    type: el.getAttribute('type') || '',
                    name: el.getAttribute('name') || el.id || '',
                    placeholder: el.getAttribute('placeholder') || el.getAttribute('aria-label') || ''
                }))"""
            )

        # Product presence check
        lower_text = rendered_text.lower()
        for prod in cfg.expected_products:
            if any(kw.lower() in lower_text for kw in prod.keywords):
                record["products_detected_on_page"].append(prod.name)

        # Copy, Brand Kit, and SSR counter checks
        surface = f"{record['title'] or ''}\n{rendered_text}"
        for typo in cfg.known_typos:
            if typo.lower() in surface.lower():
                record["matched_typos"].append(typo)

        for phrase in cfg.brand_kit_discouraged:
            if phrase.lower() in surface.lower():
                record["matched_brand_kit_flags"].append(phrase)

        for pat in cfg.broken_counter_patterns:
            if pat.lower() in raw_html.lower():
                record["matched_counters_raw_html"].append(pat)
            if pat.lower() in rendered_text.lower():
                record["matched_counters_rendered"].append(pat)

        # Mobile viewport overflow check
        page.set_viewport_size(
            {"width": cfg.mobile_viewport.width, "height": cfg.mobile_viewport.height}
        )
        page.wait_for_timeout(400)
        record["mobile_overflow"] = page.evaluate(
            "() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2"
        )

        record["console_errors"] = console_errors[:15]
        record["failed_requests"] = failed_requests[:15]

    except Exception as exc:
        record["error"] = str(exc)
    finally:
        page.close()

    return record


def main() -> None:
    cfg = load_config()
    results = []

    print("=" * 76)
    print(f"{cfg.project_name.upper()} — PHASE 1 LIVE RECONNAISSANCE (READ-ONLY)")
    print("=" * 76)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(user_agent=cfg.user_agent)

        for target in cfg.targets:
            print(f"\n[*] Inspecting: {target.name} ({target.url})")
            res = inspect_target(context, target, cfg)
            results.append(res)

            if res["error"]:
                print(f"    ERROR: {res['error']}")
            else:
                t = res["timings_ms"]
                print(
                    f"    Status: {res['status']} | Final: {res['final_url']} | "
                    f"TTFB: {t.get('ttfb_ms')}ms | Wall: {t.get('wall_ms')}ms"
                )
                print(f"    Title: {res['title']}")
                print(
                    f"    ConsoleErrs: {len(res['console_errors'])} | "
                    f"FailedReqs: {len(res['failed_requests'])} | "
                    f"BrokenImgs: {len(res['broken_images'])} | "
                    f"NoAltImgs: {res['images_missing_alt']}"
                )
                print(
                    f"    Overflow -> Desktop: {res['desktop_overflow']} | "
                    f"Mobile: {res['mobile_overflow']}"
                )
                missing_sec = [
                    k for k in cfg.required_headers if not res["security_headers"].get(k)
                ]
                if missing_sec:
                    print(f"    Missing Required Security Headers: {missing_sec}")
                if res["select_dropdowns"]:
                    for dd in res["select_dropdowns"]:
                        print(f"    <select> [{dd['name']}]: {dd['options']}")
                if res["form_inputs"]:
                    print(f"    Contact Form Inputs: {res['form_inputs']}")
                if target.check_product_catalog:
                    print(f"    Products Detected ({len(res['products_detected_on_page'])}/9): {res['products_detected_on_page']}")
                if res["matched_typos"]:
                    print(f"    Typos Found: {res['matched_typos']}")
                if res["matched_brand_kit_flags"]:
                    print(f"    Brand Kit Flags: {res['matched_brand_kit_flags']}")
                if res["matched_counters_raw_html"] or res["matched_counters_rendered"]:
                    print(
                        f"    Counters -> RawHTML: {res['matched_counters_raw_html']} | "
                        f"Rendered: {res['matched_counters_rendered']}"
                    )

            time.sleep(cfg.request_delay_sec)

        browser.close()

    payload = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "results": results,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[+] Snapshot written to: {OUT_PATH}")


if __name__ == "__main__":
    main()