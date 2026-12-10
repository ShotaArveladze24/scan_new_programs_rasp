"""Persisted bookmarks - a snapshot of a repo's info at the time it was
bookmarked, so it can still be listed later even if it's no longer trending
(or GitHub search no longer surfaces it for any period)."""

import json
from datetime import datetime, timezone

from config import BOOKMARKS_PATH


def _load() -> list[dict]:
    if not BOOKMARKS_PATH.exists():
        return []
    with open(BOOKMARKS_PATH, encoding="utf-8") as f:
        return json.load(f)


def _save(bookmarks: list[dict]) -> None:
    BOOKMARKS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(BOOKMARKS_PATH, "w", encoding="utf-8") as f:
        json.dump(bookmarks, f, indent=2, ensure_ascii=False)


def add_bookmark(repo: dict) -> bool:
    """Snapshots the fields needed to display this repo later, deduplicated by
    GitHub's repo id. Returns True if newly added, False if already bookmarked."""
    bookmarks = _load()
    repo_id = repo["id"]
    if any(b["id"] == repo_id for b in bookmarks):
        return False

    bookmarks.append(
        {
            "id": repo_id,
            "full_name": repo.get("full_name", "?"),
            "html_url": repo.get("html_url", ""),
            "description": repo.get("description"),
            "stargazers_count": repo.get("stargazers_count", 0),
            "language": repo.get("language"),
            "topics": repo.get("topics") or [],
            "bookmarked_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    _save(bookmarks)
    return True


def list_bookmarks() -> list[dict]:
    """Most-recently-bookmarked first."""
    return sorted(_load(), key=lambda b: b["bookmarked_at"], reverse=True)


def remove_bookmark(repo_id: int) -> str | None:
    """Removes a bookmark by GitHub repo id. Returns its full name, or None if it wasn't bookmarked."""
    bookmarks = _load()
    kept = [b for b in bookmarks if b["id"] != repo_id]
    if len(kept) == len(bookmarks):
        return None
    _save(kept)
    return next(b["full_name"] for b in bookmarks if b["id"] == repo_id)
