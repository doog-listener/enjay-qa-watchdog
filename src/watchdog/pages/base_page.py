from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, Response

from watchdog.config import Viewport
from watchdog.models import CopyMatch, LinkCheckResult, OverflowElement
from watchdog.text import find_copy_matches


class BasePage:
    """Base Page Object encapsulating non-destructive DOM, layout, and performance checks."""

    _IGNORED_CONSOLE_PATTERNS = (
        "font-size:0;color:transparent",
        "challenges.cloudflare.com",
    )
    _IGNORED_NETWORK_HOSTS = ("challenges.cloudflare.com",)

    def __init__(self, page: Page, timeout_ms: int = 30000) -> None:
        self.page = page
        self.timeout_ms = timeout_ms
        self.console_errors: list[str] = []
        self.failed_requests: list[dict[str, Any]] = []
        self._attach_listeners()

    def _attach_listeners(self) -> None:
        def _on_console(msg) -> None:
            if msg.type != "error":
                return
            message = msg.text or ""
            if any(pattern in message for pattern in self._IGNORED_CONSOLE_PATTERNS):
                return
            self.console_errors.append(message)

        def _on_response(response) -> None:
            if response.status < 400:
                return
            if any(host in response.url for host in self._IGNORED_NETWORK_HOSTS):
                return
            self.failed_requests.append(
                {
                    "url": response.url,
                    "status": response.status,
                    "resource_type": response.request.resource_type,
                }
            )

        self.page.on("console", _on_console)
        self.page.on("pageerror", lambda error: self.console_errors.append(str(error)))
        self.page.on("response", _on_response)

    def navigate(self, url: str, viewport: Viewport) -> tuple[Response | None, int]:
        self.page.set_viewport_size({"width": viewport.width, "height": viewport.height})
        start = time.perf_counter()
        response = self.page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
        try:
            self.page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            # Some marketing pages keep analytics or chat connections open.
            pass
        wall_ms = round((time.perf_counter() - start) * 1000)
        return response, wall_ms

    def scroll_to_load_lazy_assets(self) -> None:
        """Scroll incrementally to trigger lazy assets before image inspection."""
        self.page.evaluate(
            """async () => {
                const step = Math.max(window.innerHeight * 0.75, 450);
                const maxScroll = Math.min(document.body.scrollHeight, 12000);
                for (let y = 0; y <= maxScroll; y += step) {
                    window.scrollTo(0, y);
                    await new Promise(resolve => setTimeout(resolve, 120));
                }
                window.scrollTo(0, 0);
                await new Promise(resolve => setTimeout(resolve, 300));
            }"""
        )
        try:
            self.page.wait_for_load_state("networkidle", timeout=4000)
        except Exception:
            pass

    def get_navigation_timings(self) -> dict[str, int | None]:
        return self.page.evaluate(
            """() => {
                const nav = performance.getEntriesByType('navigation')[0];
                if (!nav) {
                    return { ttfb_ms: null, dom_content_loaded_ms: null, load_event_ms: null };
                }
                return {
                    ttfb_ms: nav.responseStart > 0
                        ? Math.max(0, Math.round(nav.responseStart - nav.requestStart))
                        : null,
                    dom_content_loaded_ms: nav.domContentLoadedEventEnd > 0
                        ? Math.round(nav.domContentLoadedEventEnd - nav.startTime)
                        : null,
                    load_event_ms: nav.loadEventEnd > 0
                        ? Math.round(nav.loadEventEnd - nav.startTime)
                        : null
                };
            }"""
        )

    def get_seo_metadata(self) -> dict[str, Any]:
        meta_desc = ""
        desc_locator = self.page.locator('meta[name="description"]')
        if desc_locator.count() > 0:
            meta_desc = (desc_locator.first.get_attribute("content") or "").strip()

        canonical = ""
        canonical_locator = self.page.locator('link[rel="canonical"]')
        if canonical_locator.count() > 0:
            canonical = (canonical_locator.first.get_attribute("href") or "").strip()

        h1_texts = [
            text.strip()
            for text in self.page.locator("h1").all_inner_texts()
            if text.strip()
        ]
        return {
            "title": (self.page.title() or "").strip(),
            "meta_description": meta_desc,
            "canonical_url": canonical,
            "h1_texts": h1_texts,
        }

    def get_broken_visible_images(self) -> list[str]:
        """Return truly broken visible images after lazy assets have been requested."""
        dom_broken: list[str] = self.page.evaluate(
            """() => {
                const broken = [];
                for (const image of document.images) {
                    const style = window.getComputedStyle(image);
                    const visible = style.display !== 'none'
                        && style.visibility !== 'hidden'
                        && image.offsetParent !== null;
                    if (!visible) continue;
                    const src = image.currentSrc || image.getAttribute('src') || '';
                    if (!src || src.startsWith('data:image/svg')) continue;
                    if (image.complete && image.naturalWidth === 0) broken.push(src);
                }
                return [...new Set(broken)];
            }"""
        )
        network_broken = [
            request["url"]
            for request in self.failed_requests
            if request.get("resource_type") == "image"
        ]
        return sorted(set(dom_broken + network_broken))

    def get_meaningful_images_missing_alt(self) -> list[str]:
        """Find visible, non-decorative images missing an alt attribute."""
        return self.page.evaluate(
            """() => {
                const missing = [];
                for (const image of document.images) {
                    const style = window.getComputedStyle(image);
                    const visible = style.display !== 'none'
                        && style.visibility !== 'hidden'
                        && image.offsetParent !== null;
                    if (!visible) continue;
                    const ariaHidden = image.getAttribute('aria-hidden') === 'true';
                    const role = (image.getAttribute('role') || '').toLowerCase();
                    if (ariaHidden || role === 'presentation' || role === 'none') continue;
                    const alt = image.getAttribute('alt');
                    if (alt === null || alt.trim() === '') {
                        const src = image.getAttribute('src') || image.currentSrc || 'inline-image';
                        missing.push(src.slice(0, 140));
                    }
                }
                return missing;
            }"""
        )

    def detect_horizontal_overflow(self) -> tuple[bool, list[OverflowElement]]:
        """Detect horizontal overflow and pinpoint offending DOM selectors."""
        data = self.page.evaluate(
            """() => {
                const viewportWidth = document.documentElement.clientWidth;
                const hasOverflow = document.documentElement.scrollWidth > viewportWidth + 2;
                const culprits = [];
                if (hasOverflow) {
                    for (const element of document.querySelectorAll('body *')) {
                        const rect = element.getBoundingClientRect();
                        if (rect.width === 0 || rect.height === 0) continue;
                        if (rect.right > viewportWidth + 2) {
                            const tag = element.tagName.toLowerCase();
                            const id = element.id ? '#' + element.id : '';
                            const rawClass = typeof element.className === 'string'
                                ? element.className
                                : (element.getAttribute('class') || '');
                            const classes = rawClass.trim().split(/\\s+/)
                                .filter(Boolean).slice(0, 2)
                                .map(name => '.' + name).join('');
                            culprits.push({
                                selector: tag + id + classes,
                                right_px: Math.round(rect.right),
                                viewport_px: viewportWidth,
                                overflow_px: Math.round(rect.right - viewportWidth)
                            });
                        }
                    }
                    culprits.sort((left, right) => right.overflow_px - left.overflow_px);
                }
                return { hasOverflow, culprits: culprits.slice(0, 5) };
            }"""
        )
        elements = [OverflowElement(**item) for item in data["culprits"]]
        return bool(data["hasOverflow"]), elements

    def check_internal_links(self, limit: int) -> list[LinkCheckResult]:
        """Check a capped, deduplicated set of same-origin links using safe HTTP methods."""
        urls: list[str] = self.page.evaluate(
            """() => {
                const origin = window.location.origin;
                const found = new Set();
                for (const anchor of document.querySelectorAll('a[href]')) {
                    try {
                        const url = new URL(anchor.href, origin);
                        if (url.protocol !== 'http:' && url.protocol !== 'https:') continue;
                        if (url.origin !== origin) continue;
                        url.hash = '';
                        if (url.href !== window.location.href.split('#')[0]) found.add(url.href);
                    } catch (_) {
                        // Ignore malformed links rather than interrupting the audit.
                    }
                }
                return [...found];
            }"""
        )

        results: list[LinkCheckResult] = []
        request_timeout = min(self.timeout_ms, 8000)
        for url in urls[:limit]:
            method = "HEAD"
            status_code: int | None = None
            error: str | None = None
            try:
                response = self.page.request.head(url, timeout=request_timeout)
                status_code = response.status
                if status_code in (403, 405, 501):
                    method = "GET"
                    response = self.page.request.get(url, timeout=request_timeout)
                    status_code = response.status
                ok = 200 <= status_code < 400
                if not ok:
                    error = f"HTTP {status_code}"
            except Exception as exc:
                ok = False
                error = f"{type(exc).__name__}: {exc}"
            results.append(
                LinkCheckResult(
                    url=url,
                    method=method,
                    status_code=status_code,
                    ok=ok,
                    error=error,
                )
            )
            time.sleep(0.12)
        return results

    def find_copy_matches(self, patterns: list[str], surface_text: str) -> list[CopyMatch]:
        return find_copy_matches(patterns, surface_text)

    def capture_evidence_screenshot(
        self,
        save_path: Path,
        highlight_text: str | None = None,
        highlight_overflow: bool = False,
        full_page: bool = False,
    ) -> str:
        """Capture an evidence screenshot and restore any temporary visual annotation."""
        save_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if highlight_overflow:
                self.page.evaluate(
                    """() => {
                        const viewportWidth = document.documentElement.clientWidth;
                        for (const element of document.querySelectorAll('body *')) {
                            const rect = element.getBoundingClientRect();
                            if (rect.width > 0 && rect.right > viewportWidth + 2) {
                                element.dataset.qaOrigOutline = element.style.outline || '';
                                element.style.outline = '3px solid #dc2626';
                                element.scrollIntoView({ block: 'center', behavior: 'instant' });
                                break;
                            }
                        }
                    }"""
                )
            elif highlight_text:
                self.page.evaluate(
                    """(needle) => {
                        const lower = needle.toLowerCase();
                        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                        let node;
                        while ((node = walker.nextNode())) {
                            if (node.nodeValue && node.nodeValue.toLowerCase().includes(lower)) {
                                const element = node.parentElement;
                                if (element) {
                                    element.dataset.qaOrigOutline = element.style.outline || '';
                                    element.style.outline = '3px solid #dc2626';
                                    element.style.outlineOffset = '4px';
                                    element.scrollIntoView({ block: 'center', behavior: 'instant' });
                                    break;
                                }
                            }
                        }
                    }""",
                    highlight_text,
                )
            self.page.wait_for_timeout(200)
            self.page.screenshot(path=str(save_path), full_page=full_page)
        finally:
            self.page.evaluate(
                """() => {
                    for (const element of document.querySelectorAll('[data-qa-orig-outline]')) {
                        element.style.outline = element.dataset.qaOrigOutline;
                        delete element.dataset.qaOrigOutline;
                        element.style.removeProperty('outline-offset');
                    }
                }"""
            )
        return f"screenshots/{save_path.name}"
