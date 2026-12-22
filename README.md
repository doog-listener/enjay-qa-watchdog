# Enjay QA Watchdog

An automated, **read-only QA monitoring framework** built specifically for the **Enjay IT Solutions Ltd.** public web ecosystem (`enjayworld.com` & `sandeshchat.com`) using **Python, Pytest, Playwright (Page Object Model), and GitHub Actions**.

**Live QA Dashboard:** https://doog-listener.github.io/enjay-qa-watchdog/

---

## Why I Built This
Instead of demonstrating QA skills on a generic mock site, I built a non-destructive automated regression suite targeting Enjay's real public web presence across all **9 SaaS products** (Sangam CRM, Sanchay CRM, Sugam Tally Cloud, Synapse, Samvad, SandeshChat, Sampark Setu, Saaransh AI, and Sarathi Tracking).

The suite is designed around **strict ethical boundaries**:
- 100% read-only (zero form submissions, zero spam, zero intrusive probing).
- Single-pass session caching per URL with polite pacing (~30s full run).
- Constructive, solution-oriented reporting aligned with Enjay's core values of **Trust, Transparency, and Reliability**.

---

## Architecture

```text
enjay-qa-watchdog/
├── config/targets.yaml              # Single source of truth (URLs, 9 products, budgets, copy rules)
├── src/watchdog/
│   ├── config.py                    # Typed YAML configuration loader
│   ├── models.py                    # Structured telemetry dataclasses (Severity, OverflowElement, CopyMatch)
│   ├── auditor.py                   # Single-pass Playwright audit orchestrator
│   └── pages/
│       ├── base_page.py             # Base Page Object (lazy-scroll, timings, overflow locator, annotated screenshots)
│       └── specialized.py           # ProductsPage & read-only ContactPage (detects honeypot field safely)
├── tests/
│   ├── conftest.py                  # Session fixtures + custom Pytest hooks exporting structured JSON
│   ├── test_health.py               # HTTP 200, TTFB/load budgets, console/network errors, post-scroll broken images
│   ├── test_business_logic.py       # 9-product catalog parity & /contact dropdown sync guard
│   ├── test_content_qa.py           # Live typo detection, Brand Kit voice linter & stat-counter checks
│   ├── test_responsive.py           # Desktop (1440x900) & Mobile (390x844) overflow + CSS culprit pinpointing
│   └── test_hygiene.py              # HTTPS enforcement, security headers, SEO tags & image alt accessibility
├── reporting/build_dashboard.py     # Jinja2 static HTML dashboard generator with screenshot lightbox
└── .github/workflows/daily_qa.yml   # Automated daily 8:30 AM IST run + GitHub Pages deployment