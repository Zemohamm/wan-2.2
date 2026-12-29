"""Shared tools for marvelchan stories told in Voice 1: word times, joining and the finished sound."""
import json, sys
from pathlib import Path
R = "/home/user/wan22/studio"
sys.path[:0] = [R + "/promo", R, R + "/voice"]
import numpy as np
import soundfile as sf
from ad import Ad, RATE
from join import join, load_choice, plain


def hear(folder, names):
    """Recognise each take; keep word times and the real first and last sound."""
    from faster_whisper import WhisperModel
    from scipy.signal import resample_poly
    folder = Path(folder); f = folder / "report.json"; rep = json.loads(f.read_text()) if f.exists() else {}
    todo = [n for n in names if n not in rep and (folder / f"{n}.wav").exists()]
    if todo:
        m = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=4)
        for n in todo:
            a, r = sf.read(folder / f"{n}.wav"); x16 = resample_poly(a, 2, 3).astype("float32") if r == 24000 else a.astype("float32"); seg, _ = m.transcribe(x16, word_timestamps=True, beam_size=5, condition_on_previous_text=False)
            w = [(x.word.strip(), round(x.start, 3), round(x.end, 3)) for s in seg for x in s.words]
            k = np.flatnonzero(np.abs(a) > .02 * np.abs(a).max()) / r
            rep[n] = dict(words=w, start=float(k[0]), end=float(k[-1]), text=" ".join(x[0] for x in w))
        f.write_text(json.dumps(rep, indent=0))
    return rep


def edges(wav, w, a, b, r):
    """Real start and end of the words a..b in the sound itself, so no first or last letter is cut."""
    x, sr = sf.read(wav); h = sr // 100; e = np.sqrt(np.convolve(x ** 2, np.ones(h * 2) / h / 2, "same")[::h]); on = e > .035 * np.percentile(e, 98)
    def quiet(k, d, need):  # walk from k in direction d until it has been quiet for `need` steps
        run = 0
        while 0 < k < len(on) - 1:
            run = 0 if on[k] else run + 1; k += d
            if run >= need: return k - d * run
        return k
    st, en = r["start"], r["end"]
    if a: 
        k = int((w[a][1] + .12) * 100); lo = int((w[a - 1][1] + .08) * 100); st = max(quiet(k, -1, 9), lo) / 100 - .03
    if b < len(w):
        k = int((w[b - 1][2] - .05) * 100); en = min(quiet(k, 1, 12) / 100 + .03, w[b][1] + .05)
    return max(0, st), en


class Story(Ad):
    """takes: [{'take': 'c0_s21', 'lines': [0, 1], 'gap': .12, 'longest': .3, 'speed': 1.05}, ...]"""
    def __init__(self, folder, takes, lead=.05, tail=.9):
        self.home, self.cues = Path(folder).resolve(), {}; self.out = self.home
        L = json.loads((self.home / "lines.json").read_text()); picks, texts, owner = [], [], []
        for t in takes:
            t = dict(t); ls = t.pop("lines"); texts.append(" ".join(L[i] for i in ls))
            owner += [i for i in ls for _ in L[i].replace("...", "... ").split()]
            part = t.pop("part", None); c = load_choice(self.home / "takes", t.pop("take"), **t)
            if part:  # use only some of the heard words of a longer take
                r = dict(c["report"]); w = r["words"]; a, b = part[0], part[1] if part[1] is not None else len(w)
                r["start"], r["end"] = edges(c["take"], w, a, b, r); r["words"] = w[a:b]; c["report"] = r
            picks.append(c)
        self.voice, self.words, _ = join(texts, picks, lead)
        assert len(owner) == len(self.words)
        for w, n in zip(self.words, owner): w["line"] = n
        self.spans = [(min(w["start"] for w in self.words if w["line"] == i), max(w["end"] for w in self.words if w["line"] == i)) for i in range(len(L))]
        self.length = round((self.spans[-1][1] + tail) * 24) / 24
        n = int(self.length * RATE); self.voice = np.pad(self.voice, (0, max(0, n + RATE - len(self.voice))))[:n]
        self.fx = np.zeros((int((self.length + 3) * RATE), 2))

    def show(self):
        for i, (a, b) in enumerate(self.spans): print(i, round(a, 2), round(b, 2), " ".join(f"{w['word']}@{w['start']:.2f}" for w in self.words if w["line"] == i))


def mixdown(ad, music, beats, lufs=-22.5, duck=6.5):
    """music: [(start, end, mood), ...]; beats: [(kind, time, strength=1), ...]. Puts simple effects on the beats and writes mix.wav."""
    import foley as f, score, sound as s
    hit = ad.hit
    for i, b in enumerate(beats):
        k, t, g = (*b, 1)[:3]; q = i % 13 + 1
        if k == "whoosh": hit(s.whoosh(.32 + .04 * (i % 4), q), t - .16, .27 * g)
        elif k == "boom": hit(s.impact(2.7, q, 1.25), t, .54 * g); hit(s.braam(36.7, 2.1), t, .30 * g)
        elif k == "hit": hit(s.impact(1.8, q, 1.0), t, .38 * g)
        elif k == "land": hit(f.soft_land(1.0, q), t, .36 * g)
        elif k == "rise": hit(s.riser(.9, q), t - .94, .20 * g)
        elif k == "punch": hit(f.punch(q, 1.1), t, .40 * g)
        elif k == "pop": hit(f.pop_up(), t, .20 * g)
        elif k == "ding": hit(f.ding(1568), t, .13 * g)
        elif k == "shut": hit(s.shutter(), t, .22 * g)
        elif k == "scratch": hit(f.scratch(), t, .26 * g)
        elif k == "beat": hit(s.heartbeat(3, .6, q), t, .32 * g)
        elif k == "spark": hit(f.sparkle("A5"), t, .13 * g)
        elif k == "alarm": hit(s.alarm(2), t, .20 * g)
        elif k == "thunder": hit(s.thunder(2.8, q), t, .32 * g)
        elif k == "scribble": hit(s.scribble(.8, 8, q), t, .22 * g)
        elif k == "wind": hit(f.wind(2.6, q), t, .14 * g)
        elif k == "blade": hit(s.blade(1.5, q), t, .16 * g)
        elif k == "metal": hit(s.metal(1.1, 210, q), t, .26 * g)
        elif k == "crowd": hit(f.crowd(2.0, 26, q), t, .14 * g)
        elif k == "womp": hit(f.womp(.7), t, .12 * g)
        elif k == "tick":
            for j in range(int(g)): hit(f.tick(j % 2 == 0), t + j * .1, .20)
        else: raise ValueError(k)
    ad.finish(score.score(music, ad.length + 1), music_lufs=lufs, duck=duck)


if __name__ == "__main__":
    import difflib
    folder = Path(sys.argv[1]); jobs = [j for f in sorted(folder.glob("voice*.json")) for j in json.loads(f.read_text())]; rep = hear(folder / "takes", [j[0] for j in jobs])
    for name, _, text, *_ in jobs:
        if name not in rep: continue
        a, b = [plain(w) for w in text.replace("...", " ").split()], [plain(w) for w in rep[name]["text"].split()]
        bad = [(" ".join(a[i:j]), " ".join(b[k:l])) for t, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if t != "equal"]
        r = rep[name]; print(name, f"{r['end'] - r['start']:.1f}s", "different:", bad or "none")
