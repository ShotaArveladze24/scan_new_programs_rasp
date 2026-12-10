"""Who may use the bot, from Pineapple Hub.

With HUB_SECRET set, the hub's Admin menu (Admin → Access) decides who may use the bot besides
OWNER_TELEGRAM_ID: the list is fetched every minute and written into the bot's user filter, so a change
there (removals included) reaches the bot within a minute, without a restart. Until the hub has answered,
and without HUB_SECRET, only OWNER_TELEGRAM_ID is allowed, as before. If the hub stops answering, the
last list is kept.
"""

import logging

import httpx
from telegram.ext import filters

import config

logger = logging.getLogger(__name__)

REFRESH_SECONDS = 60


def allowed_ids(answer: dict) -> set[int]:
    ids = {int(i) for i in answer.get("telegram_ids", [])}
    if str(answer.get("admin_telegram_id") or "").isdigit():
        ids.add(int(answer["admin_telegram_id"]))
    return ids | {config.OWNER_TELEGRAM_ID}


async def refresh(user_filter: filters.User) -> None:
    if not config.HUB_SECRET:
        return
    url = f"{config.HUB_URL.rstrip('/')}/hub/api/apps/{config.HUB_APP_SLUG}/telegram-ids"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(url, headers={"X-Hub-Secret": config.HUB_SECRET})
        response.raise_for_status()
        ids = allowed_ids(response.json())
    except Exception as exc:  # noqa: BLE001 - keep the last list
        logger.warning("Could not read the allowed people from Pineapple Hub: %s", exc)
        return
    if ids != set(user_filter.user_ids):
        logger.info("Pineapple Hub allows %d people to use the bot", len(ids))
        user_filter.user_ids = ids
