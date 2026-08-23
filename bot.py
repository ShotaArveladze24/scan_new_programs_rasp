"""Entry point: registers handlers, schedules the Monday report, starts polling."""

import asyncio
import logging
from datetime import time
from zoneinfo import ZoneInfo

from telegram.ext import Application, CommandHandler, ContextTypes, filters

from config import ALLOWED_TELEGRAM_IDS, OWNER_TELEGRAM_ID, TELEGRAM_BOT_TOKEN, TIMEZONE, WEEKLY_REPORT_TIME
from handlers import start, topics, trending, week_report

logger = logging.getLogger(__name__)

owner_filter = filters.User(user_id=list(ALLOWED_TELEGRAM_IDS))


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

    application.add_handler(CommandHandler("topics", topics.topics, filters=owner_filter))
    application.add_handler(CommandHandler("ignore_topic", topics.ignore_topic, filters=owner_filter))
    application.add_handler(CommandHandler("unignore_topic", topics.unignore_topic, filters=owner_filter))
    application.add_handler(CommandHandler("ignored_topics", topics.ignored_topics, filters=owner_filter))

    hour, minute = (int(part) for part in WEEKLY_REPORT_TIME.split(":"))
    application.job_queue.run_daily(
        week_report.scheduled_week_report,
        time=time(hour=hour, minute=minute, tzinfo=ZoneInfo(TIMEZONE)),
        days=(1,),  # PTB's day numbering is 0-6 = Sunday-Saturday, so Monday is 1
        name="weekly_report",
    )

    application.add_error_handler(error_handler)

    return application


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.exception("Unhandled error while processing update", exc_info=context.error)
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
    # Python 3.14 removed asyncio.get_event_loop()'s implicit loop creation, which
    # python-telegram-bot 21.x's run_polling() still relies on. Setting a loop
    # explicitly keeps that call working without needing to patch the library.
    asyncio.set_event_loop(asyncio.new_event_loop())
    application = build_application()
    application.run_polling()


if __name__ == "__main__":
    main()
