"""Join the chosen narration takes into one clean voice track with exact word times."""
import difflib
import json
import re
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

RATE = 48000
NUMBERS = {"1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "jr": "junior"}

# Clean-up for a young, close, natural voice: no rumble, less boxiness, a little presence and air, light levelling.
POLISH = ("highpass=f=85,equalizer=f=260:t=q:w=1.1:g=-2,equalizer=f=3400:t=q:w=1.0:g=2,"
          "equalizer=f=9500:t=q:w=0.8:g=1.5,acompressor=threshold=-22dB:ratio=2.4:attack=6:release=110:makeup=2")


def run_filter(audio, rate, chain, out_rate=RATE):
    """Send mono audio through an ffmpeg filter chain."""
    done = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "-",
         "-af", chain, "-f", "f32le", "-ar", str(out_rate), "-ac", "1", "-"],
        input=np.float32(audio).tobytes(), capture_output=True, check=True)
    return np.frombuffer(done.stdout, np.float32).astype(np.float64)


def plain(word):
    word = re.sub(r"[^a-z0-9']", "", word.lower().replace("’", "'"))
    return NUMBERS.get(word, word)


def quiet_spans(audio, rate, floor=-40, shortest=0.12):
    """Spans quieter than `floor` dB below the loudest part."""
    size = int(0.01 * rate)
    level = np.array([np.sqrt(np.mean(audio[i:i + size] ** 2)) for i in range(0, len(audio) - size, size)])
    quiet = level < np.percentile(level, 98) * 10 ** (floor / 20)
    spans, start = [], None
    for i, flag in enumerate(np.append(quiet, False)):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            if (i - start) * 0.01 >= shortest:
                spans.append((start * 0.01, i * 0.01))
            start = None
    return spans


def tighten(audio, rate, longest):
    """Shorten every pause above `longest` seconds. Returns the audio and a time map."""
    pieces, cuts, cursor = [], [], 0.0
    for a, b in quiet_spans(audio, rate):
        if b - a > longest and a > 0.05 and b < len(audio) / rate - 0.05:
            keep = longest / 2
            pieces.append((cursor, a + keep))
            cuts.append((a + keep, b - keep))
            cursor = b - keep
    pieces.append((cursor, len(audio) / rate))
    blend, out = int(0.008 * rate), np.zeros(0)
    for a, b in pieces:
        part = audio[int(a * rate): int(b * rate)].copy()
        if len(out):
            ramp = np.linspace(0, 1, blend)
            out[-blend:] = out[-blend:] * (1 - ramp) + part[:blend] * ramp
            part = part[blend:]
        out = np.concatenate([out, part])

    def moved(t):
        return t - sum(max(0, min(t, b) - a) + (0.008 if t >= b else 0) for a, b in cuts if t > a)
    return out, moved


def script_times(text, heard):
    """Give every word of the script a time, even where the recogniser wrote it differently."""
    shown = text.replace("...", "... ").split()
    script, spoken = [plain(w) for w in shown], [plain(w[0]) for w in heard]
    starts, ends = [None] * len(script), [None] * len(script)
    for tag, a0, a1, b0, b1 in difflib.SequenceMatcher(None, script, spoken, autojunk=False).get_opcodes():
        if tag == "equal":
            for a, b in zip(range(a0, a1), range(b0, b1)):
                starts[a], ends[a] = heard[b][1], heard[b][2]
        elif tag == "replace":
            first, last = heard[b0][1], heard[b1 - 1][2]
            sizes = np.cumsum([0] + [len(script[a]) + 1 for a in range(a0, a1)])
            for a in range(a0, a1):
                starts[a] = first + (last - first) * sizes[a - a0] / sizes[-1]
                ends[a] = first + (last - first) * sizes[a - a0 + 1] / sizes[-1]
    for i in range(len(script)):
        if starts[i] is None:
            starts[i] = ends[i - 1] if i else heard[0][1]
            ends[i] = starts[i] + 0.12
    return [(w, s, e) for w, s, e in zip(shown, starts, ends)]


def join(lines, choices, lead=0.0):
    """choices: one dict per line with take (path), report (dict for that take), gap, speed, longest (pause)."""
    import pyloudnorm
    track, words, spans, now = [], [], [], lead
    track.append(np.zeros(int(lead * RATE)))
    for number, (text, pick) in enumerate(zip(lines, choices)):
        audio, rate = sf.read(pick["take"])
        info = pick["report"]
        begin, end = max(0, info["start"] - 0.04), min(len(audio) / rate, info["end"] + 0.10)
        audio = audio[int(begin * rate): int(end * rate)]
        fade = int(0.008 * rate)
        audio[:fade] *= np.linspace(0, 1, fade)
        audio[-fade * 4:] *= np.linspace(1, 0, fade * 4)
        audio, moved = tighten(audio, rate, pick.get("longest", 0.26))
        speed = pick.get("speed", 1.0)
        audio = run_filter(audio, rate, f"atempo={speed}," + POLISH if speed != 1 else POLISH)
        audio *= 10 ** ((-18 - pyloudnorm.Meter(RATE, block_size=0.2).integrated_loudness(audio)) / 20)
        audio *= 10 ** (pick.get("gain", 0) / 20)
        for word, a, b in script_times(text, info["words"]):
            words.append(dict(line=number, word=word, start=now + moved(a - begin) / speed, end=now + moved(b - begin) / speed))
        spans.append((now, now + len(audio) / RATE))
        gap = pick.get("gap", 0.12)
        track += [audio, np.zeros(int(max(gap, 0) * RATE))]
        now = sum(map(len, track)) / RATE
    for a, b in zip(words, words[1:]):
        b["start"] = max(b["start"], a["start"] + 0.04)
        a["end"] = max(a["start"] + 0.05, min(a["end"], b["start"]))
    return np.concatenate(track), words, spans


def load_choice(folder, name, **options):
    folder = Path(folder)
    report = json.loads((folder / "report.json").read_text())
    return dict(take=str(folder / f"{name}.wav"), report=report[name], **options)
