"""What do the first frames of the most-viewed Shorts look like?  covers.py "search" ["search" ...]
Click rates of other channels are private; views are the nearest public sign."""
import datetime as dt, json, sys, time, urllib.parse, urllib.request, re, concurrent.futures as cf
import ytpush as y, watch as w
a = y.access("horrorchan")
get = lambda p, **q: y.call(f"{y.API}/{p}?" + urllib.parse.urlencode(q), headers=a)[2]["items"]
since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
ids = [i["id"]["videoId"] for q in sys.argv[1:] for i in get("search", part="id", q=q, type="video", videoDuration="short", order="viewCount", publishedAfter=since, maxResults=15, relevanceLanguage="en", regionCode="US")]
vs = sorted(get("videos", part="snippet,statistics", id=",".join(list(dict.fromkeys(ids))[:50])), key=lambda v: -int(v["statistics"].get("viewCount", 0)))[:12]
ASK = ("Look only at the very first frame of this video. Answer as JSON with keys: subject (what fills the frame), face_closeup (true/false), "
       "creature_visible (true/false), text_on_screen (exact words or empty), text_words (number), text_position (top/middle/bottom/none), brightness (dark/medium/bright).")

def one(v):
    for k in range(3):
        body = {"model": w.MODELS[k % len(w.MODELS)], "messages": [{"role": "user", "content": [{"type": "text", "text": ASK},
                {"type": "image_url", "image_url": {"url": "https://www.youtube.com/watch?v=" + v["id"]}}]}]}
        try:
            r = urllib.request.Request(w.URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "study-client"})
            with urllib.request.urlopen(r, timeout=180) as x:
                t = json.load(x)["choices"][0]["message"]["content"]
            d = json.loads(re.search(r"\{.*\}", t, re.S).group(0))
            return dict(id=v["id"], views=int(v["statistics"]["viewCount"]), title=v["snippet"]["title"], **d)
        except Exception:
            time.sleep(15)

with cf.ThreadPoolExecutor(4) as p:
    rows = [r for r in p.map(one, vs) if r]
json.dump(rows, open("covers.json", "w"), indent=1)
for r in rows:
    print(r["views"], "| face", r.get("face_closeup"), "| creature", r.get("creature_visible"), "|", r.get("brightness"), "|", r.get("text_position"), repr(r.get("text_on_screen", ""))[:45], "|", str(r.get("subject"))[:60])
n = len(rows)
print(f"{n} read: face close-up {sum(bool(r.get('face_closeup')) for r in rows)}, creature {sum(bool(r.get('creature_visible')) for r in rows)}, has text {sum(bool(r.get('text_on_screen')) for r in rows)}")
