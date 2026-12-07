#!/usr/bin/env python3
"""Historical compare helper for Twitch Index snapshots.

Computes daily_rate_of_change = (today - yesterday) / yesterday for each game
by normalized name. Used by scrape_and_build.py; also runnable standalone:

  python3 /workspace/twitch_index/scripts/compare_snapshots.py
  python3 /workspace/twitch_index/scripts/compare_snapshots.py 2026-09-15 2026-09-14
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
SNAPSHOTS = ROOT / "data" / "snapshots"

sys.path.insert(0, str(SCRIPT_DIR))
from publishers import normalize  # noqa: E402


def daily_rate_of_change(today_hours: Optional[float], yesterday_hours: Optional[float]) -> Optional[float]:
    """Return percent change: (today - yesterday) / yesterday * 100."""
    if today_hours is None or yesterday_hours is None:
        return None
    if yesterday_hours == 0:
        return None
    return ((float(today_hours) - float(yesterday_hours)) / float(yesterday_hours)) * 100.0


def metric_hours(game: dict) -> Optional[float]:
    """Prefer 1d Twitch hours, else 30d, else combined."""
    for k in ("twitch_hours_1d", "twitch_viewer_hours_30d", "combined_hours"):
        v = game.get(k)
        if v is not None:
            return float(v)
    return None


def load_snapshot(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def list_snapshot_dates() -> List[date]:
    out = []
    for p in sorted(SNAPSHOTS.glob("????-??-??.json")):
        try:
            out.append(date.fromisoformat(p.stem))
        except ValueError:
            continue
    return out


def previous_snapshot_path(before: date) -> Optional[Path]:
    prev = None
    for d in list_snapshot_dates():
        if d < before:
            prev = SNAPSHOTS / f"{d.isoformat()}.json"
    return prev


def index_games(payload: dict) -> Dict[str, dict]:
    return {normalize(g.get("game", "")): g for g in payload.get("games", []) if g.get("game")}


def compare(today_path: Path, yesterday_path: Path) -> List[dict]:
    today = load_snapshot(today_path)
    yday = load_snapshot(yesterday_path)
    y_idx = index_games(yday)
    rows = []
    for g in today.get("games", []):
        key = normalize(g.get("game", ""))
        t_h = metric_hours(g)
        y_g = y_idx.get(key)
        y_h = metric_hours(y_g) if y_g else None
        rows.append(
            {
                "game": g.get("game"),
                "today_hours": t_h,
                "yesterday_hours": y_h,
                "daily_rate_of_change_pct": daily_rate_of_change(t_h, y_h),
            }
        )
    return rows


def main() -> int:
    args = sys.argv[1:]
    if len(args) >= 2:
        today_path = SNAPSHOTS / f"{args[0]}.json"
        yday_path = SNAPSHOTS / f"{args[1]}.json"
    else:
        today = date.fromisoformat(args[0]) if args else datetime.now(timezone.utc).date()
        today_path = SNAPSHOTS / f"{today.isoformat()}.json"
        yday_path = previous_snapshot_path(today)
        if yday_path is None:
            print("No previous snapshot found; daily Δ unavailable until second run.")
            return 0

    if not today_path.exists():
        print(f"Missing today snapshot: {today_path}", file=sys.stderr)
        return 1
    if not yday_path or not Path(yday_path).exists():
        print(f"Missing yesterday snapshot: {yday_path}", file=sys.stderr)
        return 1

    rows = compare(today_path, Path(yday_path))
    print(f"Compare {today_path.name} vs {Path(yday_path).name}  ({len(rows)} games)")
    for r in rows[:20]:
        dlt = r["daily_rate_of_change_pct"]
        dlt_s = f"{dlt:+.2f}%" if dlt is not None else "—"
        print(f"  {r['game']:<36} {dlt_s:>10}  (today={r['today_hours']}, yday={r['yesterday_hours']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
