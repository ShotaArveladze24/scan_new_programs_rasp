"""Web app and hub access tests. GitHub and Telegram are faked; data goes to a temporary folder."""

import asyncio
import re
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bookmarks_service  # noqa: E402
import config  # noqa: E402
import hub_access  # noqa: E402
import trending_service  # noqa: E402
from github_client import GitHubRateLimitError  # noqa: E402

SECRET = "test-hub-secret"
HUB = {"X-Hub-Secret": SECRET, "X-Hub-User": "42", "X-Hub-Name": "Anna"}

REPOS = [
    {"id": 1, "full_name": "acme/rocket", "html_url": "https://github.com/acme/rocket", "description": "Fast rockets",
     "stargazers_count": 900, "language": "Python", "topics": ["space", "cli"]},
    {"id": 2, "full_name": "acme/garden", "html_url": "https://github.com/acme/garden", "description": "Plants",
     "stargazers_count": 300, "language": "Go", "topics": ["garden", "cli"]},
    {"id": 3, "full_name": "x/hanzi", "html_url": "https://github.com/x/hanzi", "description": "中文项目",
     "stargazers_count": 5000, "language": "Python", "topics": ["cli"]},
]


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SETTINGS_PATH", tmp_path / "settings.json")
    monkeypatch.setattr(config, "BOOKMARKS_PATH", tmp_path / "bookmarks.json")
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path / "history" / "reports")
    monkeypatch.setattr(config, "AUDIT_LOG_PATH", tmp_path / "history" / "audit.jsonl")
    for module in ("settings_service", "bookmarks_service", "history_service"):
        mod = sys.modules[module]
        for name in ("SETTINGS_PATH", "BOOKMARKS_PATH", "REPORTS_DIR", "AUDIT_LOG_PATH"):
            if hasattr(mod, name):
                monkeypatch.setattr(mod, name, getattr(config, name))
    calls = []

    async def fake_search(start, end, token, languages):
        calls.append(sorted(languages))
        return [dict(r) for r in REPOS]

    monkeypatch.setattr(trending_service, "search_repositories", fake_search)
    return calls


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, **kw):
        self.sent.append((chat_id, text))


@pytest.fixture
def bot():
    return FakeBot()


@pytest.fixture
def client(data, bot):
    from fastapi.testclient import TestClient

    from web.app import create_app

    return TestClient(create_app(hub_secret=SECRET, send_bot=bot), headers=HUB, follow_redirects=False)


def csrf(client, url="/languages"):
    return re.search(r'name="csrf" value="([0-9a-f]+)"', client.get(url).text).group(1)


def test_refused_without_the_hub_key(data):
    from fastapi.testclient import TestClient

    from web.app import create_app

    r = TestClient(create_app(hub_secret=SECRET)).get("/report/today")
    assert r.status_code == 403 and r.headers["X-Hub-Required"] == "1"
    assert TestClient(create_app(hub_secret="")).get("/report/today", headers={"X-Hub-Secret": ""}).status_code == 403


def test_report_page_and_cache(client, data):
    r = client.get("/report/this_week")
    assert r.status_code == 200 and "Anna" in r.text
    assert r.text.index("acme/rocket") < r.text.index("acme/garden")
    assert "x/hanzi" not in r.text  # non-Latin descriptions are always left out
    assert "🏷 cli" in r.text and "2 found" in r.text
    client.get("/report/this_week")
    assert len(data) == 1  # served from the cache
    client.get("/report/this_week?fresh=1")
    assert len(data) == 2
    assert client.get("/report/nonsense").status_code == 404


def test_rate_limit_is_shown(client, monkeypatch):
    async def limited(*a):
        raise GitHubRateLimitError("GitHub rate limit reached, try again in a minute.")

    monkeypatch.setattr(trending_service, "search_repositories", limited)
    r = client.get("/report/today")
    assert r.status_code == 502 and "rate limit" in r.text


def test_bookmarks_add_and_remove(client):
    client.get("/report/this_week")
    token = csrf(client)
    r = client.post("/bookmarks/add", data={"csrf": token, "id": "1", "back": "/report/this_week"})
    assert r.status_code == 303 and r.headers["location"] == "/report/this_week"
    assert [b["full_name"] for b in bookmarks_service.list_bookmarks()] == ["acme/rocket"]
    assert "Bookmarked acme/rocket" in client.get("/report/this_week").text
    page = client.get("/bookmarks").text
    assert "acme/rocket" in page and "1 saved" in page
    client.post("/bookmarks/remove", data={"csrf": token, "id": "1"})
    assert bookmarks_service.list_bookmarks() == []
    assert client.post("/bookmarks/add", data={"id": "1"}).status_code == 403  # no CSRF token


def test_categories_hide_and_show(client):
    token = csrf(client)
    r = client.get("/categories?period=last_week")
    assert "cli" in r.text and "space" in r.text
    client.post("/categories/exclude", data={"csrf": token, "name": "CLI"})
    report = client.get("/report/this_week?fresh=1").text
    assert "🏷 cli" not in report and "🏷 space" in report
    client.post("/categories/include", data={"csrf": token, "name": "cli"})
    assert "🏷 cli" in client.get("/report/this_week").text


def test_language_filter(client, data):
    token = csrf(client)
    client.post("/languages/add", data={"csrf": token, "name": "Python"})
    assert "python" in client.get("/languages").text
    client.get("/report/today")
    assert data[-1] == ["python"]
    client.post("/languages/remove", data={"csrf": token, "name": "python"})
    assert "every language" in client.get("/languages").text


def test_send_to_telegram_and_past_reports(client, bot):
    token = csrf(client)
    r = client.post("/send/last_week", data={"csrf": token})
    assert r.status_code == 303 and "Sent" in client.get(r.headers["location"]).text
    assert bot.sent and bot.sent[0][0] == 42 and "acme/rocket" in bot.sent[0][1]
    files = list(config.REPORTS_DIR.glob("*.md"))
    assert len(files) == 1
    history = client.get("/history").text
    assert "Last week" in history
    page = client.get(f"/history?name={files[0].name}").text
    assert "acme/rocket" in page
    assert client.get("/history?name=../../.env").status_code == 404


def test_hub_access_refresh(monkeypatch):
    from telegram.ext import filters

    monkeypatch.setattr(config, "HUB_SECRET", "k")
    monkeypatch.setattr(config, "HUB_URL", "http://hub")
    monkeypatch.setattr(config, "OWNER_TELEGRAM_ID", 1)
    answer = {"status": 200}
    seen = {}

    def handle(request):
        seen["url"], seen["key"] = str(request.url), request.headers.get("x-hub-secret")
        if answer["status"] != 200:
            return httpx.Response(answer["status"])
        return httpx.Response(200, json={"telegram_ids": [8], "admin_telegram_id": 7})

    class Fake(httpx.AsyncClient):
        def __init__(self, **kw):
            super().__init__(transport=httpx.MockTransport(handle), **kw)

    monkeypatch.setattr(hub_access.httpx, "AsyncClient", Fake)
    user_filter = filters.User(user_id=[1])
    asyncio.run(hub_access.refresh(user_filter))
    assert seen == {"url": "http://hub/hub/api/apps/trending/telegram-ids", "key": "k"}
    assert set(user_filter.user_ids) == {1, 7, 8}
    answer["status"] = 500
    asyncio.run(hub_access.refresh(user_filter))
    assert set(user_filter.user_ids) == {1, 7, 8}  # kept while the hub is down
    answer["status"] = 200
    monkeypatch.setattr(config, "HUB_SECRET", "")
    user_filter.user_ids = {1}
    asyncio.run(hub_access.refresh(user_filter))
    assert set(user_filter.user_ids) == {1}  # without HUB_SECRET nothing changes


def test_languages_of_the_pages(client):
    from web import i18n

    here = Path(i18n.__file__).parent
    code = [here / "app.py", here.parent / "github_client.py"]
    labels = list(trending_service.PERIOD_LABELS.values())
    assert i18n.missing(sorted((here / "templates").glob("*.html")), code, labels) == []
    assert i18n.unsaid(code, {"go", "msg", "HTTPException", "GitHubRateLimitError", "GitHubSearchError"}) == []
    assert "Categories" in client.get("/categories").text
    for headers, words in (({"X-Hub-Lang": "es", "Accept-Language": "it"}, ["Categorías", 'lang="es"', "Esta semana"]),
                           ({"Accept-Language": "it-IT,it;q=0.9"}, ["Categorie", 'lang="it"', "Questa settimana"]),
                           ({"X-Hub-Lang": "en", "Accept-Language": "it"}, ["Categories", 'lang="en"'])):
        text = client.get("/categories", headers=headers).text
        assert all(w in text for w in words), (headers, words)
    es = {"X-Hub-Lang": "es"}
    r = client.post("/languages/add", data={"csrf": csrf(client), "name": "Rust"}, headers=es)
    assert "Solo se mostrará Rust" in client.get(r.headers["location"], headers=es).text
    assert "Ese informe no existe." in client.get("/history?name=x", headers=es).text
