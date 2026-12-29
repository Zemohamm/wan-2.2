"""Learning loop. Data lives in data/videos/<id>.json (dated, versioned snapshots).
  loop.py collect                       public numbers for every video on every signed-in channel
  loop.py add ID source=studio k=v ...  numbers from a native screen (reach, stayed_pct, avd_s, drop_s, shares, comments, subs, follows)
  loop.py note ID evidence=.. guess=.. experiment=.. outcome=..     diagnosis; evidence and guess stay separate
  loop.py report                        winners and losers against the same channel at the same age"""
import datetime as dt, json, statistics, sys, urllib.parse
from pathlib import Path
import ytpush as y

HERE = Path(__file__).resolve().parent
DB = HERE / "data/videos"; DB.mkdir(parents=True, exist_ok=True)
NOW = dt.datetime.now(dt.timezone.utc)
CHANNELS = ["marvelchan", "storychan", "horrorchan", "whatif"]
band = lambda h: "2h" if h < 12 else "24h" if h < 96 else "7d" if h < 336 else "late"
load = lambda i: json.loads((DB / f"{i}.json").read_text()) if (DB / f"{i}.json").exists() else {"id": i, "snapshots": [], "notes": []}
save = lambda v: (DB / f"{v['id']}.json").write_text(json.dumps(v, indent=1))
num = lambda x: float(x) if x.replace(".", "", 1).isdigit() else x

def collect():
    for name in CHANNELS:
        try:
            a = y.access(name)
            get = lambda p, **q: y.call(f"{y.API}/{p}?" + urllib.parse.urlencode(q), headers=a)[2]["items"]
            up = get("channels", part="contentDetails", mine="true")[0]["contentDetails"]["relatedPlaylists"]["uploads"]
            ids = [i["contentDetails"]["videoId"] for i in get("playlistItems", part="contentDetails", playlistId=up, maxResults=50)]
            n = 0
            for x in get("videos", part="snippet,status,statistics", id=",".join(ids)) if ids else []:
                if x["status"]["privacyStatus"] != "public":
                    continue
                t = x["status"].get("publishAt") or x["snippet"]["publishedAt"]
                age = (NOW - dt.datetime.fromisoformat(t.replace("Z", "+00:00"))).total_seconds() / 3600
                v = load(x["id"]); v.update(channel=name, channelId=x["snippet"]["channelId"], title=x["snippet"]["title"], published=t)
                s = x["statistics"]
                v["snapshots"].append(dict(at=NOW.isoformat(timespec="seconds"), age_h=round(age, 1), source="youtube-api",
                                           views=int(s.get("viewCount", 0)), likes=int(s.get("likeCount", 0)), comments=int(s.get("commentCount", 0))))
                save(v); n += 1
            print(name, n, "public videos saved")
        except Exception as e:  # a channel not signed in must not stop the others
            print(name, "NOT READ:", str(e)[:100])

def report():
    rows = {}
    for f in DB.glob("*.json"):
        v = json.loads(f.read_text())
        for s in v["snapshots"]:
            if "views" in s and "age_h" in s:
                rows.setdefault((v.get("channel"), band(s["age_h"])), {})[v["id"]] = (s["views"], v.get("title", v["id"]))
    for (ch, b), d in sorted(rows.items(), key=str):
        med = statistics.median(x[0] for x in d.values())
        r = sorted(d.items(), key=lambda kv: -kv[1][0])
        print(f"{ch} at {b}: {len(d)} videos, median {med:.0f}" + ("  (too few to judge)" if len(d) < 5 else ""))
        for vid, (views, title) in r[:2] + (r[-2:] if len(r) > 3 else []):
            print(f"   {views:>6}  {vid}  {title[:55]}")

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "collect": collect()
    elif cmd == "report": report()
    else:
        v = load(sys.argv[2]); kv = {k: num(x) for k, x in (a.split("=", 1) for a in sys.argv[3:])}
        v["snapshots" if cmd == "add" else "notes"].append(dict(at=NOW.isoformat(timespec="seconds"), **kv)); save(v)

# After every report: which title and hook shapes are winning, and what to suggest (patterns.py).
if __name__ == "__main__" and sys.argv[1:2] == ["report"]:
    import patterns
    patterns.run()
