"""One check per platform, plus "is the topic trending right now?".
    voice-venv/bin/python engine/platforms.py youtube|instagram NAME meta.json video.mp4
meta.json: title, searchQuery, description, and for Instagram "caption".
MUST lines stop the upload; TRY lines are things to improve. Sources are third-party guides and our own
numbers, except Instagram's originality and AI-label rules. None of this promises views."""
import datetime, json, re, sys, urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def trending(name, query):
    """Videos on this search from the last 7 days, counted on YouTube (Instagram gives no such search)."""
    import ytpush as y
    a = y.access(name)
    after = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    p = dict(part="id", q=query, type="video", order="viewCount", maxResults=25, publishedAfter=after, relevanceLanguage="en", regionCode="US")
    ids = [i["id"]["videoId"] for i in y.call(f"{y.API}/search?" + urllib.parse.urlencode(p), headers=a)[2]["items"]]
    if not ids:
        return 0, 0
    views = [int(v["statistics"].get("viewCount", 0)) for v in y.call(f"{y.API}/videos?part=statistics&id={','.join(ids)}", headers=a)[2]["items"]]
    return sum(x >= 100_000 for x in views), max(views)


def check(platform, meta, m, trend):
    """(must pass?, passed?, what) rows. m: viral.measure() of the video."""
    title, q = meta.get("title", ""), meta.get("searchQuery", "").lower()
    cap = meta.get("caption") or meta.get("description", "")
    words = lambda s: set(re.findall(r"[a-z0-9]+", s.lower()))
    hot, best = trend
    rows = [(True, hot >= 3, f"trending topic: {hot} videos on this search passed 100K in 7 days (best {best:,}); want 3+"),
            (True, m["firstWord"] <= 1.2 and m["firstCut"] <= 2, "starts talking at once and changes picture inside 2 s"),
            (True, m["seconds"] <= 180, "3 minutes or shorter"),
            (False, m["turns"] >= 2 and m["shotLongest"] <= 6, "a new turn around 7 s and 12 s, no long still shot"),
            (False, bool(m["endsAsking"]), "ends on a question people disagree about")]
    if platform == "youtube":
        rows += [(True, bool(q) and words(q) <= words(title), "title holds every word people search"),
                 (False, len(title) <= 70, "title 70 characters or fewer"),
                 (False, (title + " " + cap).count("#") <= 2 or title.count("#") <= 2, "2 hashtags at most in the title"),
                 (False, m["loopMatch"] >= .7 or m["seconds"] < 45, "short, or the end loops back to the start")]
    else:
        first = cap.split("\n")[0]
        rows += [(True, bool(q) and len(words(q) & words(first)) >= 2, "first caption line says what people search"),
                 (True, "AI" in cap or bool(meta.get("isAiGenerated")), "labelled as AI (Instagram rule since Dec 2, 2026)"),
                 (False, bool(re.search(r"\b(send|share|tag)\b", cap, re.I)), "asks people to send it to someone"),
                 (False, cap.count("#") <= 5, "5 hashtags at most")]
    ref = meta.get("reference", "")
    rows.append((False, bool(ref), f"uses a current reference where it fits the story: {ref or 'none; see trending.json'}"))
    return rows


def run(platform, name, meta, video):
    from viral import measure
    rows = check(platform, meta, measure(video), trending(name, meta.get("searchQuery") or meta.get("title", "")))
    t = json.loads((Path(__file__).resolve().parent / "trending.json").read_text())
    age = (datetime.date.today() - datetime.date.fromisoformat(t["checked"])).days
    print(f"trending list {age} days old" + (": SEARCH AGAIN and update trending.json" if age > 2 else ""))
    for a in t["audio"]:
        print(f"  audio: {a['what']} | why: {a['why']} | {a['use']}")
    print("  references:", "; ".join(t["references"]))
    print(f"{platform} check:")
    for must, ok, what in rows:
        print(f"  {'ok  ' if ok else 'MUST' if must else 'TRY '} {what}")
    return all(ok for must, ok, _ in rows if must)


if __name__ == "__main__":
    platform, name, meta, video = sys.argv[1:5]
    sys.exit(0 if run(platform, name, json.load(open(meta)), video) else 1)
