"""Experiment: Wikipedia pageviews before release -> US opening weekend (3-day, $M).
Opening figures typed from memory of public reports; treat as +/- a few %. Paper only."""
import json, math, statistics, urllib.request, urllib.parse, datetime as dt, sys, time

UA = {"User-Agent": "edge-experiments/0.1 (https://github.com/actions; research script) python-urllib"}
FILMS = [  # wiki title, release date (US), opening 3-day $M
("The Super Mario Bros. Movie","2023-04-05",146.4),("Guardians of the Galaxy Vol. 3","2023-05-05",118.4),
("Fast X","2023-05-19",67.0),("The Little Mermaid (2023 film)","2023-05-26",95.6),
("Spider-Man: Across the Spider-Verse","2023-06-02",120.7),("Transformers: Rise of the Beasts","2023-06-09",61.0),
("The Flash (film)","2023-06-16",55.0),("Elemental (2023 film)","2023-06-16",29.6),
("Indiana Jones and the Dial of Destiny","2023-06-30",60.4),("Barbie (film)","2023-07-21",162.0),
("Oppenheimer (film)","2023-07-21",82.5),("Teenage Mutant Ninja Turtles: Mutant Mayhem","2023-08-02",28.0),
("Blue Beetle (film)","2023-08-18",25.0),("The Nun II","2023-09-08",32.6),
("Five Nights at Freddy's (film)","2023-10-27",80.0),("The Marvels","2023-11-10",46.1),
("The Hunger Games: The Ballad of Songbirds & Snakes","2023-11-17",44.6),("Wonka (film)","2023-12-15",39.0),
("Aquaman and the Lost Kingdom","2023-12-22",27.7),("Dune: Part Two","2024-03-01",82.5),
("Godzilla x Kong: The New Empire","2024-03-29",80.0),("Kingdom of the Planet of the Apes","2024-05-10",56.5),
("Furiosa: A Mad Max Saga","2024-05-24",26.3),("Bad Boys: Ride or Die","2024-06-07",56.5),
("Inside Out 2","2024-06-14",154.2),("Despicable Me 4","2024-07-03",75.0),("Twisters (film)","2024-07-19",81.3),
("Deadpool & Wolverine","2024-07-26",211.4),("Alien: Romulus","2024-08-16",42.0),
("Beetlejuice Beetlejuice","2024-09-06",111.0),("Joker: Folie à Deux","2024-10-04",37.7),
("Venom: The Last Dance","2024-10-25",51.0),("Wicked (2024 film)","2024-11-22",112.5),
("Gladiator II","2024-11-22",55.5),("Moana 2","2024-11-27",139.8),("Mufasa: The Lion King","2024-12-20",35.4),
("Sonic the Hedgehog 3 (film)","2024-12-20",60.1),("Captain America: Brave New World","2025-02-14",88.8),
("A Minecraft Movie","2025-04-04",162.8),("Sinners (2025 film)","2025-04-18",48.0),("Thunderbolts*","2025-05-02",74.3),
("Lilo & Stitch (2025 film)","2025-05-23",146.0),("Mission: Impossible – The Final Reckoning","2025-05-23",64.0),
("How to Train Your Dragon (2025 film)","2025-06-13",84.0),("F1 (film)","2025-06-27",57.0),
("Jurassic World Rebirth","2025-07-02",92.0),("Superman (2025 film)","2025-07-11",125.0),
("The Fantastic Four: First Steps","2025-07-25",117.6),("Weapons (2025 film)","2025-08-08",43.5),
]
UPCOMING = [("Avengers: Doomsday","2026-12-18"),("Dune: Part Three","2026-12-18")]

def get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception as e:
            print("ERR", getattr(e, "code", None), url[:120], flush=True)
            if getattr(e, "code", None) in (403, 404): return None
            time.sleep(2 * (i + 1))
    return None

def resolve(title):
    q = urllib.parse.urlencode({"action":"query","titles":title,"redirects":1,"format":"json"})
    d = get("https://en.wikipedia.org/w/api.php?" + q)
    if not d: return title
    for p in d.get("query", {}).get("pages", {}).values():
        if "missing" not in p: return p["title"]
    return None

def views(title, start, end):
    t = urllib.parse.quote(title.replace(" ", "_"), safe="")
    url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
           f"{t}/daily/{start:%Y%m%d}/{end:%Y%m%d}")
    d = get(url)
    return sum(i["views"] for i in d["items"]) if d and d.get("items") else None

def window(rel, a, b):
    r = dt.date.fromisoformat(rel); return r - dt.timedelta(days=a), r - dt.timedelta(days=b)

def fit(xs, ys):
    mx, my = statistics.mean(xs), statistics.mean(ys)
    b = sum((x-mx)*(y-my) for x, y in zip(xs, ys)) / sum((x-mx)**2 for x in xs)
    return my - b*mx, b

out = ["# Wikipedia pageviews -> opening weekend", f"run {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC", ""]
rows = []
for title, rel, gross in FILMS:
    t = resolve(title)
    if not t: out.append(f"- missing article: {title}"); continue
    w1 = views(t, *window(rel, 7, 1)); w2 = views(t, *window(rel, 14, 8))
    if w1 and w2: rows.append((t, rel, gross, w1, w2))
    else: out.append(f"- no views: {t}")
    print(t, w1, w2, flush=True); time.sleep(0.2)

out.append(f"\nfilms used: {len(rows)}\n")
res = {}
for name, idx in (("days -7..-1", 3), ("days -14..-8", 4)):
    xs = [math.log(r[idx]) for r in rows]; ys = [math.log(r[2]) for r in rows]
    a, b = fit(xs, ys)
    pred = [a + b*x for x in xs]
    ss = sum((y-p)**2 for y, p in zip(ys, pred)); st = sum((y-statistics.mean(ys))**2 for y in ys)
    loo = []
    for i in range(len(rows)):
        a2, b2 = fit(xs[:i]+xs[i+1:], ys[:i]+ys[i+1:])
        loo.append(abs(math.exp(a2+b2*xs[i]) / rows[i][2] - 1))
    base = [abs(math.exp(statistics.mean(ys[:i]+ys[i+1:])) / rows[i][2] - 1) for i in range(len(rows))]
    res[idx] = (a, b, statistics.median(loo))
    out += [f"## {name}", f"log(open$M) = {a:.3f} + {b:.3f}*log(views)  R2={1-ss/st:.2f}",
            f"leave-one-out median abs error {statistics.median(loo):.0%} (no-info baseline {statistics.median(base):.0%}); "
            f"within 20%: {sum(e<0.2 for e in loo)}/{len(loo)}", ""]
out.append("| film | release | open $M | views -7..-1 | views -14..-8 |\n|---|---|---|---|---|")
out += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]:,} | {r[4]:,} |" for r in rows]
out.append("\n## Upcoming (uses whatever window has data so far)")
today = dt.date.today()
for title, rel in UPCOMING:
    t = resolve(title) or title
    for idx, (a_, b_) in ((4, (14, 8)), (3, (7, 1))):
        s, e = window(rel, a_, b_)
        if e >= today: continue
        v = views(t, s, e)
        if v:
            a, b, err = res[idx]
            out.append(f"- {t} ({rel}) window -{a_}..-{b_}: {v:,} views -> predicted opening ${math.exp(a+b*math.log(v)):.0f}M (typical miss {err:.0%})")
    out.append(f"  - {t}: views last 10 days = {views(t, today-dt.timedelta(days=10), today-dt.timedelta(days=1))}")
import os; os.makedirs(os.path.dirname(sys.argv[1]), exist_ok=True); open(sys.argv[1], "w").write("\n".join(out) + "\n")
print("\n".join(out[:20]))
