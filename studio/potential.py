"""Million-view check: does an idea have real proof behind it, and is the finished video ready?

    python potential.py brief.json [video.hook.json video.mp4]

brief.json: {"title", "idea", "today": "YYYY-MM-DD", "searched": how many videos were looked at,
  "trend": the current trend it rides, with its number and date, "music": what the music does and why,
  "follow_reason": what a viewer gets by following, in one sentence (curiosity, missing out, a reward or a challenge),
  "follow_line": the words inside the story, before the ending, that make them want it,
  "closest": the most similar video found, "different": what ours does that it does not,
  "proof": [{"id", "title", "views", "subs", "posted": "YYYY-MM-DD"}]}   # same core idea only, real numbers only

HOLD means do not upload. GO means the idea has already reached a million for others and ours passed every
check. It is a filter, not a forecast: most videos with a proven idea still stay far below a million.
"""
import json, sys
from datetime import date


def judge(b, hook=None, mix=None):
    now = date.fromisoformat(b["today"])
    p = [dict(x, age=(now - date.fromisoformat(x["posted"])).days) for x in b["proof"]]
    p = [x for x in p if x["age"] <= 180]
    big = [x for x in p if x["views"] >= 1_000_000]
    small = [x for x in p if x["subs"] < 50_000 and x["views"] >= 50_000 and x["views"] >= 10 * max(x["subs"], 1)]
    fresh = [x for x in p if x["age"] <= 30 and x["views"] >= 300_000]
    show = lambda xs: "; ".join(f"{x['views']:,} views, {x['subs']:,} subs, {x['age']} d: {x['title']}" for x in sorted(xs, key=lambda x: -x["views"])[:3]) or "none"
    tests = {
        "idea reached 1M three times, or 5M once (180 days)": (len(big) >= 3 or any(x["views"] >= 5_000_000 for x in p), show(big)),
        "a small channel broke out with it (10x its subs)": (bool(small), show(small)),
        "still working in the last 30 days (300K+)": (bool(fresh), show(fresh)),
        "searched widely (40+ videos)": (b.get("searched", 0) >= 40, b.get("searched", 0)),
        "not a repeat of the closest video": (bool(b.get("closest") and b.get("different")), f"{b.get('closest')} | ours: {b.get('different')}"),
    }
    if hook is None:
        tests["finished video passes the hook check"] = (False, "not checked yet")
    else:
        bad = [k for k, v in hook["tests"].items() if not v[0]]
        tests["finished video passes the hook check"] = (not bad, bad or "all passed")
    tests["rides a named current trend"] = (bool(b.get("trend")), b.get("trend"))
    tests["music chosen for this story"] = (bool(b.get("music")), b.get("music"))
    tests["gives a reason to follow inside the story"] = (bool(b.get("follow_reason") and b.get("follow_line")), f"{b.get('follow_reason')} | line: {b.get('follow_line')}")
    bad = ["not checked yet"] if mix is None else [f"{k}: {v[1]}" for k, v in mix.items() if not v[0]]
    tests["music and sound effects pass the mix check"] = (not bad, bad or "all passed")
    strength = "strong" if len(big) >= 3 and any(x["subs"] < 50_000 for x in big) else "fair"
    return tests, strength


if __name__ == "__main__":
    brief = json.load(open(sys.argv[1]))
    done = len(sys.argv) > 3
    if done:
        from mixcheck import check
    tests, strength = judge(brief, json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None, check(sys.argv[3]) if done else None)
    print(brief["title"], "\n  proof:", strength)
    for name, (ok, why) in tests.items():
        print(f"  {'ok  ' if ok else 'HOLD'} {name}\n         {why}")
    go = all(ok for ok, _ in tests.values())
    print("  RESULT:", "GO" if go else "HOLD")
    sys.exit(0 if go else 1)
