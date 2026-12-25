# GitHub Trending Bot

Personal Telegram bot: reports the top GitHub repositories created in a given
period, ranked by stars and grouped by category, with a weekly automatic report,
a programming-language filter, and bookmarking.

"Trending" here means **repositories created in the requested period, ranked by
total star count** (via the GitHub Search API) - GitHub has no public API for its
real trending algorithm (stars *gained* in a period), and the actual trending page
only supports live daily/weekly/monthly snapshots, not arbitrary historical ranges
like `/last_year`. See [data/history/REQUIREMENTS.md](data/history/REQUIREMENTS.md)
for the full reasoning.

The bot only responds to `OWNER_TELEGRAM_ID` (see [CONFIGURATION.md](CONFIGURATION.md)) and, behind
Pineapple Hub, to the people given access there - everyone else is silently ignored.

## Commands

- `/today`, `/this_week`, `/last_week`, `/last_month`, `/last_year` - trending report
  for that period: an "Overall top" list (each repo with a 🔖 bookmark button) plus
  one section per category.
- `/week_report` - the same content as the automatic Monday report, on demand,
  re-runnable any time.
- `/categories [period]` - categories seen in that period's results (default:
  `this_week`), so you know what to pass to `/exclude_category`.
- `/exclude_category <name>` / `/include_category <name>` - hide/restore a
  category's section from future reports (persisted in `data/settings.json`).
- `/excluded_categories` - list currently excluded categories.
- `/languages` - list the current programming-language filter (empty = all
  languages shown).
- `/add_language <name>` / `/remove_language <name>` - only show repos in an
  allowed language, e.g. `/add_language Python`. Applied server-side in the
  GitHub Search query itself, so it doesn't shrink your results the way
  filtering after the fact would.
- `/bookmarks` - repos you've saved via the 🔖 button, regardless of whether
  they're still trending.
- `/start`, `/help` - command reference.

"Category" is GitHub's own "topics" tag on a repo - shown as a 🏷 line under
each repo entry. `language` filtering is the repo's dominant *programming*
language (Python, Go, ...), not the natural language of its documentation -
GitHub's Search API has no field for the latter, and detecting it would need a
README fetch per repo instead of the single request each report currently
costs.

Separately, and not configurable: any repo whose **description** contains
non-Latin-script text (Chinese, Cyrillic, Arabic, Greek, ...) is always
excluded from every report and from `/categories`, `/bookmarks`, etc. This
only checks the description (already included in the same request every
report already makes), not the full README, so it's a cheap heuristic rather
than true documentation-language detection.

## Web app (through Pineapple Hub)

The pages are in English, Italian or Spanish: the language the person chose in the hub, else the browser's
(`web/i18n.py`, `web/locales/`). The bot stays in English.

The same reports are in the browser, in the 📁 OTHER folder of Pineapple Hub (the `mini-pineapple`
repository): every period with 🔖 Save buttons, a "Send to my Telegram" button, categories (hide / show
with one click), the language filter, bookmarks (which can also be removed there) and the past reports
the bot has sent. Reports are reused for 10 minutes to stay within GitHub's search limits (↻ Refresh
fetches a new one).

The web app has no login of its own: the hub logs people in with their Telegram ID and decides who may use
it (Admin → Access). Every request must carry the hub's link key (`HUB_SECRET` in `.env`, written by the
hub when it registers the app), otherwise it answers 403. With `HUB_SECRET` set, the bot also answers the
people the hub allows (checked every minute), besides `OWNER_TELEGRAM_ID`.

On the Pi (services of the Pi user, the web app listens on 127.0.0.1:8003 only):

```bash
bash deploy/install-user-services.sh
# once, to move the bot from the system service too (then restarts need no sudo):
sudo systemctl disable --now scan-new-programs-rasp && bash deploy/install-user-services.sh
```

Logs: `journalctl --user -u scan-new-programs-web -f`. Tests: `pip install pytest && python -m pytest tests`.

## 1. Prerequisites

- Python 3.11+
- A Telegram bot registered in [@BotFather](https://t.me/BotFather)

## 2. Install

```bash
python -m venv .venv
.venv\Scripts\activate      # Windows
pip install -r requirements.txt
```

## 3. Configure `.env`

Copy `.env.example` to `.env` and fill in `TELEGRAM_BOT_TOKEN`. Everything else
(including `OWNER_TELEGRAM_ID`) has a working default - see
[CONFIGURATION.md](CONFIGURATION.md) for the full list.

## 4. Run

```bash
python bot.py
```

The bot polls Telegram for updates and schedules the Monday report internally
(via python-telegram-bot's JobQueue) - keep this one process running.

## 5. Deploying on a Raspberry Pi 5 (always-on)

1. **Raspberry Pi OS**: 64-bit, Python 3.11+ (`python3 --version`; if needed:
   `sudo apt update && sudo apt install python3-venv python3-pip`).

2. **Set the timezone** the OS itself uses (separate from the `TIMEZONE` env var,
   which is what the bot actually uses for date-range/schedule logic - keep the two
   in agreement): `sudo raspi-config` → Localisation Options → Timezone.

3. **Get the code onto the Pi**, then copy your gitignored secrets over separately
   (never committed, never in the repo):
   ```bash
   git clone <this-repo-url> /home/ciccunitt/Webapp_PNC/scan_new_programs_rasp
   ```
   ```powershell
   # from Windows PowerShell, run in this project folder
   scp .env ciccunitt@<pi-ip-address>:/home/ciccunitt/Webapp_PNC/scan_new_programs_rasp/
   ```
   To update later, `git pull` on the Pi - `.env` and `data/` are gitignored, so an
   update never resets your token or your ignored-topics list.

4. **Install dependencies on the Pi**:
   ```bash
   cd /home/ciccunitt/Webapp_PNC/scan_new_programs_rasp
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

5. **Test it manually first**:
   ```bash
   .venv/bin/python bot.py
   ```
   Confirm it starts without errors (logs a successful Telegram connection), then
   Ctrl+C.

6. **Install it as a systemd service** so it starts on boot and restarts if it
   crashes. Edit `User=`/`WorkingDirectory=`/`ExecStart=` in
   `deploy/scan-new-programs-rasp.service` if your username or path differs from
   `ciccunitt` / `/home/ciccunitt/Webapp_PNC/scan_new_programs_rasp`:
   ```bash
   sudo cp deploy/scan-new-programs-rasp.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now scan-new-programs-rasp
   sudo systemctl status scan-new-programs-rasp   # confirm it's running
   journalctl -u scan-new-programs-rasp -f        # follow logs
   ```

No separate timer/cron job is needed - the Monday report is scheduled inside the
bot process itself via `WEEKLY_REPORT_TIME`, as long as the service stays running.

## Notes

- `.env`, `data/settings.json`, `data/bookmarks.json`, and
  `data/history/audit.jsonl`/`data/history/reports/` are all gitignored - never
  commit them, and transfer `.env` to the Pi over a secure channel (`scp`, not
  email/chat).
- `data/history/REQUIREMENTS.md` is the one file under `data/history/` that *is*
  committed - it's the fixed requirements reference, not runtime output.
