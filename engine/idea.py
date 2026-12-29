"""Check an idea BEFORE anything is made: `python3 idea.py brief.json` (brief format: potential.py).
Only an idea that answers GO gets written and rendered; potential.py checks again before upload."""
import json, sys
from potential import judge

LATER = ("finished video", "mix check", "music chosen")
tests, strength = judge(json.load(open(sys.argv[1])))
tests = {k: v for k, v in tests.items() if not any(s in k for s in LATER)}
for name, (ok, why) in tests.items():
    print(f"  {'ok  ' if ok else 'NO  '} {name}: {why}")
go = all(ok for ok, _ in tests.values())
print("RESULT:", f"MAKE IT (proof {strength})" if go else "PICK ANOTHER IDEA")
sys.exit(0 if go else 1)
