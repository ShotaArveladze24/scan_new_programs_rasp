"""Bookmark button callback + /bookmarks - repos you've saved, regardless of
whether they're still trending."""

import logging

from telegram import Update
from telegram.ext import ContextTypes

import bookmarks_service
import trending_service
from config import GITHUB_TOKEN
from github_client import get_repository

logger = logging.getLogger(__name__)


async def handle_bookmark_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    repo_id = query.data.removeprefix(trending_service.BOOKMARK_CALLBACK_PREFIX)

    repo_cache = context.bot_data.setdefault("repo_cache", {})
    repo = repo_cache.get(repo_id)
    if repo is None:
        try:
            repo = await get_repository(int(repo_id), GITHUB_TOKEN)
        except Exception:
            logger.exception("Fallback repo lookup failed for id=%s", repo_id)
            repo = None

    if repo is None:
        await query.answer("Couldn't find that repo anymore - try bookmarking from a fresh report.", show_alert=True)
        return

    added = bookmarks_service.add_bookmark(repo)
    message = f"Bookmarked {repo['full_name']}" if added else f"Already bookmarked: {repo['full_name']}"
    await query.answer(message)


def _bookmark_line_html(repo: dict) -> str:
    line = trending_service.repo_line_html(repo)
    saved_at = repo.get("bookmarked_at", "")[:10]
    if saved_at:
        line += f"\n📌 saved {saved_at}"
    return line


async def bookmarks(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    saved = bookmarks_service.list_bookmarks()
    if not saved:
        await update.message.reply_text("No bookmarks yet - tap 🔖 under a repo in any report to save it.")
        return

    sections = [_bookmark_line_html(repo) for repo in saved]
    header = f"<b>Bookmarks</b> ({len(saved)})"
    messages = trending_service.pack_sections([header] + sections)
    for message in messages:
        await update.message.reply_html(message, disable_web_page_preview=True)
