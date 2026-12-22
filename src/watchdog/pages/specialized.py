from __future__ import annotations

from watchdog.config import ProductSpec
from watchdog.pages.base_page import BasePage


class ProductsPage(BasePage):
    """Page Object for validating Enjay's 9-product catalog representation."""

    def detect_products(self, expected_products: list[ProductSpec]) -> list[str]:
        body_lower = self.page.inner_text("body").lower()
        return [
            prod.name
            for prod in expected_products
            if any(kw.lower() in body_lower for kw in prod.keywords)
        ]


class ContactPage(BasePage):
    """Read-only Page Object for Enjay's Contact / Lead-Capture form (never submits)."""

    def get_product_dropdown_options(self) -> list[str]:
        return self.page.evaluate(
            """() => {
                const sel = document.querySelector('select[name="product"], select');
                if (!sel) return [];
                return Array.from(sel.options)
                    .map(o => o.textContent.trim())
                    .filter(t => t && !t.toLowerCase().includes('select a product'));
            }"""
        )

    def inspect_form_fields(self) -> tuple[list[str], bool]:
        """Return visible field names and whether an anti-spam honeypot field is present."""
        data = self.page.evaluate(
            """() => {
                const fields = [];
                let honeypot = false;
                const els = document.querySelectorAll('form input, form select, form textarea');
                for (const el of els) {
                    const name = (el.getAttribute('name') || el.id || '').trim();
                    if (!name) continue;
                    const style = window.getComputedStyle(el);
                    const hidden = style.display === 'none' || style.visibility === 'hidden' || el.type === 'hidden';
                    if (name.toLowerCase() === 'website' && hidden) {
                        honeypot = true;
                        continue;
                    }
                    if (!hidden) fields.push(name);
                }
                return { fields, honeypot };
            }"""
        )
        return list(data["fields"]), bool(data["honeypot"])