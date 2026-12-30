"""Algorithm lab: learn from measured Shorts which choices go with being pushed by YouTube.

    python lab.py add db.json source.jsonl [--fair ids.txt --topic horror]   # pull YouTube stats out of saved tool replies
    python lab.py report db.json [--topic horror]                             # what the numbers say, with luck filtered out
    python lab.py ours ours.json                                              # our own videos: music, sounds, characters, time

"Fair" videos come from searches sorted by date, so flops are in. Only those are used for the report: a list of hits
alone cannot show what makes a hit. The public data has no music, sound effect or retention figures, so those are
tested on our own videos, one change at a time. A pattern is a link, not proof of cause, and YouTube can change it.
"""
import argparse, json, re
from datetime import datetime, timezone
from math import comb
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
WORDS = {
    "says 'in this town/world'": r"in th(is|e) (roblox )?(town|world)", "never / don't rule": r"\b(never|don.?t|do not)\b", "question": r"\?", "mom, dad or grandparent": r"\b(mom|mum|dad|mother|father|grandma|grandpa)",
    "brother, sister or friend": r"\b(brother|sister|friend)", "names a time (3 AM, midnight)": r"\b\d+ ?(am|pm)\b|midnight", "Roblox": r"roblox", "part / episode number": r"\b(part|ep|episode) ?\d", "3+ hashtags": r"#.*#.*#",
    "monster or giant": r"monster|giant|demon|ghost|creature", "door, knock or call": r"door|knock|call|answer", "ending explained": r"ending|explained", "theory or secret": r"theory|secret|hidden|missed|detail",
    "Doctor Doom": r"doctor doom|dr\.? ?doom|\bdoom'?s?\b", "Tony Stark": r"stark|iron man|tony", "Thor or Loki": r"thor|loki", "Secret Wars / Battleworld": r"secret wars|battleworld", "a death": r"\b(die|dies|dead|death|kill|killed|survive)",
}


def secs(d):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", d); return sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def features(v):
    t = datetime.fromisoformat(v["publishedAt"].replace("Z", "+00:00")).astimezone(ET); s = secs(v["duration"]); h = t.hour
    f = {"length: " + ("under 30 s" if s < 30 else "30-44 s" if s < 45 else "45-59 s" if s < 60 else "1:00-1:29" if s < 90 else "1:30-3:00"),
         "posted: " + ("12-6 AM" if h < 6 else "6 AM-12 PM" if h < 12 else "12-3 PM" if h < 15 else "3-6 PM" if h < 18 else "6 PM-12 AM") + " ET"}
    return f | {k for k, r in WORDS.items() if re.search(r, v["title"], re.I)}


def chance(a, n, b, m):                                             # Fisher: how often luck alone gives a gap this big
    N, K = n + m, a + b; p = lambda x: comb(K, x) * comb(N - K, n - x) / comb(N, n); q = p(a)
    return min(1, sum(p(x) for x in range(max(0, n - (N - K)), min(n, K) + 1) if p(x) <= q * 1.0000001))


def add(db, source, fair, topic):
    found = {}
    pat = re.compile(r'\{"id":"([\w-]{11})","title":"((?:[^"\\]|\\.)*)","channelId":"([\w-]+)","publishedAt":"([^"]+)","duration":"([^"]+)","viewCount":"(\d+)"\}')
    def walk(o):
        if isinstance(o, str):
            for i, t, c, p, d, n in pat.findall(o): found[i] = dict(title=json.loads(f'"{t}"'), channelId=c, publishedAt=p, duration=d, views=int(n))
        elif isinstance(o, dict): [walk(x) for x in o.values()]
        elif isinstance(o, list): [walk(x) for x in o]
    for line in open(source):
        if "viewCount" in line: walk(json.loads(line))
    now = datetime.now(timezone.utc).isoformat()[:16]
    for i, v in found.items():
        old = db.setdefault(i, {}); hist = old.get("history", [])
        if not hist or hist[-1][1] != v["views"]: hist.append([now, v["views"]])
        old.update(v, history=hist)
        if i in fair: old.update(fair=True, topic=topic)
    return len(found)


def report(db, topic):
    V = [v for v in db.values() if v.get("fair") and v["views"] > 0 and secs(v["duration"]) <= 180 and (not topic or v["topic"] == topic)]
    n = len(V); x = sorted(v["views"] for v in V); cut = max(10_000, x[int(n * .75)]); win = lambda v: v["views"] >= cut; W = sum(map(win, V))
    print(f"{topic or 'all'}: {n} fair videos. Middle one: {int(median(x)):,} views. 10K+: {sum(q >= 1e4 for q in x) / n:.0%}. 100K+: {sum(q >= 1e5 for q in x) / n:.0%}. 1M+: {sum(q >= 1e6 for q in x)} of {n}")
    band = sum(900 <= q <= 2000 for q in x); print(f"  stuck at 900-2,000 views: {band / n:.0%}; under 900: {sum(q < 900 for q in x) / n:.0%}")
    rows = []
    for k in sorted({k for v in V for k in features(v)}):
        a = [v for v in V if k in features(v)]; b = [v for v in V if k not in features(v)]
        if len(a) < 6 or len(b) < 6: continue
        wa, wb = sum(map(win, a)), sum(map(win, b)); rows.append((wa / len(a) - wb / len(b), k, len(a), wa / len(a), wb / len(b), chance(wa, len(a), wb, len(b)), median(v["views"] for v in a)))
    print(f"  a 'push' here = {cut:,}+ views ({W} videos). Tested {len(rows)} choices, so about {len(rows) * .05:.0f} would look real by luck.")
    for d, k, c, pa, pb, p, m in sorted(rows, reverse=True):
        print(f"  {'SOLID ' if p < .05 / len(rows) else 'likely' if p < .05 else '  ?   '} {k:32s} {pa:4.0%} pushed vs {pb:4.0%} without   n={c:<3d} middle {int(m):,}   luck {p:.2f}")


def ours(path):
    V = json.load(open(path)); print(len(V), "of our videos with 24 h views")
    for key in ("music", "sounds", "character", "length", "slot", "opening"):
        g = {}
        for v in V:
            if v.get("views24") is not None and v.get(key): g.setdefault(v[key], []).append(v["views24"])
        print(" ", key, {k: f"{int(median(q)):,} (n={len(q)}{'' if len(q) >= 5 else ', too few'})" for k, q in g.items()} or "nothing logged yet")
    notes = Path(path).with_name("lessons.md")
    if notes.exists(): print("\n" + notes.read_text())


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("do", choices=["add", "report", "ours"]); a.add_argument("db"); a.add_argument("source", nargs="?"); a.add_argument("--fair"); a.add_argument("--topic"); a = a.parse_args()
    if a.do == "ours": ours(a.db)
    else:
        db = json.loads(Path(a.db).read_text()) if Path(a.db).exists() else {}
        if a.do == "add":
            print(add(db, a.source, set(re.findall(r"[\w-]{11}", open(a.fair).read())) if a.fair else set(), a.topic), "read;", len(db), "in the lab"); Path(a.db).write_text(json.dumps(db, indent=0, ensure_ascii=False))
        else: report(db, a.topic)
