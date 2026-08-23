"""Period -> date range resolution, fetching, topic grouping, and Telegram/markdown
formatting for GitHub trending reports."""

import html
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import config
import history_service
import settings_service
from github_client import search_repositories

PERIOD_LABELS = {
    "today": "Today",
    "this_week": "This week",
    "last_week": "Last week",
    "last_month": "Last month",
    "last_year": "Last year",
    "week_report": "Weekly report (last week)",
}

TELEGRAM_MESSAGE_LIMIT = 4096


def _today() -> date:
    return datetime.now(ZoneInfo(config.TIMEZONE)).date()


def period_to_range(period: str) -> tuple[date, date]:
    """Calendar-based date range for a period, using the configured TIMEZONE for
    "today"."""
    today = _today()

    if period == "today":
        return today, today

    if period == "this_week":
        monday = today - timedelta(days=today.weekday())
        return monday, today

    if period in ("last_week", "week_report"):
        this_monday = today - timedelta(days=today.weekday())
        last_monday = this_monday - timedelta(days=7)
        last_sunday = this_monday - timedelta(days=1)
        return last_monday, last_sunday

    if period == "last_month":
        first_of_this_month = today.replace(day=1)
        last_day_prev_month = first_of_this_month - timedelta(days=1)
        first_day_prev_month = last_day_prev_month.replace(day=1)
        return first_day_prev_month, last_day_prev_month

    if period == "last_year":
        return date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)

    raise ValueError(f"Unknown period: {period}")


async def fetch_repos_for_period(period: str) -> tuple[date, date, list[dict]]:
    start_date, end_date = period_to_range(period)
    repos = await search_repositories(start_date, end_date, config.GITHUB_TOKEN)
    return start_date, end_date, repos


def topic_counts(repos: list[dict]) -> list[tuple[str, int]]:
    """Topics seen across the given repos, most-common first."""
    counts: dict[str, int] = {}
    for repo in repos:
        for topic in repo.get("topics") or []:
            counts[topic] = counts.get(topic, 0) + 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def group_by_topic(
    repos: list[dict], ignored_topics: set[str]
) -> list[tuple[str, list[dict]]]:
    """Groups repos by topic (a repo can appear in several groups), skipping
    ignored topics entirely, sorted by each group's best repo's star count,
    capped to TRENDING_TOPIC_GROUPS_LIMIT groups of up to TRENDING_PER_TOPIC_LIMIT
    repos each."""
    by_topic: dict[str, list[dict]] = {}
    for repo in repos:
        for topic in repo.get("topics") or []:
            if topic.lower() in ignored_topics:
                continue
            by_topic.setdefault(topic, []).append(repo)

    groups = [
        (topic, sorted(group, key=lambda r: r.get("stargazers_count", 0), reverse=True))
        for topic, group in by_topic.items()
    ]
    groups.sort(key=lambda g: g[1][0].get("stargazers_count", 0), reverse=True)
    groups = groups[: config.TRENDING_TOPIC_GROUPS_LIMIT]
    return [(topic, repos[: config.TRENDING_PER_TOPIC_LIMIT]) for topic, repos in groups]


def _repo_line_html(repo: dict) -> str:
    name = html.escape(repo.get("full_name", "?"))
    url = html.escape(repo.get("html_url", ""), quote=True)
    stars = repo.get("stargazers_count", 0)
    description = html.escape((repo.get("description") or "").strip())
    if len(description) > 140:
        description = description[:139] + "…"
    line = f'⭐ {stars} — <a href="{url}">{name}</a>'
    if description:
        line += f"\n{description}"
    return line


def _repo_line_markdown(repo: dict) -> str:
    name = repo.get("full_name", "?")
    url = repo.get("html_url", "")
    stars = repo.get("stargazers_count", 0)
    description = (repo.get("description") or "").strip()
    line = f"- ⭐ {stars} — [{name}]({url})"
    if description:
        line += f" — {description}"
    return line


def format_report_html(
    period: str, start_date: date, end_date: date, overall: list[dict], groups: list[tuple[str, list[dict]]]
) -> list[str]:
    """Formats the report as one or more HTML-parse-mode Telegram messages, split to
    stay under Telegram's 4096-char message limit."""
    label = PERIOD_LABELS.get(period, period)
    sections: list[str] = []

    header = f"<b>{html.escape(label)}</b> ({start_date.isoformat()} → {end_date.isoformat()})"
    sections.append(header)

    if overall:
        overall_lines = "\n\n".join(_repo_line_html(r) for r in overall)
        sections.append(f"<b>Overall top {len(overall)}</b>\n\n{overall_lines}")
    else:
        sections.append("No repositories found for this period.")

    for topic, repos in groups:
        topic_lines = "\n\n".join(_repo_line_html(r) for r in repos)
        sections.append(f"<b>#{html.escape(topic)}</b>\n\n{topic_lines}")

    return _pack_sections(sections)


def _pack_sections(sections: list[str]) -> list[str]:
    messages: list[str] = []
    current = ""
    for section in sections:
        candidate = f"{current}\n\n{section}" if current else section
        if len(candidate) > TELEGRAM_MESSAGE_LIMIT:
            if current:
                messages.append(current)
            current = section
        else:
            current = candidate
    if current:
        messages.append(current)
    return messages


def format_report_markdown(
    period: str, start_date: date, end_date: date, overall: list[dict], groups: list[tuple[str, list[dict]]]
) -> str:
    """Full markdown snapshot for the local history/audit trail (not size-limited)."""
    label = PERIOD_LABELS.get(period, period)
    lines = [f"# {label} ({start_date.isoformat()} -> {end_date.isoformat()})", ""]

    lines.append(f"## Overall top {len(overall)}")
    lines.append("")
    if overall:
        lines.extend(_repo_line_markdown(r) for r in overall)
    else:
        lines.append("No repositories found for this period.")
    lines.append("")

    for topic, repos in groups:
        lines.append(f"## #{topic}")
        lines.append("")
        lines.extend(_repo_line_markdown(r) for r in repos)
        lines.append("")

    return "\n".join(lines)


@dataclass
class ReportResult:
    period: str
    start_date: date
    end_date: date
    repos: list[dict]
    overall: list[dict]
    groups: list[tuple[str, list[dict]]]
    html_messages: list[str]
    markdown_text: str


async def build_report(period: str, ignored_topics: set[str]) -> ReportResult:
    """Fetches, groups, and formats a full report for one period - the single
    entry point shared by all command handlers and the scheduled weekly job."""
    start_date, end_date, repos = await fetch_repos_for_period(period)
    overall = sorted(repos, key=lambda r: r.get("stargazers_count", 0), reverse=True)[
        : config.TRENDING_OVERALL_LIMIT
    ]
    groups = group_by_topic(repos, ignored_topics)
    html_messages = format_report_html(period, start_date, end_date, overall, groups)
    markdown_text = format_report_markdown(period, start_date, end_date, overall, groups)
    return ReportResult(
        period=period,
        start_date=start_date,
        end_date=end_date,
        repos=repos,
        overall=overall,
        groups=groups,
        html_messages=html_messages,
        markdown_text=markdown_text,
    )


async def deliver_report(bot, chat_id: int, period: str, trigger: str) -> ReportResult:
    """Builds a report, sends it (as one or more messages) to chat_id, and records
    it to the local audit trail. Used by every command handler and the scheduled
    Monday job so delivery + auditing stays identical everywhere."""
    ignored_topics = settings_service.get_ignored_topics()
    result = await build_report(period, ignored_topics)

    for message in result.html_messages:
        await bot.send_message(
            chat_id=chat_id, text=message, parse_mode="HTML", disable_web_page_preview=True
        )

    history_service.record_report(
        trigger=trigger,
        period=period,
        start_date=result.start_date,
        end_date=result.end_date,
        repo_count=len(result.repos),
        topic_group_count=len(result.groups),
        ignored_topics=ignored_topics,
        report_text=result.markdown_text,
    )
    return result
