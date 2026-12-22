from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def update_history(
    report: dict[str, Any],
    previous: dict[str, Any] | None,
    limit: int = 14,
) -> dict[str, list[dict[str, Any]]]:
    """Append one daily summary, replace same-day runs, and retain a bounded history."""
    generated_at = datetime.fromisoformat(
        report["generated_at_utc"].replace("Z", "+00:00")
    ).astimezone(timezone.utc)
    summary = report.get("summary", {})
    entry = {
        "date": generated_at.date().isoformat(),
        "generated_at_utc": generated_at.isoformat(),
        "health_score": float(summary.get("health_score", 0.0)),
        "total": int(summary.get("total", 0)),
        "passed": int(summary.get("passed", 0)),
        "failed": int(summary.get("failed", 0)),
        "skipped": int(summary.get("skipped", 0)),
        "high_severity_failures": int(summary.get("high_severity_failures", 0)),
    }

    existing = previous.get("runs", []) if isinstance(previous, dict) else []
    runs_by_date = {
        str(item.get("date")): item
        for item in existing
        if isinstance(item, dict) and item.get("date")
    }
    runs_by_date[entry["date"]] = entry
    ordered = [runs_by_date[key] for key in sorted(runs_by_date)]
    return {"runs": ordered[-max(1, limit):]}
