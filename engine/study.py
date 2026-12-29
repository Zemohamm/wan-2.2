"""Viral against regular Shorts on the same searches, with the viral ones' top comments.
    python3 study.py NAME "query" ["query" ...]   -> study/NAME.json and a summary
Viral: 500K+ views. Regular: under 20K, at least 3 days old. Comment authors are not kept."""
import datetime, json, re, statistics, sys, urllib.parse
from pathlib import Path
import ytpush as y

name, queries = sys.argv[1], sys.argv[2:]
a = y.access(name)
get = lambda path, **p: y.call(f"{y.API}/{path}?" + urllib.parse.urlencode(p), headers=a)[2]["items"]
now = datetime.datetime.now(datetime.timezone.utc)
iso = lambda d: (now - datetime.timedelta(days=d)).strftime("%Y-%m-%dT%H:%M:%SZ")
ids = []
for q in queries:
    for order, extra in (("viewCount", dict(publishedAfter=iso(60))), ("date", dict(publishedBefore=iso(3), publishedAfter=iso(12)))):
        ids += [i["id"]["videoId"] for i in get("search", part="id", q=q, type="video", videoDuration="short", order=order,
                                                maxResults=40, relevanceLanguage="en", regionCode="US", **extra)]
ids = list(dict.fromkeys(ids))
rows = []
for k in range(0, len(ids), 50):
    for v in get("videos", part="snippet,statistics,contentDetails", id=",".join(ids[k:k + 50])):
        s, st = v["snippet"], v["statistics"]
        if s.get("defaultAudioLanguage", "en")[:2] != "en" or sum(c.isalpha() and ord(c) > 0x250 for c in s["title"]) > 2:
            continue
        m = re.match(r"PT(?:(\d+)M)?(?:(\d+)S)?", v["contentDetails"]["duration"])
        sec = int(m.group(1) or 0) * 60 + int(m.group(2) or 0) if m else 0
        n = int(st.get("viewCount", 0))
        rows.append(dict(id=v["id"], title=s["title"], seconds=sec, views=n, channel=s["channelTitle"],
                         likeRate=round(100 * int(st.get("likeCount", 0)) / max(n, 1), 2),
                         commentRate=round(100 * int(st.get("commentCount", 0)) / max(n, 1), 3)))
viral = sorted([r for r in rows if r["views"] >= 500_000], key=lambda r: -r["views"])[:30]
regular = [r for r in rows if r["views"] < 20_000][:30]
for r in viral[:15] if __import__("os").environ.get("COMMENTS") else []:
    try:
        cs = get("commentThreads", part="snippet", videoId=r["id"], order="relevance", maxResults=12, textFormat="plainText")
        r["comments"] = [(c["snippet"]["topLevelComment"]["snippet"]["likeCount"],
                          c["snippet"]["topLevelComment"]["snippet"]["textDisplay"][:160].replace("\n", " ")) for c in cs]
    except (Exception, SystemExit):
        r["comments"] = []
Path("study").mkdir(exist_ok=True)
Path(f"study/{name}.json").write_text(json.dumps(dict(at=now.isoformat(), viral=viral, regular=regular), indent=1))


def summary(label, g):
    if not g:
        return print(label, "none")
    share = lambda f: f"{100 * sum(map(f, g)) // len(g)}%"
    med = lambda k: statistics.median(r[k] for r in g)
    print(f"{label} n={len(g)}: views {med('views'):,.0f}, length {med('seconds'):.0f}s, likes {med('likeRate')}%, comments {med('commentRate')}%, "
          f"title chars {statistics.median(len(r['title']) for r in g):.0f}, question {share(lambda r: '?' in r['title'])}, "
          f"emoji {share(lambda r: any(ord(c) > 0x2600 for c in r['title']))}, 3+ hashtags {share(lambda r: r['title'].count('#') >= 3)}, over 45s {share(lambda r: r['seconds'] > 45)}")


print("=====", name)
summary("VIRAL  ", viral)
summary("REGULAR", regular)
for r in viral[:10]:
    print(f"\n* {r['views']:,} | {r['seconds']}s | {r['title'][:90]}")
    for likes, text in sorted(r.get("comments", []), reverse=True)[:5]:
        print(f"    [{likes}] {text[:130]}")
