#!/usr/bin/env python3
"""Snapshot live player counts for the top Roblox experiences.

Uses only Roblox's public, unauthenticated web endpoints (the same ones the
Roblox home page calls). One run = ~40 light requests. Run it every 30-60 min.

Outputs (appended, never rewritten):
  data/totals.csv              ts, games_tracked, total_playing, top10, top100, top500
  data/games/YYYY-MM.csv       ts, universe_id, playing, visits, favorites, genre, name
  data/universes.txt           every universe id ever seen (grows over time)

Stdlib only:  python3 collector.py
"""
import csv, json, os, sys, time, uuid, urllib.request, urllib.error
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SORTS = "https://apis.roblox.com/explore-api/v1/get-sorts?sessionId={sid}&device={dev}&country={cc}"
GAMES = "https://games.roblox.com/v1/games?universeIds={ids}"
DEVICES = ["computer", "high_end_phone", "low_end_phone", "high_end_tablet", "console"]
COUNTRIES = ["all", "us", "br", "id", "ph", "mx", "gb", "de", "jp", "fr"]
UA = {"User-Agent": "rblx-signal-research/0.1", "Accept": "application/json"}


def get_json(url, tries=5):
    for a in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(3 * (a + 1))  # back off; 429s are common
    return None


def discover():
    """Universe ids from Roblox's charts across devices/countries, plus every id seen before."""
    ids = set()
    path = os.path.join(DATA, "universes.txt")
    if os.path.exists(path):
        ids.update(int(x) for x in open(path).read().split() if x.strip())
    sid = str(uuid.uuid4())
    for dev in DEVICES:
        for cc in COUNTRIES:
            j = get_json(SORTS.format(sid=sid, dev=dev, cc=cc))
            for s in (j or {}).get("sorts", []):
                for g in s.get("games") or []:
                    ids.add(int(g["universeId"]))
            time.sleep(0.3)
    with open(path, "w") as f:
        f.write("\n".join(str(i) for i in sorted(ids)))
    return sorted(ids)


def snapshot(ids):
    rows = []
    for i in range(0, len(ids), 50):
        j = get_json(GAMES.format(ids=",".join(map(str, ids[i:i + 50]))))
        for g in (j or {}).get("data", []):
            rows.append((g["id"], g.get("playing") or 0, g.get("visits") or 0,
                         g.get("favoritedCount") or 0, g.get("genre_l1") or "",
                         (g.get("name") or "").replace("\n", " ")[:80]))
        time.sleep(0.5)
    rows.sort(key=lambda r: -r[1])
    return rows


def append(path, header, rows):
    new = not os.path.exists(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(header)
        w.writerows(rows)


def main():
    os.makedirs(DATA, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = discover()
    rows = snapshot(ids)
    if len(rows) < 0.8 * len(ids):
        print(f"warning: only {len(rows)}/{len(ids)} games returned (rate limited?)", file=sys.stderr)
    p = [r[1] for r in rows]
    append(os.path.join(DATA, "totals.csv"),
           ["ts", "games_tracked", "total_playing", "top10", "top100", "top500"],
           [[ts, len(rows), sum(p), sum(p[:10]), sum(p[:100]), sum(p[:500])]])
    append(os.path.join(DATA, "games", ts[:7] + ".csv"),
           ["ts", "universe_id", "playing", "visits", "favorites", "genre", "name"],
           [[ts, *r] for r in rows[:500]])
    print(f"{ts}: {len(rows)} games, {sum(p):,} playing (top500 {sum(p[:500]):,})")


if __name__ == "__main__":
    main()
