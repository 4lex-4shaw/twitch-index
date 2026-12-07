#!/usr/bin/env python3
"""Fetch SullyGnome past-24h game stats (top 100) via the DataTables API.

Always fetches (no age-based reuse). Writes:
  raw/sullygnome_1d.json        list of rows (format consumed by scrape_and_build.py)
  raw/sully_payload.json        identical copy (legacy name)
  raw/sullygnome_1d.meta.json   {"fetched_at": UTC ISO, "rows": N, "fingerprint": ...}

Freshness is judged from meta.fetched_at, NOT file mtime (mtimes get reset when
the box/workspace is restored, which is what caused stale reuse on 2026-10-09).
Exit codes: 0 ok, 1 fetch/parse failure (existing files left untouched).
Run with the project venv: .venv/bin/python scripts/fetch_sully.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
OUT = RAW / "sullygnome_1d.json"
OUT_LEGACY = RAW / "sully_payload.json"
META = RAW / "sullygnome_1d.meta.json"
PAGE = "https://sullygnome.com/games/today/watched"
API = "https://sullygnome.com/api/tables/gametables/getgames/1/%20/0/1/3/desc/0/100"
MIN_ROWS = 50


def fingerprint(rows: list) -> str:
    key = [(r["name"], round(float(r["watch_time_hours"]))) for r in rows[:30]]
    return hashlib.sha1(json.dumps(key).encode()).hexdigest()


def fetch() -> list:
    import cloudscraper

    s = cloudscraper.create_scraper(browser={"browser": "chrome", "platform": "linux", "desktop": True})
    s.get(PAGE, timeout=40)
    r = s.get(API, timeout=40, headers={"X-Requested-With": "XMLHttpRequest", "Referer": PAGE})
    r.raise_for_status()
    data = r.json()["data"]
    rows = []
    for i, d in enumerate(data, 1):
        vm, pvm = d.get("viewminutes"), d.get("previousviewminutes")
        pct = round((vm - pvm) / pvm * 100, 1) if vm is not None and pvm else None
        rows.append({
            "rank": d.get("rownum") or i,
            "name": d["name"],
            "watch_time_hours": round(vm / 60.0, 0),
            "stream_time_hours": round((d.get("streamedminutes") or 0) / 60.0, 0),
            "peak_viewers": d.get("maxviewers"),
            "average_viewers": d.get("avgviewers"),
            "percent_change": pct,
        })
    return rows


ARCHIVE = RAW / "sully_archive"


def archive_raw(text: str) -> None:
    """Append-only history: keep a timestamped copy of every fetch (never overwritten).
    Writes raw/sully_archive/<YYYY-MM-DD>T<HHMMSS>Z_sullygnome_1d.json (+ .meta.json). Never blocks the run."""
    try:
        ARCHIVE.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")
        dst = ARCHIVE / f"{stamp}_sullygnome_1d.json"
        with open(dst, "x", encoding="utf-8") as f:
            f.write(text)
        if META.exists():
            (ARCHIVE / f"{stamp}_sullygnome_1d.meta.json").write_text(META.read_text(), encoding="utf-8")
        print(f"[fetch_sully] archived raw -> {dst.relative_to(ROOT)}")
    except Exception as e:  # noqa: BLE001
        print(f"[fetch_sully] WARNING: raw archive failed: {e}", file=sys.stderr)


def main() -> int:
    try:
        rows = fetch()
    except Exception as e:  # noqa: BLE001
        print(f"[fetch_sully] FAILED: {e}", file=sys.stderr)
        return 1
    if len(rows) < MIN_ROWS or not all(r["watch_time_hours"] > 0 for r in rows[:10]):
        print(f"[fetch_sully] FAILED: implausible payload ({len(rows)} rows)", file=sys.stderr)
        return 1
    fp = fingerprint(rows)
    old_fp, old_age_h = None, None
    if META.exists():
        try:
            old = json.loads(META.read_text())
            old_fp = old.get("fingerprint")
            old_age_h = (datetime.now(timezone.utc) - datetime.fromisoformat(old["fetched_at"])).total_seconds() / 3600
        except Exception:
            pass
    text = json.dumps(rows, indent=2, ensure_ascii=False) + "\n"
    OUT.write_text(text, encoding="utf-8")
    OUT_LEGACY.write_text(text, encoding="utf-8")
    META.write_text(json.dumps({
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": API,
        "rows": len(rows),
        "fingerprint": fp,
    }, indent=2) + "\n", encoding="utf-8")
    archive_raw(text)
    print(f"[fetch_sully] wrote {len(rows)} rows; #1 {rows[0]['name']} {rows[0]['watch_time_hours']:,.0f}h")
    if old_fp == fp and (old_age_h is None or old_age_h > 6):
        print("[fetch_sully] WARNING: data identical to previous fetch (upstream not updated?)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
