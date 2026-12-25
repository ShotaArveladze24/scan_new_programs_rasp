"""Web app for the GitHub Trending bot, opened through Pineapple Hub (python -m web).

Pineapple Hub (mini-pineapple/hub) does the login: every request must carry the hub's link key
(X-Hub-Secret = HUB_SECRET in .env) and says who is using the app (X-Hub-User, X-Hub-Name).
Settings, bookmarks and past reports are the same files the bot uses (DATA_DIR).
The pages are in English, Italian or Spanish (i18n.py): the language the person chose in the hub, else the browser's.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
import secrets
import time
from pathlib import Path
from urllib.parse import quote, unquote

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

import bookmarks_service
import config
import settings_service
import trending_service
from github_client import GitHubRateLimitError, GitHubSearchError

from . import i18n

log = logging.getLogger(__name__)
HERE = Path(__file__).parent
PERIODS = ("today", "this_week", "last_week", "last_month", "last_year")
CACHE_SECONDS = 600  # GitHub allows 10 searches a minute without a token: reuse a report for 10 minutes
REPORT_FILE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{6}_[a-z_]+\.md$")


class Me:
    def __init__(self, user_id: int, name: str):
        self.id, self.name = user_id, name


def create_app(hub_secret: str | None = None, send_bot=None) -> FastAPI:
    """`send_bot` replaces the Telegram bot in tests (anything with an async send_message)."""
    secret = config.HUB_SECRET if hub_secret is None else hub_secret
    app = FastAPI(title="GitHub Trending", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.cache = {}  # (period, languages, ignored) -> (time, ReportResult)
    templates = Jinja2Templates(directory=str(HERE / "templates"))
    templates.env.globals.update(PERIODS=PERIODS, LABELS=trending_service.PERIOD_LABELS)
    i18n.setup(templates.env)
    app.mount("/static", StaticFiles(directory=str(HERE / "static")), name="static")

    def csrf_for(user_id: int) -> str:
        return hmac.new(secret.encode(), f"csrf:{user_id}".encode(), hashlib.sha256).hexdigest()[:32]

    @app.middleware("http")
    async def from_hub_only(request: Request, call_next):
        if request.url.path.startswith("/static/"):
            return await call_next(request)
        i18n.use(i18n.choose(request.headers.get("x-hub-lang"), request.headers.get("accept-language")))
        sent = request.headers.get("x-hub-secret", "")
        if not secret or not secrets.compare_digest(sent.encode(), secret.encode()):
            return HTMLResponse(
                "<!doctype html><meta charset=utf-8><title>GitHub Trending</title><p style='font:1.1rem system-ui;"
                "margin:2rem'>" + i18n.t("Open GitHub Trending from the apps page, after logging in there.") + "</p>",
                status_code=403, headers={"X-Hub-Required": "1"})
        raw = request.headers.get("x-hub-user", "0")
        request.state.me = Me(int(raw) if raw.isdigit() else 0, unquote(request.headers.get("x-hub-name", "")))
        if request.method == "POST":
            form = await request.form()
            if not secrets.compare_digest(str(form.get("csrf", "")), csrf_for(request.state.me.id)):
                return HTMLResponse(i18n.t("Your page was out of date. Go back, reload and try again."), status_code=403)
            request.state.form = {k: v for k, v in form.items() if isinstance(v, str)}
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response

    def render(request: Request, name: str, status_code: int = 200, **ctx) -> HTMLResponse:
        flash = request.cookies.get("gt_flash")
        ctx.update(me=request.state.me, csrf=csrf_for(request.state.me.id), path=request.url.path,
                   flash=i18n.say(unquote(flash)) if flash else None)
        for shown in ("error", "detail"):
            if ctx.get(shown):
                ctx[shown] = i18n.say(ctx[shown])
        response = templates.TemplateResponse(request, name, ctx, status_code=status_code)
        if flash:
            response.delete_cookie("gt_flash")
        return response

    def go(url: str, message: str = "") -> RedirectResponse:
        response = RedirectResponse(url, status_code=303)
        if message:
            response.set_cookie("gt_flash", quote(message), max_age=60, httponly=True, samesite="lax")
        return response

    def back(request: Request, default: str) -> str:
        target = request.state.form.get("back", "")
        return target if target.startswith("/") and not target.startswith("//") else default

    async def report(period: str, fresh: bool = False):
        ignored = settings_service.get_ignored_topics()
        key = (period, frozenset(settings_service.get_allowed_languages()), frozenset(ignored))
        hit = app.state.cache.get(key)
        if hit and not fresh and time.time() - hit[0] < CACHE_SECONDS:
            return hit[1], hit[0]
        result = await trending_service.build_report(period, ignored)
        now = time.time()
        app.state.cache = {k: v for k, v in app.state.cache.items() if now - v[0] < CACHE_SECONDS}
        app.state.cache[key] = (now, result)
        return result, now

    def find_repo(repo_id: int) -> dict | None:
        for _, result in app.state.cache.values():
            for repo in result.repos:
                if repo.get("id") == repo_id:
                    return repo
        return None

    # ------------------------------------------------------------------ pages
    @app.get("/")
    async def home():
        return go("/report/this_week")

    @app.get("/report/{period}", response_class=HTMLResponse)
    async def report_page(request: Request, period: str, fresh: int = 0):
        if period not in PERIODS + ("week_report",):
            raise HTTPException(404, "Unknown period.")
        try:
            result, built = await report(period, fresh=bool(fresh))
        except (GitHubRateLimitError, GitHubSearchError) as exc:
            return render(request, "report.html", status_code=502, period=period, result=None, error=str(exc))
        saved = {b["id"] for b in bookmarks_service.list_bookmarks()}
        age = int((time.time() - built) // 60)
        return render(request, "report.html", period=period, result=result, error=None, saved=saved, age=age,
                      languages=sorted(settings_service.get_allowed_languages()))

    @app.post("/send/{period}")
    async def send(request: Request, period: str):
        me = request.state.me
        if period not in PERIODS + ("week_report",):
            raise HTTPException(404, "Unknown period.")
        if not me.id:
            return go(f"/report/{period}", "Link your Telegram ID in the hub (Admin → Login) to receive reports.")
        try:
            if send_bot is not None:
                await trending_service.deliver_report(send_bot, me.id, period, trigger="web")
            else:
                from telegram import Bot

                async with Bot(config.TELEGRAM_BOT_TOKEN) as bot:
                    await trending_service.deliver_report(bot, me.id, period, trigger="web")
        except (GitHubRateLimitError, GitHubSearchError) as exc:
            return go(f"/report/{period}", str(exc))
        except Exception as exc:  # noqa: BLE001 - shown to the user, details in the log
            log.exception("Could not send the %s report", period)
            return go(f"/report/{period}", f"Telegram did not take the report: {exc}")
        return go(f"/report/{period}", "Sent to your Telegram chat.")

    @app.get("/categories", response_class=HTMLResponse)
    async def categories_page(request: Request, period: str = "this_week"):
        if period not in PERIODS:
            period = "this_week"
        try:
            result, _ = await report(period)
            counts, error = trending_service.topic_counts(result.repos), None
        except (GitHubRateLimitError, GitHubSearchError) as exc:
            counts, error = [], str(exc)
        ignored = settings_service.get_ignored_topics()
        return render(request, "categories.html", period=period, counts=counts, ignored=sorted(ignored),
                      error=error)

    @app.post("/categories/{action}")
    async def change_category(request: Request, action: str):
        name = request.state.form.get("name", "").strip()
        if not name:
            return go(back(request, "/categories"), "Write the category first.")
        if action == "exclude":
            settings_service.ignore_topic(name)
            msg = f"“{name}” is hidden from the reports."
        elif action == "include":
            settings_service.unignore_topic(name)
            msg = f"“{name}” is shown again."
        else:
            raise HTTPException(404, "Unknown action.")
        return go(back(request, "/categories"), msg)

    @app.get("/languages", response_class=HTMLResponse)
    async def languages_page(request: Request):
        return render(request, "languages.html", languages=sorted(settings_service.get_allowed_languages()))

    @app.post("/languages/{action}")
    async def change_language(request: Request, action: str):
        name = request.state.form.get("name", "").strip()
        if not name or len(name) > 40:
            return go("/languages", "Write the language, like Python.")
        if action == "add":
            settings_service.add_language(name)
            msg = f"Only {name} (and the other languages listed) will be shown."
        elif action == "remove":
            settings_service.remove_language(name)
            msg = f"{name} removed from the filter."
        else:
            raise HTTPException(404, "Unknown action.")
        return go("/languages", msg)

    @app.get("/bookmarks", response_class=HTMLResponse)
    async def bookmarks_page(request: Request):
        return render(request, "bookmarks.html", bookmarks=bookmarks_service.list_bookmarks())

    @app.post("/bookmarks/add")
    async def add_bookmark(request: Request):
        raw = request.state.form.get("id", "")
        repo = find_repo(int(raw)) if raw.isdigit() else None
        if repo is None and raw.isdigit():
            from github_client import get_repository

            repo = await get_repository(int(raw), config.GITHUB_TOKEN)
        if repo is None:
            return go(back(request, "/bookmarks"), "That repository was not found anymore.")
        added = bookmarks_service.add_bookmark(repo)
        return go(back(request, "/bookmarks"),
                  f"🔖 Bookmarked {repo['full_name']}." if added else f"Already bookmarked: {repo['full_name']}.")

    @app.post("/bookmarks/remove")
    async def remove_bookmark(request: Request):
        raw = request.state.form.get("id", "")
        removed = bookmarks_service.remove_bookmark(int(raw)) if raw.isdigit() else None
        return go(back(request, "/bookmarks"), f"Removed {removed}." if removed else "That bookmark was not found.")

    @app.get("/history", response_class=HTMLResponse)
    async def history_page(request: Request, name: str = ""):
        files = sorted((p.name for p in config.REPORTS_DIR.glob("*.md")), reverse=True) \
            if config.REPORTS_DIR.is_dir() else []
        text = None
        if name:
            if not REPORT_FILE_RE.match(name) or name not in files:
                raise HTTPException(404, "That report does not exist.")
            text = (config.REPORTS_DIR / name).read_text(encoding="utf-8")
        return render(request, "history.html", files=files[:200], chosen=name, text=text)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        if not hasattr(request.state, "me"):
            return HTMLResponse(str(exc.detail), status_code=exc.status_code)
        return render(request, "message.html", status_code=exc.status_code, detail=exc.detail)

    @app.get("/healthz")
    async def healthz():
        return {"ok": True}

    return app
