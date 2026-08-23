"""/today, /this_week, /last_week, /last_month, /last_year."""

import logging

from telegram import Update
from telegram.ext import ContextTypes

import trending_service
from github_client import GitHubRateLimitError, GitHubSearchError

logger = logging.getLogger(__name__)


async def _handle_period(update: Update, context: ContextTypes.DEFAULT_TYPE, period: str) -> None:
    try:
        await trending_service.deliver_report(
            context.bot,
            update.effective_chat.id,
            period,
            trigger="command",
            repo_cache=context.bot_data.setdefault("repo_cache", {}),
        )
    except (GitHubRateLimitError, GitHubSearchError) as exc:
        await update.message.reply_text(str(exc))
    except Exception:
        logger.exception("Failed to build %s report", period)
        await update.message.reply_text("Something went wrong building that report.")


async def today(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _handle_period(update, context, "today")


async def this_week(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _handle_period(update, context, "this_week")


async def last_week(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _handle_period(update, context, "last_week")


async def last_month(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _handle_period(update, context, "last_month")


async def last_year(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _handle_period(update, context, "last_year")
