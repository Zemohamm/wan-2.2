"""Gemini watches and listens to public Shorts from their links (nothing is downloaded).
    python3 watch.py NAME [how_many_each]   uses study/NAME.json (study.py), writes study/NAME-watched.json
The key is a saved network secret sent as Authorization: Bearer, which Google accepts only on the
OpenAI-style address; the video link goes in the image_url slot."""
import json, re, sys, time, urllib.request, urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
MODELS = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash"]
ASK = ("Watch and listen to this short video. Answer with ONLY a JSON object with these keys: "
       "hook (what is seen and heard in the first 2 seconds), voice (who speaks: gender, age feel, tone, speed; AI or human; or none), "
       "music (song name if you know it, else style and mood), music_starts, sfx (list of sound effects with seconds), "
       "cut_every_s (number), captions (style or none), twist_times (seconds where something new happens), ending, "
       "reference (trend or meme it uses, or none), why_watch (one sentence). If you cannot open the video answer {\"cannot\": true}.")


def watch(vid):
    body = {"messages": [{"role": "user", "content": [{"type": "text", "text": ASK},
            {"type": "image_url", "image_url": {"url": "https://www.youtube.com/watch?v=" + vid}}]}]}
    for attempt in range(6):
        body["model"] = MODELS[attempt % len(MODELS)]
        try:
            r = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "study-client"})
            with urllib.request.urlopen(r, timeout=240) as x:
                t = json.load(x)["choices"][0]["message"]["content"]
            return json.loads(re.search(r"\{.*\}", t, re.S).group(0))
        except urllib.error.HTTPError as e:
            err = f"{e.code} {e.read().decode()[:200]}"
            if e.code in (401, 403):
                sys.exit(err)
            time.sleep(30 if e.code in (429, 503) else 5)
        except Exception as e:
            err = str(e)[:200]
    return {"failed": " ".join(err.split())}


if __name__ == "__main__":
    if sys.argv[1].startswith("http"):  # one pasted YouTube link: python3 watch.py LINK
        vid = re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{11})", sys.argv[1])
        print(json.dumps(watch(vid.group(1)), indent=1) if vid else "Not a YouTube link. For Instagram: hear.py on a screen recording.")
        sys.exit()
    name, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10
    d = json.loads((HERE / "study" / f"{name}.json").read_text())
    out = HERE / "study" / f"{name}-watched.json"
    done = json.loads(out.read_text()) if out.exists() else []
    for group in ("viral", "regular"):
        pick = [r for r in d[group] if 8 <= r["seconds"] <= 90 and not re.search(r"hindi|trailer|official", r["title"], re.I)][:n]
        for r in pick:
            if any(x["id"] == r["id"] for x in done):
                continue
            w = watch(r["id"])
            done.append(dict(group=group, id=r["id"], views=r["views"], seconds=r["seconds"], title=r["title"], **w))
            out.write_text(json.dumps(done, indent=1))
            print(group, r["views"], r["title"][:50], "->", "ok" if "hook" in w else w, flush=True)
