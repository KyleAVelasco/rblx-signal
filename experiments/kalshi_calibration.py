"""Experiment: are Kalshi prices calibrated? For recently settled markets in chosen series,
take the quote N hours before close and compare implied odds with outcomes. Read-only public API. Paper only."""
import json, math, sys, time, urllib.request, urllib.parse, datetime as dt, collections

BASE = "https://api.elections.kalshi.com/trade-api/v2"
SERIES = ["KXHIGHNY","KXHIGHCHI","KXHIGHMIA","KXHIGHAUS","KXHIGHDEN",
          "KXAAAGASD","KXAAAGASW","KXNETFLIXRANKSHOW","KXCPI","KXFEDDECISION","KXALBUMEQUIV"]
PER_SERIES = int(sys.argv[2]) if len(sys.argv) > 2 else 300
HOURS = [24, 6, 2]
if len(sys.argv) > 3: SERIES = sys.argv[3].split(",")
if len(sys.argv) > 4: HOURS = [int(h) for h in sys.argv[4].split(",")]
calls = 0

def get(path, params=None):
    global calls
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    for i in range(5):
        try:
            calls += 1; time.sleep(0.25)
            with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/json"}), timeout=30) as r:
                return json.load(r)
        except Exception as e:
            c = getattr(e, "code", None)
            print("ERR", c, url[:120], flush=True)
            if c in (400, 401, 403, 404): return None
            time.sleep(5 * (i + 1) if c == 429 else 1.5 * (i + 1))
    return None

def cents(v):
    if v is None: return None
    if isinstance(v, str): v = float(v); return v * 100 if v <= 1 else v
    return float(v)

def quote(c, side):
    d = c.get(side) or {}
    v = d.get("close")
    if v is None and d.get("close_dollars") is not None: v = float(d["close_dollars"]) * 100
    return cents(v)

def markets(series):
    out, cur = [], None
    for path in ("/markets", "/historical/markets"):
        cur = None
        while len(out) < PER_SERIES:
            p = {"series_ticker": series, "status": "settled", "limit": 200}
            if path == "/historical/markets": p.pop("status")
            if cur: p["cursor"] = cur
            d = get(path, p)
            if not d: break
            out += [m for m in d.get("markets", []) if m.get("result") in ("yes", "no")]
            cur = d.get("cursor")
            if not cur: break
        if out: break
    return out[:PER_SERIES]

def ts(s): return int(dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())

rows, counts = [], {}
for s in SERIES:
    ms = markets(s); counts[s] = len(ms); print(s, len(ms), flush=True)
    for m in ms:
        close = ts(m["close_time"])
        d = get(f"/series/{s}/markets/{m['ticker']}/candlesticks",
                {"start_ts": close - (max(HOURS)+2)*3600, "end_ts": close, "period_interval": 60})
        if d is None:
            d = get(f"/historical/markets/{m['ticker']}/candlesticks",
                    {"start_ts": close - (max(HOURS)+2)*3600, "end_ts": close, "period_interval": 60})
        cs = (d or {}).get("candlesticks") or []
        for h in HOURS:
            target = close - h*3600
            prior = [c for c in cs if c.get("end_period_ts", 0) <= target]
            if not prior: continue
            c = prior[-1]; bid, ask = quote(c, "yes_bid"), quote(c, "yes_ask")
            if bid is None or ask is None or ask <= 0 or ask - bid > 20: continue
            rows.append((s, h, bid, ask, 1 if m["result"] == "yes" else 0))

def fee(p):  # Kalshi taker fee per contract in cents, p in cents
    return math.ceil(7 * (p/100) * (1 - p/100) * 100) / 100 * 1  # ~0.07*P*(1-P)$ -> cents

def fee_c(p): return math.ceil(0.07 * (p/100) * (1 - p/100) * 100)  # cents, rounded up

out = ["# Kalshi calibration check", f"run {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC, API calls {calls}", "",
       "markets per series: " + ", ".join(f"{k}={v}" for k, v in counts.items()), ""]
BUCKETS = [(0,5),(5,10),(10,20),(20,35),(35,50),(50,65),(65,80),(80,90),(90,95),(95,101)]
def family(s): return "Temps" if s.startswith("KXHIGH") else s
fams = sorted({family(r[0]) for r in rows})
for h in HOURS:
    out.append(f"## {h}h before close")
    for f in ["ALL"] + fams:
        sel = [r for r in rows if r[1] == h and (f == "ALL" or family(r[0]) == f)]
        if len(sel) < 30: continue
        out.append(f"### {f} (n={len(sel)})\n| mid bucket | n | avg mid | actual yes | gap |\n|---|---|---|---|---|")
        for lo, hi in BUCKETS:
            b = [r for r in sel if lo <= (r[2]+r[3])/2 < hi]
            if len(b) < 10: continue
            mid = sum((r[2]+r[3])/2 for r in b)/len(b); act = 100*sum(r[4] for r in b)/len(b)
            out.append(f"| {lo}-{hi} | {len(b)} | {mid:.1f} | {act:.1f} | {act-mid:+.1f} |")
        # paper strategies, paying the ask plus taker fee, 1 contract each
        for name, cond, side in (("buy NO on longshots (YES mid 3-15)", lambda r: 3 <= (r[2]+r[3])/2 < 15, "no"),
                                 ("buy YES on favorites (YES mid 85-97)", lambda r: 85 <= (r[2]+r[3])/2 < 97, "yes"),
                                 ("buy YES on longshots (YES mid 3-15)", lambda r: 3 <= (r[2]+r[3])/2 < 15, "yes"),
                                 ("buy YES on mid favorites (YES mid 50-85)", lambda r: 50 <= (r[2]+r[3])/2 < 85, "yes"),
                                 ("buy NO on mid underdogs (YES mid 20-50)", lambda r: 20 <= (r[2]+r[3])/2 < 50, "no")):
            t = [r for r in sel if cond(r)]
            if len(t) < 10: continue
            pnl = 0
            for s_, h_, bid, ask, y in t:
                cost = ask if side == "yes" else 100 - bid
                win = y if side == "yes" else 1 - y
                pnl += 100*win - cost - fee_c(cost)
            wins = sum((r[4] if side == "yes" else 1 - r[4]) for r in t)
            exp = sum(((r[2]+r[3])/200 if side == "yes" else 1 - (r[2]+r[3])/200) for r in t)
            z = (wins - exp) / max(1e-9, math.sqrt(sum(((r[2]+r[3])/200)*(1-(r[2]+r[3])/200) for r in t)))
            out.append(f"- {name}: wins {wins}/{len(t)} vs {exp:.1f} implied (z={z:+.1f})")
            out.append(f"- {name}: n={len(t)}, P&L {pnl/100:+.2f}$ on ${sum((r[3] if side=='yes' else 100-r[2]) for r in t)/100:.0f} staked, avg {pnl/len(t):+.1f}c/contract")
        out.append("")
import os; os.makedirs(os.path.dirname(sys.argv[1]), exist_ok=True); open(sys.argv[1], "w").write("\n".join(out) + "\n")
print("\n".join(out[:60]))
