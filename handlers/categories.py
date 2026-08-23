"""/categories, /exclude_category, /include_category, /excluded_categories.

"Category" here is GitHub's own "topics" field on a repo (shown as 🏷 tags in
reports) - the user-facing name is "category" since that's clearer than
GitHub's internal term, but it's the same underlying data."""

import html
import logging

from telegram import Update
from telegram.ext import ContextTypes

import settings_service
import trending_service
from github_client import GitHubRateLimitError, GitHubSearchError

logger = logging.getLogger(__name__)

VALID_PERIODS = ("today", "this_week", "last_week", "last_month", "last_year")


async def categories(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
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
        logger.exception("Failed to fetch repos for /categories %s", period)
        await update.message.reply_text("Something went wrong fetching categories.")
        return

    counts = trending_service.topic_counts(repos)
    if not counts:
        await update.message.reply_text(f"No categories found for {period}.")
        return

    excluded = settings_service.get_ignored_topics()
    header = f"<b>Categories — {html.escape(trending_service.PERIOD_LABELS[period])}</b>"
    lines = []
    for topic, count in counts:
        marker = " (excluded)" if topic.lower() in excluded else ""
        lines.append(f"#{html.escape(topic)} — {count}{marker}")
    for message in trending_service.pack_lines(header, lines):
        await update.message.reply_html(message)


async def exclude_category(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text("Usage: /exclude_category <category>")
        return
    category = context.args[0]
    settings_service.ignore_topic(category)
    await update.message.reply_text(f"Excluding category '{category.lower()}' from now on.")


async def include_category(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text("Usage: /include_category <category>")
        return
    category = context.args[0]
    settings_service.unignore_topic(category)
    await update.message.reply_text(f"No longer excluding category '{category.lower()}'.")


async def excluded_categories(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    excluded = sorted(settings_service.get_ignored_topics())
    if not excluded:
        await update.message.reply_text("No categories are currently excluded.")
        return
    lines = [f"- {t}" for t in excluded]
    for message in trending_service.pack_lines("Excluded categories:", lines):
        await update.message.reply_text(message)
