#!/usr/bin/env python3
"""Render /workspace/twitch_index/output/latest.json → twitch_index.html"""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def fmt(n):
    if n is None:
        return "—"
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "—"
    return f"{n:,.0f}"


def fmt_pct(p):
    if p is None:
        return "—"
    try:
        p = float(p)
    except (TypeError, ValueError):
        return "—"
    cls = "up" if p > 0 else ("down" if p < 0 else "flat")
    return f'<span class="delta {cls}">{p:+.1f}%</span>'


def render(payload: dict) -> str:
    games = payload.get("games", [])
    meta = payload.get("meta", {})
    sources = payload.get("sources", {})
    snap = payload.get("snapshot_date", "")
    gen = payload.get("generated_at", "")
    yt_note = meta.get("youtube_note") or ""
    if not yt_note and meta.get("youtube_formula"):
        yt_note = f"YouTube score formula: {meta.get('youtube_formula')}"
    elif yt_note and "view units" not in yt_note.lower() and meta.get("youtube_formula"):
        yt_note = yt_note + " — " + str(meta.get("youtube_formula"))

    rows = []
    for g in games:
        hours = g.get("twitch_hours_1d")
        if hours is None:
            hours = g.get("twitch_viewer_hours_30d")
            hours_note = "30d"
        else:
            hours_note = "1d"
        yt = g.get("youtube_score")
        if yt is None:
            yt = g.get("youtube_hours")
        new_n = g.get("youtube_new_videos")
        new_html = (
            f'<span class="unit">{int(new_n)} new</span>'
            if new_n is not None
            else ""
        )
        rows.append(
            f"""<tr data-rank="{g.get('rank')}" data-name="{escape(str(g.get('game','')).lower())}" data-publisher="{escape(str(g.get('publisher','')).lower())}">
  <td class="rank">{g.get('rank')}</td>
  <td class="game">{escape(str(g.get('game','')))}</td>
  <td class="publisher">{escape(str(g.get('publisher','')))}</td>
  <td class="num" data-v="{hours if hours is not None else ''}">{fmt(hours)}<span class="unit">{hours_note}</span></td>
  <td class="num" data-v="{yt if yt is not None else ''}">{fmt(yt)}{new_html}</td>
  <td class="delta-cell">{fmt_pct(g.get('daily_change_pct'))}</td>
  <td class="num" data-v="{g.get('combined_hours') if g.get('combined_hours') is not None else ''}">{fmt(g.get('combined_hours'))}</td>
</tr>"""
        )

    note_html = f"<div class='note'>{escape(yt_note)}</div>" if yt_note else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Twitch Index — {escape(snap)}</title>
<style>
  :root {{
    --bg: #0e0e10; --panel: #18181b; --panel2: #1f1f23; --border: #2a2a2e;
    --text: #efeff1; --muted: #adadb8; --accent: #9146ff; --up: #00c853; --down: #ff5252; --flat: #adadb8;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif;
    background: radial-gradient(1200px 600px at 10% -10%, #2a114f 0%, transparent 55%),
                radial-gradient(900px 500px at 100% 0%, #1a2744 0%, transparent 50%), var(--bg);
    color: var(--text); min-height: 100vh;
  }}
  header {{ padding: 28px 28px 12px; max-width: 1280px; margin: 0 auto; }}
  .brand {{ display: flex; align-items: center; gap: 12px; margin-bottom: 8px; }}
  .logo {{
    width: 36px; height: 36px; border-radius: 10px;
    background: linear-gradient(135deg, var(--accent), #5c16c5);
    display: grid; place-items: center; font-weight: 800; color: white;
    box-shadow: 0 0 24px rgba(145,70,255,.45);
  }}
  h1 {{ margin: 0; font-size: 1.6rem; letter-spacing: -0.02em; }}
  .sub {{ color: var(--muted); font-size: 0.95rem; line-height: 1.45; max-width: 820px; }}
  .chips {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }}
  .chip {{
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 999px; padding: 6px 12px; font-size: 0.82rem; color: var(--muted);
  }}
  .chip strong {{ color: var(--text); font-weight: 600; }}
  .toolbar {{
    max-width: 1280px; margin: 0 auto; padding: 8px 28px 16px;
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
  }}
  input[type="search"], select {{
    background: var(--panel); color: var(--text); border: 1px solid var(--border);
    border-radius: 10px; padding: 10px 12px; font-size: 0.92rem; outline: none;
  }}
  input[type="search"] {{ flex: 1; min-width: 220px; }}
  input[type="search"]:focus, select:focus {{ border-color: var(--accent); }}
  .wrap {{ max-width: 1280px; margin: 0 auto 40px; padding: 0 28px; }}
  .table-card {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 16px; overflow: hidden;
    box-shadow: 0 20px 60px rgba(0,0,0,.35);
  }}
  .scroll {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; min-width: 880px; }}
  thead th {{
    position: sticky; top: 0; z-index: 2; background: var(--panel2);
    text-align: left; font-size: 0.78rem; text-transform: uppercase;
    letter-spacing: 0.04em; color: var(--muted); padding: 14px 14px;
    border-bottom: 1px solid var(--border); cursor: pointer; user-select: none; white-space: nowrap;
  }}
  thead th:hover {{ color: var(--text); }}
  thead th .arrow {{ opacity: 0.35; margin-left: 4px; }}
  thead th.sorted .arrow {{ opacity: 1; color: var(--accent); }}
  tbody td {{
    padding: 12px 14px; border-bottom: 1px solid rgba(42,42,46,.8);
    font-size: 0.94rem; vertical-align: middle;
  }}
  tbody tr:hover {{ background: rgba(145,70,255,.08); }}
  .rank {{ width: 56px; color: var(--muted); font-variant-numeric: tabular-nums; }}
  .game {{ font-weight: 600; }}
  .publisher {{ color: var(--muted); }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .unit {{ margin-left: 6px; font-size: 0.7rem; color: var(--muted); text-transform: uppercase; }}
  .delta {{ font-weight: 600; font-variant-numeric: tabular-nums; }}
  .delta.up {{ color: var(--up); }} .delta.down {{ color: var(--down); }} .delta.flat {{ color: var(--flat); }}
  .delta-cell {{ text-align: right; }}
  footer {{
    max-width: 1280px; margin: 0 auto; padding: 0 28px 40px;
    color: var(--muted); font-size: 0.82rem; line-height: 1.5;
  }}
  .note {{
    margin-top: 10px; padding: 12px 14px; border-radius: 12px;
    background: rgba(145,70,255,.1); border: 1px solid rgba(145,70,255,.25);
    color: #d2b8ff; font-size: 0.88rem;
  }}
</style>
</head>
<body>
  <header>
    <div class="brand"><div class="logo">TI</div><h1>Twitch Index</h1></div>
    <p class="sub">Games ranked by Twitch hours watched (past 24 hours) plus a YouTube index score (new videos × view units; deltas for repeats). YouTube is an index score, not hours — combined ranking adds it as a breadth signal.</p>
    <div class="chips">
      <div class="chip"><strong>Snapshot</strong> {escape(snap)}</div>
      <div class="chip"><strong>Games</strong> {len(games)}</div>
      <div class="chip"><strong>Ranking</strong> {escape(str(meta.get('ranking_key','')))}</div>
      <div class="chip"><strong>SullyGnome</strong> {escape(str(sources.get('sullygnome_1d','')))}</div>
      <div class="chip"><strong>TwitchMetrics 30d</strong> {escape(str(sources.get('twitchmetrics_30d','')))}</div>
    </div>
    {note_html}
  </header>
  <div class="toolbar">
    <input id="q" type="search" placeholder="Filter by game or publisher…" />
    <select id="publisher"><option value="">All publishers</option></select>
  </div>
  <div class="wrap"><div class="table-card"><div class="scroll">
    <table id="index">
      <thead>
        <tr>
          <th data-col="0" data-type="num">Rank <span class="arrow">▾</span></th>
          <th data-col="1" data-type="str">Game <span class="arrow">▾</span></th>
          <th data-col="2" data-type="str">Publisher <span class="arrow">▾</span></th>
          <th data-col="3" data-type="num">Twitch hours <span class="arrow">▾</span></th>
          <th data-col="4" data-type="num" title="new videos × view units (deltas for repeats)">YouTube score <span class="arrow">▾</span></th>
          <th data-col="5" data-type="num">Daily Δ % <span class="arrow">▾</span></th>
          <th data-col="6" data-type="num">Combined <span class="arrow">▾</span></th>
        </tr>
      </thead>
      <tbody>
        {''.join(rows)}
      </tbody>
    </table>
  </div></div></div>
  <footer>
    Generated {escape(gen)}. Open in Chrome via File → Open File…. Filters and column sorting work offline. YouTube score = new videos × view units (absolute views for new videos; day-over-day deltas for returning).
  </footer>
<script>
(function () {{
  const table = document.getElementById('index');
  const tbody = table.tBodies[0];
  const q = document.getElementById('q');
  const pub = document.getElementById('publisher');
  const pubs = new Set();
  [...tbody.rows].forEach(r => pubs.add(r.cells[2].textContent.trim()));
  [...pubs].sort((a,b) => a.localeCompare(b)).forEach(name => {{
    const o = document.createElement('option');
    o.value = name.toLowerCase(); o.textContent = name; pub.appendChild(o);
  }});
  function applyFilter() {{
    const term = q.value.trim().toLowerCase();
    const p = pub.value;
    [...tbody.rows].forEach(r => {{
      const name = r.dataset.name || '';
      const publisher = r.dataset.publisher || '';
      r.style.display = ((!term || name.includes(term) || publisher.includes(term)) && (!p || publisher === p)) ? '' : 'none';
    }});
  }}
  q.addEventListener('input', applyFilter);
  pub.addEventListener('change', applyFilter);
  let sortCol = 0, sortDir = 1;
  table.querySelectorAll('thead th').forEach(th => {{
    th.addEventListener('click', () => {{
      const col = +th.dataset.col; const type = th.dataset.type;
      if (sortCol === col) sortDir *= -1;
      else {{ sortCol = col; sortDir = (type === 'num' && col !== 0) ? -1 : 1; }}
      table.querySelectorAll('thead th').forEach(h => h.classList.remove('sorted'));
      th.classList.add('sorted');
      th.querySelector('.arrow').textContent = sortDir > 0 ? '▴' : '▾';
      const rows = [...tbody.rows];
      rows.sort((a, b) => {{
        if (type === 'num') {{
          let av, bv;
          if (col === 5) {{
            av = parseFloat((a.cells[col].textContent || '').replace('%',''));
            bv = parseFloat((b.cells[col].textContent || '').replace('%',''));
          }} else {{
            const ac = a.cells[col], bc = b.cells[col];
            av = ac.dataset.v !== '' ? parseFloat(ac.dataset.v) : NaN;
            bv = bc.dataset.v !== '' ? parseFloat(bc.dataset.v) : NaN;
          }}
          if (Number.isNaN(av)) av = sortDir > 0 ? Infinity : -Infinity;
          if (Number.isNaN(bv)) bv = sortDir > 0 ? Infinity : -Infinity;
          return (av - bv) * sortDir;
        }}
        return a.cells[col].textContent.trim().toLowerCase()
          .localeCompare(b.cells[col].textContent.trim().toLowerCase()) * sortDir;
      }});
      rows.forEach(r => tbody.appendChild(r));
    }});
  }});
  table.querySelector('thead th').classList.add('sorted');
}})();
</script>
</body>
</html>
"""


def main() -> int:
    latest = ROOT / "output" / "latest.json"
    payload = json.loads(latest.read_text(encoding="utf-8"))
    html = render(payload)
    out1 = ROOT / "output" / "twitch_index.html"
    out2 = ROOT / "output" / "index.html"
    out1.write_text(html, encoding="utf-8")
    out2.write_text(html, encoding="utf-8")
    print(f"wrote {out1} ({out1.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
