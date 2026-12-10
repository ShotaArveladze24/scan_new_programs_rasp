# Configuration reference

All configuration is read from a `.env` file in the project root (see `.env.example`
for a fillable template). `.env` is gitignored - never committed, and it's what
carries the bot token across deployments/updates. Mutable runtime settings (the
excluded-categories list and the language allow-list) live in `data/settings.json`,
and bookmarks live in `data/bookmarks.json` - both also gitignored, so `git pull`
on the Pi never resets any of them.

## Required parameters

| Variable | Description | Where to get it |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Your bot's API token | [@BotFather](https://t.me/BotFather) on Telegram |

## Optional parameters

| Variable | Default | Description |
|---|---|---|
| `OWNER_TELEGRAM_ID` | `1173517594` | The only Telegram user id the bot responds to |
| `GITHUB_TOKEN` | *(empty)* | Optional GitHub personal access token (public repo read is enough). Raises the Search API rate limit from 10/min to 30/min - not required since the bot only makes one search call per command/report |
| `TIMEZONE` | `Europe/Rome` | IANA timezone used to resolve "today"/"this week"/etc. and to schedule the Monday report |
| `WEEKLY_REPORT_TIME` | `08:00` | HH:MM (24h, in `TIMEZONE`) the automatic Monday report is sent at |
| `TRENDING_OVERALL_LIMIT` | `10` | Repos shown in the ungrouped "Overall top" section |
| `TRENDING_PER_TOPIC_LIMIT` | `5` | Repos shown per topic group |
| `TRENDING_TOPIC_GROUPS_LIMIT` | `10` | Max number of topic groups shown per report |

## Runtime state (not environment variables)

| File | Purpose |
|---|---|
| `data/settings.json` | Excluded-categories list (`/exclude_category`, `/include_category`) and the language allow-list (`/add_language`, `/remove_language`) |
| `data/bookmarks.json` | Repos saved via the 🔖 button, listed with `/bookmarks` |
| `data/history/audit.jsonl` | One line per report generated (scheduled or on demand): timestamp, trigger, period, date range, repo/category counts, active exclusion list |
| `data/history/reports/` | Full markdown snapshot of every report actually sent |
| `data/history/REQUIREMENTS.md` | Committed - the original requirements this project was built from |

## Minimal `.env` example

```
TELEGRAM_BOT_TOKEN=123456789:AAxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

Everything else falls back to its default.

## Pineapple Hub (web app)

| Setting | Default | Meaning |
|---|---|---|
| `HUB_SECRET` | (empty) | Link key written by Pineapple Hub. Required by the web app; with it the bot also follows the hub's Admin → Access list |
| `HUB_URL` | `http://127.0.0.1:8100` | Where the bot asks the hub who may use it |
| `HUB_APP_SLUG` | `trending` | This app's short name in the hub |
| `WEB_PORT` | `8003` | Port of the web app (127.0.0.1 only) |
