"""Entry point: registers handlers, schedules the Monday report, starts polling."""

import asyncio
import logging
import os
import sys
from datetime import time
from zoneinfo import ZoneInfo

from telegram.error import Conflict, NetworkError
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, filters

from config import (
    ALLOWED_TELEGRAM_IDS,
    DATA_DIR,
    OWNER_TELEGRAM_ID,
    TELEGRAM_BOT_TOKEN,
    TIMEZONE,
    WEEKLY_REPORT_TIME,
)
import hub_access
from handlers import bookmarks, categories, languages, start, trending, week_report
from trending_service import BOOKMARK_CALLBACK_PREFIX

logger = logging.getLogger(__name__)

owner_filter = filters.User(user_id=list(ALLOWED_TELEGRAM_IDS))

LOCK_PATH = DATA_DIR / "bot.lock"


def _acquire_single_instance_lock():
    """Refuses to start a second poller against the same bot token - Telegram
    allows only one long-polling connection per token and otherwise crash-loops
    both instances with a Conflict error."""
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    lock_file = open(LOCK_PATH, "w")
    try:
        if os.name == "nt":
            import msvcrt

            lock_file.write("locked")
            lock_file.flush()
            lock_file.seek(0)
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        logger.error(
            "Another instance of this bot is already running (lock file: %s) - exiting.", LOCK_PATH
        )
        sys.exit(1)
    return lock_file  # kept open for the process lifetime; released on exit


async def on_startup(application: Application) -> None:
    me = await application.bot.get_me()
    logger.info("Connected to Telegram as @%s - GitHub Trending bot is polling for updates.", me.username)


def build_application() -> Application:
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).post_init(on_startup).build()

    application.add_handler(CommandHandler("start", start.start, filters=owner_filter))
    application.add_handler(CommandHandler("help", start.help_command, filters=owner_filter))

    application.add_handler(CommandHandler("today", trending.today, filters=owner_filter))
    application.add_handler(CommandHandler("this_week", trending.this_week, filters=owner_filter))
    application.add_handler(CommandHandler("last_week", trending.last_week, filters=owner_filter))
    application.add_handler(CommandHandler("last_month", trending.last_month, filters=owner_filter))
    application.add_handler(CommandHandler("last_year", trending.last_year, filters=owner_filter))

    application.add_handler(
        CommandHandler("week_report", week_report.week_report_command, filters=owner_filter)
    )

    application.add_handler(CommandHandler("categories", categories.categories, filters=owner_filter))
    application.add_handler(
        CommandHandler("exclude_category", categories.exclude_category, filters=owner_filter)
    )
    application.add_handler(
        CommandHandler("include_category", categories.include_category, filters=owner_filter)
    )
    application.add_handler(
        CommandHandler("excluded_categories", categories.excluded_categories, filters=owner_filter)
    )

    application.add_handler(CommandHandler("add_language", languages.add_language, filters=owner_filter))
    application.add_handler(
        CommandHandler("remove_language", languages.remove_language, filters=owner_filter)
    )
    application.add_handler(CommandHandler("languages", languages.languages, filters=owner_filter))

    application.add_handler(CommandHandler("bookmarks", bookmarks.bookmarks, filters=owner_filter))
    application.add_handler(
        CallbackQueryHandler(
            bookmarks.handle_bookmark_button, pattern=rf"^{BOOKMARK_CALLBACK_PREFIX}\d+$"
        )
    )

    hour, minute = (int(part) for part in WEEKLY_REPORT_TIME.split(":"))
    application.job_queue.run_daily(
        week_report.scheduled_week_report,
        time=time(hour=hour, minute=minute, tzinfo=ZoneInfo(TIMEZONE)),
        days=(1,),  # PTB's day numbering is 0-6 = Sunday-Saturday, so Monday is 1
        name="weekly_report",
    )

    application.job_queue.run_repeating(
        refresh_hub_access, interval=hub_access.REFRESH_SECONDS, first=1, name="hub_access"
    )

    application.add_error_handler(error_handler)

    return application


async def refresh_hub_access(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Pineapple Hub's Admin → Access decides who else may use the bot (see hub_access.py)."""
    await hub_access.refresh(owner_filter)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.exception("Unhandled error while processing update", exc_info=context.error)
    # Conflict/NetworkError come from the polling loop itself (e.g. another instance
    # or process already holding this token, a transient network blip) - PTB retries
    # these on its own, and there's no in-chat action the user can take, so messaging
    # them here would just repeat once per retry instead of once per real problem.
    if isinstance(context.error, (Conflict, NetworkError)):
        return
    try:
        await context.bot.send_message(
            chat_id=OWNER_TELEGRAM_ID, text=f"An error occurred: {context.error}"
        )
    except Exception:
        logger.exception("Could not notify the user about the error")


def main() -> None:
    logging.basicConfig(
        level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    logger.setLevel(logging.INFO)
    _acquire_single_instance_lock()
    # Python 3.14 removed asyncio.get_event_loop()'s implicit loop creation, which
    # python-telegram-bot 21.x's run_polling() still relies on. Setting a loop
    # explicitly keeps that call working without needing to patch the library.
    asyncio.set_event_loop(asyncio.new_event_loop())
    application = build_application()
    application.run_polling()


if __name__ == "__main__":
    main()
