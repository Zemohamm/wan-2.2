"""Original ad music, made from scratch: drums, bass, electric piano, plucks, brass, whistle and South Indian percussion.

Nothing is sampled, so nothing can be claimed. Every tune is written for its ad, with its changes on the spoken words.
"""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.signal import lfilter

sys.path.insert(0, str(Path(__file__).parent))
import sound as s  # noqa: E402

RATE = s.RATE


def hz(name):
    return s.note(name)


def wide(x, delay=0.011, amount=0.5):
    """Mono to stereo with a tiny delayed side signal."""
    n = int(delay * RATE)
    side = np.concatenate([np.zeros(n), x])[: len(x)] * amount
    return np.stack([x + side, x - side], 1) * 0.8


# ---- drums -----------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def kick(kind="tight"):
    seconds, low, top, bend, decay = {"tight": (0.34, 50, 190, 38, 12), "deep": (0.6, 42, 170, 30, 6.5), "soft": (0.3, 58, 130, 30, 13)}[kind]
    t, rng = s.times(seconds), np.random.default_rng(1)
    x = np.sin(2 * np.pi * np.cumsum(low + (top - low) * np.exp(-t * bend)) / RATE) * np.exp(-t * decay)
    x = np.tanh(1.9 * x) + 0.16 * s.band(rng.standard_normal(len(t)), 1500, 8000) * np.exp(-t * 260)
    return s.stereo(s.fade(s.norm(x), 0.0005, 0.03))


@lru_cache(maxsize=None)
def snare(kind="fat"):
    t, rng = s.times(0.32), np.random.default_rng(2)
    tone = np.sin(2 * np.pi * np.cumsum(178 + 90 * np.exp(-t * 60)) / RATE) * np.exp(-t * 20)
    noise = s.band(rng.standard_normal(len(t)), 900, 11000) * np.exp(-t * (15 if kind == "fat" else 26))
    return s.reverb(wide(s.norm(0.75 * tone + 0.6 * s.norm(noise))), 0.5, 0.16, 7000)


@lru_cache(maxsize=None)
def clap():
    t, rng = s.times(0.3), np.random.default_rng(3)
    x = s.band(rng.standard_normal(len(t)), 850, 6500)
    shape = sum(np.where(t >= d, np.exp(-(t - d) * r), 0) for d, r in ((0, 170), (0.011, 170), (0.023, 170), (0.034, 19)))
    return s.reverb(wide(s.norm(x * shape), 0.007, 0.7), 0.7, 0.22, 7500)


@lru_cache(maxsize=None)
def hat(length=0.05, seed=0):
    t, rng = s.times(max(0.06, length * 3)), np.random.default_rng(40 + seed)
    x = 0.7 * rng.standard_normal(len(t)) + sum(np.sign(np.sin(2 * np.pi * f * t + rng.uniform(0, 6))) for f in (3170, 4510, 5630, 6890, 8330)) * 0.22
    return s.stereo(s.fade(s.norm(s.band(x, 6800, 17000)) * np.exp(-t / length), 0.0005, 0.01), 0.22)


@lru_cache(maxsize=None)
def shaker(seed=0):
    t, rng = s.times(0.09), np.random.default_rng(60 + seed)
    return s.stereo(s.norm(s.band(rng.standard_normal(len(t)), 4200, 12000)) * np.sin(np.pi * np.clip(t / 0.085, 0, 1)) ** 1.8, -0.35)


@lru_cache(maxsize=None)
def snap(seed=0):
    t, rng = s.times(0.14), np.random.default_rng(80 + seed)
    x = s.band(rng.standard_normal(len(t)), 1700, 3400) * np.exp(-t * 75) + 0.4 * s.band(rng.standard_normal(len(t)), 900, 9000) * np.exp(-t * 320)
    return s.reverb(wide(s.norm(x)), 0.5, 0.2, 8000)


@lru_cache(maxsize=None)
def tom(freq=110):
    t = s.times(0.42)
    return s.stereo(s.norm(np.tanh(1.5 * np.sin(2 * np.pi * np.cumsum(freq * (1 + 0.7 * np.exp(-t * 26))) / RATE) * np.exp(-t * 9))), 0.1)


@lru_cache(maxsize=None)
def crash(seed=0):
    t, rng = s.times(1.9), np.random.default_rng(90 + seed)
    x = rng.standard_normal(len(t)) * 0.6 + sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) for f in rng.uniform(2600, 11500, 26)) * 0.12
    return wide(s.fade(s.norm(s.band(x, 2800, 16000)) * np.exp(-t * 2.6), 0.001, 0.3), 0.013, 0.8)


# ---- pitched ---------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def pluck(name, seconds=1.0, bright=0.5, damp=0.996, seed=0):
    """Plucked string (Karplus-Strong). bright 0..1 sets how sharp the pick is."""
    f, n, rng = hz(name), int(seconds * RATE), np.random.default_rng(seed + 11)
    delay = RATE / f
    whole = int(delay - 0.12)
    part = min(delay - whole, 0.94)
    burst = rng.uniform(-1, 1, whole)
    burst = s.band(np.tile(burst, 3), high=900 + 9000 * bright)[whole: 2 * whole]
    x = np.zeros(n)
    x[:whole] = burst - burst.mean()
    a = np.zeros(whole + 2)
    a[0], a[whole], a[whole + 1] = 1, -damp * (1 - part), -damp * part
    y = lfilter([1.0], a, x)
    return s.fade(s.norm(y), 0.0005, min(0.12, seconds / 4))


@lru_cache(maxsize=None)
def keys(names, seconds=1.6, vel=0.7):
    """Electric piano chord (FM), with a slow stereo shimmer."""
    t = s.times(seconds)
    out = np.zeros(len(t))
    for i, name in enumerate(names):
        f = hz(name)
        body = np.sin(2 * np.pi * f * t + (1.3 * vel * np.exp(-t * 3.2) + 0.25) * np.sin(2 * np.pi * f * t))
        tine = np.sin(2 * np.pi * f * 14.02 * t) * np.exp(-t * 26) * 0.13 * vel if f * 14 < 18000 else 0
        out += (body * np.exp(-t * (1.1 + f / 900)) + tine) * np.minimum(t / 0.003, 1)
    out = s.fade(s.norm(out), 0.001, 0.08)
    sway = 0.18 * np.sin(2 * np.pi * 4.6 * t)
    return np.stack([out * (1 + sway), out * (1 - sway)], 1) * 0.8


@lru_cache(maxsize=None)
def bass(name, seconds=0.4, kind="round"):
    f, t = hz(name), s.times(seconds)
    if kind == "sub":
        x = np.tanh(1.7 * np.sin(2 * np.pi * np.cumsum(f * (1 + 0.55 * np.exp(-t * 34))) / RATE) * np.exp(-t * 1.5))
    elif kind == "pop":
        x = pluck(name, seconds, 0.75, 0.992, 5) * 0.6 + np.sin(2 * np.pi * f * t) * np.exp(-t * 5) * 0.8
        x = np.tanh(1.6 * x)
    else:
        saw = sum(np.sin(2 * np.pi * f * h * t) / h * np.exp(-t * (2 + h * 2.4)) for h in range(1, 10))
        x = np.tanh(1.3 * (saw + 0.5 * np.sin(2 * np.pi * f * t) * np.exp(-t * 2)))
    return s.stereo(s.fade(s.norm(x), 0.003, min(0.05, seconds / 5)))


@lru_cache(maxsize=None)
def mallet(name, seconds=0.7, wood=True):
    f, t = hz(name), s.times(seconds)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * (6 if wood else 3.4)) + 0.32 * np.sin(2 * np.pi * f * (3.93 if wood else 4.01) * t) * np.exp(-t * 22) + 0.1 * np.sin(2 * np.pi * f * 9.2 * t) * np.exp(-t * 60)
    return s.reverb(s.stereo(s.fade(s.norm(x), 0.001, 0.05), 0.15), 0.8, 0.14, 7000)


@lru_cache(maxsize=None)
def brass(names, seconds=0.4, bright=2600, seed=0):
    """Short section stab."""
    rng, t = np.random.default_rng(seed), s.times(seconds)
    out = np.zeros((len(t), 2))
    cut = np.minimum(t / 0.035, 1) * np.exp(-t * 2.2)
    for name in names:
        for side in (0, 1):
            f = hz(name) * 2 ** (rng.normal(0, 7) / 1200) * (1 - 0.025 * np.exp(-t * 55))
            phase = 2 * np.pi * np.cumsum(f) / RATE
            for h in range(1, 16):
                level = np.exp(-(hz(name) * h / (300 + bright * cut)) ** 1.3)
                out[:, side] += np.sin(phase * h + rng.uniform(0, 6.28)) * level / h ** 0.75
    out = np.tanh(1.5 * s.norm(out)) * (np.minimum(t / 0.012, 1) * np.exp(-t * 0.6))[:, None]
    return s.reverb(s.fade(out, 0.002, min(0.07, seconds / 4)), 0.9, 0.2, 5200)


@lru_cache(maxsize=None)
def whistle(name, seconds=0.4, scoop=0.94):
    f, t, rng = hz(name), s.times(seconds), np.random.default_rng(8)
    bend = 1 - (1 - scoop) * np.exp(-t * 34) + 0.0065 * np.sin(2 * np.pi * 5.4 * t) * np.clip((t - 0.13) / 0.12, 0, 1)
    phase = 2 * np.pi * np.cumsum(f * bend) / RATE
    air = s.band(rng.standard_normal(len(t)), f * 0.8, min(f * 1.4, 20000))
    x = np.sin(phase) + 0.05 * np.sin(2 * phase) + 0.10 * s.norm(air)
    return s.reverb(s.stereo(s.fade(x * 0.9, 0.022, min(0.07, seconds / 3)), -0.12), 1.0, 0.22, 7000)


@lru_cache(maxsize=None)
def pad(names, seconds, seed=0, bright=1300):
    rng, t = np.random.default_rng(seed + 70), s.times(seconds)
    out = np.zeros((len(t), 2))
    for name in names:
        for side in (0, 1):
            for _ in range(3):
                f = hz(name) * 2 ** (rng.normal(0, 8) / 1200)
                for h in range(1, 9):
                    out[:, side] += np.sin(2 * np.pi * f * h * t + rng.uniform(0, 6.28)) / h ** 1.2 * np.exp(-(f * h / bright) ** 2)
    return s.fade(s.norm(out), min(0.35, seconds / 3), min(0.5, seconds / 3))


# ---- South Indian colours ----------------------------------------------------------------------------

@lru_cache(maxsize=None)
def mridangam(stroke, sa="C3"):
    """thom: low open. dhin: ringing. tha: closed slap. num: ringing high. ka: soft tap."""
    f, rng = hz(sa), np.random.default_rng(len(stroke) + 21)
    if stroke == "thom":
        t = s.times(0.5)
        x = np.sin(2 * np.pi * np.cumsum(f * 0.5 * (1 + 0.5 * np.exp(-t * 20))) / RATE) * np.exp(-t * 7.5) + 0.12 * s.band(rng.standard_normal(len(t)), 200, 1500) * np.exp(-t * 90)
    elif stroke in ("dhin", "num"):
        t, top = s.times(0.55), 2 if stroke == "dhin" else 3
        x = sum(a * np.sin(2 * np.pi * f * top * r * t) * np.exp(-t * d) for r, a, d in ((1, 1, 7), (2.0, .5, 10), (3.0, .3, 15), (4.02, .16, 22))) + 0.25 * s.band(rng.standard_normal(len(t)), 1500, 7000) * np.exp(-t * 160)
        if stroke == "dhin":
            x += 0.7 * np.sin(2 * np.pi * np.cumsum(f * 0.5 * (1 + 0.4 * np.exp(-t * 20))) / RATE) * np.exp(-t * 9)
    else:
        t = s.times(0.12)
        x = s.band(rng.standard_normal(len(t)), 700 if stroke == "tha" else 1400, 5200) * np.exp(-t * (58 if stroke == "tha" else 90)) + 0.3 * np.sin(2 * np.pi * f * 3 * t) * np.exp(-t * 60)
    return s.reverb(s.stereo(s.fade(s.norm(x), 0.0006, 0.03), 0.1 if stroke != "thom" else -0.15), 0.7, 0.13, 6500)


@lru_cache(maxsize=None)
def veena(name, seconds=0.9, slide_from=None, seed=0):
    """Plucked string with a bend into the note and a slow shake."""
    base = pluck(name, seconds + 0.2, 0.62, 0.9975, seed)
    t = s.times(seconds)
    start = hz(slide_from) / hz(name) if slide_from else 0.985
    speed = 1 + (start - 1) * np.exp(-t * (15 if slide_from else 40)) + 0.006 * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - 0.2) / 0.2, 0, 1)
    where = np.cumsum(speed)
    x = np.interp(where, np.arange(len(base)), base)
    x = np.tanh(1.8 * x) + 0.25 * s.band(x, 1800, 6500)
    return s.reverb(s.stereo(s.fade(s.norm(x), 0.001, 0.08), 0.2), 1.2, 0.2, 5000)


def tanpura(seconds, sa="C3", seed=0):
    out = np.zeros((int(seconds * RATE) + RATE, 2))
    pattern = [("G", 0.75), ("C", 1.0), ("C", 1.0), ("C", 0.5)]
    f, step = hz(sa), 0.62
    for i in range(int(seconds / step) + 1):
        letter, ratio = pattern[i % 4]
        freq, t = f * ratio * (1 if letter == "C" else 1), s.times(2.6)
        x = sum(np.sin(2 * np.pi * freq * h * (1 + 0.0002 * h) * t) * np.exp(-t * (0.9 + 0.05 * h)) * np.exp(-((h - 3 - 6 * np.exp(-t * 1.6)) / 6) ** 2) for h in range(1, 22))
        s.place(out, s.stereo(s.fade(s.norm(x), 0.012, 0.3), 0.35 * (-1) ** i), i * step, 0.5)
    return s.norm(s.reverb(out, 1.6, 0.25, 4500)[: int(seconds * RATE)])


# ---- sequencing ------------------------------------------------------------------------------------------

class Song:
    def __init__(self, seconds, bpm, swing=0.0):
        self.out, self.kicks, self.beat, self.swing, self.length = np.zeros((int((seconds + 3) * RATE), 2)), [], 60 / bpm, swing, seconds

    def play(self, sound, at, gain=1.0):
        s.place(self.out, sound, at, gain)

    def drums(self, start, end, bars, gain=1.0, human=0.004, seed=0):
        """bars: list of dicts of 16-step strings, e.g. {'kick': 'x...x...'}; X is louder."""
        rng, step, n = np.random.default_rng(seed), self.beat / 4, 0
        sounds = {"kick": (kick("tight"), .95), "deep": (kick("deep"), .95), "soft": (kick("soft"), .8), "snare": (snare(), .55), "clap": (clap(), .5), "hat": (hat(.035), .17), "open": (hat(.13, 1), .16), "shaker": (shaker(), .13),
                  "snap": (snap(), .42), "tom": (tom(110), .5), "tom2": (tom(78), .55), "tha": (mridangam("tha"), .42), "dhin": (mridangam("dhin"), .6), "thom": (mridangam("thom"), .7), "num": (mridangam("num"), .42), "ka": (mridangam("ka"), .26)}
        while start + n * step < end - 0.01:
            bar, i = bars[(n // 16) % len(bars)], n % 16
            at = start + n * step + (self.swing * step if n % 2 else 0)
            for name, row in bar.items():
                mark = row[i % len(row)]
                if mark in "xXo":
                    sound, level = sounds[name]
                    if name in ("kick", "deep"):
                        self.kicks.append(at)
                    self.play(sound, max(0, at + rng.normal(0, human)), level * gain * {"x": 1, "X": 1.25, "o": .5}[mark] * rng.uniform(.9, 1.05))
            n += 1

    def pump(self, track, depth=0.35, release=0.18):
        """Let the kick breathe through the other parts."""
        curve = np.ones(len(track))
        shape = 1 - depth * np.exp(-s.times(release * 3) / release)
        for k in self.kicks:
            a = int(k * RATE)
            b = min(len(track), a + len(shape))
            if a < b:
                curve[a:b] = np.minimum(curve[a:b], shape[: b - a])
        return track * curve[:, None]

    def finish(self, tail=0.6):
        n = int(self.length * RATE)
        x = self.out[:n]
        x = s.fade(x, 0.002, tail)
        return np.tanh(1.15 * x / max(np.percentile(np.abs(x), 99.7), 1e-6) * 0.7)
