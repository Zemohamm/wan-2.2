"""Fetch chosen Wikimedia Commons photos and keep the licence and credit line for each one.

    python photos.py list.json folder      list.json: {"short_name": "File title.jpg", ...}

The site limits how fast one address may ask, so this waits as long as it is told to. Safe to rerun.
"""
import json, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

AGENT = {"User-Agent": "licensed-photo-finder/1.0 (generic script)"}


def fetch(url):
    for attempt in range(10):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=90).read()
        except urllib.error.HTTPError as error:
            if error.code != 429:
                raise
            wait = int(error.headers.get("Retry-After") or 20) + 3
            print(f"   asked to wait {wait}s", flush=True)
            time.sleep(wait)
    raise SystemExit("still rate limited, try again later")


def plain(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text or "")).strip()


want = json.loads(Path(sys.argv[1]).read_text())
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
record = out / "credits.json"
credits = json.loads(record.read_text()) if record.exists() else {}

missing = {name: title for name, title in want.items() if name not in credits}
if missing:
    query = urllib.parse.urlencode(dict(
        action="query", format="json", prop="imageinfo", iiprop="url|size|extmetadata",
        titles="|".join("File:" + title for title in missing.values())))
    answer = json.loads(fetch("https://commons.wikimedia.org/w/api.php?" + query))
    pages = {page["title"][5:]: page for page in answer["query"]["pages"].values()}
    for name, title in missing.items():
        if "imageinfo" not in pages.get(title, {}):
            print("not found:", title)
            continue
        info = pages[title]["imageinfo"][0]
        field = lambda key: plain(info["extmetadata"].get(key, {}).get("value"))
        credits[name] = dict(
            title=title, artist=field("Artist"), license=field("LicenseShortName"),
            license_url=field("LicenseUrl"), page=info["descriptionurl"], file=info["url"],
            size=[info["width"], info["height"]], taken=field("DateTimeOriginal"))
    record.write_text(json.dumps(credits, indent=2, ensure_ascii=False))

def get_picture(item):
    """Ask once. Return None when the site is busy, so the other pictures are not held up."""
    width, height = item["size"]
    url = item["file"].split("?")[0]
    if width > 2600:
        folder, title = url.rsplit("/", 1)
        url = folder.replace("/commons/", "/commons/thumb/") + f"/{title}/1920px-{title}"
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60).read()
    except urllib.error.HTTPError as error:
        if error.code != 429:
            raise
        print(f"   busy, told to wait {error.headers.get('Retry-After')}s: {item['title'][:60]}", flush=True)


for name in want:
    target = out / f"{name}.jpg"
    if name in credits and not target.exists():
        data = get_picture(credits[name])
        if data:
            target.write_bytes(data)
        time.sleep(12)
    if target.exists():
        item = credits[name]
        print(f"{name:10s} {item['license']:14s} {item['artist'][:40]}", flush=True)
left = [name for name in want if not (out / f"{name}.jpg").exists()]
print("PHOTOS DONE" if not left else f"still missing: {left} (run again later)")
