"""/languages, /add_language, /remove_language - the programming-language
allow-list. Empty means unrestricted (all languages shown); once you add one or
more, only repos GitHub classifies under an allowed language are returned."""

from telegram import Update
from telegram.ext import ContextTypes

import settings_service
import trending_service


async def add_language(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text("Usage: /add_language <language>  (e.g. /add_language Python)")
        return
    language = context.args[0]
    settings_service.add_language(language)
    await update.message.reply_text(f"Added '{language.lower()}' to the allowed languages.")


async def remove_language(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text("Usage: /remove_language <language>")
        return
    language = context.args[0]
    settings_service.remove_language(language)
    await update.message.reply_text(f"Removed '{language.lower()}' from the allowed languages.")


async def languages(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    allowed = sorted(settings_service.get_allowed_languages())
    if not allowed:
        await update.message.reply_text(
            "No language filter is active - repos in any language are shown."
        )
        return
    lines = [f"- {lang}" for lang in allowed]
    for message in trending_service.pack_lines("Allowed languages:", lines):
        await update.message.reply_text(message)
