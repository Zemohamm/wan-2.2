"""Keep native Studio reports exactly as sent, and grade DISTRIBUTION and RETENTION separately.
python3 ingest.py save TRANSCRIPT.jsonl "First words" NAME    python3 ingest.py grade"""
import json, re, sys
from pathlib import Path
here = Path(__file__).resolve().parent; nat = here / "data/native"

def save(transcript, start, name):
    best = None
    for line in open(transcript, errors="ignore"):
        if start not in line: continue
        def walk(o):
            nonlocal best
            if isinstance(o, str):
                if o.lstrip().startswith(start) and len(o) > len(best or ""): best = o
            elif isinstance(o, dict): [walk(v) for v in o.values()]
            elif isinstance(o, list): [walk(v) for v in o]
        walk(json.loads(line))
    if best: (nat / name).write_text(best); print(name, len(best), "characters,", best.count("\n"), "lines saved")
    else: print("NOT FOUND:", start)

def grade():
    feed = {}
    for f in nat.glob("*interactions*.txt"):
        for m in re.finditer(r"\[([\w-]{11})\] (.*)", f.read_text()):
            s = re.search(r"Shorts feed:([\d,]+) \(([\d.]+)%\)", m.group(2))
            feed[m.group(1)] = int(s.group(1).replace(",", "")) if s else 0
    names = {}
    for p in (here / "data/videos").glob("*.json"):
        d = json.loads(p.read_text()); names[p.stem] = d.get("title", "")
    rows = [l.split("|") for l in (nat / "studio-2026-12-28.tsv").read_text().splitlines() if l.startswith("marvelchan|") and l.endswith("public")]
    for vid, n in sorted(feed.items(), key=lambda kv: -kv[1]):
        t = names.get(vid, "")
        words = lambda s: set(re.findall(r"[a-z]{4,}", s.lower()))
        row = max(rows, key=lambda r: (len(words(r[1]) & words(t)) / max(1, len(words(r[1]))), len(words(r[1]) & words(t))), default=None)
        if not row or len(words(row[1]) & words(t)) < 2: continue
        stayed, pct = float(row[6]), float(row[5])
        dist = "reached" if n >= 1000 else "tested" if n >= 100 else "hardly shown"
        ret = "too few" if n < 50 else "strong" if stayed >= 60 and pct >= 65 else "weak hook" if stayed < 45 else "weak middle" if pct < 50 else "ok"
        print(f"{dist:12} feed {n:>5} | {ret:11} stayed {stayed:.0f}% watched {pct:.0f}% | {t[:48]}")

if __name__ == "__main__":
    save(*sys.argv[2:5]) if sys.argv[1] == "save" else grade()
