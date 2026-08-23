# Original requirements

Captured from the conversation that created this project (2026-08-23), as a fixed
reference point independent of how the implementation evolves later.

## Request

> I want to create a Telegram bot that scans a list of most trending Github programs,
> grouped by topics and that I can install in my Raspberry PI5 computer. Through this
> new application, I can check the most trending ones in general and by topic, and
> decide to ignore specific topics. In addition, I need commands to check /today,
> /this_week, /last_week, /last_month, /last_year.
>
> Configuration files to be saved to a separate file that won't be overwritten every
> time a new release will be available, and I also want an automatic report to be
> created every Monday morning, that can be also requested on demand or requested
> again if needed: /week_report
>
> So, a copy of all these requirements, as well as the audit, will be saved locally
> in a /data/history subfolder.

## Target deployment

- Raspberry Pi 5, always-on, systemd service (matching the `pieapple-diet-bot`
  project's deployment style).
- Telegram chat id: `1173517594` (the only account the bot responds to).

## Derived requirements

1. Trending reports grouped by topic, plus an overall (ungrouped) top list.
2. Period commands: `/today`, `/this_week`, `/last_week`, `/last_month`, `/last_year`.
3. Ability to ignore specific topics (persisted), so ignored topics' sections stop
   appearing in future reports.
4. `/week_report` - same content as the automatic Monday-morning report, re-runnable
   on demand at any time, repeatably.
5. Config (secrets, mutable settings like the ignore list) stored outside of what a
   future code update/release would touch or reset.
6. A local audit trail of every report generated (scheduled or on demand), plus this
   requirements document, kept under `data/history/`.

## Key design decision (confirmed with the user)

GitHub has no public API for its real trending algorithm (stars *gained* in a
period), and the actual trending page only supports live daily/weekly/monthly
snapshots - it can't answer `/last_year` or a historical `/last_week`. The user chose
to define "trending" via the **GitHub Search API**: repositories *created* within the
requested date range, ranked by star count descending. This works uniformly across
all five periods using GitHub's official, stable API, at the cost of not surfacing
older repos that are newly regaining popularity.
