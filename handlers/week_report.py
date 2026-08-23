"""/week_report - same content as the automatic Monday report, callable on demand
and repeatably (no "already sent" guard)."""

import logging

from telegram.ext import ContextTypes

import trending_service
from config import OWNER_TELEGRAM_ID
from github_client import GitHubRateLimitError, GitHubSearchError

logger = logging.getLogger(__name__)


async def _send(bot, chat_id: int, trigger: str, bot_data: dict) -> None:
    try:
        await trending_service.deliver_report(
            bot, chat_id, "week_report", trigger=trigger, repo_cache=bot_data.setdefault("repo_cache", {})
        )
    except (GitHubRateLimitError, GitHubSearchError) as exc:
        await bot.send_message(chat_id=chat_id, text=str(exc))
    except Exception:
        logger.exception("Failed to build week_report")
        await bot.send_message(chat_id=chat_id, text="Something went wrong building the weekly report.")


async def week_report_command(update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _send(context.bot, update.effective_chat.id, trigger="command", bot_data=context.bot_data)


async def scheduled_week_report(context: ContextTypes.DEFAULT_TYPE) -> None:
    await _send(context.bot, OWNER_TELEGRAM_ID, trigger="scheduled", bot_data=context.bot_data)
