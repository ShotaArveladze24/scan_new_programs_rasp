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


def _auth_headers(github_token: str | None) -> dict:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"
    return headers


async def search_repositories(
    start_date: date,
    end_date: date,
    github_token: str | None,
    languages: set[str] | None = None,
    per_page: int = 100,
) -> list[dict]:
    """Fetches a single page of up to `per_page` repositories created between
    start_date and end_date (inclusive), ranked by star count descending.

    When `languages` is non-empty, an OR'd `language:` qualifier group is added
    to the query so filtering happens server-side - this keeps the "one page
    fetch" request budget instead of over-fetching and discarding results
    client-side, which could otherwise under-fill the requested top-N when many
    of that period's top repos aren't in an allowed language."""
    query = f"created:{start_date.isoformat()}..{end_date.isoformat()}"
    if languages:
        language_clause = " OR ".join(f'language:"{lang}"' for lang in sorted(languages))
        query += f" ({language_clause})"

    params = {"q": query, "sort": "stars", "order": "desc", "per_page": per_page}

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(SEARCH_URL, headers=_auth_headers(github_token), params=params)

    if response.status_code in (403, 429):
        logger.warning("GitHub rate limit hit: %s", response.text)
        raise GitHubRateLimitError("GitHub API rate limit exceeded - try again shortly.")
    if response.status_code != 200:
        logger.warning("GitHub search failed (%s): %s", response.status_code, response.text)
        raise GitHubSearchError(f"GitHub search failed with status {response.status_code}")

    return response.json().get("items", [])


async def get_repository(repo_id: int, github_token: str | None) -> dict | None:
    """Fallback lookup by GitHub's stable numeric repo id, used when bookmarking
    a repo that's no longer in the in-memory report cache (e.g. after a bot
    restart)."""
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(
            f"https://api.github.com/repositories/{repo_id}", headers=_auth_headers(github_token)
        )
    if response.status_code != 200:
        return None
    return response.json()
