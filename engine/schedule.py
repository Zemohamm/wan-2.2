"""Schedule engine (the owner, Dec 28: nothing the owner asked for gets missed or is late).
  python3 schedule.py check            today and tomorrow (US Eastern): quota vs what is really on YouTube, and every open job
  python3 schedule.py add DUE "what"   DUE as 2026-12-30 or "2026-12-30 17:00" (Eastern)
  python3 schedule.py done N
A job is done only after it is verified. Instagram is counted by hand from Buffer (list_posts, scheduled + sent)."""
import json, sys, datetime as dt, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")
F = Path(__file__).resolve().parent / "data/assignments.json"
QUOTA = {"marvelchan": 5, "storychan": 2, "horrorchan": 2, "whatif": 2}  # videos a day, YouTube
HELD = {"whatif": "becoming the aura farming channel; waiting for the owner's screen recording"}
load = lambda: json.loads(F.read_text()) if F.exists() else []
save = lambda d: F.write_text(json.dumps(d, indent=1))

def days(name):
    import ytpush as y
    a = y.access(name)
    get = lambda p, **q: y.call(f"{y.API}/{p}?" + urllib.parse.urlencode(q), headers=a)[2]["items"]
    up = get("channels", part="contentDetails", mine="true")[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [i["contentDetails"]["videoId"] for i in get("playlistItems", part="contentDetails", playlistId=up, maxResults=50)]
    out = {}
    for v in get("videos", part="snippet,status", id=",".join(ids)) if ids else []:
        s = v["status"]
        t = s.get("publishAt") or (v["snippet"]["publishedAt"] if s["privacyStatus"] == "public" else None)
        if t:
            d = dt.datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone(ET).date()
            out[d] = out.get(d, 0) + 1
    return out

def check():
    now = dt.datetime.now(ET); today = now.date(); short = False
    print("Now", now.strftime("%a %b %d %I:%M %p ET"))
    for name, q in QUOTA.items():
        if name in HELD:
            print(f"  {name}: ON HOLD ({HELD[name]})"); continue
        try:
            got = days(name)
        except (Exception, SystemExit) as e:
            print(f"  {name}: COULD NOT CHECK ({str(e)[:80]})"); short = True; continue
        for d in (today, today + dt.timedelta(1)):
            n = got.get(d, 0); short |= n < q
            print(f"  {name} {d}: {n}/{q} " + ("OK" if n >= q else f"MISSING {q - n}"))
    ig = F.with_name("instagram.json")  # Buffer can only be read by Claude: it saves the dates, this counts them
    d = json.loads(ig.read_text()) if ig.exists() else {"at": "", "dueAt": []}
    age = (now - dt.datetime.fromisoformat(d["at"])).total_seconds() / 3600 if d["at"] else 999
    for day in (today, today + dt.timedelta(1)):
        n = sum(dt.datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone(ET).date() == day for t in d["dueAt"])
        if age > 3:
            print(f"  marvelchan instagram {day}: NOT COUNTED, save Buffer's dates first (schedule.py ig)"); short = True
        else:
            short |= n < 5
            print(f"  marvelchan instagram {day}: {n}/5 " + ("OK" if n >= 5 else f"MISSING {5 - n}"))
    for i, j in enumerate(load()):
        if not j["done"]:
            due = dt.datetime.fromisoformat(j["due"] + ("" if " " in j["due"] else " 23:59")).replace(tzinfo=ET)
            late = due < now; short |= late and not j.get("zee")
            if j.get("zee"): print(f"  job {i}: WAITING ON ZEE{' (past date)' if late else ''} due {j['due']}  {j['what']}"); continue
            print(f"  job {i}: {'LATE ' if late else ''}due {j['due']}  {j['what']}")
    print("Daily (ET): 3:12 AM other chat's viral run | 6:19 idea radar | 6:38 and 9:38 PM schedule check | 9:07 horror uploads | 8:41 PM analytics")
    print("marvelchan slots 10:00 12:00 2:00 5:00 8:00 (YouTube + Instagram) | horror 5:00 8:00 PM | old storychan 10:00 5:00 (other chat)")
    print("GAPS: fill them now" if short else "All on schedule")

if __name__ == "__main__":
    if sys.argv[1] == "check": check()
    elif sys.argv[1] == "ig":  # ig DUEAT... from Buffer list_posts (scheduled, sending and sent, marvelchan Instagram)
        F.with_name("instagram.json").write_text(json.dumps({"at": dt.datetime.now(ET).isoformat(), "dueAt": sys.argv[2:]}))
    elif sys.argv[1] == "add":
        d = load(); d.append({"due": sys.argv[2], "what": sys.argv[3], "done": False}); save(d)
    elif sys.argv[1] == "done":
        d = load(); d[int(sys.argv[2])]["done"] = True; save(d)
