"""Thin async wrapper around the GitHub Search API (repositories endpoint)."""

import logging
from datetime import date

import httpx

logger = logging.getLogger(__name__)

SEARCH_URL = "https://api.github.com/search/repositories"


class GitHubRateLimitError(Exception):
    """Raised when GitHub responds with a rate-limit error (403/429)."""


class GitHubSearchError(Exception):
    """Raised for any other non-2xx response from the Search API."""


async def search_repositories(
    start_date: date, end_date: date, github_token: str | None, per_page: int = 100
) -> list[dict]:
    """Fetches a single page of up to `per_page` repositories created between
    start_date and end_date (inclusive), ranked by star count descending."""
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"

    params = {
        "q": f"created:{start_date.isoformat()}..{end_date.isoformat()}",
        "sort": "stars",
        "order": "desc",
        "per_page": per_page,
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(SEARCH_URL, headers=headers, params=params)

    if response.status_code in (403, 429):
        logger.warning("GitHub rate limit hit: %s", response.text)
        raise GitHubRateLimitError("GitHub API rate limit exceeded - try again shortly.")
    if response.status_code != 200:
        logger.warning("GitHub search failed (%s): %s", response.status_code, response.text)
        raise GitHubSearchError(f"GitHub search failed with status {response.status_code}")

    return response.json().get("items", [])
