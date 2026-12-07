# Twitch Index × listed-owner stocks: is there a predictive signal?

*Analysis date: Tue 2026-10-06 (ET). Data: Twitch Index snapshots 2026-09-15 → 2026-10-06, YouTube ledgers 2026-09-16 → 2026-10-06, daily closes (yfinance) 2026-07-01 → latest completed session.*

## TL;DR

- **Twitch viewership changes did not predict stock moves.** Pooled across all listed owners, the change in a company's share of Twitch watch hours vs. its next-session excess return: Spearman **ρ = +0.01, n = 194, permutation p = 0.88**. The same-window (coincident) correlation was **ρ = 0.00 (n = 192, p = 0.99)**. Restricting to the pre-specified "pure-play" game companies gives the same result (ρ = −0.02, n = 130, p = 0.81). **No signal.**
- **Launch events: a small day-0 pop that fades (weak).** Across 8 material launches by listed owners, the mean launch-day abnormal return was **+1.3% (t = 2.43, p = 0.045)** and CAR[0,+1] was **+2.6% (p = 0.059)**, but CAR[0,+5] was **−3.4% (p = 0.28)**. Launch dates are announced months ahead, so this is not something Twitch can predict, and the effect disappears without tinyBuild (p = 0.10).
- **The biggest stock moves came from sales and earnings news, not viewership.** Everplay (WARDOGS) gained **+20% excess return over [0,+1] (z = 6.0)** and **+15.5% over the sample**, while WARDOGS' share of Twitch hours fell about 80% (6.6% → 1.2%). tinyBuild ran up **+13%** before Graveyard Keeper II launched, then fell **−21% over [0,+5] (z = −3.1)**, mostly on H1 results that came out the same week.
- **YouTube moves with Twitch on the same day but doesn't lead it, or stocks.** Same-day YouTube activity vs. the Twitch change: ρ = +0.16 (n = 459, p < 0.001). YouTube in the days *before* a Twitch window: ρ = −0.04 (p = 0.41). YouTube change vs. next-session stock return: ρ = +0.12 (n = 194, naive p = 0.085, date-clustered p = 0.30). **None as a leading signal.**
- **Viewership-share trends vs. stock trends: none.** Across 25 tickers, ρ = −0.01 (p = 0.95).

## 1. Game → owner → ticker map

File: `game_ticker_map.csv` (one row per unique title after case-normalizing; for example "AION 2"/"Aion 2" and "Dressmaker"/"Dressmaker (2026)" are merged).

| Status | Titles | Avg share of top-100 Twitch hours |
|---|---|---|
| Listed (mapped to a ticker) | **92** | 45.4% |
| Unlisted / private | 92 | 27.1% |
| Twitch category (Just Chatting, IRL, Slots…) | 24 | 27.2% |
| Excluded (listed but unusable or ambiguous) | 4 | 0.3% |
| **Total** | **212** | |

**34 listed tickers:** MSFT, TTWO, 0700.HK (Tencent: Riot, MoreFun, TiMi, GGG, Digital Extremes, Funcom, Supercell, Kuro), UBI.PA, NTES, 036570.KS (NC: AION 2, Guild Wars 2), 9766.T (Konami), 9697.T (Capcom), 259960.KS (Krafton: PUBG, Last Epoch, MIMESIS), RBLX, 7974.T (Nintendo), 6758.T (Sony: Wolverine, Destiny 2, TLOU2), 9684.T (Square Enix), 6460.T (Sega), 7832.T (Bandai Namco), 9468.T (Kadokawa: ELDEN RING, Shiren), EVPL.L (Everplay/Team17: WARDOGS), CDR.WA, PDX.ST (Transport Fever 3), 3659.T (Nexon: ARC Raiders), REMEDY.HE (CONTROL Resonant), COFFEE-B.ST (Valheim), TBLD.L (Graveyard Keeper II), 263750.KQ (Pearl Abyss), SF.ST (Stillfront: Albion), 251270.KS (Netmarble: MCoC), EG7.ST (Palia), 069080.KQ (Webzen: R2), HAS (MTG, D&D), STAR-B.ST (PAYDAY 3), DIB.MI (505 Games: Nivalis Nights), SNAL (ARK), ALPUL.PA (Space Marine II), 002624.SZ (Perfect World: NTE).

**Ownership calls worth knowing:**
- **EA is no longer listed.** The PIF/Silver Lake/Affinity take-private closed on 2026-08-04, and Nasdaq suspended trading on 08-05. EA Sports FC 27/26, Madden 27, Apex Legends and Battlefield 6 (about 5.5% of top-100 hours) are therefore marked private.
- **ELDEN RING** is mapped to its IP owner, FromSoftware/Kadokawa (9468.T). Bandai Namco (7832.T), the publisher, is noted in the CSV.
- **Publisher-basis mappings** (the developer is private and a listed company publishes the game): WARDOGS → Everplay (published by Team17; Everplay owns 28% of BULKHEAD's parent), The Blood of Dawnwalker → Bandai Namco, Graveyard Keeper II → tinyBuild, Transport Fever 3 → Paradox, Nivalis Nights → Digital Bros, ARK → Snail, Space Marine II → Pullup, Pokémon video games → Nintendo (The Pokémon Company is only about 32% owned by Nintendo). These are flagged in the `mapping_basis` column.
- **Fixed "Unknown" publishers** include EA Sports FC 27 (EA, private), AION 2 (NC), SILENT HILL: Townfall (Konami, co-published with the private Annapurna), CONTROL Resonant (Remedy, self-published), Marvel's Wolverine (Sony), Gears of War: E-Day and Minecraft Dungeons II (MSFT), Fire Emblem (Nintendo), Witcher 3 Remastered (CD Projekt), ARC Raiders (Nexon), Arena Breakout: Infinite (Tencent), and Valheim (Coffee Stain Group, spun out of Embracer 2025-12-11), among others.
- **Excluded:**
  - LEGO Batman: Warner Bros. Discovery is being acquired by Paramount Skydance, so its stock is pinned to the deal terms.
  - Pokémon TCG: owned by The Pokémon Company, which is private; Nintendo is only a minority holder.
  - LOTR: Gollum: ownership is unclear.
  - Z1: Battle Royale: a community-run revival with no publisher revenue.
- **Unlisted or private owners (excluded):**
  - Valve (Counter-Strike, Dota 2, Deadlock)
  - Epic (Fortnite, Rocket League, Fall Guys; Tencent, Sony and Disney hold minority stakes only)
  - EA (now private)
  - Facepunch (Rust)
  - miHoYo (Genshin, Honkai: Star Rail)
  - FunPlus/Pawprint (Aniimo)
  - Battlestate (Tarkov)
  - Behaviour (Dead by Daylight)
  - Wargaming
  - Innersloth
  - Hello Games
  - The Fun Pimps
  - CipSoft (Tibia)
  - IllFonic/Gun (Halloween)
  - Gaijin (Active Matter)
  - Jagex (OSRS, Dragonwilds; owned by CVC/Haveli funds)
  - ByteDance/Moonton (MLBB)
  - Crytek
  - Bohemia
  - Kinetic Games
  - VRChat
  - Cloud Imperium
  - Larian (Tencent minority)
  - Ankama
  - Team Cherry, ConcernedApe, Re-Logic, RobTop, The Indie Stone
  - Playstack
  - Secret Mode
  - Kepler/Sloclap
  - about 40 small indies
- **Minority stakes** are recorded in the `minority_stakes` column and not treated as ownership: Tencent in Epic, Krafton (~13–14%), Ubisoft/Vantage (25%), Larian (~30%) and FromSoftware (16.25%); Sony in Kadokawa (~10%); Everplay in Super Media Group (28%); Nintendo in The Pokémon Company (~32%).
- The `confidence` column marks the mappings I'm less sure of (low or medium), mostly tiny indies and Pokémon.

## 2. Data handling

- **Repeated SullyGnome data:** On 10 of the 22 snapshot days, 100% of game hours were identical to the previous snapshot because the pipeline reused stale data. Those days were dropped, leaving **12 fresh observations**: 09-15, 16, 17, 18, 21, 23, 25, 27, 29, 10-01, 03, 05. That gives 11 changes; after 09-18 each change spans about 48 hours. See `fresh_day_detection.csv`.
- **Twitch signal:** Δlog(share of top-100 hours) between consecutive fresh observations, computed per ticker over all its owned games. A game below the top-100 cutoff counts as 0. Using share rather than raw hours removes weekday/weekend and site-wide swings. Raw Δlog hours was also tested and gave the same results.
- **Timing:** Each fresh pull covers about the 24 hours before the scrape (around 09:45–10:30 ET). Every close was put on an ET clock: Tokyo/Seoul 02:30, Hong Kong 04:00, Shenzhen 03:00, Europe and London 11:30, US 16:00.
  - **Coincident return:** the closes between the previous scrape and this scrape.
  - **Lead k:** the k-th session close after the scrape. For Asian stocks, lead-1 is the next local day.
  - When several fresh observations map to the same next session (weekends; Tokyo Silver Week 09-21–23; Korea Chuseok and the 10-05 substitute holiday), only the latest observation is kept, so returns aren't double-counted.
  - US and European sessions on 10-06 hadn't closed when this was run and are excluded.
- **Excess return:** the stock's log return minus its local index (^N225, ^KS11/^KQ11, ^HSI, ^FCHI, ^OMX, ^FTSE, ^OMXH25, FTSEMIB.MI, 399001.SZ, WIG20TR ETF for Warsaw, SPY for US names). For US names, excess vs. the ESPO gaming ETF is also in the merged CSV. SPY, ESPO and HERO were downloaded as benchmarks.
- **p-values:** naive Spearman p-values, plus a **date-block permutation** p that shuffles which date's Twitch signal pairs with which date's returns, keeping the cross-section together. Per-ticker tests use a Benjamini–Hochberg correction for multiple testing.

## 3. Findings

### (a) Lead-lag: **no signal**

| Signal → target (all listed tickers) | ρ | n | p (perm.) |
|---|---|---|---|
| Δshare → coincident excess return | +0.00 | 192 | 0.99 |
| Δshare → next-session excess return | +0.01 | 194 | 0.88 |
| Δshare → excess return, session +2 | −0.01 | 168 | 0.96 |
| Δshare → cumulative excess, next 3 sessions | +0.11 | 156 | 0.23 |
| Δshare → next-session raw return | +0.09 | 194 | 0.26 |
| Pure-play subset: Δshare → next-session excess | −0.02 | 130 | 0.81 |

- **Per ticker** (n ≈ 6–10 each): 5 of 53 tests had p < 0.05, about what chance produces. After multiple-testing correction, none hold up (smallest q = 0.17).
- **Big single titles** (16 games × 2 targets): one striking result, **Marvel Rivals share vs. NetEase coincident excess return, ρ = −0.88, n = 10, p = 0.001**. I'd treat it as spurious:
  - The sign has no plausible mechanism.
  - It is driven by 2–3 weekend windows where Rivals' share rose while NTES fell on Friday.
  - It is one of about 80 title/ticker tests run.

### (b) Event study: **weak evidence of a launch-day pop that fades; Twitch magnitude is unproven**

Abnormal return = stock minus local index. z-scores use each stock's Jul–Aug daily volatility. t0 = first local session on or after the launch or early-access date.

| Event (start) | Ticker | Peak Twitch hrs | CAR[−5,−1] | AR[0] | CAR[0,+1] (z) | CAR[0,+5] (z) |
|---|---|---|---|---|---|---|
| Marvel's Wolverine (09-15) | 6758.T | 2.06M | +4.7% | −1.7% | −2.5% (−0.6) | −6.5% (−0.9) |
| Fire Emblem: Fortune's Weave (09-17) | 7974.T | 267k | −1.4% | +3.9% | +0.9% (+0.2) | −5.3% (−0.6) |
| WARDOGS EA (09-10, before Twitch sample) | EVPL.L | 2.58M | +11.0% | +2.0% | **+20.2% (+6.0)** | **+28.1% (+4.9)** |
| Graveyard Keeper II (09-22) | TBLD.L | 231k | **+13.0% (z 2.1)** | +2.1% | +7.2% (+1.8) | **−20.9% (−3.1)** |
| SILENT HILL: Townfall EA (09-22; Tokyo t0 = 09-24) | 9766.T | 1.50M | 0.0% | +0.8% | −1.0% (−0.2) | −0.3% (0.0) |
| CONTROL Resonant (09-24) | REMEDY.HE | 642k | −3.0% | −0.5% | −0.9% (−0.3) | +0.2% (0.0) |
| Witcher 3 Remastered (09-29) | CDR.WA | 634k | −0.2% | +1.8% | +3.3% (+1.2) | +3.9% (+0.9) |
| Transport Fever 3 (09-29) | PDX.ST | 77k | −1.7% | +0.5% | +1.8% (+0.7) | −5.6% (−1.3) |
| Minecraft Dungeons II (09-29) | MSFT | 548k | +2.5% | +0.1% | +1.1% (+0.3) | +1.9% (+0.3) |
| ACE COMBAT 8 EA (09-29) | 7832.T | 139k | −1.3% | +2.4% | +2.0% (+0.4) | −3.8% (−0.4) |
| AION 2 global EA (09-30) | 036570.KS | 2.31M | +1.3% | −0.5% | +7.2% (+1.0) | +5.0% (+0.5)* |
| Gears of War: E-Day EA (10-01) | MSFT | 706k | +3.1% | −0.2% | 0.0% | +0.8%* |

\*The window is truncated by today's date.

**Average over the 8 material launches** (Fire Emblem, Graveyard Keeper II, Silent Hill, CONTROL, Witcher 3, Transport Fever 3, Ace Combat 8, AION 2):

| Window | Mean | Significance |
|---|---|---|
| AR[0] | **+1.3%** | t = 2.43, p = 0.045 |
| CAR[0,+1] | **+2.6%** | p = 0.059; combined z = 1.69 |
| CAR[+1,+3] | −1.7% | p = 0.45 |
| CAR[0,+5] | −3.4% | p = 0.28 |

Pre-launch CAR[−5,−1] averaged +0.8% (p = 0.66).

- **Strength: weak.** It rests on 8 events, it is sensitive to tinyBuild (without it, AR[0] p = 0.10), and the launch dates were public months in advance. It is a calendar effect, not a Twitch signal.
- **Twitch peak size vs. 5-day post-launch CAR:** Spearman ρ = +0.79 (p = 0.02, n = 8); without tinyBuild, ρ = +0.82 (p = 0.02, n = 7).
  - The same test against CAR[0,+1] shows nothing (ρ = −0.17, p = 0.69).
  - It is one of several post-hoc tests, and the windows are truncated and confounded by earnings.
  - **Treat it as a hypothesis to re-test with more launches, not a finding.**
- **Confounders I checked:**
  - Everplay released H1 results on 09-15 that raised guidance on WARDOGS sales (1M copies on day one), and brokers upgraded on 09-30 at about 3M copies.
  - tinyBuild released H1 results on 09-24; profit fell 70% and the shares dropped about 10% that day.
  - Large caps (Sony, MSFT) don't react to single launches, as you'd expect.

### (c) YouTube: **moves with Twitch, doesn't lead it; nothing for stocks**

YouTube is measured on view units and score in logs, demeaned within each game and across dates.

| Test | ρ | n | p |
|---|---|---|---|
| YouTube on the fresh day vs. Twitch Δ, same window | **+0.16** | 459 | <0.001 (per-date check: p < 0.001 across 10 dates) |
| YouTube in the days before the window vs. Twitch Δ | −0.04 | 401 | 0.41 |
| New-video count before the window vs. Twitch Δ | +0.03 | 401 | 0.52 |
| ΔYouTube (ticker, matched games) vs. coincident excess return | −0.11 | 203 | 0.13 |
| ΔYouTube vs. next-session excess return | +0.12 | 194 | 0.085 naive / 0.30 date-clustered |
| ΔYouTube vs. cumulative excess, next 3 sessions | +0.07 | 158 | 0.40 |

**Pipeline artifact found:** `youtube_collect.py` counts every video as "new" (at its full view count) when the game wasn't scored the previous day. Games that newly enter the YouTube top 50, often *because* their Twitch hours spiked, therefore get inflated scores. Without a guard, the same-day correlation is ρ = +0.22. All YouTube tests above use only games that were also scored the day before.

### (d) Share of viewership vs. stock trend: **none**

Over 09-15 → 10-05 (`share_vs_excess.png`), the cross-sectional Spearman between each company's Twitch-share trend and its cumulative excess return is **ρ = −0.01 (n = 25, p = 0.95)**. Some cases line up and others don't:

| Company | Share of Twitch hours | Cumulative excess return | Consistent? |
|---|---|---|---|
| Take-Two | 9.1% → 5.6% | −10.9% | Yes |
| NC (NCSoft) | 0 → 3.4% (AION 2) | +11.1% | Yes |
| Everplay | 6.6% → 1.2% | **+15.5%** | **No (opposite)** |
| Microsoft | 12.0% → 13.3% | +1.0% | Flat |
| Tencent | 9.5% → 11.2% | −1.1% | Flat |
| Sony | Wolverine launch decayed to 0 | −9.3% | Yes |
| Remedy | CONTROL decayed | −9.1% | Yes |

### (e) Other observations

- Launch hype on Twitch decays fast. For single-player launches the half-life is roughly 2–4 days; for multiplayer WARDOGS it is about 9 days:
  - SILENT HILL: Townfall: 1.50M → 147k hours in 12 days.
  - CONTROL Resonant: 642k → 90k in 10 days.
  - Marvel's Wolverine: 2.06M → 66k in 11 days.
  - WARDOGS: 2.58M → 568k in 20 days.

  The stock reactions don't track this decay. Everplay rose while WARDOGS viewership fell, so **Twitch decay is not a sales or stock signal** for games that are bought up front (buy-to-play).
- About 54% of top-100 Twitch hours are non-game categories (27%) or private owners (27%). With EA delisted, the second-largest sports/shooter exposure no longer has a stock.
- Roughly 45% of hours belong to listed companies, but most of that is MSFT, Tencent and TTWO. For those, Twitch-tracked games are a small slice of company value, so you wouldn't expect daily viewership to move the stock.

## 4. Caveats

1. **Tiny sample:** 12 fresh observations (11 changes, about 10 per ticker after removing holiday duplicates) over 3 weeks. The power to detect anything except huge effects is low. "No signal" means no *detectable* signal.
2. **Launches are scheduled.** Release dates and early-access windows are known months ahead, so prices already reflect expectations. Only the *size* of a launch is news, and it's also visible from Steam concurrent users, sales press releases and broker notes, often faster than a daily SullyGnome pull.
3. **Confounders:** earnings (Everplay 09-15, tinyBuild 09-24), broker notes, market and macro moves (excess vs. local index is a simple beta = 1 adjustment), and market holidays (Tokyo 09-21–23; Korea Chuseok and 10-05; Hong Kong 10-01; China Golden Week, when the Perfect World data stops on 09-30).
4. **Materiality:** for MSFT, Sony, Tencent and Nintendo, single games are immaterial. Only small and mid caps (Remedy, Everplay, tinyBuild, NC, CD Projekt) can plausibly react.
5. **Data quirks:**
   - The top-100 cutoff makes small titles drop in and out (counted as 0).
   - The 09-15 → 09-23 snapshot files were (re)written on 09-23 (file mtimes), so their scrape timestamps may be reconstructed.
   - YouTube scores carry the "new video" artifact (guarded against) and extreme outliers (logs and ranks were used).
   - yfinance quality is fine for majors; STAR-B.ST shows an odd ~0.10 SEK price, but it's minor and unused in events.
6. **Mapping judgment calls:** publisher vs. owner, ELDEN RING → Kadokawa, Pokémon → Nintendo, Tencent "controlling" stakes in Supercell and Kuro. All are documented in the CSV.
7. **Multiple testing:** around 150 correlations were run. The few nominal "hits" are what chance produces, and none survive correction.

## 5. Files (all in `/workspace/twitch_index/analysis/`)

- `game_ticker_map.csv`: every title → studio → owner → ticker/exchange/benchmark, with status, basis, minority stakes, confidence and notes.
- `merged_dataset.csv`: ticker × fresh day, with hours, share, Δlog, coincident/lead raw and excess returns (local index; ESPO for US names), lead-session timestamp and dedupe flag, and YouTube aggregates.
- `game_level_fresh_panel.csv`: game × fresh day hours, share and YouTube.
- `leadlag_pooled.csv`, `leadlag_per_ticker.csv` (with BH q-values), `leadlag_big_titles.csv`.
- `event_study.csv`, `event_study_aggregate.csv`, `twitch_spikes.csv` (all ≥2× jumps among games with ≥150k hours).
- `youtube_tests.csv`, `share_trend_vs_stock.csv`, `fresh_day_detection.csv`, `launch_titles_daily.csv`.
- Charts: `event_study.png`, `share_vs_excess.png`.
- `report.md` and `report.html` (self-contained, dark theme).
- Code: `build_map.py`, `analyze.py`, `extras_charts.py`. Price cache: `_prices_raw.csv`.
