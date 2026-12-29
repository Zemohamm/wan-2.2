"""How the fastest fresh winners are BUILT (first seconds, picture, sound, pacing). Reads data/radar.json.
python3 hooks.py [channel] [n]   saves data/hooks.json; each video is watched once."""
import json, sys, watch as w
from pathlib import Path
here = Path(__file__).resolve().parent
ch, n = (sys.argv[1] if len(sys.argv) > 1 else "marvelchan"), int(sys.argv[2]) if len(sys.argv) > 2 else 4
out = here / "data/hooks.json"
done = json.loads(out.read_text()) if out.exists() else {}
w.ASK += " Also add keys: first_frame (exactly what fills frame 1 and any words on it), motion (what moves in the first 2 seconds), shots_in_first_5s (number), text_hook (words shown)."
for r in json.loads((here / "data/radar.json").read_text())[ch][:n]:
    if r["id"] not in done:
        done[r["id"]] = dict(channel=ch, views=r["views"], title=r["title"], **w.watch(r["id"]))
        out.write_text(json.dumps(done, indent=1))
    d = done[r["id"]]
    print(f"\n== {d['views']:,} | {d['title'][:60]}")
    for k in ("first_frame", "motion", "hook", "shots_in_first_5s", "cut_every_s", "voice", "music", "sfx", "captions", "ending", "why_watch", "failed", "cannot"):
        if k in d: print(f"  {k}: {str(d[k])[:170]}")
