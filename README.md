# Twitch Index

A daily ranking of games on Twitch by **1-day hours watched** (from [SullyGnome](https://sullygnome.com)), with a YouTube index score, publisher tags, and day-over-day change.

The latest table is in [output/twitch_index.html](output/twitch_index.html). View it as a rendered page via [GitHub Pages](https://4lex-4shaw.github.io/twitch-index/) (the first build can take a minute or two) or [raw.githack](https://raw.githack.com/4lex-4shaw/twitch-index/main/output/twitch_index.html).

Tabular exports for the same run live in `output/latest.json`, `output/latest.csv`, and `output/latest.md`.

## What's in each update

Each game row includes:

- **Twitch hours (1 day)** — watch hours over the past ~24 hours from SullyGnome (top 100 games)
- **YouTube score** — a breadth signal from daily `yt-dlp` searches (not hours; see below)
- **Publisher** — curated tags (Riot, Valve, Epic, Rockstar, and so on). Non-game categories such as Just Chatting, IRL, and Slots are marked `N/A (category)`
- **Daily change** — SullyGnome `percent_change` when present, otherwise `(today − yesterday) / yesterday` from the previous snapshot

Games are ranked by Twitch 1-day hours when that file is available. A combined figure (`twitch_hours_1d + youtube_score`) is also stored when both exist. If SullyGnome data is missing, the build can fall back to TwitchMetrics 30-day hours.

## History is append-only

The point of this project is a comparable time series, not a latest-only snapshot.

- Daily index snapshots: `data/snapshots/YYYY-MM-DD.json`
- Daily YouTube per-video ledgers: `data/youtube_videos/YYYY-MM-DD.json`
- Raw SullyGnome pulls: `raw/sully_archive/` (timestamped; never overwritten)
- Git history on `main` records every published update

Past snapshots and commits are never rewritten or force-pushed. Re-running the scrape on the same UTC date overwrites *that day's* snapshot and `output/latest.*` in the working tree; the next successful publish is a new commit.

## Data layout

```
twitch_index/
  README.md
  index.html                 # redirects to the latest HTML table
  data/
    publishers.json          # exported curated publisher map
    snapshots/               # daily YYYY-MM-DD.json
    youtube_videos/          # daily per-video ledger YYYY-MM-DD.json
  raw/
    sullygnome_1d.json       # latest SullyGnome 1-day pull
    sully_archive/           # append-only timestamped copies of every pull
    youtube_games.json       # YouTube scores from the latest collect
    twitchmetrics_30d.json   # seed / fallback of 30-day hours
  scripts/
    scrape_and_build.py      # daily entry point
    fetch_sully.py
    youtube_collect.py
    publishers.py
    render_html.py
    publish_to_github.sh     # called after a successful build
  output/
    twitch_index.html / index.html
    latest.json / latest.csv / latest.md
  analysis/                  # research notes and supporting tables
```

## How to run

From the repository root, with Python 3:

```bash
# Refresh YouTube scores (top 50 games), fetch SullyGnome, and rebuild
python3 scripts/scrape_and_build.py --with-youtube

# Rebuild only (merges raw/youtube_games.json if present)
python3 scripts/scrape_and_build.py
```

The first step of each run is `scripts/ensure_env.sh`, which creates a local `.venv` if needed and installs `yt-dlp`, `cloudscraper`, `requests`, `beautifulsoup4`, and `pandas`. You can also collect YouTube scores on their own:

```bash
.venv/bin/python scripts/youtube_collect.py
python3 scripts/scrape_and_build.py
```

Useful flags:

- `--no-fetch-sully` — skip the SullyGnome fetch and use the existing file
- `--allow-stale-twitch` — build anyway if the Twitch data looks stale (flagged `STALE`)
- `--force-youtube` — re-collect YouTube even if today's ledger already exists (`--with-youtube` otherwise reuses it)
- `--no-publish` — skip the GitHub commit/push step

**Exit codes:** `0` success, `1` build/collect failure, `2` stale Twitch data (refused to build). Freshness is judged from `raw/sullygnome_1d.meta.json` (`fetched_at`), not file mtime. A failed GitHub push prints `PUSH FAILED` but does not change these exit codes.

Compare two snapshot dates:

```bash
python3 scripts/compare_snapshots.py
python3 scripts/compare_snapshots.py YYYY-MM-DD YYYY-MM-DD
```

## YouTube score formula

Collected daily via `yt-dlp` (`ytsearch12`) for the **top 50** games (capped for runtime; prefers games with `twitch_hours_1d`; skips non-game categories).

For each game:

1. Persist per-video view counts in `data/youtube_videos/YYYY-MM-DD.json`
2. **New video** — `video_id` not seen for that game yesterday → contribute absolute views
3. **Returning video** — seen yesterday → contribute `max(0, views_today − views_yesterday)`
4. `view_units = sum(new absolute views) + sum(returning deltas)`
5. `youtube_score = new_video_count × view_units`
   - If `new_video_count == 0` but returning deltas exist: `youtube_score = view_units`

Day 1 has no previous ledger, so every video counts as new. That first-day reading can be inflated relative to later days.

## Schedule

A daily routine runs `python3 scripts/scrape_and_build.py --with-youtube` and, after a successful build, commits and pushes to this repository. Do not cron the scrape on a machine that is not meant to be the publisher.
