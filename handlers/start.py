"""/start and /help."""

from telegram import Update
from telegram.ext import ContextTypes

HELP_TEXT = (
    "<b>GitHub Trending bot</b>\n\n"
    "Top GitHub repositories created in a given period, ranked by stars and grouped "
    "by topic.\n\n"
    "<b>Trending reports</b>\n"
    "/today - repos created today\n"
    "/this_week - since Monday\n"
    "/last_week - previous Mon-Sun\n"
    "/last_month - previous calendar month\n"
    "/last_year - previous calendar year\n"
    "/week_report - the automatic Monday report, on demand\n\n"
    "<b>Topics</b>\n"
    "/topics [period] - topics seen in that period's results (default: this_week)\n"
    "/ignore_topic &lt;topic&gt; - hide a topic's section from future reports\n"
    "/unignore_topic &lt;topic&gt; - stop hiding it\n"
    "/ignored_topics - list currently ignored topics"
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_html(HELP_TEXT)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_html(HELP_TEXT)
