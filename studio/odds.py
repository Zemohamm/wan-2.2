"""Answer "will this video get a million views?" from measured data, then keep score of the answer.

    python odds.py ask db.json forecasts.json --topic horror --title "..." --seconds 35 [--save]
    python odds.py score forecasts.json          # were the past answers right?

Uses only fair videos from the lab (flops included). Gives a range, because small samples are uncertain.
To score, fill "views7" (views after 7 days) on each saved forecast.
"""
import argparse, json, sys
from datetime import date
from math import sqrt
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from lab import features, secs

MARKS = (10_000, 100_000, 1_000_000)


def wilson(k, n, z=1.64):
    p = k / n; d = 1 + z * z / n; c = p + z * z / 2 / n; r = z * sqrt(p * (1 - p) / n + z * z / 4 / n / n); return max(0, (c - r) / d), (c + r) / d


def ask(db, topic, title, seconds):
    V = [v for v in db.values() if v.get("fair") and v.get("topic") == topic and v["views"] > 0 and secs(v["duration"]) <= 180]
    t = f"PT{seconds // 60}M{seconds % 60}S"; mine = features(dict(title=title, duration=t, publishedAt="2026-01-01T17:00:00Z")); mine = {k for k in mine if not k.startswith("posted")}
    size = next(k for k in mine if k.startswith("length")); tags = "3+ hashtags" in mine
    near = [v for v in V if size in features(v) and ("3+ hashtags" in features(v)) == tags]; use = near if len(near) >= 20 else [v for v in V if ("3+ hashtags" in features(v)) == tags]
    if len(use) < 20: use = V
    out = {}
    for m in MARKS:
        k = sum(v["views"] >= m for v in use); lo, hi = wilson(k, len(use)); out[str(m)] = [round(k / len(use), 3), round(lo, 3), round(hi, 3)]
    return dict(date=date.today().isoformat(), topic=topic, title=title, seconds=seconds, compared=len(use), odds=out, views7=None)


def score(F):
    done = [f for f in F if f.get("views7") is not None]; print(len(F), "forecasts,", len(done), "old enough to score")
    for m in map(str, MARKS):
        if done: print(f"  {int(m):,}+: expected {sum(f['odds'][m][0] for f in done):.1f}, happened {sum(f['views7'] >= int(m) for f in done)}")
    if len(done) < 20: print("  Fewer than 20 scored, so too early to say how good the answers are.")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("do", choices=["ask", "score"]); a.add_argument("files", nargs="+"); a.add_argument("--topic"); a.add_argument("--title"); a.add_argument("--seconds", type=int); a.add_argument("--save", action="store_true"); a = a.parse_args()
    p = Path(a.files[-1]); F = json.loads(p.read_text()) if p.exists() else []
    if a.do == "score": score(F)
    else:
        r = ask(json.loads(Path(a.files[0]).read_text()), a.topic, a.title, a.seconds); print(f"{r['title']}  (compared with {r['compared']} real videos)")
        for m, (q, lo, hi) in r["odds"].items(): print(f"  {int(m):>9,}+ views: {q:.1%}  (likely between {lo:.1%} and {hi:.1%})")
        print("  ANSWER to 'will it get a million?':", "likely yes" if r["odds"]["1000000"][1] > .5 else "no, not likely" if r["odds"]["1000000"][2] < .5 else "can't tell yet")
        if a.save: p.write_text(json.dumps(F + [r], indent=1))
