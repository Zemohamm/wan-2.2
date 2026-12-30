"""Check the opening and pacing of finished videos before upload.

    python hook.py [--longest 90] video.mp4 [more.mp4 ...]      # step-by-step explainers may run past 48 s

Measures what can be measured: when the first word lands, the words said in the first 3 seconds,
picture changes, the longest stretch without one, cover text on frame one, and the closing line.
The limits are working targets, not proof that a video will spread. A person still judges the idea.
"""
import json, re, subprocess, sys
from pathlib import Path
import numpy as np
from faster_whisper import WhisperModel


def cuts(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", "fps=24,scale=54:96", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, 96, 54, 3)
    top = frames[:, :58].astype(np.float32)  # leaves the captions out
    change = np.abs(np.diff(top, axis=0)).mean(axis=(1, 2, 3))
    times = []
    for i in np.where(change > 22)[0]:
        t = round((i + 1) / 24, 2)
        if not times or t - times[-1] > .3:
            times.append(t)
    return times, len(frames) / 24, frames[0]


def check(path, model, longest_allowed=48):
    times, length, first = cuts(path)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    audio = np.frombuffer(raw, np.float32)
    segments, _ = model.transcribe(audio, word_timestamps=True, beam_size=5, language="en", condition_on_previous_text=False)
    words = [w for s in segments for w in s.words]
    opening = " ".join(w.word.strip() for w in words if w.start < 3)
    ending = " ".join(w.word.strip() for w in words if w.start > length - 7)
    marks = [0] + times + [length]
    gaps = [(round(b - a, 1), round(a, 1)) for a, b in zip(marks, marks[1:])]
    longest = max(gaps)
    white = float((first.min(axis=2) > 235).mean() * 100)
    early = sum(t <= 3 for t in times)
    begin = round(words[0].start, 2) if words else 99
    quiet = max([(round(b.start - a.end, 1), round(a.end, 1)) for a, b in zip(words, words[1:])], default=(0, 0))
    tests = {
        "first word by 0.4 s": (begin <= .4, begin),
        "picture changes in first 3 s (2+)": (early >= 2, early),
        "no shot over 3.5 s": (longest[0] <= 3.5, f"{longest[0]} s at {longest[1]} s"),
        "no silence over 1.5 s": (quiet[0] <= 1.5, f"{quiet[0]} s at {quiet[1]} s"),
        f"under {longest_allowed} s": (length < longest_allowed, round(length, 1)),
        "asks for a follow": (bool(re.search(r"subscribe|follow", ending, re.I)), ""),
    }
    return dict(file=Path(path).name, opening=opening, ending=ending, cuts=len(times), cover_white_pct=round(white, 1), tests={k: [bool(a), b] for k, (a, b) in tests.items()})


if __name__ == "__main__":
    model = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=4)
    paths, limit = sys.argv[1:], 48
    if paths[0] == "--longest":
        limit, paths = float(paths[1]), paths[2:]
    for path in paths:
        r = check(path, model, limit)
        print(f"\n{r['file']}\n  OPENING: {r['opening']}\n  ENDING:  {r['ending']}\n  cuts {r['cuts']}, bright cover area {r['cover_white_pct']}%")
        for name, (ok, value) in r["tests"].items():
            print(f"  {'ok  ' if ok else 'FIX '} {name}  {value}")
        Path(path).with_suffix(".hook.json").write_text(json.dumps(r, indent=1, default=float))
