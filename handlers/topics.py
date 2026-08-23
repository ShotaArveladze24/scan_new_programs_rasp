"""/topics, /ignore_topic, /unignore_topic, /ignored_topics."""

import html
import logging

from telegram import Update
from telegram.ext import ContextTypes

import settings_service
import trending_service
from github_client import GitHubRateLimitError, GitHubSearchError

logger = logging.getLogger(__name__)

VALID_PERIODS = ("today", "this_week", "last_week", "last_month", "last_year")


async def topics(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    period = context.args[0] if context.args else "this_week"
    if period not in VALID_PERIODS:
        await update.message.reply_text(
            f"Unknown period '{period}'. Use one of: {', '.join(VALID_PERIODS)}"
        )
        return

    try:
        _, _, repos = await trending_service.fetch_repos_for_period(period)
    except (GitHubRateLimitError, GitHubSearchError) as exc:
        await update.message.reply_text(str(exc))
        return
    except Exception:
        logger.exception("Failed to fetch repos for /topics %s", period)
        await update.message.reply_text("Something went wrong fetching topics.")
        return

    counts = trending_service.topic_counts(repos)
    if not counts:
        await update.message.reply_text(f"No topics found for {period}.")
        return

    ignored = settings_service.get_ignored_topics()
    lines = [f"<b>Topics — {html.escape(trending_service.PERIOD_LABELS[period])}</b>", ""]
    for topic, count in counts:
        marker = " (ignored)" if topic.lower() in ignored else ""
        lines.append(f"#{html.escape(topic)} — {count}{marker}")
    await update.message.reply_html("\n".join(lines))


async def ignore_topic(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text("Usage: /ignore_topic <topic>")
        return
    topic = context.args[0]
    settings_service.ignore_topic(topic)
    await update.message.reply_text(f"Ignoring topic '{topic.lower()}' from now on.")


async def unignore_topic(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text("Usage: /unignore_topic <topic>")
        return
    topic = context.args[0]
    settings_service.unignore_topic(topic)
    await update.message.reply_text(f"No longer ignoring topic '{topic.lower()}'.")


async def ignored_topics(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    ignored = sorted(settings_service.get_ignored_topics())
    if not ignored:
        await update.message.reply_text("No topics are currently ignored.")
        return
    await update.message.reply_text("Ignored topics:\n" + "\n".join(f"- {t}" for t in ignored))
