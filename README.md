# Enjay QA Watchdog

![CI](https://github.com/doog-listener/enjay-qa-watchdog/actions/workflows/daily_qa.yml/badge.svg)
[![Dashboard](https://img.shields.io/badge/Live%20QA%20Dashboard-Open-3157d5)](https://doog-listener.github.io/enjay-qa-watchdog/)

**Enjay QA Watchdog** is an independent, read-only website quality monitoring project built with **Python, Pytest, Playwright, and GitHub Actions**. It audits configured public pages and turns browser observations into structured test results, annotated evidence, and a static dashboard.

> This is an independent portfolio project. It is not an official Enjay product and is not affiliated with or endorsed by Enjay IT Solutions Ltd.

## What it checks

| Area | Coverage |
|---|---|
| Availability | HTTP response and final HTTPS destination |
| Performance | Browser TTFB and navigation load-event budgets |
| Frontend health | Browser console errors and failed network responses |
| Visual quality | Broken visible images and desktop/mobile overflow |
| Business content | Product catalogue parity and read-only contact-form structure |
| Content quality | Configured typo patterns, brand-copy rules, and counter placeholders |
| Security hygiene | Required response headers and basic SEO metadata |
| Navigation | Capped, deduplicated same-origin link checks using HEAD with limited GET fallback |
| Evidence | Structured JSON telemetry and annotated screenshots |


## Project principles

- **Read-only:** no form submissions, account creation, authentication attempts, or state-changing requests.
- **Non-destructive:** the watchdog does not modify target websites or their content.
- **Polite:** page visits are separated by a configurable delay, and internal link checks are capped per page.
- **Transparent:** a descriptive User-Agent identifies the project.
- **Evidence-led:** findings include test context, severity, business impact, and a recommended next step.
- **Human-reviewed:** automated observations can be affected by transient network conditions and should be verified before being treated as confirmed defects.

## Live dashboard

**[Open the Enjay QA Watchdog dashboard](https://doog-listener.github.io/enjay-qa-watchdog/)**

The dashboard includes the latest run summary, the retained 14-day health trend, page telemetry, constructive findings, screenshot evidence, and a complete test execution log. Use the Print / Export PDF button to save a report.

## Architecture

~~~text
enjay-qa-watchdog/
├── .github/workflows/daily_qa.yml  # PR quality gate, scheduled audit, Pages deploy
├── config/targets.yaml             # Targets, products, budgets, copy and header rules
├── docs/ARCHITECTURE.md            # Design and data flow
├── reporting/build_dashboard.py    # Static dashboard, print view, and history JSON
├── scripts/recon.py                # Standalone read-only reconnaissance utility
├── src/watchdog/                   # Typed config, models, audit engine, Page Objects
├── tests/unit/                     # Offline tests
├── tests/                          # Live browser tests and reporting hooks
├── pyproject.toml
├── requirements.txt
└── requirements-dev.txt
~~~


## Run locally

### Requirements

- Python 3.10 or newer
- Git
- Windows, macOS, or Linux

### Create and activate a virtual environment

**Windows PowerShell**

~~~powershell
py -3.12 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
~~~

**macOS / Linux**

~~~bash
python3 -m venv .venv
source .venv/bin/activate
~~~

### Install dependencies and Chromium

~~~bash
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
playwright install chromium
~~~

On Linux CI runners, use playwright install --with-deps chromium to install browser system dependencies too.


### Run offline checks

These tests do not launch a browser or contact the monitored websites.

~~~bash
ruff check src tests reporting
pytest -m "not live"
~~~

### Run the live read-only audit

~~~bash
pytest -m live
~~~

The live suite may exit with code 1 when it finds QA observations. That is an expected test outcome, not necessarily an infrastructure failure. Review the generated JSON report and associated evidence in the reports folder.

### Build and view the dashboard

~~~bash
python reporting/build_dashboard.py
~~~

Open the generated site index file in your browser. The builder expects a report from a completed live test run.


## Configuration

The YAML configuration file is the single source of truth for target URLs, expected products, viewports, performance budgets, internal-link limits, copy patterns, and response headers.

Configuration is validated before Playwright starts. Target URLs must be absolute HTTPS URLs and target IDs must be unique.

## Reports and artifacts

A live run generates:

- A machine-readable JSON report containing test outcomes, page telemetry, link results, and recommendations.
- Annotated PNG evidence in the screenshots folder.
- A static HTML dashboard.
- A bounded 14-day history JSON file used by the dashboard.

The generated reports and site folders are intentionally git-ignored. GitHub Actions stores run artifacts and publishes the dashboard through GitHub Pages.

## CI/CD behavior

- Pull requests and pushes to main run Ruff and offline unit tests.
- Scheduled runs execute at **08:30 IST** (**03:00 UTC**).
- Scheduled and manual runs execute the live browser suite, build the dashboard, and deploy it to GitHub Pages.
- Ordinary QA assertion failures are published as findings. Test collection, setup, or infrastructure failures stop the deployment instead of silently publishing an incomplete report.

## Ethical scope

The audit is restricted to public pages listed in the YAML configuration. It does not submit forms, create accounts, attempt authentication, bypass access controls, or send state-changing requests. Internal link validation is same-origin only, deduplicated, and capped. Obtain appropriate authorization before adapting it to monitor any other website.

## Tech stack

**Python · Pytest · Playwright · Page Object Model · YAML · Jinja2 · GitHub Actions · GitHub Pages**
