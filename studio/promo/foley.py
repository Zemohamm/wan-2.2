"""Sound effects for ads, all made from scratch."""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import beats as b  # noqa: E402
import sound as s  # noqa: E402

RATE = s.RATE


def _noise(t, seed=0):
    return np.random.default_rng(seed).standard_normal(len(t))


def chirp(notes=3, seed=0):
    """A small bird."""
    rng, out = np.random.default_rng(seed), np.zeros((int((0.13 * notes + 0.25) * RATE), 2))
    for i in range(notes):
        t = s.times(rng.uniform(.055, .1))
        p = t / t[-1]
        f = rng.uniform(3300, 3900) + rng.uniform(900, 1900) * np.sin(np.pi * p * rng.uniform(.8, 1.6)) + 260 * np.sin(2 * np.pi * 46 * t)
        x = np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.sin(np.pi * p) ** .8
        s.place(out, s.stereo(x, .25), i * rng.uniform(.1, .14), rng.uniform(.7, 1))
    return s.reverb(s.norm(out), .5, .12, 9000)


def clippers(seconds, bite=(), seed=0):
    """Electric hair clippers. bite: moments where they cut through thick hair and the motor strains."""
    t = s.times(seconds)
    load = sum(np.exp(-((t - k) / .09) ** 2) for k in bite) if len(bite) else np.zeros(len(t))
    f = 118 * (1 - .10 * load) * (1 + .004 * np.sin(2 * np.pi * 7 * t))
    phase = 2 * np.pi * np.cumsum(f) / RATE
    x = sum(np.sin(h * phase + h * .7) * (1 if h % 2 else .45) / h ** .55 for h in range(1, 34))
    x = s.band(np.tanh(x * .5), 100, 6500) + .35 * s.band(_noise(t, seed), 2500, 9000) * (.4 + 1.6 * load) * (.6 + .4 * np.sign(np.sin(phase)))
    return s.stereo(s.fade(s.norm(x), .03, .06))


def snip(count=2, gap=.15, seed=0):
    out, rng = np.zeros((int((count * gap + .4) * RATE), 2)), np.random.default_rng(seed)
    for i in range(count):
        for delay, gain in ((0, .45), (.052, 1)):
            t = s.times(.16)
            x = sum(a * np.sin(2 * np.pi * f * rng.uniform(.985, 1.015) * t) * np.exp(-t * d) for f, a, d in ((3150, .5, 60), (4720, .8, 48), (6890, .7, 55), (9200, .4, 70)))
            x += .9 * s.band(_noise(t, seed + i), 2800, 12000) * np.exp(-t * 210)
            s.place(out, s.stereo(s.fade(s.norm(x), .0004, .02), -.15 + .3 * (i % 2)), i * gap + delay, gain)
    return s.reverb(s.norm(out), .4, .1, 9000)


def razor(seconds=.55, seed=1):
    t = s.times(seconds)
    x = s.sweep_noise(seconds, 2300, 5200, .4, seed, shape=lambda p: np.sin(np.pi * p) ** .7 * (.75 + .25 * np.sin(p * 90)))
    return s.stereo(s.fade(s.norm(x), .01, .05), .1)


def sparkle(root="C6", up=(0, 4, 7, 12, 16), gap=.045, seed=0):
    out = np.zeros((int((len(up) * gap + 1.2) * RATE), 2))
    for i, n in enumerate(up):
        t = s.times(1.0)
        f = b.hz(root) * 2 ** (n / 12)
        x = (np.sin(2 * np.pi * f * t) + .35 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 9)) * np.exp(-t * 5.5)
        s.place(out, s.stereo(s.fade(x, .001, .05), -.5 + i / max(1, len(up) - 1)), i * gap, .7 + .3 * i / len(up))
    return s.reverb(s.norm(out), 1.4, .3, 9500)


def ding(freq=1975, seconds=1.4):
    t = s.times(seconds)
    x = sum(a * np.sin(2 * np.pi * freq * r * t) * np.exp(-t * d) for r, a, d in ((1, 1, 3.4), (2.71, .5, 6), (5.15, .3, 11), (8.4, .15, 18)))
    return s.reverb(s.stereo(s.fade(s.norm(x), .0006, .1), .2), 1.2, .2, 9000)


def scratch(pattern=((0, 1), (.09, -1), (.16, 1.4), (.23, -1.4), (.29, 2.2)), seconds=.42, seed=0):
    """A record pushed back and forth under the needle."""
    body = b.brass(("D4", "F4", "A4", "C5"), .8, 4200, seed).mean(1) + .25 * s.band(_noise(s.times(1.7), 3), 1500, 7000)
    t = s.times(seconds)
    speed = np.zeros(len(t))
    for i, (start, rate) in enumerate(pattern):
        stop = pattern[i + 1][0] if i + 1 < len(pattern) else seconds
        k = (t >= start) & (t < stop)
        speed[k] = rate * np.sin(np.pi * np.clip((t[k] - start) / (stop - start), 0, 1)) ** .6 * 1.6
    where = np.abs(np.cumsum(speed) + 2600)
    x = np.interp(where, np.arange(len(body)), body) * np.clip(np.abs(speed), 0, 1)
    return s.stereo(s.fade(s.norm(s.band(x, 250, 9000)), .003, .02))


def soft_land(size=1.0, seed=0, wet=.3):
    """Food landing on food. size below 1 is lighter and higher."""
    t = s.times(.28)
    x = np.sin(2 * np.pi * np.cumsum((70 + 75 * np.exp(-t * 34)) / size ** .8) / RATE) * np.exp(-t * 17)
    x += .5 * s.band(_noise(t, seed), 260, 1500) * np.exp(-t * 42) + wet * s.band(_noise(t, seed + 1), 1600, 6000) * np.exp(-t * 60)
    return s.stereo(s.fade(s.norm(np.tanh(1.5 * x)), .001, .03))


def crunch(seconds=.42, seed=0, grains=36):
    """A bite through something crisp."""
    rng, t = np.random.default_rng(seed), s.times(seconds)
    x = np.zeros(len(t))
    for _ in range(grains):
        a = int(abs(rng.normal(0, .09)) * RATE + rng.uniform(0, .16) * RATE)
        g = s.times(rng.uniform(.004, .017))
        if a + len(g) < len(x):
            x[a:a + len(g)] += s.band(rng.standard_normal(len(g) + 400), rng.uniform(500, 1500), rng.uniform(3500, 9500))[400:] * np.exp(-g * rng.uniform(150, 420)) * rng.uniform(.25, 1)
    return s.reverb(s.stereo(s.norm(x)), .3, .07, 6000)


def sizzle(seconds=2.0, seed=0):
    rng, t = np.random.default_rng(seed), s.times(seconds)
    x = .5 * s.norm(s.band(_noise(t, seed), 3200, 13000)) * (.7 + .3 * np.interp(t, np.linspace(0, seconds, 24), rng.random(24)))
    for _ in range(int(seconds * 46)):
        a, g = int(rng.uniform(0, seconds - .03) * RATE), s.times(rng.uniform(.002, .012))
        x[a:a + len(g)] += rng.standard_normal(len(g)) * np.exp(-g * 420) * rng.uniform(.15, .9)
    return s.stereo(s.fade(s.norm(s.band(x, 1500)), .12, .3), -.1)


def boing(freq=150, seconds=.55):
    t = s.times(seconds)
    f = freq * (1 + .9 * np.exp(-t * 5)) * (1 + .22 * np.exp(-t * 4) * np.sin(2 * np.pi * 13 * t))
    x = np.sin(2 * np.pi * np.cumsum(f) / RATE) + .4 * np.sin(4 * np.pi * np.cumsum(f) / RATE)
    return s.stereo(s.fade(x * np.exp(-t * 5.5), .002, .05))


def pop_up(start=320, end=980, seconds=.12):
    t = s.times(seconds)
    f = start * (end / start) ** (t / seconds)
    return s.stereo(s.fade(np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-t * 9), .002, .03))


def wind(seconds=2.0, seed=0):
    rng, t = np.random.default_rng(seed), s.times(seconds)
    x = s.sweep_noise(seconds, 420, 760, .3, seed, shape=lambda p: .5 + .5 * np.sin(np.pi * p)) + .6 * s.sweep_noise(seconds, 900, 560, .22, seed + 1, shape=lambda p: np.sin(np.pi * p) ** 2)
    return s.stereo(s.fade(s.norm(x), .2, .4), .2)


def cricket(seconds=1.6, seed=0):
    out = np.zeros((int(seconds * RATE), 2))
    for start in np.arange(.05, seconds - .2, .62):
        for i in range(3):
            t = s.times(.042)
            s.place(out, s.stereo(np.sin(2 * np.pi * 4350 * t) * np.sin(np.pi * t / t[-1]) ** 1.2 * (.7 + .3 * np.sign(np.sin(2 * np.pi * 120 * t))), .5), start + i * .055)
    return s.norm(out)


def punch(seed=0, weight=1.0):
    t = s.times(.3)
    x = np.sin(2 * np.pi * np.cumsum(62 + 130 * np.exp(-t * 48)) / RATE) * np.exp(-t * 15) * weight
    x += .8 * s.band(_noise(t, seed), 700, 5200) * np.exp(-t * 95) + .3 * s.band(_noise(t, seed + 1), 200, 900) * np.exp(-t * 38)
    return s.reverb(s.stereo(s.norm(np.tanh(2.2 * x))), .45, .13, 5000)


def ring_bell(times_=1):
    out = np.zeros((int((times_ * .24 + 1.9) * RATE), 2))
    for i in range(times_):
        t = s.times(1.8)
        x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in ((742, .8, 2.6), (1236, .9, 3), (1893, .7, 4), (2610, .5, 5), (3480, .4, 7), (4820, .25, 10)))
        s.place(out, s.stereo(s.fade(s.norm(x), .0006, .2)), i * .24)
    return s.reverb(s.norm(out), 1.0, .15, 9000)


def tick(high=True):
    t = s.times(.05)
    f = 2600 if high else 1900
    return s.stereo((np.sin(2 * np.pi * f * t) + .5 * _noise(t, 2) * np.exp(-t * 900)) * np.exp(-t * 160))


def crowd(seconds=2.0, people=26, seed=0):
    """Happy restaurant talk: many soft voices at once, no real words."""
    rng, t = np.random.default_rng(seed), s.times(seconds)
    out = np.zeros((len(t), 2))
    for _ in range(people):
        f0 = rng.uniform(105, 270) * np.interp(t, np.linspace(0, seconds, 9), rng.uniform(.85, 1.2, 9))
        raw = 2 * ((np.cumsum(f0) / RATE) % 1) - 1
        beat = np.clip(np.interp(t, np.linspace(0, seconds, int(seconds * 9) + 2), rng.uniform(-.5, 1, int(seconds * 9) + 2)), 0, 1)
        v = rng.uniform(420, 780), rng.uniform(1000, 1900)
        x = sum(s.band(raw, f * .85, f * 1.15) * a for f, a in zip(v, (1, .5)))
        out += s.stereo(s.norm(x) * beat, rng.uniform(-.9, .9)) * rng.uniform(.2, 1)
    return s.reverb(s.fade(s.norm(out), .25, .4), 1.0, .3, 3500)[: len(t)]


def register():
    """Cash drawer."""
    out = np.zeros((int(1.5 * RATE), 2))
    s.place(out, snip(1), 0, .5)
    s.place(out, ding(2350, 1.1), .09, .8)
    s.place(out, ding(3135, 1.1), .17, .7)
    return s.norm(out)


def tape_stop(track, at, seconds=.4):
    """Slow the music to a halt, in place, then keep it silent. Returns the index where silence starts."""
    a, n = int(at * RATE), int(seconds * RATE)
    k = np.linspace(0, 1, n)
    where = a + np.cumsum((1 - k) ** 1.3)
    for c in range(track.shape[1]):
        track[a:a + n, c] = np.interp(where, np.arange(len(track)), track[:, c]) * (1 - k ** 4)
    return a + n


def knock(times_=3, gap=.19):
    out = np.zeros((int((times_ * gap + .5) * RATE), 2))
    for i in range(times_):
        t = s.times(.16)
        x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in ((168, 1, 34), (287, .7, 42), (455, .4, 60))) + .4 * s.band(_noise(t, i), 500, 3000) * np.exp(-t * 180)
        s.place(out, s.stereo(s.fade(s.norm(x), .0005, .02), .15), i * gap, 1 if i else .85)
    return s.reverb(s.norm(out), .4, .15, 4000)


def womp(seconds=.9, start=233, end=147):
    """A sad little horn that sinks."""
    t = s.times(seconds)
    f = start * (end / start) ** np.clip((t - .28) / (seconds - .3), 0, 1) * (1 + .013 * np.sin(2 * np.pi * 6 * t))
    phase = 2 * np.pi * np.cumsum(f) / RATE
    x = sum(np.sin(h * phase) / h ** 1.1 * np.exp(-(h * f.mean() / 1500) ** 2) for h in range(1, 12))
    wah = s.band(np.tanh(1.4 * x), 180, 1900)
    return s.reverb(s.stereo(s.fade(s.norm(wah), .04, .2)), .7, .16, 4000)


def notify():
    """A phone gets a message."""
    out = np.zeros((int(1.0 * RATE), 2))
    for i, f in enumerate((1318.5, 1760.0)):
        t = s.times(.5)
        s.place(out, s.stereo(s.fade((np.sin(2 * np.pi * f * t) + .3 * np.sin(4 * np.pi * f * t) * np.exp(-t * 14)) * np.exp(-t * 9), .002, .05), .1), i * .1)
    return s.reverb(s.norm(out), .5, .12, 9000)


def snore(seconds=1.5, seed=0):
    """Rattling breath in, soft whistle out."""
    t = s.times(seconds)
    p, x = t / seconds, _noise(t, seed)
    inn = s.band(x, 180, 1500) * (.35 + .65 * np.clip(np.sin(2 * np.pi * 27 * t + 1.4 * np.sin(2 * np.pi * 3 * t)), 0, 1)) * np.sin(np.pi * np.clip(p / .52, 0, 1)) ** .8
    q = np.clip((p - .58) / .42, 0, 1)
    out = np.sin(2 * np.pi * np.cumsum(900 - 260 * q) / RATE) * np.sin(np.pi * q) ** 1.5 * .16 + s.band(x, 1200, 4000) * np.sin(np.pi * q) * .10
    return s.reverb(s.stereo(s.norm(s.norm(inn) + out), -.25), .5, .12, 6000)


def blower(seconds=.75, base=392, seed=0):
    """A paper party blower: it unrolls, honks and sags."""
    t = s.times(seconds)
    p = t / seconds
    f = base * np.interp(p, [0, .08, .7, 1], [.80, 1.0, 1.02, .74]) * (1 + .012 * np.sin(2 * np.pi * 31 * t))
    ph = np.cumsum(f) / RATE
    raw = np.sign(np.sin(2 * np.pi * ph)) * .5 + (2 * (ph % 1) - 1) * .6
    x = s.band(raw, 420, 3400) * np.interp(p, [0, .05, .75, 1], [0, 1, .8, 0]) + .22 * s.band(_noise(t, seed), 2500, 8000) * np.interp(p, [0, .03, .2, 1], [0, 1, .15, 0])
    return s.reverb(s.stereo(s.norm(x), -.2), .4, .10, 7000)


def rip(seconds=.38, seed=0):
    t, rng = s.times(seconds), np.random.default_rng(seed)
    steps = np.repeat(rng.uniform(.15, 1, int(seconds * 130) + 1), RATE // 130 + 1)[: len(t)]
    x = s.sweep_noise(seconds, 1500, 5200, .7, seed) * steps * np.interp(t / seconds, [0, .1, .8, 1], [0, 1, .9, 0])
    return s.stereo(s.norm(x), .1)


def birds(seconds=2.4, seed=0):
    rng, out = np.random.default_rng(seed), np.zeros((int((seconds + 1) * RATE), 2))
    at = .05
    while at < seconds - .4:
        s.place(out, chirp(int(rng.integers(2, 5)), int(rng.integers(1000))) * [rng.uniform(.4, 1), rng.uniform(.4, 1)], at, rng.uniform(.5, 1))
        at += rng.uniform(.38, .8)
    return s.fade(s.norm(out[: int(seconds * RATE)]), .05, .4)


def clink():
    t = s.times(.7)
    return s.reverb(s.stereo(s.fade(s.norm(sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in ((2480, 1, 14), (3910, .7, 18), (6120, .45, 26), (7400, .3, 34)))), .0006, .1), .2), .4, .10, 9000)


def firework(seed=0, rise=.55):
    """Whistle up, thump, crackle."""
    rng, up = np.random.default_rng(seed), s.times(rise)
    q = up / rise
    whistle = np.sin(2 * np.pi * np.cumsum(900 + 1700 * q + 40 * np.sin(2 * np.pi * 21 * up)) / RATE) * np.sin(np.pi * q) ** .7 * .22
    t = s.times(1.5)
    boom = np.sin(2 * np.pi * np.cumsum(46 + 90 * np.exp(-t * 22)) / RATE) * np.exp(-t * 6) + .6 * s.band(_noise(t, seed), 150, 2400) * np.exp(-t * 11)
    out = np.zeros((int((rise + 1.9) * RATE), 2)); s.place(out, s.stereo(whistle), 0); s.place(out, s.stereo(s.norm(boom)), rise, .9)
    for _ in range(46):
        c = s.times(.02)
        s.place(out, s.stereo(s.band(_noise(c, int(rng.integers(9999))), 2500, 9000) * np.exp(-c * 260), rng.uniform(-.8, .8)), rise + .12 + rng.exponential(.38), rng.uniform(.08, .34))
    return s.reverb(s.norm(out), 1.4, .22, 6000)


def cannon():
    """A giant confetti cannon: thump, blast of air, paper falling."""
    t = s.times(1.7)
    x = 1.2 * np.sin(2 * np.pi * np.cumsum(40 + 120 * np.exp(-t * 26)) / RATE) * np.exp(-t * 7) + .9 * s.band(_noise(t, 3), 300, 7000) * np.exp(-t * 15)
    flutter = s.band(_noise(t, 5), 3500, 9500) * np.clip(np.sin(2 * np.pi * 17 * t) + .4 * np.sin(2 * np.pi * 29 * t), 0, 1) * np.interp(t, [0, .2, .5, 1.7], [0, .1, .16, 0])
    return s.reverb(s.stereo(s.norm(np.tanh(1.8 * x) + flutter)), 1.0, .16, 7000)
