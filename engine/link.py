"""One door for any reference video: python3 link.py LINK_OR_FILE   (python3 link.py waiting)
YouTube link: watched now.  Video file: heard and seen now.  Instagram link: queued, because Instagram
does not let outside tools open reels; only vidIQ can (10 credits, only after the owner says yes).
Every report is kept in library.json."""
import datetime, json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
lib, queue = HERE / "library.json", HERE / "queue.json"
read = lambda p: json.loads(p.read_text()) if p.exists() else []
x = sys.argv[1]
now = datetime.date.today().isoformat()
if x == "waiting":
    print("\n".join(read(queue)) or "no Instagram links waiting")
elif "instagram.com" in x:
    url = x.split("?")[0]
    if url not in read(queue):
        queue.write_text(json.dumps(read(queue) + [url], indent=1))
    print("queued:", url, "| needs 10 vidIQ credits and the owner's yes, or a screen recording now")
else:
    cmd = [sys.executable, str(HERE / ("watch.py" if x.startswith("http") else "hear.py")), x]
    out = subprocess.run(cmd, check=True, capture_output=True, text=True, cwd=HERE).stdout
    lib.write_text(json.dumps(read(lib) + [dict(at=now, source=x, report=out.strip())], indent=1))
    print(out)
