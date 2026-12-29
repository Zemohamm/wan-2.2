"""python3 yfind.py "query" ... -> top YouTube results by views (free official search)."""
import sys, urllib.parse, ytpush as y
a = y.access("marvelchan")
get = lambda path, **p: y.call(f"{y.API}/{path}?" + urllib.parse.urlencode(p), headers=a)[2]["items"]
ids = [i["id"]["videoId"] for q in sys.argv[1:] for i in get("search", part="snippet", q=q, type="video", maxResults=20)]
vs = get("videos", part="snippet,statistics,contentDetails", id=",".join(list(dict.fromkeys(ids))[:50]))
for v in sorted(vs, key=lambda v: -int(v["statistics"].get("viewCount", 0)))[:14]:
    s = v["snippet"]
    print(v["statistics"].get("viewCount"), v["id"], v["contentDetails"]["duration"], s["channelTitle"][:25], "|", s["title"][:70], s["publishedAt"][:10])
