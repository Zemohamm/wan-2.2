"""Morning idea radar: fresh Shorts that are pulling big numbers in our topics, fastest first.
python3 radar.py  -> prints and saves data/radar.json. Uses 6 of the free daily searches."""
import datetime as dt, json, re, urllib.parse
from pathlib import Path
import ytpush as y

QUERIES = {"marvelchan": ["avengers doomsday", "doctor doom secret", "marvel theory", "dc movie explained"],
           "horror": ["scary story animation", "horror story shorts"]}
a = y.access("marvelchan")
get = lambda p, **q: y.call(f"{y.API}/{p}?" + urllib.parse.urlencode(q), headers=a)[2]["items"]
now = dt.datetime.now(dt.timezone.utc)
since = (now - dt.timedelta(days=4)).strftime("%Y-%m-%dT%H:%M:%SZ")
out = {}
for channel, qs in QUERIES.items():
    ids = [i["id"]["videoId"] for q in qs for i in get("search", part="id", q=q, type="video", videoDuration="short", order="viewCount", publishedAfter=since, maxResults=15, relevanceLanguage="en", regionCode="US")]
    rows = []
    for v in get("videos", part="snippet,statistics", id=",".join(list(dict.fromkeys(ids))[:50])):
        s, views = v["snippet"], int(v["statistics"].get("viewCount", 0))
        hours = max(1, (now - dt.datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00"))).total_seconds() / 3600)
        if len(re.findall(r"[A-Za-z]", s["title"])) > 10:  # English-letter titles only
            rows.append(dict(id=v["id"], views=views, per_hour=round(views / hours), title=s["title"][:90]))
    out[channel] = sorted(rows, key=lambda r: -r["per_hour"])[:12]
    print(f"== {channel}: fastest fresh Shorts (views per hour | views | title)")
    for r in out[channel]:
        print(f"{r['per_hour']:>8} {r['views']:>9}  {r['title']}")
Path(__file__).resolve().parent.joinpath("data/radar.json").write_text(json.dumps(dict(at=now.isoformat(timespec="seconds"), **out), indent=1))
