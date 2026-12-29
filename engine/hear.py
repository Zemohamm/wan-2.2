"""The YouTube-link report, for a video FILE (an Instagram screen recording): Gemini gets the sound and stills.
    python3 hear.py video.mp4"""
import base64, json, subprocess, sys, tempfile, time, urllib.request, urllib.error
from pathlib import Path
from watch import URL, MODELS, ASK

src = sys.argv[1]
with tempfile.TemporaryDirectory() as d:
    subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-t", "90", "-vn", "-ac", "1", "-ar", "32000", "-b:a", "96k", f"{d}/a.mp3"], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-t", "90", "-vf", "fps=1/2,scale=360:-2", f"{d}/f%03d.jpg"], check=True)
    b64 = lambda p: base64.b64encode(Path(p).read_bytes()).decode()
    parts = [{"type": "text", "text": ASK.replace("this short video", "this short video (its full sound, and one still every 2 seconds)")},
             {"type": "input_audio", "input_audio": {"data": b64(f"{d}/a.mp3"), "format": "mp3"}}]
    parts += [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64(p)}} for p in sorted(Path(d).glob("f*.jpg"))[:45]]
for k in range(5):
    body = {"model": MODELS[k % len(MODELS)], "messages": [{"role": "user", "content": parts}]}
    try:
        r = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "study-client"})
        with urllib.request.urlopen(r, timeout=240) as x:
            print(json.load(x)["choices"][0]["message"]["content"]); break
    except urllib.error.HTTPError as e:
        print(e.code, e.read().decode()[:200], file=sys.stderr); time.sleep(20)
else:
    sys.exit("no answer")
