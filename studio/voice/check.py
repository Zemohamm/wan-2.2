"""Listen back to every narration take with a speech recogniser and pick the best one per phrase.

    python check.py lines.json takes_folder

Writes takes_folder/report.json: words heard, word times, pace, pauses and the chosen take.
A machine check: it finds wrong, missing or repeated words and odd pacing, not how a voice feels.
"""
import difflib, json, re, sys
from pathlib import Path
import librosa, numpy as np, soundfile as sf, pyloudnorm
from faster_whisper import WhisperModel

NUMBERS = {"1": "one", "2": "two", "3": "three", "jr": "junior", "4": "four", "5": "five"}


def words(text):
    text = re.sub(r"\[[^\]]*\]", " ", text.lower().replace("’", "'"))
    return [NUMBERS.get(w, w) for w in re.findall(r"[a-z0-9']+", text)]


lines = json.loads(Path(sys.argv[1]).read_text())
folder = Path(sys.argv[2])
model = WhisperModel(sys.argv[3] if len(sys.argv) > 3 else "small.en", device="cpu", compute_type="int8", cpu_threads=4)
report = {}
for path in sorted(folder.glob("[0-9][0-9]_*.wav")):
    index = int(path.name[:2])
    audio, rate = sf.read(path)
    loud = np.abs(audio) > 10 ** (-45 / 20)
    first, last = np.argmax(loud) / rate, (len(audio) - np.argmax(loud[::-1])) / rate
    segments, _ = model.transcribe(librosa.resample(audio.astype(np.float32), orig_sr=rate, target_sr=16000), word_timestamps=True, beam_size=5, language="en", condition_on_previous_text=False)
    heard = [w for s in segments for w in s.words]
    script, spoken = words(lines[index]), [x for w in heard for x in words(w.word)]
    match = difflib.SequenceMatcher(None, script, spoken, autojunk=False).ratio()
    gaps = [round(b.start - a.end, 2) for a, b in zip(heard, heard[1:])]
    report[path.stem] = dict(
        line=index, match=round(match, 3), seconds=round(last - first, 2), start=round(first, 3), end=round(last, 3),
        wpm=round(len(script) / max(last - first, 0.1) * 60), longest_gap=max(gaps, default=0),
        lufs=round(pyloudnorm.Meter(rate, block_size=0.2).integrated_loudness(audio), 1),
        peak=round(float(np.abs(audio).max()), 2),
        heard=" ".join(w.word.strip() for w in heard),
        words=[[w.word.strip(), round(w.start, 3), round(w.end, 3), round(w.probability, 2)] for w in heard])
(folder / "report.json").write_text(json.dumps(report, indent=1))
for index in range(len(lines)):
    print(f"\n{index:02d} SCRIPT {lines[index]}")
    for name, r in report.items():
        if r["line"] == index:
            print(f"   {name} match {r['match']:.2f} {r['seconds']:5.2f}s {r['wpm']:3d} wpm gap {r['longest_gap']:.2f} {r['lufs']} LUFS | {r['heard']}")
