from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, Response

from watchdog.config import Viewport
from watchdog.models import CopyMatch, OverflowElement


class BasePage:
    """Base Page Object encapsulating non-destructive DOM, layout, and performance checks."""

    _IGNORED_CONSOLE_PATTERNS = (
        "font-size:0;color:transparent",
        "challenges.cloudflare.com",
    )
    _IGNORED_NETWORK_HOSTS = (
        "challenges.cloudflare.com",
    )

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
            text = msg.text or ""
            if any(pat in text for pat in self._IGNORED_CONSOLE_PATTERNS):
                return
            self.console_errors.append(text)

        def _on_response(res) -> None:
            if res.status < 400:
                return
            if any(host in res.url for host in self._IGNORED_NETWORK_HOSTS):
                return
            self.failed_requests.append(
                {
                    "url": res.url,
                    "status": res.status,
                    "resource_type": res.request.resource_type,
                }
            )

        self.page.on("console", _on_console)
        self.page.on("pageerror", lambda err: self.console_errors.append(str(err)))
        self.page.on("response", _on_response)

    def navigate(self, url: str, viewport: Viewport) -> tuple[Response | None, int, str]:
        self.page.set_viewport_size({"width": viewport.width, "height": viewport.height})
        start = time.perf_counter()
        response = self.page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
        raw_html = self.page.content()
        try:
            self.page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            pass
        wall_ms = round((time.perf_counter() - start) * 1000)
        return response, wall_ms, raw_html

    def scroll_to_load_lazy_assets(self) -> None:
        """Scroll incrementally to trigger loading='lazy' images and eliminate false positives."""
        self.page.evaluate(
            """async () => {
                const step = Math.max(window.innerHeight * 0.75, 450);
                const maxScroll = Math.min(document.body.scrollHeight, 12000);
                for (let y = 0; y <= maxScroll; y += step) {
                    window.scrollTo(0, y);
                    await new Promise(r => setTimeout(r, 120));
                }
                window.scrollTo(0, 0);
                await new Promise(r => setTimeout(r, 300));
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
                if (!nav) return { ttfb_ms: null, dom_content_loaded_ms: null, load_event_ms: null };
                return {
                    ttfb_ms: Math.max(0, Math.round(nav.responseStart - nav.requestStart)),
                    dom_content_loaded_ms: Math.max(0, Math.round(nav.domContentLoadedEventEnd - nav.startTime)),
                    load_event_ms: Math.max(0, Math.round(nav.loadEventEnd - nav.startTime))
                };
            }"""
        )

    def get_seo_metadata(self) -> dict[str, Any]:
        meta_desc = ""
        desc_loc = self.page.locator('meta[name="description"]')
        if desc_loc.count() > 0:
            meta_desc = (desc_loc.first.get_attribute("content") or "").strip()

        canonical = ""
        canon_loc = self.page.locator('link[rel="canonical"]')
        if canon_loc.count() > 0:
            canonical = (canon_loc.first.get_attribute("href") or "").strip()

        h1_texts = [
            t.strip() for t in self.page.locator("h1").all_inner_texts() if t.strip()
        ]
        return {
            "title": (self.page.title() or "").strip(),
            "meta_description": meta_desc,
            "canonical_url": canonical,
            "h1_texts": h1_texts,
        }

    def get_broken_visible_images(self) -> list[str]:
        """Return only truly broken visible images (post-scroll) or failed image requests."""
        dom_broken: list[str] = self.page.evaluate(
            """() => {
                const broken = [];
                for (const img of document.images) {
                    const style = window.getComputedStyle(img);
                    const isVisible = style.display !== 'none' && style.visibility !== 'hidden' && img.offsetParent !== null;
                    if (!isVisible) continue;
                    const src = img.currentSrc || img.getAttribute('src') || '';
                    if (!src || src.startsWith('data:image/svg')) continue;
                    if (img.complete && img.naturalWidth === 0) {
                        broken.push(src);
                    }
                }
                return [...new Set(broken)];
            }"""
        )
        net_broken = [
            req["url"]
            for req in self.failed_requests
            if req.get("resource_type") == "image"
        ]
        return sorted(set(dom_broken + net_broken))

    def get_meaningful_images_missing_alt(self) -> list[str]:
        """Find visible, non-decorative images missing an alt attribute."""
        return self.page.evaluate(
            """() => {
                const missing = [];
                for (const img of document.images) {
                    const style = window.getComputedStyle(img);
                    const isVisible = style.display !== 'none' && style.visibility !== 'hidden' && img.offsetParent !== null;
                    if (!isVisible) continue;
                    const ariaHidden = img.getAttribute('aria-hidden') === 'true';
                    const role = (img.getAttribute('role') || '').toLowerCase();
                    if (ariaHidden || role === 'presentation' || role === 'none') continue;
                    const alt = img.getAttribute('alt');
                    if (alt === null || alt.trim() === '') {
                        const src = img.getAttribute('src') || img.currentSrc || 'inline-image';
                        missing.push(src.slice(0, 140));
                    }
                }
                return missing;
            }"""
        )

    def detect_horizontal_overflow(self) -> tuple[bool, list[OverflowElement]]:
        """Detect horizontal overflow and pinpoint the exact offending DOM selectors."""
        data = self.page.evaluate(
            """() => {
                const vw = document.documentElement.clientWidth;
                const hasOverflow = document.documentElement.scrollWidth > vw + 2;
                const culprits = [];
                if (hasOverflow) {
                    const all = document.querySelectorAll('body *');
                    for (const el of all) {
                        const rect = el.getBoundingClientRect();
                        if (rect.width === 0 || rect.height === 0) continue;
                        if (rect.right > vw + 2) {
                            const tag = el.tagName.toLowerCase();
                            const id = el.id ? '#' + el.id : '';
                            const rawCls = typeof el.className === 'string'
                                ? el.className
                                : (el.getAttribute('class') || '');
                            const cls = rawCls.trim().split(/\\s+/).filter(Boolean).slice(0, 2).map(c => '.' + c).join('');
                            culprits.push({
                                selector: `${tag}${id}${cls}`,
                                right_px: Math.round(rect.right),
                                viewport_px: vw,
                                overflow_px: Math.round(rect.right - vw)
                            });
                        }
                    }
                    culprits.sort((a, b) => b.overflow_px - a.overflow_px);
                }
                return { hasOverflow, culprits: culprits.slice(0, 5) };
            }"""
        )
        elements = [OverflowElement(**item) for item in data["culprits"]]
        return bool(data["hasOverflow"]), elements

    def find_copy_matches(self, patterns: list[str], surface_text: str) -> list[CopyMatch]:
        matches: list[CopyMatch] = []
        for pat in patterns:
            m = re.search(re.escape(pat), surface_text, flags=re.IGNORECASE)
            if m:
                start = max(0, m.start() - 40)
                end = min(len(surface_text), m.end() + 40)
                snippet = " ".join(surface_text[start:end].split())
                matches.append(CopyMatch(pattern=pat, snippet=f"...{snippet}..."))
        return matches

    def capture_evidence_screenshot(
        self,
        save_path: Path,
        highlight_text: str | None = None,
        highlight_overflow: bool = False,
        full_page: bool = False,
    ) -> str:
        """Capture a clean evidence screenshot, optionally annotating the defect in red."""
        save_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if highlight_overflow:
                self.page.evaluate(
                    """() => {
                        const vw = document.documentElement.clientWidth;
                        for (const el of document.querySelectorAll('body *')) {
                            const rect = el.getBoundingClientRect();
                            if (rect.width > 0 && rect.right > vw + 2) {
                                el.dataset.qaOrigOutline = el.style.outline || '';
                                el.style.outline = '3px solid #dc2626';
                                el.scrollIntoView({ block: 'center', behavior: 'instant' });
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
                                const el = node.parentElement;
                                if (el) {
                                    el.dataset.qaOrigOutline = el.style.outline || '';
                                    el.style.outline = '3px solid #dc2626';
                                    el.style.outlineOffset = '4px';
                                    el.scrollIntoView({ block: 'center', behavior: 'instant' });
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
                    for (const el of document.querySelectorAll('[data-qa-orig-outline]')) {
                        el.style.outline = el.dataset.qaOrigOutline;
                        delete el.dataset.qaOrigOutline;
                    }
                }"""
            )
        return f"screenshots/{save_path.name}"