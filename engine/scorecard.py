"""Scorecard: every platform measurement with its age and where it came from, plus the check each new video must pass.

  python3 scorecard.py ingest FILE.tsv     add measurements (header: id platform channel at source then key=value cells)
  python3 scorecard.py grade               reach, hook, hold and conversion, judged separately; same-age comparisons only
  python3 scorecard.py rules               which tested choice may become a rule (needs 5 per side at the same age)
  python3 scorecard.py check PLAN.json [VIDEO]   the pre-upload plan check (ytpush.py runs it too)
  python3 scorecard.py test                self-test
Unknown age stays unknown: such rows are kept but never compared.
"""
import datetime as dt, json, re, statistics, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB = HERE / "data/metrics.jsonl"
BANDS = {"2h": (0.75, 4), "24h": (18, 32), "7d": (144, 192)}
ARMS = {"25-35": (25, 35), "44-48": (44, 48), "30-45": (30, 45)}
when = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def published(vid):
    f = HERE / "data/videos" / f"{vid}.json"
    return json.loads(f.read_text()).get("published") if f.exists() else None


def band(age):
    return next((b for b, (lo, hi) in BANDS.items() if age is not None and lo <= age <= hi), None)


def rows():
    return [json.loads(l) for l in DB.read_text().splitlines()] if DB.exists() else []


def ingest(path):
    have = {(r["id"], r["platform"], r["at"], r["source"]) for r in rows()}
    n = 0
    with DB.open("a") as out:
        for line in Path(path).read_text().splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            vid, platform, channel, at, source, *cells = line.split("\t")
            if (vid, platform, "" if at == "unknown" else at, source) in have:
                continue
            m = {k: float(v) for k, v in (c.split("=") for c in cells if c)}
            pub = published(vid)
            # Instagram times are not recorded separately: its post went out with the YouTube one, so this is approximate there.
            age = round((when(at) - when(pub)).total_seconds() / 3600, 1) if pub and at != "unknown" else None
            out.write(json.dumps(dict(id=vid, platform=platform, channel=channel, at="" if at == "unknown" else at,
                                      age_h=age, source=source, metrics=m)) + "\n")
            n += 1
    print(n, "measurements added")


def judge(m):
    """Separate verdicts. A sample under 50 says nothing about the opening."""
    shown = m.get("feed_views", m.get("views", 0))
    sample = "too small" if shown < 50 else "early" if shown < 200 else "usable"
    out = {"reach": "reached" if m.get("views", 0) >= 1000 else "tested" if m.get("views", 0) >= 100 else "hardly shown", "sample": sample}
    if "stayed_pct" in m:
        out["hook"] = "strong" if m["stayed_pct"] >= 60 else "weak" if m["stayed_pct"] < 45 else "middling"
    if "avd_s" in m and "length_s" in m:
        p = 100 * m["avd_s"] / m["length_s"]
        out["hold"] = f"{'strong' if p >= 65 else 'weak' if p < 50 else 'ok'} {p:.0f}%"
    got = m.get("subs", m.get("follows"))
    if got is not None and m.get("views"):
        out["convert"] = f"{1000 * got / m['views']:.1f} per 1000"
    return out


def grade():
    latest = {}
    for r in rows():
        latest[(r["id"], r["platform"], band(r["age_h"]) or "age " + (str(r["age_h"]) if r["age_h"] is not None else "unknown"))] = r
    title = lambda i: (json.loads((HERE / "data/videos" / f"{i}.json").read_text()).get("title", i) if (HERE / "data/videos" / f"{i}.json").exists() else i)
    for (vid, plat, b), r in sorted(latest.items(), key=lambda kv: (kv[1]["channel"], kv[0][1], -kv[1]["metrics"].get("views", 0))):
        v = judge(r["metrics"])
        print(f"{r['channel'][:9]:9} {plat[:2]} {b:11} {int(r['metrics'].get('views', 0)):>5} {v['reach']:12} "
              + " | ".join(f"{k} {v[k]}" for k in ("hook", "hold", "convert") if k in v)
              + (f" [sample {v['sample']}]" if "hook" in v else "") + f"  {title(vid)[:34]}")


def rules():
    """A choice logged in a plan becomes a rule only with 5+ videos on each side at the same age, and only if stayed differs by 8+ points."""
    plans = {}
    for f in (HERE.parent / "projects").glob("*/*/plan.json"):
        p = json.loads(f.read_text())
        if p.get("video_id"):
            plans[p["video_id"]] = p
    found = False
    for platform in ("youtube", "instagram"):
        for b in BANDS:
            arms = {}
            for r in rows():
                if r["platform"] == platform and band(r["age_h"]) == b and r["id"] in plans and "stayed_pct" in r["metrics"]:
                    p = plans[r["id"]]
                    arms.setdefault((p["channel"], p["arm"]), {})[r["id"]] = r["metrics"]["stayed_pct"]
            for (ch, arm), d in arms.items():
                found = True
                print(f"{ch} {platform} {b} length {arm}: {len(d)} videos, median stayed {statistics.median(d.values()):.0f}%"
                      + ("" if len(d) >= 5 else "  (not enough to decide; need 5)"))
    if not found:
        print("No planned video has a same-age result yet. No new rule.")


def check(plan, video=None):
    """Returns a list of problems. Empty list = pass."""
    bad = []
    hooks = plan.get("hooks", [])
    if len(hooks) != 3 or len({h.get("frame", "").lower() for h in hooks}) != 3 or len({h.get("line", "").lower() for h in hooks}) != 3:
        bad.append("need 3 different hooks, each with its own first frame and first line")
    if any(not h.get(k) for h in hooks for k in ("frame", "line", "stakes")):
        bad.append("each hook needs frame, line and stakes")
    if plan.get("pick") not in (0, 1, 2) or not plan.get("why"):
        bad.append("pick one hook and say why")
    beats = plan.get("beats", [])
    ts = [b["t"] for b in beats]
    seconds = plan.get("seconds", 0)
    if video:
        seconds = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                                       capture_output=True, text=True, check=True).stdout)
    if not ts or ts != sorted(ts) or ts[0] > 1:
        bad.append("first beat must show the concrete consequence by second 1")
    if not any(3 <= b["t"] <= 6 and b.get("kind") in ("evidence", "escalation") for b in beats):
        bad.append("need evidence or a real escalation between seconds 3 and 6")
    gaps = [b - a for a, b in zip(ts, ts[1:] + [seconds])]
    if gaps and max(gaps) > 7:
        bad.append(f"{max(gaps):.1f} s with no new beat (limit 7)")
    if not 0 < plan.get("hook_end_t", 0) <= 2:  # the owner, Dec 28: the hook is finished in 2 seconds (hook_end_t = when it is fully said)
        bad.append("the whole hook must be said by second 2 (set hook_end_t from the real voice file)")
    twists = [b["t"] for b in beats if b.get("kind") == "twist"]  # the owner, Dec 28: one twist right after the hook, one at the end
    if not any(2 <= t <= 6 for t in twists):
        bad.append("need a twist right after the hook (seconds 2 to 6)")
    if not any(t >= .65 * seconds for t in twists):
        bad.append("need a second twist near the end (last third)")
    payoff, cta = plan.get("payoff_t"), plan.get("cta_t")
    if payoff is None or (cta is not None and payoff >= cta):
        bad.append("the payoff must come before the call to follow or comment")
    lo, hi = ARMS.get(plan.get("arm"), (0, 0))
    if not lo <= seconds <= hi:
        bad.append(f"length {seconds:.1f} s is outside the planned arm {plan.get('arm')} (change the arm, never cut a story short)")
    lines = [re.sub(r"[^a-z ]", "", l.lower()).strip() for l in plan.get("script", [])]
    if not lines:
        bad.append("put the spoken lines in script")
    elif len(lines) != len(set(lines)):
        bad.append("a line is repeated")
    for k in ("channel", "change", "next_test"):
        if not plan.get(k):
            bad.append(f"missing {k}")
    if plan.get("channel") == "marvelchan" and not plan.get("fact_sources"):
        bad.append("marvelchan needs fact_sources; label anything unconfirmed as a theory")
    return bad


def test():
    good = dict(channel="horrorchan", change="c", next_test="n", why="w", pick=0, arm="25-35", seconds=30, payoff_t=25, cta_t=28,
                hooks=[dict(frame=f, line=f + " line", stakes="s") for f in "abc"], script=["one", "two"], hook_end_t=1.8,
                beats=[dict(t=t, kind=k) for t, k in [(0, "hook"), (3, "twist"), (5, "evidence"), (10, "turn"), (16, "turn"), (22, "twist"), (25, "payoff")]])
    assert check(good) == []
    assert any("second 1" in x for x in check({**good, "beats": good["beats"][1:]}))
    assert any("no new beat" in x for x in check({**good, "beats": good["beats"][:3]}))
    assert any("payoff" in x for x in check({**good, "cta_t": 20}))
    assert any("outside" in x for x in check({**good, "seconds": 40}))
    assert any("repeated" in x for x in check({**good, "script": ["a", "A."]}))
    assert any("second 2" in x for x in check({**good, "hook_end_t": 4.2}))
    assert any("near the end" in x for x in check({**good, "beats": [{**b, "kind": "turn"} if b["kind"] == "twist" else b for b in good["beats"]]}))
    assert judge(dict(views=43, feed_views=36, stayed_pct=44.4))["sample"] == "too small"
    assert band(None) is None and band(2) == "2h" and band(9) is None and band(24) == "24h"
    print("all checks passed")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "check":
        problems = check(json.loads(Path(sys.argv[2]).read_text()), sys.argv[3] if len(sys.argv) > 3 else None)
        print("PLAN OK" if not problems else "\n".join("  FIX " + p for p in problems))
        sys.exit(bool(problems))
    {"ingest": lambda: ingest(sys.argv[2]), "grade": grade, "rules": rules, "test": test}[cmd]()
