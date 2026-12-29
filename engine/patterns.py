"""Which title/hook shapes do best on each channel, and what to suggest next. Run by `loop.py report`.
Each video counts once, by its views; videos younger than 12 h are left out. Small groups are hints, not proof."""
import json, re, statistics
from pathlib import Path

SHAPES = {
    "asks a question": (r"\?|^(who|why|what|did|is|will|how|can)\b", "open with a question said mysteriously to the viewer"),
    "starts with Who/Why": (r"^(who|why)\b", "'Who is ...?' or 'Why does ...?' about an unexplained thing"),
    "names a searched character": (r"doom|thor|stark|iron man|malachi|moon knight|ant-man|loki|wanda", "put the character's name first"),
    "says Secret / Explained": (r"secret|explained", "promise the hidden meaning"),
    "warning or rule": (r"don'?t|never|rule", "a rule the viewer must not break"),
    "What If": (r"^what if", "one everyday thing changes"),
}

def run():
    vids = {}
    for p in (Path(__file__).resolve().parent / "data/videos").glob("*.json"):
        d = json.loads(p.read_text())
        seen = [s for s in d.get("snapshots", []) if "views" in s]
        old = [s for s in seen if s.get("age_h", 99) >= 12]
        if old and d.get("title"):
            vids.setdefault(d.get("channel"), []).append((max(s["views"] for s in old), d["title"]))
    for ch, v in sorted(vids.items(), key=str):
        base = statistics.median(x for x, _ in v)
        print(f"PATTERNS {ch}: {len(v)} videos, typical {base:.0f} views" + ("  (too few to judge)" if len(v) < 5 else ""))
        if len(v) < 5:
            continue
        won = []
        for name, (rx, tip) in SHAPES.items():
            yes = [x for x, t in v if re.search(rx, t, re.I)]
            no = [x for x, t in v if not re.search(rx, t, re.I)]
            if len(yes) >= 3 and len(no) >= 2:
                a, b = statistics.median(yes), statistics.median(no)
                print(f"   {name}: {a:.0f} with ({len(yes)}) vs {b:.0f} without ({len(no)})")
                if a > b * 1.2:
                    won.append((a / max(b, 1), name, tip))
        for _, name, tip in sorted(won, reverse=True)[:3]:
            print(f"   SUGGEST: {name} -> {tip}")
        print("   best titles to model: " + " | ".join(t[:50] for _, t in sorted(v, reverse=True)[:3]))

if __name__ == "__main__":
    run()
