"""Configuration for the GitHub Trending Telegram bot."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")

OWNER_TELEGRAM_ID = int(os.environ.get("OWNER_TELEGRAM_ID", "1173517594"))
ALLOWED_TELEGRAM_IDS: set[int] = {OWNER_TELEGRAM_ID}

# Pineapple Hub: the web app's link key (written here by the hub), and where the bot asks who may use it.
HUB_SECRET = (os.environ.get("HUB_SECRET") or "").strip()
HUB_URL = (os.environ.get("HUB_URL") or "http://127.0.0.1:8100").strip()
HUB_APP_SLUG = (os.environ.get("HUB_APP_SLUG") or "trending").strip()

# Optional - raises the GitHub Search API rate limit from 10/min to 30/min. Not
# required since the bot only ever makes one search call per command/report.
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN") or None

TIMEZONE = os.environ.get("TIMEZONE", "Europe/Rome")

# HH:MM (24h, in TIMEZONE) the automatic Monday report is sent at.
WEEKLY_REPORT_TIME = os.environ.get("WEEKLY_REPORT_TIME", "08:00")

TRENDING_OVERALL_LIMIT = int(os.environ.get("TRENDING_OVERALL_LIMIT", "10"))
TRENDING_PER_TOPIC_LIMIT = int(os.environ.get("TRENDING_PER_TOPIC_LIMIT", "5"))
TRENDING_TOPIC_GROUPS_LIMIT = int(os.environ.get("TRENDING_TOPIC_GROUPS_LIMIT", "10"))

DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))
HISTORY_DIR = DATA_DIR / "history"
REPORTS_DIR = HISTORY_DIR / "reports"
SETTINGS_PATH = DATA_DIR / "settings.json"
BOOKMARKS_PATH = DATA_DIR / "bookmarks.json"
AUDIT_LOG_PATH = HISTORY_DIR / "audit.jsonl"
