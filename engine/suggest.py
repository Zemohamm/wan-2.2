"""What people are typing in YouTube's search bar: python3 suggest.py "doctor doom" "scary story" ...
Prints the suggestions (most popular first, as YouTube orders them) and keeps them in data/suggest.json.
the owner's rule, Dec 28: each title leads with one of these phrases, worded as a hooky question."""
import json, sys, time, urllib.parse, urllib.request, datetime
from pathlib import Path

def suggest(q):
    u = "https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl=en&gl=US&q=" + urllib.parse.quote(q)
    with urllib.request.urlopen(u, timeout=20) as r:
        return json.loads(r.read().decode("utf-8", "replace"))[1]

if __name__ == "__main__":
    store = Path(__file__).resolve().parent / "data/suggest.json"
    data = json.loads(store.read_text()) if store.exists() else {}
    for q in sys.argv[1:]:
        got = suggest(q)
        data[q] = {"at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "suggestions": got}
        print(f"## {q}\n   " + " | ".join(got))
        time.sleep(1)
    store.write_text(json.dumps(data, indent=1))
