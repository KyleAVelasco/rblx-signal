#!/usr/bin/env python3
"""Turn collected snapshots into a plain-language RBLX nowcast.

  python3 analyze.py            -> prints report and writes data/report.md

Signal logic (deliberately simple):
  1. Daily average of total concurrent players (CCU) across tracked games.
  2. Quarter-to-date (QTD) average CCU vs the same days of the prior quarter
     (and prior year, once a year of data exists).
  3. Implied DAU = QTD avg CCU x (DAU / avg CCU) from the last fully covered
     reported quarter. Needs one full quarter of data to calibrate.
  4. Monetization-mix check: share of CCU in the top 10 games. Viral hits that
     pull players from evergreen games have monetized worse in 2026, so a high
     top-10 share is flagged as a bookings risk even if CCU is up.
"""
import csv, os
from collections import defaultdict
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")


def quarter(d):
    return f"{d.year}Q{(d.month - 1) // 3 + 1}"


def qstart(q):
    y, n = int(q[:4]), int(q[-1])
    return date(y, 3 * (n - 1) + 1, 1)


def prev_q(q, back=1):
    y, n = int(q[:4]), int(q[-1]) - back
    while n < 1:
        y, n = y - 1, n + 4
    return f"{y}Q{n}"


def load_daily():
    day = defaultdict(list)
    top10 = defaultdict(list)
    with open(os.path.join(DATA, "totals.csv")) as f:
        for r in csv.DictReader(f):
            d = date.fromisoformat(r["ts"][:10])
            day[d].append(int(r["total_playing"]))
            if r.get("top10"):
                top10[d].append(int(r["top10"]) / int(r["total_playing"]))
    avg = {d: sum(v) / len(v) for d, v in day.items()}
    share = {d: sum(v) / len(v) for d, v in top10.items()}
    return avg, share


def load_reported():
    with open(os.path.join(DATA, "reported_quarters.csv")) as f:
        return {r["quarter"]: r for r in csv.DictReader(f)}


def q_avg(avg, q, max_day_of_q=None):
    s = qstart(q)
    vals = [v for d, v in avg.items() if quarter(d) == q and
            (max_day_of_q is None or (d - s).days <= max_day_of_q)]
    return (sum(vals) / len(vals), len(vals)) if vals else (None, 0)


def main():
    avg, share = load_daily()
    rep = load_reported()
    if not avg:
        print("no data yet")
        return
    last = max(avg)
    q = quarter(last)
    day_of_q = (last - qstart(q)).days
    cur, n = q_avg(avg, q)
    lines = [f"# RBLX player-count signal ({last.isoformat()})", "",
             f"- Days of data: {len(avg)} (first {min(avg).isoformat()})",
             f"- {q} to date: avg {cur/1e6:.2f}M concurrent players over {n} days"]

    for label, back in (("prior quarter", 1), ("prior year", 4)):
        pq = prev_q(q, back)
        p, pn = q_avg(avg, pq, day_of_q)
        if p and pn >= 0.7 * n:
            lines.append(f"- vs same days of {label} ({pq}): {100*(cur/p-1):+.1f}%")
        else:
            lines.append(f"- vs {label} ({pq}): not enough data yet")

    # Calibrate DAU/CCU on the latest reported quarter we fully covered.
    ratio = None
    for rq in sorted(rep, reverse=True):
        r = rep[rq]
        a, an = q_avg(avg, rq)
        if r["dau_m"] and a and an >= 75:
            ratio = float(r["dau_m"]) * 1e6 / a
            lines.append(f"- Calibration from {rq}: DAU = {ratio:.1f} x avg CCU")
            break
    if ratio:
        lines.append(f"- **Implied {q} DAU: {cur*ratio/1e6:.0f}M**")
        pr = rep.get(prev_q(q))
        if pr and pr["dau_m"]:
            lines.append(f"  (last reported {prev_q(q)}: {pr['dau_m']}M)")
    else:
        lines.append("- Implied DAU: needs one full quarter of data to calibrate")

    if share:
        s_now = sum(v for d, v in share.items() if quarter(d) == q) / max(1, sum(1 for d in share if quarter(d) == q))
        flag = "high, viral-hit heavy, bookings risk" if s_now > 0.45 else "normal"
        lines.append(f"- Top-10 games' share of players: {100*s_now:.0f}% ({flag})")

    lines += ["", "Not financial advice. Small sample; treat as one input, not a trade signal."]
    out = "\n".join(lines)
    print(out)
    with open(os.path.join(DATA, "report.md"), "w") as f:
        f.write(out + "\n")


if __name__ == "__main__":
    main()
