#!/usr/bin/env python3
"""Twitch Index: scrape/build daily ranked games by hours watched.

Runnable as:
  python3 scripts/scrape_and_build.py
  python3 scripts/scrape_and_build.py --with-youtube

Each run: scripts/ensure_env.sh (recreate .venv if missing) → scripts/fetch_sully.py
(always fetch fresh SullyGnome 1d) → freshness check (exit 2 if Twitch data is stale,
unless --allow-stale-twitch, which builds with a STALE flag) → build →
scripts/publish_to_github.sh (non-fatal commit + push of the update).
Flags: --no-fetch-sully, --allow-stale-twitch, --force-youtube (re-collect YouTube even
if today's ledger exists; otherwise --with-youtube reuses today's collection),
--no-publish (skip the GitHub push).

Idempotent: re-running the same day overwrites that day's snapshot and latest outputs.
Daily Δ% uses previous snapshot in data/snapshots/ (or SullyGnome percent_change when present).
"""

from __future__ import annotations

import csv
import json
import re
import sys
from datetime import datetime, timezone, date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Allow importing publishers from same directory
SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from publishers import lookup_publisher, normalize, save_publishers_json  # noqa: E402

RAW = ROOT / "raw"
SNAPSHOTS = ROOT / "data" / "snapshots"
OUTPUT = ROOT / "output"
TM_SEED = RAW / "twitchmetrics_30d.json"
SULLY_1D = RAW / "sullygnome_1d.json"
SULLY_META = RAW / "sullygnome_1d.meta.json"
SULLY_MAX_AGE_H = 26.0
VENV_PY = ROOT / ".venv" / "bin" / "python"
YT_GAMES = RAW / "youtube_games.json"
TM_URL = "https://www.twitchmetrics.net/games/viewership"

USER_AGENT = (
    "Mozilla/5.0 (compatible; TwitchIndexBot/1.0; +https://github.com/local/twitch_index)"
)


def ensure_dirs() -> None:
    for d in (RAW, SNAPSHOTS, OUTPUT, ROOT / "data"):
        d.mkdir(parents=True, exist_ok=True)


def parse_hours(text: str) -> Optional[float]:
    """Parse hour strings like '207,949,509' or '1.2M' or '3.4K'."""
    if text is None:
        return None
    s = str(text).strip().replace(",", "").replace(" ", "")
    if not s or s.lower() in ("n/a", "null", "-", "—"):
        return None
    m = re.match(r"^([+-]?\d*\.?\d+)\s*([kKmMbB])?$", s)
    if m:
        val = float(m.group(1))
        suf = (m.group(2) or "").lower()
        if suf == "k":
            val *= 1_000
        elif suf == "m":
            val *= 1_000_000
        elif suf == "b":
            val *= 1_000_000_000
        return val
    try:
        return float(s)
    except ValueError:
        return None


def scrape_twitchmetrics_30d(timeout: int = 45) -> Tuple[List[dict], Optional[str]]:
    """Scrape TwitchMetrics viewership page for 30d hours.

    HTML pattern: each ranking row is li.list-group-item containing
    a[href=/g/{id}-slug] + h5 (title) + samp (hours with commas).
    Returns (rows, error_message_or_None).
    """
    try:
        import requests
        from bs4 import BeautifulSoup
    except ImportError as e:
        return [], f"missing dependency: {e}"

    try:
        resp = requests.get(
            TM_URL,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html"},
            timeout=timeout,
        )
        resp.raise_for_status()
    except Exception as e:
        return [], f"network/fetch error: {e}"

    try:
        soup = BeautifulSoup(resp.text, "html.parser")
        rows: List[dict] = []
        seen = set()

        for li in soup.select("li.list-group-item"):
            a = li.select_one('a[href*="/g/"]')
            h5 = li.find("h5")
            samp = li.find("samp")
            if not (a and h5 and samp):
                continue
            href = a.get("href") or ""
            m = re.search(r"/g/(\d+)", href)
            if not m:
                continue
            gid = m.group(1)
            if gid in seen:
                continue
            name = h5.get_text(" ", strip=True)
            hours = parse_hours(samp.get_text(strip=True))
            if not name or hours is None:
                continue
            seen.add(gid)
            rows.append(
                {
                    "rank": len(rows) + 1,
                    "twitch_game_id": gid,
                    "game": name,
                    "twitch_viewer_hours_30d": int(hours) if hours == int(hours) else hours,
                }
            )

        # Fallback: pair consecutive h5+samp under shared ancestors
        if not rows:
            for h5 in soup.find_all("h5"):
                name = h5.get_text(" ", strip=True)
                samp = h5.find_next("samp")
                if not name or not samp:
                    continue
                hours = parse_hours(samp.get_text(strip=True))
                if hours is None:
                    continue
                gid = ""
                parent = h5.find_parent("li") or h5.find_parent("div")
                link = None
                if parent:
                    link = parent.select_one('a[href*="/g/"]')
                if link:
                    mm = re.search(r"/g/(\d+)", link.get("href", ""))
                    if mm:
                        gid = mm.group(1)
                if gid and gid in seen:
                    continue
                if gid:
                    seen.add(gid)
                rows.append(
                    {
                        "rank": len(rows) + 1,
                        "twitch_game_id": gid or str(len(rows) + 1),
                        "game": name,
                        "twitch_viewer_hours_30d": int(hours) if hours == int(hours) else hours,
                    }
                )

        if not rows:
            return [], "parsed 0 games from TwitchMetrics HTML (layout may have changed)"
        return rows, None
    except Exception as e:
        return [], f"parse error: {e}"


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def load_tm30d() -> Tuple[List[dict], str]:
    """Prefer live scrape; fall back to seed JSON."""
    rows, err = scrape_twitchmetrics_30d()
    if rows:
        # Persist fresh scrape as seed cache
        try:
            TM_SEED.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
        except OSError:
            pass
        return rows, "twitchmetrics_live"
    if TM_SEED.exists():
        return load_json(TM_SEED), f"twitchmetrics_seed ({err})"
    return [], f"no twitchmetrics data ({err})"


def load_sully_1d() -> Optional[List[dict]]:
    if not SULLY_1D.exists():
        return None
    try:
        data = load_json(SULLY_1D)
        if isinstance(data, dict) and "games" in data:
            data = data["games"]
        return data if isinstance(data, list) else None
    except Exception:
        return None


def load_youtube() -> Tuple[Dict[str, dict], Optional[str]]:
    """Return map normalized_name → youtube metrics dict, plus optional note.

    Accepts youtube_score / youtube_new_videos / youtube_view_units (preferred),
    or legacy youtube_hours / hours fields.
    """
    if not YT_GAMES.exists():
        return {}, "YouTube score unavailable — raw/youtube_games.json not present"
    try:
        data = load_json(YT_GAMES)
        if isinstance(data, dict) and "games" in data:
            data = data["games"]
        mapping: Dict[str, dict] = {}
        if isinstance(data, list):
            for item in data:
                name = item.get("game") or item.get("name") or item.get("title")
                if not name:
                    continue
                score = item.get("youtube_score")
                if score is None:
                    score = item.get("youtube_hours") or item.get("hours") or item.get("viewer_hours")
                s = parse_hours(score) if score is not None else None
                if s is None:
                    continue
                new_v = item.get("youtube_new_videos")
                units = item.get("youtube_view_units")
                ret_v = item.get("youtube_returning_videos")
                try:
                    new_v = int(new_v) if new_v is not None else None
                except (TypeError, ValueError):
                    new_v = None
                try:
                    units = float(units) if units is not None else None
                except (TypeError, ValueError):
                    units = None
                try:
                    ret_v = int(ret_v) if ret_v is not None else None
                except (TypeError, ValueError):
                    ret_v = None
                mapping[normalize(name)] = {
                    "youtube_score": s,
                    "youtube_hours": s,  # ranking-compat alias
                    "youtube_new_videos": new_v,
                    "youtube_view_units": units,
                    "youtube_returning_videos": ret_v,
                }
        elif isinstance(data, dict):
            for name, hours in data.items():
                h = parse_hours(hours)
                if h is not None:
                    mapping[normalize(str(name))] = {
                        "youtube_score": h,
                        "youtube_hours": h,
                        "youtube_new_videos": None,
                        "youtube_view_units": None,
                        "youtube_returning_videos": None,
                    }
        if not mapping:
            return {}, (
                "YouTube score unavailable — run scripts/youtube_collect.py "
                "(or scrape_and_build.py --with-youtube)"
            )
        return mapping, None
    except Exception as e:
        return {}, f"YouTube parse error: {e}"


def list_snapshots() -> List[Path]:
    if not SNAPSHOTS.exists():
        return []
    return sorted(SNAPSHOTS.glob("????-??-??.json"))


def load_previous_snapshot(today: date) -> Optional[dict]:
    """Load the most recent snapshot strictly before today."""
    prev = None
    for p in list_snapshots():
        try:
            d = date.fromisoformat(p.stem)
        except ValueError:
            continue
        if d < today:
            prev = p
    if prev is None:
        return None
    try:
        return load_json(prev)
    except Exception:
        return None


def check_sully_freshness(today: date) -> List[str]:
    """Return a list of problems if raw/sullygnome_1d.json looks stale.

    Uses meta.fetched_at written by fetch_sully.py (never file mtime, which is
    reset when the workspace is restored) and also compares hours with the
    previous snapshot: identical hours mean the same SullyGnome pull was reused.
    """
    problems: List[str] = []
    sully = load_sully_1d()
    if not sully:
        return ["raw/sullygnome_1d.json missing or unreadable"]
    try:
        meta = load_json(SULLY_META)
        fetched = datetime.fromisoformat(meta["fetched_at"])
        age_h = (datetime.now(timezone.utc) - fetched).total_seconds() / 3600
        if age_h > SULLY_MAX_AGE_H:
            problems.append(f"SullyGnome data fetched {age_h:.1f}h ago (> {SULLY_MAX_AGE_H:.0f}h)")
    except Exception as e:  # noqa: BLE001
        problems.append(f"no valid fetch timestamp in {SULLY_META.name} ({e})")
    prev = load_previous_snapshot(today)
    if prev and prev.get("games"):
        prev_h = {normalize(g.get("game", "")): g.get("twitch_hours_1d") for g in prev["games"]}
        top = sully[:30]
        same = 0
        for item in top:
            name = item.get("game") or item.get("name") or item.get("title") or ""
            h, _ = extract_sully_hours(item)
            ph = prev_h.get(normalize(name))
            if h is not None and ph is not None and round(h) == round(ph):
                same += 1
        if top and same >= 0.9 * len(top):
            problems.append(
                f"Twitch 1d hours identical to snapshot {prev.get('snapshot_date')} "
                f"({same}/{len(top)} top games) - SullyGnome data was not refreshed"
            )
    return problems


def index_by_name(games: List[dict], hours_key: str = "combined_hours") -> Dict[str, dict]:
    out = {}
    for g in games:
        out[normalize(g.get("game", ""))] = g
    return out


def daily_rate_of_change(
    today_hours: Optional[float],
    yesterday_hours: Optional[float],
) -> Optional[float]:
    """(today - yesterday) / yesterday * 100, as percent. None if not computable."""
    if today_hours is None or yesterday_hours is None:
        return None
    if yesterday_hours == 0:
        return None
    return ((today_hours - yesterday_hours) / yesterday_hours) * 100.0


def extract_sully_hours(item: dict) -> Tuple[Optional[float], Optional[float]]:
    """Return (hours_1d, percent_change) from a SullyGnome-style row."""
    hours = None
    for k in (
        "watch_time_hours",
        "twitch_hours_1d",
        "hours_watched",
        "hours",
        "viewer_hours",
        "viewminutes",  # SullyGnome raw minutes if ever present
    ):
        if k in item and item[k] is not None:
            hours = parse_hours(item[k])
            if hours is not None:
                # viewminutes is minutes; convert to hours
                if k == "viewminutes":
                    hours = hours / 60.0
                break
    pct = None
    for k in ("percent_change", "daily_change_pct", "change_pct", "pct_change"):
        if k in item and item[k] is not None:
            try:
                pct = float(str(item[k]).replace("%", "").replace(",", "").strip())
                break
            except ValueError:
                pass
    return hours, pct


def build_index(today: Optional[date] = None, stale_problems: Optional[List[str]] = None) -> dict:
    ensure_dirs()
    today = today or datetime.now(timezone.utc).date()
    today_str = today.isoformat()
    generated_at = datetime.now(timezone.utc).isoformat()

    save_publishers_json(ROOT / "data" / "publishers.json")

    tm_rows, tm_source = load_tm30d()
    sully = load_sully_1d()
    yt_map, yt_note = load_youtube()
    prev_snap = load_previous_snapshot(today)
    prev_by_name: Dict[str, dict] = {}
    if prev_snap and "games" in prev_snap:
        prev_by_name = index_by_name(prev_snap["games"])

    # Build master list keyed by normalized name
    by_name: Dict[str, dict] = {}

    # Seed from TwitchMetrics 30d
    for row in tm_rows:
        name = row.get("game", "")
        key = normalize(name)
        if not key:
            continue
        by_name[key] = {
            "game": name,
            "twitch_game_id": str(row.get("twitch_game_id", "")),
            "twitch_viewer_hours_30d": parse_hours(row.get("twitch_viewer_hours_30d")),
            "twitch_hours_1d": None,
            "youtube_hours": None,
            "youtube_score": None,
            "youtube_new_videos": None,
            "youtube_view_units": None,
            "youtube_returning_videos": None,
            "daily_change_pct": None,
            "publisher": lookup_publisher(name),
        }

    # Overlay SullyGnome 1d (primary ranking when present)
    sully_used = False
    if sully:
        sully_used = True
        for item in sully:
            name = item.get("game") or item.get("name") or item.get("title") or ""
            key = normalize(name)
            if not key:
                continue
            hours_1d, pct = extract_sully_hours(item)
            if key not in by_name:
                by_name[key] = {
                    "game": name,
                    "twitch_game_id": str(item.get("twitch_game_id") or item.get("id") or ""),
                    "twitch_viewer_hours_30d": None,
                    "twitch_hours_1d": hours_1d,
                    "youtube_hours": None,
                    "youtube_score": None,
                    "youtube_new_videos": None,
                    "youtube_view_units": None,
                    "youtube_returning_videos": None,
                    "daily_change_pct": pct,
                    "publisher": lookup_publisher(name),
                }
            else:
                by_name[key]["twitch_hours_1d"] = hours_1d
                if pct is not None:
                    by_name[key]["daily_change_pct"] = pct
                # Prefer Sully display name if richer? keep existing

    def apply_yt_fields(entry: dict, yt: dict) -> None:
        entry["youtube_score"] = yt.get("youtube_score")
        entry["youtube_hours"] = yt.get("youtube_hours")  # = score for combined ranking
        entry["youtube_new_videos"] = yt.get("youtube_new_videos")
        entry["youtube_view_units"] = yt.get("youtube_view_units")
        entry["youtube_returning_videos"] = yt.get("youtube_returning_videos")

    # Merge YouTube (score is an index, not hours — still used in combined ranking)
    for key, entry in by_name.items():
        entry.setdefault("youtube_score", None)
        entry.setdefault("youtube_new_videos", None)
        entry.setdefault("youtube_view_units", None)
        entry.setdefault("youtube_returning_videos", None)
        if key in yt_map:
            apply_yt_fields(entry, yt_map[key])

    # Add YT-only titles
    for yk, yt in yt_map.items():
        if yk not in by_name:
            entry = {
                "game": yk.title(),
                "twitch_game_id": "",
                "twitch_viewer_hours_30d": None,
                "twitch_hours_1d": None,
                "youtube_hours": None,
                "youtube_score": None,
                "youtube_new_videos": None,
                "youtube_view_units": None,
                "youtube_returning_videos": None,
                "daily_change_pct": None,
                "publisher": lookup_publisher(yk),
            }
            apply_yt_fields(entry, yt)
            by_name[yk] = entry

    # Compute combined hours + daily Δ from previous snapshot when needed
    games_out: List[dict] = []
    for key, entry in by_name.items():
        t1 = entry.get("twitch_hours_1d")
        yt = entry.get("youtube_hours")
        t30 = entry.get("twitch_viewer_hours_30d")

        # YouTube score is a breadth index (new_videos × view_units), not hours.
        # Keep primary ranking on Twitch watch hours; surface YouTube as its own column.
        if t1 is not None:
            combined = t1
            hours_label = "1d"
        elif t30 is not None:
            combined = t30
            hours_label = "30d"
        else:
            combined = 0
            hours_label = "none"

        entry["combined_hours"] = combined
        entry["hours_basis"] = hours_label

        # Daily change: prefer Sully pct; else compare primary twitch metric to previous snap
        if entry.get("daily_change_pct") is None and prev_by_name:
            prev = prev_by_name.get(key)
            if prev:
                # Compare like-for-like: prefer 1d hours, else 30d, else combined
                today_metric = t1 if t1 is not None else (t30 if t30 is not None else combined)
                prev_metric = prev.get("twitch_hours_1d")
                if prev_metric is None:
                    prev_metric = prev.get("twitch_viewer_hours_30d")
                if prev_metric is None:
                    prev_metric = prev.get("combined_hours")
                entry["daily_change_pct"] = daily_rate_of_change(today_metric, prev_metric)

        entry["youtube_note"] = None if yt is not None else yt_note
        games_out.append(entry)

    # Sort: prefer 1d/combined basis; push 30d-only rows below true 1d ranks
    def sort_key(g: dict):
        basis = g.get("hours_basis") or "none"
        primary = 1 if basis in ("1d", "1d+yt", "yt") else 0
        return (primary, g.get("combined_hours") or 0)

    games_out.sort(key=sort_key, reverse=True)
    for i, g in enumerate(games_out, start=1):
        g["rank"] = i

    payload = {
        "generated_at": generated_at,
        "snapshot_date": today_str,
        "sources": {
            "twitchmetrics_30d": tm_source,
            "sullygnome_1d": (
                ("STALE: " + "; ".join(stale_problems)) if (sully_used and stale_problems)
                else ("present" if sully_used else "absent")
            ),
            "youtube": "present" if yt_map else f"absent ({yt_note})",
            "previous_snapshot": (
                prev_snap.get("snapshot_date") if prev_snap else None
            ),
        },
        "meta": {
            "game_count": len(games_out),
            "ranking_key": (
                "twitch_hours_1d" if sully_used else "twitch_viewer_hours_30d"
            ),
            "youtube_note": yt_note
            or (
                "YouTube score = new_video_count × view_units "
                "(absolute views for new videos; day-over-day view deltas for returning). "
                "YouTube score = (new related videos) × (view units); returning videos use day-over-day view deltas. Not added into Twitch rank."
                if yt_map
                else None
            ),
            "youtube_formula": (
                "new_video_count * view_units (or view_units alone if new_video_count==0 but returning deltas exist)"
                if yt_map
                else None
            ),
        },
        "games": games_out,
    }
    return payload


def write_outputs(payload: dict) -> Dict[str, Path]:
    ensure_dirs()
    snap_path = SNAPSHOTS / f"{payload['snapshot_date']}.json"
    json_path = OUTPUT / "latest.json"
    csv_path = OUTPUT / "latest.csv"
    md_path = OUTPUT / "latest.md"

    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    snap_path.write_text(text, encoding="utf-8")
    json_path.write_text(text, encoding="utf-8")

    fieldnames = [
        "rank",
        "game",
        "publisher",
        "twitch_game_id",
        "twitch_hours_1d",
        "twitch_viewer_hours_30d",
        "youtube_score",
        "youtube_new_videos",
        "youtube_view_units",
        "youtube_hours",
        "daily_change_pct",
        "combined_hours",
        "hours_basis",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for g in payload["games"]:
            row = {k: g.get(k) for k in fieldnames}
            if row.get("daily_change_pct") is not None:
                row["daily_change_pct"] = round(row["daily_change_pct"], 4)
            w.writerow(row)

    # Markdown table
    has_1d = any(g.get("twitch_hours_1d") is not None for g in payload["games"])
    twitch_col = "Twitch hours (1d)" if has_1d else "Twitch hours (30d)"
    lines = [
        f"# Twitch Index — {payload['snapshot_date']}",
        "",
        f"Generated: `{payload['generated_at']}`  ",
        f"Ranking: `{payload['meta']['ranking_key']}`  ",
        f"Sources: TwitchMetrics={payload['sources']['twitchmetrics_30d']}; "
        f"SullyGnome={payload['sources']['sullygnome_1d']}; "
        f"YouTube={payload['sources']['youtube']}",
        "",
    ]
    if payload["meta"].get("youtube_note"):
        lines.append(f"> Note: {payload['meta']['youtube_note']}")
        lines.append("")
    if payload["meta"].get("youtube_formula"):
        lines.append(f"> YouTube formula: `{payload['meta']['youtube_formula']}`")
        lines.append("")

    lines.append(
        f"| Rank | Game | Publisher | {twitch_col} | YouTube score | New YT | View units | Daily Δ % | Combined |"
    )
    lines.append("| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")

    for g in payload["games"]:
        if has_1d:
            th = g.get("twitch_hours_1d")
            th_s = _fmt_num(th) if th is not None else (_fmt_num(g.get("twitch_viewer_hours_30d")) + " (30d)" if g.get("twitch_viewer_hours_30d") else "—")
        else:
            th_s = _fmt_num(g.get("twitch_viewer_hours_30d"))
        yt = g.get("youtube_score")
        if yt is None:
            yt = g.get("youtube_hours")
        yt_s = _fmt_num(yt) if yt is not None else "—"
        new_s = _fmt_num(g.get("youtube_new_videos")) if g.get("youtube_new_videos") is not None else "—"
        units_s = _fmt_num(g.get("youtube_view_units")) if g.get("youtube_view_units") is not None else "—"
        dlt = g.get("daily_change_pct")
        if dlt is None:
            dlt_s = "—"
        else:
            dlt_s = f"{dlt:+.2f}%"
        lines.append(
            f"| {g['rank']} | {g['game']} | {g['publisher']} | {th_s} | {yt_s} | {new_s} | {units_s} | {dlt_s} | {_fmt_num(g.get('combined_hours'))} |"
        )

    lines.append("")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {"snapshot": snap_path, "json": json_path, "csv": csv_path, "md": md_path}


def _fmt_num(n: Optional[float]) -> str:
    if n is None:
        return "—"
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "—"
    if abs(n) >= 1_000_000:
        return f"{n:,.0f}"
    if abs(n) >= 1_000:
        return f"{n:,.0f}"
    if n == int(n):
        return str(int(n))
    return f"{n:.2f}"


def main() -> int:
    import subprocess

    ensure_dirs()
    print(f"[twitch_index] root={ROOT}")
    args = sys.argv[1:]
    with_youtube = "--with-youtube" in args
    allow_stale = "--allow-stale-twitch" in args

    # 1. Make sure the venv exists (it has vanished several times).
    rc = subprocess.run(["bash", str(SCRIPT_DIR / "ensure_env.sh")]).returncode
    if rc != 0:
        print("[twitch_index] WARNING: ensure_env.sh failed", file=sys.stderr)

    # 2. Always pull fresh SullyGnome data (no age-based reuse).
    if "--no-fetch-sully" not in args:
        rc = subprocess.run([str(VENV_PY), str(SCRIPT_DIR / "fetch_sully.py")]).returncode
        if rc != 0:
            print("[twitch_index] WARNING: SullyGnome fetch failed; checking existing file", file=sys.stderr)

    # 3. Refuse to silently build on stale Twitch data.
    today = datetime.now(timezone.utc).date()
    stale = check_sully_freshness(today)
    if stale:
        for p in stale:
            print(f"[twitch_index] STALE TWITCH DATA: {p}", file=sys.stderr)
        if not allow_stale:
            print("[twitch_index] FATAL: refusing to build on stale SullyGnome data "
                  "(fix the fetch, or pass --allow-stale-twitch to build with a STALE flag)",
                  file=sys.stderr)
            return 2

    if with_youtube:
        ledger_today = ROOT / "data" / "youtube_videos" / f"{today.isoformat()}.json"
        if ledger_today.exists() and "--force-youtube" not in args:
            print(f"[twitch_index] --with-youtube: {ledger_today.name} already collected today; reusing "
                  "(pass --force-youtube to re-collect)")
        else:
            print("[twitch_index] --with-youtube: running youtube_collect first…")
            try:
                from youtube_collect import collect as youtube_collect_run
                youtube_collect_run()
            except Exception as e:
                print(f"[twitch_index] youtube_collect failed: {e}", file=sys.stderr)
                return 1
    try:
        payload = build_index(today, stale_problems=stale)
        paths = write_outputs(payload)
    except Exception as e:
        print(f"[twitch_index] FATAL: {e}", file=sys.stderr)
        # Still try to write a minimal failure marker
        try:
            OUTPUT.mkdir(parents=True, exist_ok=True)
            (OUTPUT / "latest.json").write_text(
                json.dumps({"error": str(e), "generated_at": datetime.now(timezone.utc).isoformat()}, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass
        return 1

    print(f"[twitch_index] games={payload['meta']['game_count']} ranking={payload['meta']['ranking_key']}")
    print(f"[twitch_index] sources={payload['sources']}")
    try:
        from render_html import main as render_html_main
        rc = render_html_main()
        if rc == 0:
            print("[twitch_index] wrote html: " + str(OUTPUT / "twitch_index.html"))
    except Exception as e:
        print(f"[twitch_index] html export skipped: {e}")
    for k, p in paths.items():
        print(f"[twitch_index] wrote {k}: {p}")
    print("\nTop 15:")
    for g in payload["games"][:15]:
        ys = g.get("youtube_score")
        if ys is None:
            ys = g.get("youtube_hours")
        print(
            f"  #{g['rank']:2d}  {g['game']:<32}  {g['publisher']:<28}  "
            f"twitch_1d={_fmt_num(g.get('twitch_hours_1d'))}  "
            f"yt_score={_fmt_num(ys)}  new={g.get('youtube_new_videos')}  "
            f"units={_fmt_num(g.get('youtube_view_units'))}  "
            f"combined={_fmt_num(g.get('combined_hours'))}"
        )

    # Publish to GitHub after a successful build. Never change this process's
    # exit code: a push failure prints PUSH FAILED and we still return 0.
    if "--no-publish" not in args:
        pub = SCRIPT_DIR / "publish_to_github.sh"
        try:
            pub_rc = subprocess.run(["bash", str(pub)], cwd=str(ROOT)).returncode
            if pub_rc != 0:
                print(
                    "[twitch_index] PUSH FAILED: publish_to_github.sh exited "
                    f"{pub_rc} (scrape result is unchanged)",
                    file=sys.stderr,
                )
        except Exception as e:  # noqa: BLE001
            print(f"[twitch_index] PUSH FAILED: {e}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
