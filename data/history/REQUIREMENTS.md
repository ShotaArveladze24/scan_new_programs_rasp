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

## Addendum: 2026-08-23 - language filter, bookmarks, categories

Follow-up request, same conversation/day:

> I should exclude programs documented in languages different than English,
> Spanish or Italian. I can add a filter to add or remove a language. In
> addition, I should have the possibility to add a repository to a bookmark,
> and check it later. In addition, I should have the possibility to see the
> category of the app, and also decide to exclude or re-include some
> categories from further updates. In addition, I need a command where all
> excluded categories are listed. [...] I also need a command to get the list
> of all bookmarked apps, regardless if they are still trending or not.

Clarified with the user before building:

- **"Language" = programming language**, not the natural/documentation
  language the wording first suggested (English/Spanish/Italian aren't
  programming languages). GitHub's Search API has a `language:` qualifier for
  a repo's dominant coding language, applied server-side via an OR'd clause in
  the same single query each report already made - no extra API calls. A true
  documentation-language filter isn't available from the API (it would need a
  README fetch + language detection per repo, ~100x the request volume) and
  was explicitly not what the user wanted once the distinction was raised.
- **"Category" is the existing "topics" feature already built for the
  original spec** (grouping + `/ignore_topic`/`/unignore_topic`/
  `/ignored_topics`), renamed to "category" throughout the user-facing
  commands to match the user's wording (`/categories`, `/exclude_category`,
  `/include_category`, `/excluded_categories`), plus each repo entry now shows
  its category tags and language inline (previously only visible via the
  grouped sections).
- **Bookmarking uses an inline 🔖 button** under each repo in the "Overall
  top" section (not a manual `/bookmark owner/repo` command) - matches the
  pieapple-diet-bot's existing inline-button UI pattern. A bookmark snapshots
  the repo's details at save time so `/bookmarks` can list it later even if it
  drops out of trending entirely.

## Addendum: 2026-08-23 (later) - non-Latin description filter + a production bug fix

Two reports from the user after deploying the previous addendum's build to the
Pi:

> 1) The system should sistematically exclude those apps having description
> that contain Chinese words or non-latin alphabet;
> 2) I need a fix to this error: [...] telegram.error.BadRequest: Message is
> too long

**Fix 1 - non-Latin descriptions**: unlike the language filter, this is a
fixed, always-on rule (not a toggleable list) - `has_non_latin_text()` in
`trending_service.py` flags any description containing a Unicode "letter"
character outside the Latin script ranges (covers Chinese, Cyrillic, Arabic,
Greek, Hebrew, Thai, etc.; accented EN/ES/IT letters and emoji are not
flagged). Applied once in `fetch_repos_for_period()` so every command
(reports, `/categories`, bookmarking) is consistently filtered. Checks only
the `description` field already returned by the existing single search
request - not the README - to avoid the extra-request-per-repo cost already
ruled out for language filtering.

**Fix 2 - real bug**: `/categories` built one unbounded HTML message (the
production traceback showed a period with 406 distinct categories) instead of
respecting Telegram's 4096-character limit like the report-sending path
already did. Added `pack_lines()` (a header-repeating line-based counterpart
to the existing `pack_sections()`) and applied it to `/categories`,
`/excluded_categories`, and `/languages` - the three other unguarded
list-based replies with the same latent bug. Verified live against a real
`last_year` fetch (406 categories, correctly split into 2 messages).
