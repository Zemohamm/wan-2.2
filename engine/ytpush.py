"""Own YouTube uploader on Google's free Data API. No third-party posting service.

  python3 ytpush.py login  CLIENT.json NAME          # prints a code to type at google.com/device
  python3 ytpush.py finish CLIENT.json NAME          # after approval, saves the token, shows the channel
  python3 ytpush.py list   NAME                      # the channel's videos
  python3 ytpush.py thumb  NAME VIDEO_ID COVER.jpg   # change a video's cover picture
  python3 ytpush.py upload NAME VIDEO META.json      # META: title, searchQuery, description, tags, publishAt, expectChannel
Tokens are kept in ~/.ytpush, outside the repository. Never commit them.
"""
import subprocess, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

HOME = Path.home() / ".ytpush"
SCOPE = "https://www.googleapis.com/auth/youtube"
API = "https://www.googleapis.com/youtube/v3"


def call(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            body = r.read()
            return r.status, dict(r.headers), json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        sys.exit(f"Google answered {e.code}: {e.read().decode(errors='replace')[:800]}")


def form(url, **f):
    return call(url, urllib.parse.urlencode(f).encode())[2]


def client(path):
    c = json.loads(Path(path).read_text())
    c = c.get("installed") or c.get("web") or c
    return c["client_id"], c["client_secret"]


def save(name, data):
    HOME.mkdir(mode=0o700, exist_ok=True)
    f = HOME / f"{name}.json"
    f.write_text(json.dumps(data))
    os.chmod(f, 0o600)


def access(name):
    t = json.loads((HOME / f"{name}.json").read_text())
    r = form("https://oauth2.googleapis.com/token", client_id=t["client_id"], client_secret=t["client_secret"],
             refresh_token=t["refresh_token"], grant_type="refresh_token")
    return {"Authorization": "Bearer " + r["access_token"]}


def channel(auth):
    items = call(f"{API}/channels?part=snippet&mine=true", headers=auth)[2].get("items", [])
    return [(c["id"], c["snippet"]["title"]) for c in items]


PINNED = {"horrorchan": "YOUR_CHANNEL_ID"}  # two channels share the title "storychan": go by ID


def pinned(name):
    want = PINNED.get(name)
    got = [i for i, _ in channel(access(name))] if want else []
    if want and got != [want]:
        (HOME / f"{name}.json").unlink()
        sys.exit(f"Wrong channel: signed in to {got}, wanted {want}. Sign-in removed, nothing uploaded.")


def main():
    cmd = sys.argv[1]
    if cmd == "login":
        cid, _ = client(sys.argv[2])
        r = form("https://oauth2.googleapis.com/device/code", client_id=cid, scope=SCOPE)
        save(sys.argv[3] + ".pending", r)
        print(f"Open {r['verification_url']} and type {r['user_code']} (valid {r['expires_in'] // 60} minutes)")
    elif cmd == "finish":
        cid, sec = client(sys.argv[2])
        p = json.loads((HOME / f"{sys.argv[3]}.pending.json").read_text())
        r = form("https://oauth2.googleapis.com/token", client_id=cid, client_secret=sec, device_code=p["device_code"],
                 grant_type="urn:ietf:params:oauth:grant-type:device_code")
        save(sys.argv[3], {"client_id": cid, "client_secret": sec, "refresh_token": r["refresh_token"]})
        (HOME / f"{sys.argv[3]}.pending.json").unlink()
        pinned(sys.argv[3])
        print("Signed in to:", channel(access(sys.argv[3])))
    elif cmd == "upload":
        name, video, meta = sys.argv[2], Path(sys.argv[3]), json.loads(Path(sys.argv[4]).read_text())
        pinned(name)
        # the owner's rule: every video passes the viral engine before it goes up.
        root = Path(__file__).resolve().parent.parent
        if name in ("marvelchan", "horrorchan", "whatif") and subprocess.run(
                [root / "voice-venv/bin/python", root / "engine/viral.py", "gate", name, video]).returncode:
            sys.exit("Viral engine says fix it first. Nothing uploaded.")
        if name in ("marvelchan", "horrorchan", "whatif") and subprocess.run(
                [root / "voice-venv/bin/python", root / "engine/platforms.py", "youtube", name, sys.argv[4], video]).returncode:
            sys.exit("YouTube check says fix it first. Nothing uploaded.")
        # the owner's rule: research what people search first, then lead the title with those words.
        q = meta.get("searchQuery", "")
        if not q or not all(w in meta["title"].lower() for w in q.lower().split()):
            sys.exit('No search check: run ytsearch.py, set "searchQuery" in the META file and use those words in the title. Nothing uploaded.')
        if name in ("marvelchan", "horrorchan", "whatif"):  # the owner, Dec 28: every channel, made from the search bar, asked as a question
            import suggest
            if q.lower() not in [x.lower() for x in suggest.suggest(q)]:
                sys.exit(f'"{q}" is not something the search bar suggests. Run suggest.py and build the video on one that is. Nothing uploaded.')
            if "?" not in meta["title"]:
                sys.exit("The title has to ask a hooky question. Nothing uploaded.")
        if not meta.get("improves") or not meta.get("experiment"):
            sys.exit('Learning loop: read engine/rules.md, then set "improves" and "experiment" in the META file. Nothing uploaded.')
        cover = Path(sys.argv[4]).resolve().parent / "cover.jpg"  # the owner's rule: every video has a hook cover
        if not cover.exists():
            sys.exit("No cover.jpg next to the META file. Every video needs a hook cover. Nothing uploaded.")
        if name in ("marvelchan", "horrorchan"):  # Dec 28: hook candidates, beats, payoff and one logged change
            plan = Path(sys.argv[4]).resolve().parent / "plan.json"
            if not plan.exists() or subprocess.run([sys.executable, root / "engine/scorecard.py", "check", plan, video]).returncode:
                sys.exit("Plan check failed: write plan.json next to the META file (engine/scorecard.py). Nothing uploaded.")
        auth = access(name)
        mine = [i for i, _ in channel(auth)]
        if meta["expectChannel"] not in mine:
            sys.exit(f"Wrong channel: signed in to {mine}, wanted {meta['expectChannel']}. Nothing uploaded.")
        status = {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
        if meta.get("publishAt"):  # scheduled videos must start private
            status.update(privacyStatus="private", publishAt=meta["publishAt"])
        body = {"snippet": {"title": meta["title"], "description": meta["description"], "tags": meta.get("tags", []),
                            "categoryId": meta.get("categoryId", "24"),
                            "defaultLanguage": "en", "defaultAudioLanguage": "en"}, "status": status}
        size = video.stat().st_size
        _, head, _ = call("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                          json.dumps(body).encode(),
                          {**auth, "Content-Type": "application/json; charset=UTF-8",
                           "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
        url = head.get("Location") or head.get("location")
        _, _, out = call(url, video.read_bytes(), {**auth, "Content-Type": "video/mp4"}, "PUT")
        time.sleep(5)
        got = call(f"{API}/videos?part=status&id={out['id']}", headers=auth)[2]["items"][0]["status"]
        print(json.dumps({"id": out["id"], "url": "https://youtube.com/shorts/" + out["id"], "status": got}), flush=True)
        for wait in (0, 30, 90):  # YouTube refuses a cover while the video is still processing
            time.sleep(wait)
            try:
                call("https://www.googleapis.com/upload/youtube/v3/thumbnails/set?uploadType=media&videoId=" + out["id"],
                     cover.read_bytes(), {**auth, "Content-Type": "image/jpeg"})
                print("cover set", file=sys.stderr)
                break
            except (Exception, SystemExit) as e:
                print("cover not set yet:", str(e)[:80], file=sys.stderr)
        else:
            print("COVER MISSING: run ytpush.py thumb later", file=sys.stderr)
    elif cmd == "list":
        auth = access(sys.argv[2])
        up = call(f"{API}/channels?part=contentDetails&mine=true", headers=auth)[2]["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        ids = [i["contentDetails"]["videoId"] for i in call(f"{API}/playlistItems?part=contentDetails&maxResults=50&playlistId={up}", headers=auth)[2]["items"]]
        for v in call(f"{API}/videos?part=snippet,status,statistics&id={','.join(ids)}", headers=auth)[2]["items"]:
            print(v["id"], v["status"]["privacyStatus"], v["statistics"].get("viewCount"), v["snippet"]["title"])
    elif cmd == "title":
        name, vid, title = sys.argv[2:5]
        auth = access(name)
        sn = call(f"{API}/videos?part=snippet&id={vid}", headers=auth)[2]["items"][0]["snippet"]
        keep = {k: sn[k] for k in ("description", "categoryId", "tags", "defaultLanguage", "defaultAudioLanguage") if k in sn}
        keep["title"] = title
        call(f"{API}/videos?part=snippet", json.dumps({"id": vid, "snippet": keep}).encode(),
             {**auth, "Content-Type": "application/json"}, "PUT")
        print("titled", vid, title)
    elif cmd == "thumb":
        name, vid, img = sys.argv[2], sys.argv[3], Path(sys.argv[4])
        call("https://www.googleapis.com/upload/youtube/v3/thumbnails/set?uploadType=media&videoId=" + vid,
             img.read_bytes(), {**access(name), "Content-Type": "image/jpeg"}, "POST")
        print("cover set on", vid)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
