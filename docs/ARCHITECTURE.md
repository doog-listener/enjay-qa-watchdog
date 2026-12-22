# Architecture and Data Flow

## Overview

The watchdog uses a single-pass audit model. Each configured page is visited once per live test session. Playwright collects page telemetry and evidence into a typed PageAuditData object. Parametrized Pytest tests then assert against those snapshots rather than repeatedly navigating to the same page.

## Execution flow

1. The YAML configuration defines target URLs, product expectations, budgets, and enabled checks.
2. The typed configuration loader validates HTTPS URLs, unique target IDs, viewport sizes, and execution limits.
3. The session-scoped audit cache creates one Chromium browser context and calls the audit orchestrator once for each target.
4. The Base Page Object gathers browser timings, console and network events, image observations, responsive overflow, and capped same-origin link status.
5. Specialized Page Objects inspect the product catalogue and contact page without submitting forms.
6. Pytest tests assert against the in-memory snapshots and attach severity, business impact, recommendation, and evidence metadata.
7. The session reporting hook writes an atomic JSON report, including setup, call, and teardown outcomes.
8. The dashboard builder renders the static report and retains the latest 14 daily summaries.
9. GitHub Actions publishes the generated site through GitHub Pages.

## Performance measurements

- **TTFB** is read from the browser Navigation Timing API.
- **Load event** is measured from navigation start to loadEventEnd.
- **Audit wall time** includes Playwright's additional settling wait and is telemetry only; it is not used as the browser load-event budget.

This distinction prevents the network-idle settling period from being misreported as page load time.

## Link-check boundaries

- Only links whose resolved origin exactly matches the current page origin are eligible.
- Duplicate URLs and fragments are removed.
- A configurable maximum number of links is checked per page.
- HEAD is attempted first. GET fallback is limited to responses where HEAD is commonly unsupported or rejected (403, 405, 501).
- No forms are submitted and no state-changing HTTP methods are used.

## Test layers

- The tests/unit folder contains deterministic offline tests for configuration, text matching, serialization, and history management.
- Live test modules are marked live and execute browser checks against configured public websites.
- Pull request CI runs only offline tests. The scheduled/manual pipeline performs live audits and dashboard deployment.

## Failure semantics

A failed navigation causes the availability assertion to fail. Dependent checks for that page are skipped rather than passing on empty telemetry. The report health score is calculated from executed pass/fail checks; skipped tests are reported separately and excluded from the score denominator.
