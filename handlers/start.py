"""/start and /help."""

from telegram import Update
from telegram.ext import ContextTypes

HELP_TEXT = (
    "<b>GitHub Trending bot</b>\n\n"
    "Top GitHub repositories created in a given period, ranked by stars and grouped "
    "by category. Tap 🔖 under any repo in the Overall list to bookmark it.\n\n"
    "<b>Trending reports</b>\n"
    "/today - repos created today\n"
    "/this_week - since Monday\n"
    "/last_week - previous Mon-Sun\n"
    "/last_month - previous calendar month\n"
    "/last_year - previous calendar year\n"
    "/week_report - the automatic Monday report, on demand\n\n"
    "<b>Categories</b>\n"
    "/categories [period] - categories seen in that period's results (default: this_week)\n"
    "/exclude_category &lt;name&gt; - hide a category's section from future reports\n"
    "/include_category &lt;name&gt; - stop hiding it\n"
    "/excluded_categories - list currently excluded categories\n\n"
    "<b>Languages</b>\n"
    "/languages - list the current programming-language filter (empty = all languages)\n"
    "/add_language &lt;name&gt; - only show repos in this language (and any others already added)\n"
    "/remove_language &lt;name&gt; - remove a language from the filter\n\n"
    "<b>Bookmarks</b>\n"
    "/bookmarks - repos you've saved, regardless of whether they're still trending\n\n"
    "<b>Web app</b>\n"
    "The same reports, categories, languages and bookmarks are in the browser: open GitHub Trending "
    "in the OTHER folder of the Pineapple apps page."
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_html(HELP_TEXT)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_html(HELP_TEXT)
