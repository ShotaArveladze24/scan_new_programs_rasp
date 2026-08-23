"""Local audit trail: one JSONL line per report generated, plus a full markdown
snapshot of what was actually sent - so past reports can be reviewed later."""

import json
from datetime import date, datetime, timezone

from config import AUDIT_LOG_PATH, REPORTS_DIR


def record_report(
    *,
    trigger: str,
    period: str,
    start_date: date,
    end_date: date,
    repo_count: int,
    topic_group_count: int,
    ignored_topics: set[str],
    report_text: str,
) -> None:
    """Appends an audit entry and writes a snapshot of the report text sent."""
    now = datetime.now(timezone.utc)

    AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": now.isoformat(),
        "trigger": trigger,
        "period": period,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "repo_count": repo_count,
        "topic_group_count": topic_group_count,
        "ignored_topics": sorted(ignored_topics),
    }
    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{now.strftime('%Y-%m-%d_%H%M%S')}_{period}.md"
    with open(REPORTS_DIR / filename, "w", encoding="utf-8") as f:
        f.write(report_text)
