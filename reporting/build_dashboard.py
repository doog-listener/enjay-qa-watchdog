from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from jinja2 import Environment, select_autoescape

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT / "reports"
RESULTS_JSON = REPORTS_DIR / "qa_results.json"
SCREENSHOTS_SRC = REPORTS_DIR / "screenshots"
SITE_DIR = ROOT / "site"
SCREENSHOTS_DST = SITE_DIR / "screenshots"

IST = timezone(timedelta(hours=5, minutes=30))
SEVERITY_RANK = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "INFO": 3}

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{{ project }} — Automated QA Dashboard</title>
  <style>
    :root {
      --bg: #f8fafc;
      --card: #ffffff;
      --text: #0f172a;
      --muted: #64748b;
      --border: #e2e8f0;
      --accent: #d92d20;
      --pass-bg: #ecfdf3;
      --pass-fg: #027a48;
      --high-bg: #fef3f2;
      --high-fg: #b42318;
      --med-bg: #fffaeb;
      --med-fg: #b54708;
      --low-bg: #eff8ff;
      --low-fg: #175cd3;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    .container { max-width: 1200px; margin: 0 auto; padding: 32px 20px 64px; }
    header {
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start;
      gap: 16px; padding-bottom: 24px; border-bottom: 1px solid var(--border); margin-bottom: 28px;
    }
    .brand { display: flex; align-items: center; gap: 12px; }
    .dot { width: 12px; height: 12px; border-radius: 50%; background: var(--accent); flex-shrink: 0; }
    h1 { margin: 0; font-size: 1.6rem; letter-spacing: -0.02em; }
    .subtitle { margin: 4px 0 0; color: var(--muted); font-size: 0.92rem; }
    .meta { text-align: right; font-size: 0.85rem; color: var(--muted); }
    .meta strong { color: var(--text); }
    .kpi-grid {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 16px; margin-bottom: 32px;
    }
    .kpi {
      background: var(--card); border: 1px solid var(--border); border-radius: 12px;
      padding: 18px 20px; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    .kpi-label { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); font-weight: 600; }
    .kpi-val { font-size: 1.9rem; font-weight: 700; margin-top: 6px; }
    .kpi-sub { font-size: 0.8rem; color: var(--muted); margin-top: 2px; }
    .c-pass { color: var(--pass-fg); }
    .c-high { color: var(--high-fg); }
    .c-med { color: var(--med-fg); }
    .c-low { color: var(--low-fg); }
    h2 { font-size: 1.15rem; margin: 28px 0 14px; letter-spacing: -0.01em; }
    .card {
      background: var(--card); border: 1px solid var(--border); border-radius: 12px;
      overflow: hidden; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    .table-wrap { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 0.88rem; }
    th, td { text-align: left; padding: 12px 14px; border-bottom: 1px solid var(--border); vertical-align: top; }
    th { background: #f8fafc; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); font-weight: 600; }
    tr:last-child td { border-bottom: none; }
    .badge {
      display: inline-block; padding: 2px 9px; border-radius: 999px;
      font-size: 0.74rem; font-weight: 600; white-space: nowrap;
    }
    .b-pass { background: var(--pass-bg); color: var(--pass-fg); }
    .b-high { background: var(--high-bg); color: var(--high-fg); }
    .b-med { background: var(--med-bg); color: var(--med-fg); }
    .b-low { background: var(--low-bg); color: var(--low-fg); }
    .b-neutral { background: #f1f5f9; color: #334155; }
    .filters { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; align-items: center; }
    .btn {
      border: 1px solid var(--border); background: var(--card); color: var(--text);
      padding: 7px 14px; border-radius: 8px; font-size: 0.84rem; font-weight: 500;
      cursor: pointer; transition: all 0.15s ease;
    }
    .btn:hover { background: #f1f5f9; }
    .btn.active { background: var(--text); color: #fff; border-color: var(--text); }
    .finding-list { display: grid; gap: 14px; }
    .finding {
      background: var(--card); border: 1px solid var(--border); border-left: 4px solid var(--border);
      border-radius: 10px; padding: 16px 18px;
    }
    .finding.sev-HIGH { border-left-color: var(--high-fg); }
    .finding.sev-MEDIUM { border-left-color: var(--med-fg); }
    .finding.sev-LOW { border-left-color: var(--low-fg); }
    .finding-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 10px; align-items: center; margin-bottom: 8px; }
    .finding-title { font-weight: 600; font-size: 0.96rem; }
    .finding-detail {
      background: #f8fafc; border: 1px solid var(--border); border-radius: 8px;
      padding: 10px 12px; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.8rem; color: #334155; margin: 10px 0; overflow-x: auto;
    }
    .finding-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; font-size: 0.86rem; }
    .finding-grid strong { display: block; font-size: 0.76rem; text-transform: uppercase; color: var(--muted); margin-bottom: 2px; }
    .thumb {
      margin-top: 12px; max-width: 340px; width: 100%; border-radius: 8px;
      border: 1px solid var(--border); cursor: zoom-in; display: block;
    }
    .modal {
      display: none; position: fixed; inset: 0; background: rgba(15, 23, 42, 0.82);
      z-index: 1000; align-items: center; justify-content: center; padding: 24px;
    }
    .modal.open { display: flex; }
    .modal img { max-width: 95vw; max-height: 90vh; border-radius: 10px; box-shadow: 0 20px 50px rgba(0,0,0,0.4); }
    .note-box {
      margin-top: 28px; background: #fff; border: 1px solid var(--border); border-radius: 12px;
      padding: 16px 20px; font-size: 0.86rem; color: var(--muted);
    }
    .note-box strong { color: var(--text); }
    a { color: #175cd3; text-decoration: none; }
    a:hover { text-decoration: underline; }
    .hidden { display: none !important; }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <div class="brand">
          <span class="dot"></span>
          <h1>{{ project }}</h1>
        </div>
        <p class="subtitle">Read-Only Automated QA Monitoring Suite for Enjay IT Solutions Public Web Ecosystem</p>
      </div>
      <div class="meta">
        <div>Last Run: <strong>{{ generated_ist }}</strong></div>
        <div>Built by <strong>Meet Bhavsar</strong> · Python · Pytest · Playwright POM</div>
      </div>
    </header>

    <section class="kpi-grid">
      <div class="kpi">
        <div class="kpi-label">Health Score</div>
        <div class="kpi-val c-pass">{{ summary.health_score }}%</div>
        <div class="kpi-sub">{{ summary.passed }} / {{ summary.total }} checks passed</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Pages Audited</div>
        <div class="kpi-val">{{ pages | length }}</div>
        <div class="kpi-sub">enjayworld.com + sandeshchat.com</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">High Severity</div>
        <div class="kpi-val c-high">{{ summary.high_severity_failures }}</div>
        <div class="kpi-sub">Security headers &amp; layout overflow</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Medium Severity</div>
        <div class="kpi-val c-med">{{ summary.medium_severity_failures }}</div>
        <div class="kpi-sub">Copy, Brand Kit &amp; runtime checks</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Low Severity</div>
        <div class="kpi-val c-low">{{ summary.low_severity_failures }}</div>
        <div class="kpi-sub">SEO metadata &amp; image alt text</div>
      </div>
    </section>

    <h2>1. Constructive QA Observations ({{ failed_tests | length }})</h2>
    <div class="filters">
      <button class="btn active" onclick="filterFindings('ALL', this)">All Findings ({{ failed_tests | length }})</button>
      <button class="btn" onclick="filterFindings('HIGH', this)">High ({{ summary.high_severity_failures }})</button>
      <button class="btn" onclick="filterFindings('MEDIUM', this)">Medium ({{ summary.medium_severity_failures }})</button>
      <button class="btn" onclick="filterFindings('LOW', this)">Low ({{ summary.low_severity_failures }})</button>
    </div>

    <div class="finding-list" id="findingList">
      {% for item in failed_tests %}
      <article class="finding sev-{{ item.severity }}" data-severity="{{ item.severity }}">
        <div class="finding-head">
          <div>
            <span class="badge {% if item.severity == 'HIGH' %}b-high{% elif item.severity == 'MEDIUM' %}b-med{% else %}b-low{% endif %}">{{ item.severity }}</span>
            <span class="badge b-neutral">{{ item.category }}</span>
            <span class="finding-title"> {{ item.target_name }} — {{ item.test_name }}</span>
          </div>
          <a href="{{ item.target_url }}" target="_blank" rel="noopener">Open Page ↗</a>
        </div>
        {% if item.failure_detail %}
        <div class="finding-detail">{{ item.failure_detail }}</div>
        {% endif %}
        <div class="finding-grid">
          <div>
            <strong>Business Impact</strong>
            {{ item.business_impact }}
          </div>
          <div>
            <strong>Recommended Fix</strong>
            {{ item.recommendation }}
          </div>
        </div>
        {% if item.screenshot %}
        <img class="thumb" src="{{ item.screenshot }}" alt="Annotated evidence for {{ item.target_name }}" onclick="openModal(this.src)" />
        {% endif %}
      </article>
      {% endfor %}
    </div>

    <h2>2. Page-by-Page Telemetry Summary</h2>
    <div class="card">
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Page</th>
              <th>HTTP</th>
              <th>TTFB</th>
              <th>Total Load</th>
              <th>Desktop Overflow</th>
              <th>Mobile Overflow</th>
              <th>Broken Visible Imgs</th>
              <th>Missing Alt</th>
            </tr>
          </thead>
          <tbody>
            {% for p in pages %}
            <tr>
              <td><a href="{{ p.requested_url }}" target="_blank" rel="noopener"><strong>{{ p.target_name }}</strong></a></td>
              <td><span class="badge {% if p.status_code == 200 %}b-pass{% else %}b-high{% endif %}">{{ p.status_code or 'ERR' }}</span></td>
              <td>{{ p.ttfb_ms if p.ttfb_ms is not none else '-' }} ms</td>
              <td>{{ p.wall_time_ms if p.wall_time_ms is not none else '-' }} ms</td>
              <td><span class="badge {% if p.desktop_overflow %}b-high{% else %}b-pass{% endif %}">{{ 'Overflow' if p.desktop_overflow else 'Clean' }}</span></td>
              <td><span class="badge {% if p.mobile_overflow %}b-high{% else %}b-pass{% endif %}">{{ 'Overflow' if p.mobile_overflow else 'Clean' }}</span></td>
              <td><span class="badge {% if p.broken_images | length > 0 %}b-med{% else %}b-pass{% endif %}">{{ p.broken_images | length }}</span></td>
              <td><span class="badge {% if p.images_missing_alt | length > 0 %}b-low{% else %}b-pass{% endif %}">{{ p.images_missing_alt | length }}</span></td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>

    <h2>3. Complete Test Execution Log ({{ all_tests | length }} Checks)</h2>
    <div class="filters">
      <button class="btn active" onclick="filterTable('ALL', this)">All ({{ all_tests | length }})</button>
      <button class="btn" onclick="filterTable('passed', this)">Passed ({{ summary.passed }})</button>
      <button class="btn" onclick="filterTable('failed', this)">Failed ({{ summary.failed }})</button>
    </div>
    <div class="card">
      <div class="table-wrap">
        <table id="allTestsTable">
          <thead>
            <tr>
              <th>Status</th>
              <th>Severity</th>
              <th>Category</th>
              <th>Target</th>
              <th>Test Case</th>
            </tr>
          </thead>
          <tbody>
            {% for t in all_tests %}
            <tr data-outcome="{{ t.outcome }}">
              <td><span class="badge {% if t.outcome == 'passed' %}b-pass{% else %}b-high{% endif %}">{{ t.outcome | upper }}</span></td>
              <td><span class="badge {% if t.severity == 'HIGH' %}b-high{% elif t.severity == 'MEDIUM' %}b-med{% else %}b-low{% endif %}">{{ t.severity }}</span></td>
              <td>{{ t.category }}</td>
              <td>{{ t.target_name }}</td>
              <td><code>{{ t.test_name }}</code></td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>

    <div class="note-box">
      <strong>Ethical &amp; Non-Destructive Scope:</strong> This watchdog inspects only public marketing pages in strictly read-only mode. It never submits contact or career forms, never bypasses authentication, uses polite request pacing, and frames all findings constructively to support Enjay's core values of Trust, Transparency, and Reliability.
    </div>
  </div>

  <div class="modal" id="imgModal" onclick="this.classList.remove('open')">
    <img id="modalImg" src="" alt="Evidence preview" />
  </div>

  <script>
    function openModal(src) {
      document.getElementById('modalImg').src = src;
      document.getElementById('imgModal').classList.add('open');
    }
    function filterFindings(sev, btn) {
      btn.parentElement.querySelectorAll('.btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      document.querySelectorAll('#findingList .finding').forEach(el => {
        el.classList.toggle('hidden', sev !== 'ALL' && el.dataset.severity !== sev);
      });
    }
    function filterTable(outcome, btn) {
      btn.parentElement.querySelectorAll('.btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      document.querySelectorAll('#allTestsTable tbody tr').forEach(tr => {
        tr.classList.toggle('hidden', outcome !== 'ALL' && tr.dataset.outcome !== outcome);
      });
    }
  </script>
</body>
</html>
"""


def main() -> None:
    if not RESULTS_JSON.exists():
        raise FileNotFoundError(
            f"Missing {RESULTS_JSON}. Run 'pytest' first to generate QA results."
        )

    raw = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    dt_utc = datetime.fromisoformat(raw["generated_at_utc"])
    generated_ist = dt_utc.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")

    tests = raw.get("tests", [])
    failed_tests = sorted(
        [t for t in tests if t.get("outcome") == "failed"],
        key=lambda x: (SEVERITY_RANK.get(x.get("severity", "INFO"), 9), x.get("target_name", "")),
    )
    all_tests = sorted(
        tests,
        key=lambda x: (
            0 if x.get("outcome") == "failed" else 1,
            SEVERITY_RANK.get(x.get("severity", "INFO"), 9),
            x.get("target_name", ""),
        ),
    )
    pages = list(raw.get("pages", {}).values())

    # Copy evidence screenshots into site/screenshots/
    SITE_DIR.mkdir(parents=True, exist_ok=True)
    if SCREENSHOTS_DST.exists():
        shutil.rmtree(SCREENSHOTS_DST)
    SCREENSHOTS_DST.mkdir(parents=True, exist_ok=True)
    if SCREENSHOTS_SRC.exists():
        for png in SCREENSHOTS_SRC.glob("*.png"):
            shutil.copy2(png, SCREENSHOTS_DST / png.name)

    env = Environment(autoescape=select_autoescape(["html", "xml"]))
    html = env.from_string(HTML_TEMPLATE).render(
        project=raw.get("project", "Enjay QA Watchdog"),
        generated_ist=generated_ist,
        summary=raw.get("summary", {}),
        failed_tests=failed_tests,
        all_tests=all_tests,
        pages=pages,
    )

    out_html = SITE_DIR / "index.html"
    out_html.write_text(html, encoding="utf-8")
    print(f"[+] Dashboard generated: {out_html}")


if __name__ == "__main__":
    main()