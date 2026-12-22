from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from jinja2 import Environment, select_autoescape

ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT / "reports"
RESULTS_JSON = REPORTS_DIR / "qa_results.json"
HISTORY_JSON = REPORTS_DIR / "history.json"
SCREENSHOTS_SRC = REPORTS_DIR / "screenshots"
SITE_DIR = ROOT / "site"
SCREENSHOTS_DST = SITE_DIR / "screenshots"
IST = timezone(timedelta(hours=5, minutes=30))
SEVERITY_RANK = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "INFO": 3}

HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#101827">
<title>{{ project }} | QA Monitoring Report</title>
<style>
:root{color-scheme:light;--ink:#172033;--muted:#667085;--line:#e4e7ec;--surface:#fff;--canvas:#f4f6fa;--navy:#101827;--blue:#3157d5;--green:#087443;--red:#b42318;--amber:#b54708}
*{box-sizing:border-box}body{margin:0;background:var(--canvas);color:var(--ink);font:14px/1.55 Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:var(--blue);text-decoration:none}a:hover{text-decoration:underline}
.shell{width:min(1240px,calc(100% - 36px));margin:0 auto;padding:34px 0 64px}
.hero{background:var(--navy);color:#fff;border-radius:18px;padding:30px;display:flex;align-items:flex-start;justify-content:space-between;gap:22px}
.eyebrow{color:#aebbe0;font-size:11px;letter-spacing:.13em;text-transform:uppercase;font-weight:700}
h1{margin:7px 0 5px;font-size:clamp(25px,4vw,36px);line-height:1.15;letter-spacing:-.04em}
.hero p{color:#c6cee0;margin:8px 0 0;max-width:650px}.hero-meta{color:#c6cee0;font-size:12px;text-align:right;min-width:180px}
.actions{display:flex;flex-wrap:wrap;gap:9px;margin-top:17px}
.button{display:inline-flex;align-items:center;justify-content:center;border:1px solid #53617e;border-radius:9px;padding:8px 12px;color:#fff;background:#26344e;font:inherit;cursor:pointer}
.button.primary{background:#fff;border-color:#fff;color:var(--navy);font-weight:700}
h2{margin:30px 0 13px;font-size:18px;letter-spacing:-.02em}.muted{color:var(--muted)}
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:13px;margin-top:17px}
.panel,.kpi{background:var(--surface);border:1px solid var(--line);border-radius:13px;box-shadow:0 1px 2px #10182808}
.kpi{padding:16px 18px}.kpi-label{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.08em;font-weight:700}
.kpi-value{font-size:29px;line-height:1.25;font-weight:750;margin-top:4px;letter-spacing:-.04em}.kpi-note{color:var(--muted);font-size:12px;margin-top:4px}
.green{color:var(--green)}.red{color:var(--red)}.panel{padding:17px}
.trend{display:flex;align-items:end;gap:8px;min-height:150px;overflow-x:auto;padding:14px 4px 0}
.trend-item{min-width:33px;flex:1;display:flex;flex-direction:column;justify-content:end;align-items:center;gap:6px}
.trend-value,.trend-date{font-size:10px;color:var(--muted)}.trend-date{white-space:nowrap}
.trend-bar{width:100%;min-height:4px;max-width:42px;border-radius:5px 5px 2px 2px;background:var(--blue)}
.section-head{display:flex;align-items:center;justify-content:space-between;gap:14px}
.filters{display:flex;flex-wrap:wrap;gap:7px;margin:0 0 13px}
.filter{border:1px solid var(--line);background:#fff;border-radius:8px;padding:6px 10px;color:var(--ink);font:inherit;font-size:12px;cursor:pointer}
.filter.active{color:#fff;background:var(--navy);border-color:var(--navy)}
.findings{display:grid;gap:11px}.finding{background:#fff;border:1px solid var(--line);border-left:4px solid #98a2b3;border-radius:12px;padding:16px}
.finding[data-severity="HIGH"]{border-left-color:var(--red)}.finding[data-severity="MEDIUM"]{border-left-color:var(--amber)}.finding[data-severity="LOW"]{border-left-color:var(--blue)}
.finding-head{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;align-items:center}.finding-title{font-weight:700}
.tag{display:inline-block;border-radius:999px;padding:2px 8px;font-size:10px;font-weight:800;letter-spacing:.04em;background:#eef2f6;color:#344054}
.tag.HIGH{background:#fee4e2;color:#912018}.tag.MEDIUM{background:#fef0c7;color:#93370d}.tag.LOW{background:#eaf2ff;color:#1849a9}
.detail{padding:9px 11px;border-radius:8px;background:#f7f8fa;color:#475467;margin:11px 0;font:12px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace;overflow-wrap:anywhere}
.finding-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px;margin-top:10px}
.finding-grid strong{display:block;font-size:10px;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);margin-bottom:3px}
.thumb{display:block;width:min(100%,360px);max-height:240px;object-fit:cover;margin-top:13px;border:1px solid var(--line);border-radius:9px}
.table-wrap{overflow-x:auto}table{width:100%;border-collapse:collapse;min-width:700px;font-size:12px}
th,td{padding:10px 11px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.06em;background:#fafbfc}tr:last-child td{border-bottom:0}
code{font-size:11px;overflow-wrap:anywhere}.status{font-size:10px;font-weight:800;border-radius:999px;padding:3px 7px;background:#eef2f6}
.status.passed{color:#067647;background:#dcfae6}.status.failed{color:#b42318;background:#fee4e2}.status.skipped{color:#475467;background:#eaecf0}
.note{margin-top:22px;padding:15px 17px;color:var(--muted);background:#fff;border:1px solid var(--line);border-radius:12px;font-size:12px}
.empty{color:var(--muted);padding:18px 0;text-align:center}.hidden{display:none!important}
@media(max-width:760px){.shell{width:min(100% - 22px,1240px);padding-top:12px}.hero{display:block;padding:22px}.hero-meta{text-align:left;margin-top:16px}.kpis{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}.kpi{padding:13px}.kpi-value{font-size:24px}.finding-grid{grid-template-columns:1fr}}
@media print{body{background:#fff}.shell{width:100%;padding:0}.hero{background:#fff;color:var(--ink);border:1px solid var(--line)}.hero p,.hero-meta,.eyebrow{color:var(--muted)}.actions,.filters{display:none!important}.panel,.kpi,.finding{box-shadow:none;break-inside:avoid}.finding.hidden{display:block!important}tr.hidden{display:table-row!important}a{color:var(--ink)}}
</style>
</head>
<body>
<main class="shell">
<header class="hero">
<div>
<div class="eyebrow">Read-only web quality monitoring</div>
<h1>{{ project }}</h1>
<p>Automated browser, content, performance, responsive, and link-integrity checks for the configured public web ecosystem.</p>
<div class="actions">
<button class="button primary" type="button" onclick="window.print()">Print / Export PDF</button>
<a class="button" href="https://github.com/doog-listener/enjay-qa-watchdog">Source repository</a>
</div>
</div>
<div class="hero-meta"><div>Last run</div><strong>{{ generated_ist }}</strong><div style="margin-top:8px">Built by Meet Bhavsar</div><div>Python · Pytest · Playwright</div></div>
</header>

<section class="kpis" aria-label="Run summary">
<div class="kpi"><div class="kpi-label">Health score</div><div class="kpi-value green">{{ summary.health_score }}%</div><div class="kpi-note">{{ summary.passed }} passed / {{ summary.executed }} executed</div></div>
<div class="kpi"><div class="kpi-label">Pages audited</div><div class="kpi-value">{{ pages | length }}</div><div class="kpi-note">Configured public URLs</div></div>
<div class="kpi"><div class="kpi-label">Failed checks</div><div class="kpi-value {% if summary.failed %}red{% endif %}">{{ summary.failed }}</div><div class="kpi-note">{{ summary.skipped }} skipped</div></div>
<div class="kpi"><div class="kpi-label">High severity</div><div class="kpi-value {% if summary.high_severity_failures %}red{% endif %}">{{ summary.high_severity_failures }}</div><div class="kpi-note">Failed high-severity assertions</div></div>
</section>

<section>
<div class="section-head"><h2>14-day health trend</h2><span class="muted">{{ history.runs | length }} recorded days</span></div>
<div class="panel">
{% if history.runs %}
<div class="trend" role="img" aria-label="Daily health score trend over retained history">
{% for run in history.runs %}
<div class="trend-item" title="{{ run.date }}: {{ run.health_score }}% health, {{ run.failed }} failed">
<span class="trend-value">{{ run.health_score }}%</span><div class="trend-bar" style="height: {{ [run.health_score, 4] | max }}%"></div><span class="trend-date">{{ run.date[5:] }}</span>
</div>
{% endfor %}
</div>
{% else %}<div class="empty">Trend data will appear after the first successful scheduled run.</div>{% endif %}
</div>
</section>

<section>
<div class="section-head"><h2>Constructive QA observations</h2><span class="muted">{{ failed_tests | length }} findings</span></div>
<div class="filters" aria-label="Filter findings by severity">
<button class="filter active" type="button" onclick="filterFindings('ALL', this)">All</button>
<button class="filter" type="button" onclick="filterFindings('HIGH', this)">High</button>
<button class="filter" type="button" onclick="filterFindings('MEDIUM', this)">Medium</button>
<button class="filter" type="button" onclick="filterFindings('LOW', this)">Low</button>
</div>
<div class="findings" id="findingList">
{% for item in failed_tests %}
<article class="finding" data-severity="{{ item.severity }}">
<div class="finding-head"><div><span class="tag {{ item.severity }}">{{ item.severity }}</span> <span class="tag">{{ item.category }}</span> <span class="finding-title">{{ item.target_name }} · {{ item.test_name }}</span></div>
{% if item.target_url %}<a href="{{ item.target_url }}" target="_blank" rel="noopener noreferrer">Open page ↗</a>{% endif %}</div>
{% if item.failure_detail %}<div class="detail">{{ item.failure_detail }}</div>{% endif %}
<div class="finding-grid"><div><strong>Business impact</strong>{{ item.business_impact or "Review the failed assertion and confirm visitor impact." }}</div><div><strong>Recommended fix</strong>{{ item.recommendation or "Investigate the evidence and validate the correction." }}</div></div>
{% if item.screenshot %}<a href="{{ item.screenshot }}" target="_blank" rel="noopener noreferrer"><img class="thumb" src="{{ item.screenshot }}" alt="Annotated evidence for {{ item.target_name }}"></a>{% endif %}
</article>
{% else %}<div class="panel empty">No failed checks were recorded in this run.</div>{% endfor %}
</div>
</section>

<section>
<h2>Page-by-page telemetry</h2>
<div class="panel table-wrap"><table>
<thead><tr><th>Page</th><th>HTTP</th><th>TTFB</th><th>Load event</th><th>Desktop</th><th>Mobile</th><th>Broken images</th><th>Missing alt</th><th>Internal links</th></tr></thead>
<tbody>
{% for page in pages %}
<tr><td><a href="{{ page.requested_url }}" target="_blank" rel="noopener noreferrer">{{ page.target_name }}</a></td><td>{{ page.status_code or "ERR" }}</td><td>{{ page.ttfb_ms if page.ttfb_ms is not none else "—" }} ms</td><td>{{ page.load_event_ms if page.load_event_ms is not none else "—" }} ms</td><td>{{ "Overflow" if page.desktop_overflow else "Clean" }}</td><td>{{ "Overflow" if page.mobile_overflow else "Clean" }}</td><td>{{ page.broken_images | length }}</td><td>{{ page.images_missing_alt | length }}</td><td>{{ page.internal_link_checks | length }} checked / {{ page.internal_link_checks | selectattr("ok", "equalto", false) | list | length }} failed</td></tr>
{% endfor %}
</tbody></table></div>
</section>

<section>
<div class="section-head"><h2>Complete test execution log</h2><span class="muted">{{ all_tests | length }} recorded checks</span></div>
<div class="filters" aria-label="Filter test results">
<button class="filter active" type="button" onclick="filterTests('ALL', this)">All</button><button class="filter" type="button" onclick="filterTests('passed', this)">Passed</button><button class="filter" type="button" onclick="filterTests('failed', this)">Failed</button><button class="filter" type="button" onclick="filterTests('skipped', this)">Skipped</button>
</div>
<div class="panel table-wrap"><table id="allTestsTable">
<thead><tr><th>Outcome</th><th>Severity</th><th>Category</th><th>Target</th><th>Test case</th><th>Duration</th></tr></thead>
<tbody>{% for test in all_tests %}
<tr data-outcome="{{ test.outcome }}"><td><span class="status {{ test.outcome }}">{{ test.outcome | upper }}</span></td><td>{{ test.severity }}</td><td>{{ test.category }}</td><td>{{ test.target_name or "—" }}</td><td><code>{{ test.test_name }}</code></td><td>{{ test.duration_ms }} ms</td></tr>
{% else %}<tr><td colspan="6" class="empty">No test records were produced.</td></tr>{% endfor %}</tbody>
</table></div>
</section>

<footer class="note"><strong>Scope and limitations:</strong> This independent portfolio project inspects only configured public pages. It does not submit forms, authenticate, bypass access controls, or modify target websites. Link checks are limited to a capped set of same-origin URLs. Automated observations can be affected by transient network conditions and should be manually reviewed before being treated as confirmed production defects. This project is not affiliated with or endorsed by Enjay IT Solutions.</footer>
</main>
<script>
function filterFindings(severity, button) {
  button.parentElement.querySelectorAll("button").forEach(item => item.classList.remove("active"));
  button.classList.add("active");
  document.querySelectorAll("#findingList .finding").forEach(item => {
    item.classList.toggle("hidden", severity !== "ALL" && item.dataset.severity !== severity);
  });
}
function filterTests(outcome, button) {
  button.parentElement.querySelectorAll("button").forEach(item => item.classList.remove("active"));
  button.classList.add("active");
  document.querySelectorAll("#allTestsTable tbody tr").forEach(item => {
    item.classList.toggle("hidden", outcome !== "ALL" && item.dataset.outcome !== outcome);
  });
}
</script>
</body>
</html>
"""


def _load_previous_history() -> dict[str, Any]:
    if not HISTORY_JSON.exists():
        return {"runs": []}
    try:
        raw = json.loads(HISTORY_JSON.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"runs": []}
    return raw if isinstance(raw, dict) else {"runs": []}


def main() -> None:
    src_path = str(ROOT / "src")
    if src_path not in sys.path:
        sys.path.insert(0, src_path)
    from watchdog.history import update_history

    if not RESULTS_JSON.exists():
        raise FileNotFoundError(
            f"Missing {RESULTS_JSON}. Run the live pytest suite first to generate QA results."
        )

    raw = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    generated_at = datetime.fromisoformat(raw["generated_at_utc"].replace("Z", "+00:00"))
    generated_ist = generated_at.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")

    summary = raw.get("summary", {})
    tests = raw.get("tests", [])
    failed_tests = sorted(
        [test for test in tests if test.get("outcome") == "failed"],
        key=lambda test: (
            SEVERITY_RANK.get(test.get("severity", "INFO"), 9),
            test.get("target_name", ""),
        ),
    )
    all_tests = sorted(
        tests,
        key=lambda test: (
            0 if test.get("outcome") == "failed" else 1,
            SEVERITY_RANK.get(test.get("severity", "INFO"), 9),
            test.get("target_name", ""),
        ),
    )
    pages = list(raw.get("pages", {}).values())
    history = update_history(raw, _load_previous_history(), limit=14)

    SITE_DIR.mkdir(parents=True, exist_ok=True)
    (SITE_DIR / "history.json").write_text(
        json.dumps(history, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    if SCREENSHOTS_DST.exists():
        shutil.rmtree(SCREENSHOTS_DST)
    SCREENSHOTS_DST.mkdir(parents=True, exist_ok=True)
    if SCREENSHOTS_SRC.exists():
        for screenshot in SCREENSHOTS_SRC.glob("*.png"):
            shutil.copy2(screenshot, SCREENSHOTS_DST / screenshot.name)

    environment = Environment(autoescape=select_autoescape(["html", "xml"], default_for_string=True))
    html = environment.from_string(HTML_TEMPLATE).render(
        project=raw.get("project", "Enjay QA Watchdog"),
        generated_ist=generated_ist,
        summary=summary,
        failed_tests=failed_tests,
        all_tests=all_tests,
        pages=pages,
        history=history,
    )
    output = SITE_DIR / "index.html"
    output.write_text(html, encoding="utf-8")
    print(f"[+] Dashboard generated: {output}")
    print(f"[+] Historical runs retained: {len(history['runs'])}")


if __name__ == "__main__":
    main()
