"""Viral engine: 60+ checks, run locally (no paid credits, no Claude usage).

  viral.py radar NAME              what is going viral now in NAME's niche (views per hour, length, title habits)
  viral.py watch NICHE FILE...     break down reference videos (files) and remember them as the bar for NICHE
  viral.py when NAME               posting times (Eastern) and how our own videos did at each hour
  viral.py learn NAME              listen to our own uploaded videos and compare what the best ones did differently
  viral.py gate NICHE FILE         score our video against that bar; exit 1 when it is too weak to upload

Run with voice-venv/bin/python (it has the speech recogniser).
We copy what works (pace, structure, sound density), never another creator's script, footage or music.
"""
import json, os, re, subprocess, sys, datetime, statistics, urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(HERE.parent / "hf"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import numpy as np

NICHES = {
    "marvelchan": ["avengers doomsday", "doctor doom theory", "marvel explained"],
    "horrorchan": ["scary story", "horror story animation", "creepy horror shorts"],
    "whatif": ["what if", "what would happen if"],
}
HOOKY = r"\b(secret|never|don'?t|why|dead|alive|hidden|wait|stop|nobody|everyone|finally|just|really|wrong|truth|changed|erased|last)\b"


# the owner's rule: ride the season. (month -> words people search around then)
SEASON = {1: "new year", 2: "valentine", 3: "spring break", 4: "easter", 5: "summer", 6: "summer", 7: "4th of july",
          8: "back to school", 9: "back to school", 10: "halloween", 11: "thanksgiving", 12: "christmas"}


def season():
    d = datetime.date.today() + datetime.timedelta(days=7)  # look a week ahead
    words = [SEASON[d.month]]
    if (d.month, d.day) <= (1, 8) or (d.month == 12 and d.day >= 26):
        words = ["new year"]
    return words


def radar(name):
    sys.path.insert(0, str(HERE)); import ytpush as y
    auth = y.access(name)
    now = datetime.datetime.now(datetime.timezone.utc)
    after = (now - datetime.timedelta(days=4)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = []
    print("season now:", ", ".join(season()))
    for q in NICHES[name] + [f"{w} {NICHES[name][0]}" for w in season()]:
        p = dict(part="id", q=q, type="video", videoDuration="short", order="viewCount", maxResults=25,
                 publishedAfter=after, relevanceLanguage="en", regionCode="US")
        ids += [i["id"]["videoId"] for i in y.call(f"{y.API}/search?" + urllib.parse.urlencode(p), headers=auth)[2]["items"]]
    ids = list(dict.fromkeys(ids))
    rows = []
    for k in range(0, len(ids), 50):
        for v in y.call(f"{y.API}/videos?part=snippet,statistics,contentDetails&id={','.join(ids[k:k+50])}", headers=auth)[2]["items"]:
            s, st = v["snippet"], v["statistics"]
            m = re.match(r"PT(?:(\d+)M)?(?:(\d+)S)?", v["contentDetails"]["duration"])
            sec = int(m.group(1) or 0) * 60 + int(m.group(2) or 0) if m else 0
            hours = max(1, (now - datetime.datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00"))).total_seconds() / 3600)
            views = int(st.get("viewCount", 0))
            if sum(c.isalpha() and ord(c) > 0x250 for c in s["title"]) > 2 or s.get("defaultAudioLanguage", "en")[:2] != "en":
                continue
            rows.append(dict(id=v["id"], title=s["title"], channel=s["channelTitle"], seconds=sec, views=views,
                             perHour=round(views / hours), likeRate=round(100 * int(st.get("likeCount", 0)) / max(views, 1), 2),
                             commentRate=round(100 * int(st.get("commentCount", 0)) / max(views, 1), 3), tags=s.get("tags", [])[:12]))
    rows.sort(key=lambda r: -r["perHour"])
    top = rows[:20]
    (HERE / "radar").mkdir(exist_ok=True)
    (HERE / "radar" / f"{name}.json").write_text(json.dumps(dict(at=now.isoformat(), top=top), indent=1))
    if not top:
        return print("nothing found")
    share = lambda f: f"{100 * sum(map(f, top)) // len(top)}%"
    words = {}
    for r in top:
        for w in set(re.findall(r"[a-z']{4,}", r["title"].lower())):
            words[w] = words.get(w, 0) + 1
    print(f"top {len(top)} of {len(rows)}: median length {statistics.median(r['seconds'] for r in top):.0f}s, "
          f"median {statistics.median(r['perHour'] for r in top):,.0f} views/hour")
    print("titles with a question", share(lambda r: "?" in r["title"]), "| emoji", share(lambda r: any(ord(c) > 0x2600 for c in r["title"])),
          "| a number", share(lambda r: bool(re.search(r"\d", r["title"]))), "| CAPITAL word", share(lambda r: bool(re.search(r"\b[A-Z]{3,}\b", r["title"]))))
    print("common title words:", ", ".join(w for w, _ in sorted(words.items(), key=lambda x: -x[1])[:12]))
    for r in top[:8]:
        print(f"{r['perHour']:>8,}/h {r['seconds']:>3}s  {r['title'][:80]}  https://youtube.com/shorts/{r['id']}")


# Starting times in US Eastern, from 2026 posting studies (evenings and Friday lead; no study isolates horror).
# They are guesses to test: our own numbers decide once there are a few videos per hour.
TIMES = {"marvelchan": ["10:00", "12:00", "15:00", "17:00", "20:00"], "horrorchan": ["17:00", "20:00"],
         "whatif": ["12:00", "19:00"]}


def when(name):
    sys.path.insert(0, str(HERE)); import ytpush as y
    from zoneinfo import ZoneInfo
    auth = y.access(name)
    print(name, "post at (Eastern):", ", ".join(TIMES[name]))
    ch = y.call(f"{y.API}/channels?part=contentDetails&mine=true", headers=auth)[2]["items"][0]
    try:
        items = y.call(f"{y.API}/playlistItems?part=contentDetails&maxResults=50&playlistId={ch['contentDetails']['relatedPlaylists']['uploads']}", headers=auth)[2]["items"]
    except SystemExit:
        items = []
    ids = ",".join(i["contentDetails"]["videoId"] for i in items)
    by = {}
    now = datetime.datetime.now(datetime.timezone.utc)
    for v in (y.call(f"{y.API}/videos?part=snippet,statistics,status&id={ids}", headers=auth)[2]["items"] if ids else []):
        t = datetime.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
        if v["status"]["privacyStatus"] == "public" and (now - t).total_seconds() > 86400:  # at least a day old
            by.setdefault(t.astimezone(ZoneInfo("America/New_York")).hour, []).append(int(v["statistics"].get("viewCount", 0)))
    for h, xs in sorted(by.items()):
        print(f"  {h:02d}:00  median {statistics.median(xs):,.0f} views over {len(xs)} videos" + ("" if len(xs) >= 3 else "  (too few to judge)"))
    if not by:
        print("  no videos of ours older than a day yet")


def learn(name):
    """Our own videos: what did the more watched half do differently? Matches local files to uploads by title."""
    sys.path.insert(0, str(HERE)); import ytpush as y
    auth = y.access(name)
    ch = y.call(f"{y.API}/channels?part=contentDetails&mine=true", headers=auth)[2]["items"][0]
    items = y.call(f"{y.API}/playlistItems?part=contentDetails&maxResults=50&playlistId={ch['contentDetails']['relatedPlaylists']['uploads']}", headers=auth)[2]["items"]
    ids = ",".join(i["contentDetails"]["videoId"] for i in items)
    now = datetime.datetime.now(datetime.timezone.utc)
    ups = {}
    for v in y.call(f"{y.API}/videos?part=snippet,statistics,status&id={ids}", headers=auth)[2]["items"]:
        if v["status"]["privacyStatus"] == "public":
            hours = max(1, (now - datetime.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))).total_seconds() / 3600)
            ups[v["snippet"]["title"]] = (int(v["statistics"].get("viewCount", 0)), hours)
    rows = []
    for meta in (HERE.parent / "projects").glob("*/*/yt.json"):
        title = json.loads(meta.read_text()).get("title"); mp4 = meta.parent / f"{meta.parent.name}-cover.mp4"
        if title in ups and mp4.exists():
            views, hours = ups[title]
            rows.append((views / hours ** .5, views, round(hours), mp4.parent.name, measure(mp4)))  # young videos are not punished
    rows.sort(key=lambda r: -r[0])
    for r in rows:
        print(f"{r[3]:<12}{r[1]:>7} views after {r[2]}h")
    if len(rows) < 6:
        return print(f"only {len(rows)} videos matched; 6 needed before any lesson is worth trusting")
    half = len(rows) // 2
    diffs = []
    for k in rows[0][4]:
        if k != "transcript":
            a, b = [np.mean([r[4][k] for r in part]) for part in (rows[:half], rows[-half:])]
            diffs.append((abs(a - b) / (abs(a) + abs(b) + 1e-9), k, a, b))
    print("biggest differences (hints to test, not proof):")
    for _, k, a, b in sorted(diffs, reverse=True)[:8]:
        print(f"  {k}: watched more {a:.3g}, watched less {b:.3g}")


def measure(path):
    """Second-by-second numbers for one video file."""
    FPS, W, H, SR = 8, 90, 160, 22050
    run = lambda a: subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), *a, "-"], check=True, capture_output=True).stdout
    v = np.frombuffer(run(["-vf", f"fps={FPS},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24"]), np.uint8).reshape(-1, H, W, 3).astype(np.float32) / 255
    a = np.frombuffer(run(["-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le"]), np.float32)
    dur = len(v) / FPS
    d = np.abs(np.diff(v, axis=0)).mean((1, 2, 3))
    cuts = []
    for i in np.flatnonzero(d > .12):
        t = (i + 1) / FPS
        if not cuts or t - cuts[-1] > .3:
            cuts.append(t)
    shots = np.diff([0, *cuts, dur])
    lum = v @ np.array([.299, .587, .114], np.float32)
    sat = v.max(3) - v.min(3)
    edge = np.abs(np.diff(lum, axis=2))
    first = slice(0, FPS * 3)
    hop = SR // 50
    n = len(a) // hop
    rms = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-12)
    db = 20 * np.log10(rms)
    rise = np.diff(db, prepend=db[0])
    hits = []
    for i in np.flatnonzero((rise > 6) & (db > db.max() - 24)):
        if not hits or i / 50 - hits[-1] > .25:
            hits.append(i / 50)
    spec = np.abs(np.fft.rfft(a[:len(a) // 2048 * 2048].reshape(-1, 2048) * np.hanning(2048), axis=1)) ** 2
    f = np.fft.rfftfreq(2048, 1 / SR)
    tot = spec.sum() + 1e-9
    env = np.maximum(rise, 0) - np.maximum(rise, 0).mean()
    ac = np.correlate(env, env, "full")[len(env) - 1:]
    lag = np.arange(17, 61)  # 50..176 beats a minute
    tempo = 3000 / lag[np.argmax(ac[lag])] if len(ac) > 61 else 0

    from faster_whisper import WhisperModel
    seg, _ = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=4).transcribe(np.frombuffer(run(["-vn", "-ac", "1", "-ar", "16000", "-f", "f32le"]), np.float32).copy(), word_timestamps=True, condition_on_previous_text=False)
    words = [(w.word.strip(), w.start, w.end) for s in seg for w in s.words]
    text = " ".join(w[0] for w in words)
    sents = [s for s in re.split(r"(?<=[.!?])\s+", text) if s]
    hook = " ".join(w for w, s, _ in words if s < 3).lower()
    low = text.lower()
    tail = " ".join(w for w, s, _ in words if s > dur - 8).lower()
    gaps = [words[i + 1][1] - words[i][2] for i in range(len(words) - 1)]
    nw = len(words)
    pitches, rates, loud = [], [], []
    for i in range(0, len(words) - 3, 4):  # every four words: pace and volume
        g = words[i:i + 4]; span = g[-1][2] - g[0][1]
        if span > .2:
            rates.append(4 / span); loud.append(20 * np.log10(np.sqrt((a[int(g[0][1] * SR):int(g[-1][2] * SR)] ** 2).mean()) + 1e-9))
    for _, s0, s1 in words:  # pitch of the voice while it is speaking
        x = a[int(s0 * SR):int(s1 * SR)]
        for k in range(0, len(x) - 1024, 1024):
            f0 = x[k:k + 1024] - x[k:k + 1024].mean()
            c = np.correlate(f0, f0, "full")[1023:]
            lag0 = SR // 400 + np.argmax(c[SR // 400:SR // 75])
            if c[0] > 1e-3 and c[lag0] > .45 * c[0]:
                pitches.append(12 * np.log2(SR / lag0 / 100))
    sec = lambda x: round(float(x), 3)
    return dict(
        # picture
        seconds=sec(dur), cuts=len(cuts), cutsPerSecond=sec(len(cuts) / dur), firstCut=sec(cuts[0] if cuts else dur),
        cutsFirst3s=sum(c <= 3 for c in cuts), shotMedian=sec(np.median(shots)), shotLongest=sec(shots.max()),
        shotsOver4s=sec((shots > 4).mean()), motion=sec(d.mean()), motionFirstSecond=sec(d[:FPS].mean()),
        motionFirst3s=sec(d[first].mean()), stillShare=sec((d < .004).mean()), flashes=int((np.diff(lum.mean((1, 2))) > .18).sum()),
        brightness=sec(lum.mean()), brightnessFirstFrame=sec(lum[0].mean()), contrast=sec(lum.std((1, 2)).mean()),
        contrastFirstFrame=sec(lum[0].std()), saturation=sec(sat.mean()), saturationFirstFrame=sec(sat[0].mean()),
        detail=sec(edge.mean()), detailFirstFrame=sec(edge[0].mean()), textTop=sec(edge[:, :H // 3].mean()),
        textMiddle=sec(edge[:, H // 3:2 * H // 3].mean()), textBottom=sec(edge[:, 2 * H // 3:].mean()),
        redShare=sec(((v[..., 0] > .6) & (v[..., 1] < .35) & (v[..., 2] < .35)).mean()),
        yellowShare=sec(((v[..., 0] > .7) & (v[..., 1] > .55) & (v[..., 2] < .35)).mean()),
        loopMatch=sec(1 - np.abs(v[0] - v[-1]).mean()),
        # sound: music bed and effects
        loudness=sec(20 * np.log10(np.sqrt((a ** 2).mean()) + 1e-9)), peak=sec(20 * np.log10(np.abs(a).max() + 1e-9)),
        dynamicRange=sec(np.percentile(db, 95) - np.percentile(db, 20)), silenceShare=sec((db < -45).mean()),
        firstSound=sec(np.argmax(db > -35) / 50), loudnessFirstSecond=sec(db[:50].mean()), hitsPerSecond=sec(len(hits) / dur),
        hitsFirst3s=sum(h <= 3 for h in hits), longestNoHit=sec(np.diff([0, *hits, dur]).max()),
        bassShare=sec(spec[:, f < 150].sum() / tot), midShare=sec(spec[:, (f >= 150) & (f < 2000)].sum() / tot),
        highShare=sec(spec[:, f >= 4000].sum() / tot), tempo=sec(tempo), endLoudness=sec(db[-100:].mean()),
        bedUnderPauses=sec(np.percentile(db, 10)),
        # words: hook, story, delivery, engagement
        words=nw, wordsPerSecond=sec(nw / dur), firstWord=sec(words[0][1] if words else dur), wordsFirst3s=sum(s < 3 for _, s, _ in words),
        hookHasQuestion=int("?" in " ".join(w for w, s, _ in words if s < 5)), hookWords=len(re.findall(HOOKY, hook)),
        hookSaysYou=int(bool(re.search(r"\b(you|your)\b", hook))), youPer100=sec(100 * len(re.findall(r"\b(you|your)\b", low)) / max(nw, 1)),
        questions=text.count("?"), exclaims=text.count("!"), sentences=len(sents), wordsPerSentence=sec(nw / max(len(sents), 1)),
        longestPause=sec(max(gaps, default=0)), pauses=sum(g > .4 for g in gaps), turns=len(re.findall(r"\b(but|so|until|then|except|suddenly)\b", low)),
        turnsPerMinute=sec(60 * len(re.findall(r"\b(but|so|until|then|except|suddenly)\b", low)) / dur),
        numbersSaid=len(re.findall(r"\d+", text)), endsAsking=int("?" in " ".join(sents[-3:])),
        asksComment=int(bool(re.search(r"comment|tell me|what would you|would you|a or b", tail + " " + low[-300:]))),
        asksFollow=int(bool(re.search(r"follow|subscribe|part (two|2)|next (one|time)", low))),
        newWordShare=sec(len(set(re.findall(r"[a-z']+", low))) / max(len(re.findall(r"[a-z']+", low)), 1)),
        voicePitchRange=sec(np.subtract(*np.percentile(pitches, [90, 10])) if pitches else 0),
        paceSwing=sec(np.std(rates) if rates else 0), voiceVolumeSwing=sec(np.std(loud) if loud else 0),
        transcript=text,
    )


# our starting bar, used until there are reference files: (check, lowest, highest, what to do)
BAR = [("seconds", 20, 65, "keep it between 20 and 65 seconds"), ("firstCut", 0, 2.0, "change the picture inside 2 seconds"),
       ("cutsPerSecond", .3, 1.6, "a new shot every 1-3 seconds"), ("shotLongest", 0, 6, "break up the long still shot"),
       ("motionFirstSecond", .008, 1, "move something in the first second"), ("firstSound", 0, .4, "sound from the very first instant"),
       ("firstWord", 0, 1.2, "start talking at once"), ("wordsPerSecond", 2.0, 3.8, "talk at a lively pace"),
       ("hitsPerSecond", .35, 2.5, "add sound effects on the beats"), ("hitsFirst3s", 1, 12, "hit a sound effect in the hook"),
       ("longestNoHit", 0, 7, "no 7 seconds without a sound beat"), ("silenceShare", 0, .12, "keep music under the pauses"),
       ("longestPause", 0, 1.2, "cut the dead air"), ("loudness", -20, -10, "set loudness near -14"),
       ("contrastFirstFrame", .18, 1, "punchier first frame"), ("endsAsking", 1, 1, "end on a question"),
       ("asksFollow", 1, 1, "tease the next one and ask to follow"), ("wordsPerSentence", 3, 16, "shorter sentences"),
       ("turns", 2, 99, "add twists: but, until, then"), ("hookWords", 1, 99, "put a charged word in the first 3 seconds")]


def bar_for(niche):
    refs = [json.loads(p.read_text()) for p in (HERE / "benchmarks" / niche).glob("*.json")]
    if len(refs) < 3:
        return BAR, f"starting bar ({len(refs)} reference files; 3 needed to learn from them)"
    out = []
    for key, lo, hi, tip in BAR:
        xs = np.array([r[key] for r in refs], float)
        if key in ("endsAsking", "asksFollow"):
            out.append((key, lo, hi, tip)); continue
        out.append((key, float(np.percentile(xs, 15)), float(np.percentile(xs, 85)), tip))
    return out, f"bar learned from {len(refs)} viral reference files"


def main():
    cmd, niche = sys.argv[1], sys.argv[2]
    if cmd == "radar":
        return radar(niche)
    if cmd == "learn":
        return learn(niche)
    if cmd == "when":
        return when(niche)
    if cmd == "watch":
        d = HERE / "benchmarks" / niche; d.mkdir(parents=True, exist_ok=True)
        for p in sys.argv[3:]:
            m = measure(p); (d / (Path(p).stem + ".json")).write_text(json.dumps(m, indent=1))
            print(Path(p).name, f"{len(m) - 1} checks:", {k: v for k, v in m.items() if k != "transcript"})
        return
    m = measure(sys.argv[3])
    bar, source = bar_for(niche)
    bad = [(k, m[k], lo, hi, tip) for k, lo, hi, tip in bar if not lo <= m[k] <= hi]
    score = round(100 * (1 - len(bad) / len(bar)))
    print(f"{len(m) - 1} checks measured; score {score}/100 against {source}")
    for k, x, lo, hi, tip in bad:
        print(f"  FIX {tip} ({k} = {x}, want {lo:g} to {hi:g})")
    # kept so scores can be compared with real views later
    with open(HERE / "scores.jsonl", "a") as f:
        f.write(json.dumps(dict(at=datetime.datetime.now(datetime.timezone.utc).isoformat(), niche=niche, file=sys.argv[3], score=score, fix=[b[0] for b in bad])) + "\n")
    sys.exit(0 if score >= 70 else 1)


if __name__ == "__main__":
    main()
