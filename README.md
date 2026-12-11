# RBLX player-count signal (prototype)

Idea: track live player counts across the top Roblox games and see whether they
lead Roblox's reported DAU/bookings and the RBLX stock around earnings.

## What's here
- `collector.py`: finds ~1,500 top games from Roblox's public charts (5 device types x 10 countries) and snapshots their live player counts. Stdlib Python, ~40 polite requests per run, with backoff.
- `analyze.py`: quarter-to-date average players vs prior quarter/year, implied DAU (after one full quarter of calibration), and a "viral-hit share" monetization flag. Writes `data/report.md`.
- `.github/workflows/collect.yml`: runs both every 30 min on GitHub Actions and commits the data (free for a private repo at this volume).
- `data/reported_quarters.csv`: Roblox's reported DAU, bookings, hours and earnings-day stock moves, 2024-2026.
- `data/totals.csv`: first live snapshot, Dec 11 2026 21:19 UTC: 11.2M players across 1,521 games (top 500 = 9.9M; RoMonitor's 14-day platform average is 12.4M, so coverage is ~90%).

## Verdict so far (not financial advice)
**Real for DAU, weak for the stock.**
- Player counts track DAU direction well. The mid-2025 Grow a Garden/Steal a Brainrot surge (47.4M platform record, Aug 2025) showed up on trackers weeks before DAU jumped from 112M to 152M and bookings grew ~70%. The 2026 slide (DAU 152M down to 123M) was also visible in live counts first.
- It doesn't predict the stock reaction on its own. In Q3 2026, DAU rose 12% quarter over quarter, yet RBLX fell 18% the next day on a bookings decline and weak guidance. Engagement moved to games that monetize worse, and age checks hit paying users. The last three reports all saw drops of 15-27%.
- The edge is crowded. Oppenheimer and JPMorgan were openly citing engagement-tracker data in mid-2025, so headline player counts are largely priced in.
- No backtest on multi-year game-level data was possible: free history stops at ~14 days (RoMonitor gates longer history behind its paid tier), and Roblox's API has no history. The evidence above is a quarterly event study (n ~ 10), not a statistical test.

## Where an edge might still be
1. Monetization mix: weight each game's players by how much it earns, not just headcount. That's the gap that caught the market in 2026.
2. Speed: daily nowcast vs consensus in the last 2-3 weeks of a quarter.
3. First live test: Q4 2026 report (~early Feb 2027). First fully calibrated quarter: Q1 2027 (report ~late Apr/May 2027).

Sources: Roblox Q3 2026 results via gaming.net; Trefis (Oct 30 2026 move); top1markets (Q2 2026); Shacknews (DAU series); PocketGamer.biz (47.4M record); Finviz/Oppenheimer (Jul 2025).
