"""Persisted mutable bot settings (currently just the ignored-topics list).

Stored as JSON under DATA_DIR, which is gitignored - so it survives `git pull`
deployments/updates instead of being reset by them.
"""

import json

from config import SETTINGS_PATH

_DEFAULTS = {"ignored_topics": []}


def _load() -> dict:
    if not SETTINGS_PATH.exists():
        return dict(_DEFAULTS)
    with open(SETTINGS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    return {**_DEFAULTS, **data}


def _save(data: dict) -> None:
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def get_ignored_topics() -> set[str]:
    return set(_load()["ignored_topics"])


def ignore_topic(topic: str) -> set[str]:
    data = _load()
    topics = set(data["ignored_topics"])
    topics.add(topic.lower())
    data["ignored_topics"] = sorted(topics)
    _save(data)
    return topics


def unignore_topic(topic: str) -> set[str]:
    data = _load()
    topics = set(data["ignored_topics"])
    topics.discard(topic.lower())
    data["ignored_topics"] = sorted(topics)
    _save(data)
    return topics
