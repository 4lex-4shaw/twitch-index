#!/usr/bin/env python3
"""Daily YouTube scoring collector for Twitch Index.

Formula (per game):
  - Search ytsearch12 for related videos via yt-dlp
  - New video  = video_id not in previous daily snapshot for that game
  - Returning  = video_id seen yesterday → contribute max(0, views_today - views_yesterday)
  - view_units = sum(absolute views for new) + sum(deltas for returning)
  - youtube_score = new_video_count * view_units
    If new_video_count == 0 but returning deltas exist: youtube_score = view_units

Cap: top 50 games from output/latest.json (prefer twitch_hours_1d, else combined/30d).
Runtime: concurrency of 4 yt-dlp subprocesses max.
"""
from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from publishers import normalize, CATEGORIES, lookup_publisher  # noqa: E402

YT_DLP = ROOT / ".venv" / "bin" / "yt-dlp"
LATEST = ROOT / "output" / "latest.json"
LEDGER_DIR = ROOT / "data" / "youtube_videos"
RAW_OUT = ROOT / "raw" / "youtube_games.json"

TOP_N = 50  # Cap for runtime — document in README
MAX_WORKERS = 4
SEARCH_N = 12


def ensure_dirs() -> None:
    LEDGER_DIR.mkdir(parents=True, exist_ok=True)
    (ROOT / "raw").mkdir(parents=True, exist_ok=True)


def select_games(payload: dict, cap: int = TOP_N) -> List[str]:
    """Prefer games with twitch_hours_1d, else top by combined/30d. Cap at TOP_N."""
    games = payload.get("games") or []
    with_1d = [g for g in games if g.get("twitch_hours_1d") is not None and (g.get("game") or "").strip()]
    if with_1d:
        with_1d.sort(key=lambda g: float(g.get("twitch_hours_1d") or 0), reverse=True)
        selected = with_1d
    else:
        selected = [
            g for g in games
            if (g.get("game") or "").strip()
        ]
        selected.sort(
            key=lambda g: float(
                g.get("combined_hours")
                or g.get("twitch_viewer_hours_30d")
                or 0
            ),
            reverse=True,
        )
    # Deduplicate by normalized name, keep display order
    out: List[str] = []
    seen = set()
    for g in selected:
        name = (g.get("game") or "").strip()
        if not name:
            continue
        key = normalize(name)
        if key in seen:
            continue
        # Skip non-game Twitch categories — bare searches inflate with unrelated viral videos
        pub = g.get("publisher") or lookup_publisher(name)
        if key in CATEGORIES or str(pub).startswith("N/A"):
            continue
        seen.add(key)
        out.append(name)
        if len(out) >= cap:
            break
    return out


def search_query(game_name: str) -> str:
    """ytsearch12 query: quote multi-word titles and bias toward game content."""
    name = game_name.strip()
    core = f'"{name}"' if " " in name else name
    return f"{core} game"


def run_yt_search(game_name: str) -> List[dict]:
    """Run yt-dlp ytsearch12 and return list of {id, title, views}."""
    q = search_query(game_name)
    search = f"ytsearch{SEARCH_N}:{q}"
    cmd = [
        str(YT_DLP),
        search,
        "--flat-playlist",
        "--print",
        "%(id)s\t%(title)s\t%(view_count)s",
        "--no-warnings",
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        print(f"  [timeout] {game_name}", flush=True)
        return []
    except Exception as e:
        print(f"  [error] {game_name}: {e}", flush=True)
        return []

    videos: List[dict] = []
    for line in (proc.stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        vid, title, views_s = parts[0].strip(), parts[1].strip(), parts[2].strip()
        if not vid or views_s in ("", "NA", "None", "null"):
            continue
        try:
            views = int(float(views_s.replace(",", "")))
        except ValueError:
            continue
        videos.append({"id": vid, "title": title, "views": views})
    return videos


def load_previous_ledger(today: date) -> Optional[dict]:
    """Most recent ledger strictly before today."""
    if not LEDGER_DIR.exists():
        return None
    prev_path = None
    for p in sorted(LEDGER_DIR.glob("????-??-??.json")):
        try:
            d = date.fromisoformat(p.stem)
        except ValueError:
            continue
        if d < today:
            prev_path = p
    if prev_path is None:
        return None
    try:
        return json.loads(prev_path.read_text(encoding="utf-8"))
    except Exception:
        return None


def score_game(
    game_name: str,
    videos: List[dict],
    prev_videos: Optional[Dict[str, int]],
) -> dict:
    """Compute new/returning counts, view_units, youtube_score."""
    prev = prev_videos or {}
    new_count = 0
    returning_count = 0
    view_units = 0
    for v in videos:
        vid = v["id"]
        views = int(v["views"])
        if vid in prev:
            returning_count += 1
            delta = max(0, views - int(prev[vid]))
            view_units += delta
        else:
            new_count += 1
            view_units += views

    if new_count > 0:
        youtube_score = new_count * view_units
    elif returning_count > 0 and view_units > 0:
        youtube_score = view_units
    else:
        youtube_score = new_count * view_units  # 0

    return {
        "game": game_name,
        "videos": videos,
        "new_video_count": new_count,
        "returning_count": returning_count,
        "view_units": view_units,
        "youtube_score": youtube_score,
    }


def collect(today: Optional[date] = None, cap: int = TOP_N, workers: int = MAX_WORKERS) -> dict:
    ensure_dirs()
    today = today or datetime.now(timezone.utc).date()
    today_str = today.isoformat()

    if not LATEST.exists():
        raise FileNotFoundError(f"missing {LATEST}")
    if not YT_DLP.exists():
        raise FileNotFoundError(f"missing yt-dlp at {YT_DLP}")

    payload = json.loads(LATEST.read_text(encoding="utf-8"))
    games = select_games(payload, cap=cap)
    print(f"[youtube_collect] date={today_str} games={len(games)} (cap={cap}) workers={workers}")

    prev = load_previous_ledger(today)
    prev_games = (prev or {}).get("games") or {}

    # Concurrent searches
    results: Dict[str, List[dict]] = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(run_yt_search, name): name for name in games}
        done = 0
        for fut in as_completed(futs):
            name = futs[fut]
            done += 1
            try:
                videos = fut.result()
            except Exception as e:
                print(f"  [{done}/{len(games)}] FAIL {name}: {e}", flush=True)
                videos = []
            results[name] = videos
            print(f"  [{done}/{len(games)}] {name}: {len(videos)} videos", flush=True)

    ledger_games: Dict[str, dict] = {}
    raw_list: List[dict] = []

    for name in games:
        key = normalize(name)
        videos = results.get(name) or []
        prev_entry = prev_games.get(key) or {}
        prev_vids = {}
        for v in prev_entry.get("videos") or []:
            if v.get("id") is not None and v.get("views") is not None:
                try:
                    prev_vids[str(v["id"])] = int(v["views"])
                except (TypeError, ValueError):
                    pass
        scored = score_game(name, videos, prev_vids)
        ledger_games[key] = scored
        raw_list.append(
            {
                "game": name,
                "youtube_score": scored["youtube_score"],
                "youtube_new_videos": scored["new_video_count"],
                "youtube_view_units": scored["view_units"],
                "youtube_returning_videos": scored["returning_count"],
                # Alias for older merge code that looks for hours
                "hours": scored["youtube_score"],
            }
        )

    ledger = {
        "date": today_str,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "cap": cap,
        "games": ledger_games,
    }

    ledger_path = LEDGER_DIR / f"{today_str}.json"
    ledger_path.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    RAW_OUT.write_text(json.dumps(raw_list, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"[youtube_collect] wrote {ledger_path}")
    print(f"[youtube_collect] wrote {RAW_OUT} ({len(raw_list)} games)")
    # Top by score
    top = sorted(raw_list, key=lambda x: x["youtube_score"], reverse=True)[:10]
    print("[youtube_collect] top by youtube_score:")
    for i, r in enumerate(top, 1):
        print(
            f"  #{i:2d} {r['game']:<32} score={r['youtube_score']:,}  "
            f"new={r['youtube_new_videos']} ret={r['youtube_returning_videos']} units={r['youtube_view_units']:,}"
        )
    return ledger


def main() -> int:
    try:
        collect()
    except Exception as e:
        print(f"[youtube_collect] FATAL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
