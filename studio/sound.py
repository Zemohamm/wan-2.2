"""Original music and sound effects, made from scratch with numpy and scipy. Nothing is sampled, so nothing can be claimed.

Every maker returns a stereo float array at 48 kHz. Use place() to put sounds on a timeline.
"""
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

RATE = 48000


def times(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def stereo(mono, pan=0.0):
    return np.stack([mono * np.cos((pan + 1) * np.pi / 4), mono * np.sin((pan + 1) * np.pi / 4)], 1) * 1.2


def band(x, low=None, high=None, order=2):
    if low and high:
        sos = butter(order, [low, high], "bandpass", fs=RATE, output="sos")
    elif low:
        sos = butter(order, low, "highpass", fs=RATE, output="sos")
    else:
        sos = butter(order, high, "lowpass", fs=RATE, output="sos")
    return sosfilt(sos, x, axis=0)


def norm(x, peak=1.0):
    return x * (peak / max(np.abs(x).max(), 1e-9))


def fade(x, start=0.005, end=0.02):
    x = x.copy()
    a, b = max(1, int(start * RATE)), max(1, int(end * RATE))
    ramp = lambda n: 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n))
    shape = (-1,) + (1,) * (x.ndim - 1)
    x[:a] *= ramp(a).reshape(shape)
    x[-b:] *= ramp(b)[::-1].reshape(shape)
    return x


def place(track, sound, at, gain=1.0):
    start = int(round(at * RATE))
    if start < 0:
        sound, start = sound[-start:], 0
    end = min(len(track), start + len(sound))
    if end > start:
        track[start:end] += sound[: end - start] * gain


_rooms = {}


def reverb(x, seconds=2.2, wet=0.3, dark=4500, seed=5):
    key = (seconds, dark, seed)
    if key not in _rooms:
        rng = np.random.default_rng(seed)
        t = times(seconds)
        tail = rng.standard_normal((len(t), 2)) * np.exp(-6.2 * t / seconds)[:, None]
        tail = band(band(tail, high=dark), low=140)
        tail[: int(0.012 * RATE)] *= 0.15
        _rooms[key] = tail / np.sqrt((tail ** 2).sum(0))
    room = _rooms[key]
    padded = np.vstack([x, np.zeros((len(room), 2))])
    return padded + wet * np.stack([fftconvolve(padded[:, c], room[:, c])[: len(padded)] for c in (0, 1)], 1)


def note(name):
    step = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[name[0]]
    step += {"#": 1, "b": -1}.get(name[1] if len(name) > 2 else "", 0)
    return 440 * 2 ** ((step + 12 * (int(name[-1]) + 1) - 69) / 12)


# ---- instruments -------------------------------------------------------------

def musicbox(freq, seconds=1.6, vel=1.0):
    t = times(seconds)
    parts = [(1, 1, 2.6), (2.003, .32, 4.0), (3.01, .10, 7), (5.42, .11, 13), (8.9, .05, 24)]
    x = sum(a * np.sin(2 * np.pi * freq * r * t) * np.exp(-d * t) for r, a, d in parts if freq * r < 18000)
    return fade(x * vel, 0.001, 0.05)


def bow(freq, seconds, vel=1.0, bright=9, seed=0):
    """Short bowed-string note: many slightly detuned rich waves."""
    rng, t = np.random.default_rng(seed), times(seconds)
    x = np.zeros(len(t))
    for _ in range(5):
        f = freq * 2 ** (rng.normal(0, 7) / 1200)
        for h in range(1, bright + 1):
            if f * h < 9000:
                x += np.sin(2 * np.pi * f * h * t + rng.uniform(0, 6.28)) / h ** 1.15
    shape = np.minimum(t / 0.018, 1) * np.exp(-t * 2.4 / seconds)
    return fade(norm(x) * shape * vel, 0.004, 0.03)


def drone(freq, seconds, seed=0):
    rng, t = np.random.default_rng(seed), times(seconds)
    out = np.zeros((len(t), 2))
    for side in (0, 1):
        for _ in range(4):
            f = freq * 2 ** (rng.normal(0, 6) / 1200)
            for h in range(1, 9):
                wave = 1 + 0.5 * np.sin(2 * np.pi * rng.uniform(.05, .22) * t + rng.uniform(0, 6.28))
                out[:, side] += wave * np.sin(2 * np.pi * f * h * t + rng.uniform(0, 6.28)) / h ** 1.6
    return norm(out)


def drum(low=48, high=130, seconds=0.9, click=0.35, seed=1):
    t, rng = times(seconds), np.random.default_rng(seed)
    freq = low + (high - low) * np.exp(-t * 26)
    x = np.sin(2 * np.pi * np.cumsum(freq) / RATE) * np.exp(-t * 5.2)
    x += click * band(rng.standard_normal(len(t)), 300, 2800) * np.exp(-t * 55)
    return norm(np.tanh(1.8 * x))


def sleigh(vel=1.0, seed=0):
    t, rng = times(0.22), np.random.default_rng(seed)
    x = band(rng.standard_normal(len(t)), 5200, 14000) * np.exp(-t * 34)
    for f in rng.uniform(4300, 9800, 9):
        x += 0.16 * np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t * rng.uniform(16, 34))
    return norm(x) * vel


# ---- effects -----------------------------------------------------------------

def sweep_noise(seconds, start, end, width=0.55, seed=0, shape=None):
    """Noise whose colour slides from one pitch to another."""
    rng, t = np.random.default_rng(seed), times(seconds)
    x, bands = rng.standard_normal(len(t)), np.geomspace(min(start, end) * .6, max(start, end) * 1.6, 14)
    centre = np.log(start) + (np.log(end) - np.log(start)) * t / seconds
    out = np.zeros(len(t))
    for f in bands:
        if f < 20000:
            out += band(x, f / 1.18, min(f * 1.18, 23000)) * np.exp(-((np.log(f) - centre) / width) ** 2)
    return norm(out * (np.sin(np.pi * t / seconds) ** 1.6 if shape is None else shape(t / seconds)))


def whoosh(seconds=0.45, seed=0, up=True):
    a, b = (500, 5200) if up else (5200, 500)
    x = sweep_noise(seconds, a, b, seed=seed, shape=lambda p: np.where(p < .62, (p / .62) ** 2.2, ((1 - p) / .38) ** 1.4))
    t = np.linspace(-0.8, 0.8, len(x)) * (1 if seed % 2 else -1)
    return np.stack([x * np.cos((t + 1) * np.pi / 4), x * np.sin((t + 1) * np.pi / 4)], 1)


def riser(seconds=2.0, seed=0):
    t = times(seconds)
    p = t / seconds
    x = 0.8 * sweep_noise(seconds, 300, 7000, seed=seed, shape=lambda q: q ** 2.4)
    for ratio in (1, 1.498, 2.01):
        x += 0.22 * np.sin(2 * np.pi * np.cumsum(110 * ratio * 2 ** (1.6 * p ** 1.5)) / RATE) * p ** 2 * (0.6 + 0.4 * np.sin(2 * np.pi * (5 + 11 * p) * t))
    return stereo(fade(norm(x), 0.05, 0.012))


def impact(seconds=2.6, seed=0, weight=1.0):
    t, rng = times(seconds), np.random.default_rng(seed)
    x = 1.0 * np.sin(2 * np.pi * np.cumsum(34 + 85 * np.exp(-t * 11)) / RATE) * np.exp(-t * 2.1)
    x += 0.5 * band(rng.standard_normal(len(t)), 90, 900) * np.exp(-t * 13)
    x += 0.16 * band(rng.standard_normal(len(t)), 1500, 7000) * np.exp(-t * 24)
    return reverb(stereo(norm(np.tanh(1.6 * weight * x))), 2.4, 0.42, 3200)


def braam(freq=36.7, seconds=2.2, seed=3):
    """Huge low brass-like swell."""
    rng, t = np.random.default_rng(seed), times(seconds)
    out = np.zeros((len(t), 2))
    open_up = np.minimum(t / 0.09, 1) * np.exp(-t * 1.5)
    for side in (0, 1):
        for octave in (1, 2, 3):
            f = freq * octave * 2 ** (rng.normal(0, 9) / 1200)
            for h in range(1, 22):
                if f * h < 5000:
                    out[:, side] += np.sin(2 * np.pi * f * h * t + rng.uniform(0, 6.28)) / h ** 0.95 * open_up ** (1 + h * 0.10) / octave ** .5
    return reverb(fade(np.tanh(2.2 * norm(out)) * 0.8, 0.004, 0.2), 2.4, 0.35, 3500)


def metal(seconds=0.9, base=310, seed=0, thud=0.8):
    """An armoured hand landing on a desk."""
    t, rng = times(seconds), np.random.default_rng(seed)
    x = np.zeros(len(t))
    for ratio in (1, 1.47, 2.09, 2.56, 3.39, 4.11, 5.43, 6.8, 8.2):
        f = base * ratio * rng.uniform(.98, 1.02)
        x += np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t * (9 + 4.2 * ratio)) / ratio ** .55
    x += 0.7 * band(rng.standard_normal(len(t)), 1800, 9000) * np.exp(-t * 70)
    x = norm(x) * 0.6 + thud * norm(np.sin(2 * np.pi * np.cumsum(58 + 90 * np.exp(-t * 40)) / RATE) * np.exp(-t * 13))
    for delay in (0.028, 0.061):
        n = int(delay * RATE)
        x[n:] += 0.28 * x[:-n]
    return reverb(stereo(norm(x)), 1.1, 0.16, 6000)


def blade(seconds=1.7, seed=2):
    """A sword leaving its sheath."""
    t, rng = times(seconds), np.random.default_rng(seed)
    scrape = np.where(t < .26, (t / .26) ** 1.3, np.exp(-(t - .26) * 26))
    x = 0.55 * sweep_noise(seconds, 2600, 9500, .35, seed, shape=lambda p: scrape)
    ring = np.where(t > .2, np.exp(-(t - .2) * 3.4), 0) * np.clip((t - .2) / .012, 0, 1)
    for f, a in ((2310, .5), (3470, .9), (4985, .7), (6420, .5), (8210, .35), (10450, .2)):
        x += 0.3 * a * ring * (np.sin(2 * np.pi * f * t) + 0.7 * np.sin(2 * np.pi * f * 1.0035 * t + 1))
    return reverb(stereo(norm(x)), 1.8, 0.22, 9000)


def slide(seconds=0.7, seed=0):
    """Something heavy dragged across paper."""
    t, rng = times(seconds), np.random.default_rng(seed)
    rough = band(np.abs(rng.standard_normal(len(t))), high=38)
    x = band(rng.standard_normal(len(t)), 1100, 7800) * np.clip(rough / rough.mean(), .2, 2.2)
    x += 0.5 * band(rng.standard_normal(len(t)), 160, 620)
    return stereo(fade(norm(x), 0.09, 0.22), 0.1)


def scribble(seconds=1.6, strokes=7.5, seed=0):
    """Wax crayon strokes."""
    t, rng = times(seconds), np.random.default_rng(seed)
    pace = np.cumsum(strokes * (1 + 0.25 * np.interp(t, np.linspace(0, seconds, 9), rng.uniform(-1, 1, 9)))) / RATE
    push = np.abs(np.sin(np.pi * pace)) ** 0.8
    x = band(rng.standard_normal(len(t)), 900, 5200) * push + 0.35 * band(rng.standard_normal(len(t)), 240, 800) * push
    return stereo(fade(norm(x), 0.02, 0.08), -0.1)


def heartbeat(count=3, gap=0.62, seed=0):
    out = np.zeros((int((count * gap + 0.6) * RATE), 2))
    for i in range(count):
        for delay, gain in ((0, 1.0), (0.17, 0.62)):
            place(out, stereo(band(drum(40, 78, 0.34, 0.03, seed), high=170)), i * gap + delay, gain)
    return norm(out)


def shutter():
    rng, out = np.random.default_rng(4), np.zeros((int(0.2 * RATE), 2))
    for delay, gain in ((0, 1), (0.055, .7)):
        t = times(0.05)
        place(out, stereo(band(rng.standard_normal(len(t)), 1400, 9500) * np.exp(-t * 130)), delay, gain)
    return norm(out)


def pop(freq=620):
    t = times(0.11)
    return stereo(fade(np.sin(2 * np.pi * np.cumsum(freq * (1 + 1.1 * np.exp(-t * 48))) / RATE) * np.exp(-t * 36), 0.001, 0.02))


def alarm(count=2):
    out = np.zeros((int((count * 0.2 + 0.1) * RATE), 2))
    for i in range(count):
        t = times(0.13)
        x = np.sign(np.sin(2 * np.pi * 880 * t)) * 0.4 + np.sin(2 * np.pi * 1320 * t) * 0.5
        place(out, stereo(band(fade(x, 0.004, 0.03), high=5200)), i * 0.2)
    return norm(out)


def cheer(seconds=2.4, people=70, seed=0):
    """A theatre crowd: many separate voices shouting vowels, plus clapping."""
    rng, t = np.random.default_rng(seed), times(seconds)
    out = np.zeros((len(t), 2))
    vowels = ((800, 1250, 2700), (620, 1080, 2500), (420, 820, 2350), (720, 1700, 2600))
    for _ in range(people):
        length = rng.uniform(0.5, 1.5)
        n = times(min(length, seconds))
        base = rng.uniform(170, 520) * np.interp(n / n[-1], [0, .2, .7, 1], [.82, 1.12, 1.05, .78])
        phase = np.cumsum(base * (1 + 0.012 * np.sin(2 * np.pi * rng.uniform(4, 7) * n))) / RATE
        raw = 2 * (phase % 1) - 1 + 0.25 * rng.standard_normal(len(n))
        voice = sum(band(raw, f * .88, f * 1.12) * a for f, a in zip(vowels[rng.integers(4)], (1, .7, .35)))
        voice = fade(norm(voice), 0.07, 0.25) * rng.uniform(.3, 1)
        place(out, stereo(voice, rng.uniform(-.9, .9)), abs(rng.normal(0, 0.28)) + rng.uniform(0, max(seconds - length, 0.01)) * rng.integers(0, 2))
    for _ in range(int(people * seconds * 2.2)):
        c = times(0.03)
        place(out, stereo(band(rng.standard_normal(len(c)), 900, 4200) * np.exp(-c * 190), rng.uniform(-.9, .9)), rng.uniform(0.1, seconds - .05), rng.uniform(.05, .3))
    shape = np.minimum(t / 0.16, 1) * np.interp(t / seconds, [0, .55, 1], [1, .85, 0])
    return norm(reverb(norm(out) * shape[:, None], 1.6, 0.35, 5000)[: len(t)])


def thunder(seconds=3.0, seed=6):
    t, rng = times(seconds), np.random.default_rng(seed)
    crackle = np.interp(t, np.linspace(0, seconds, 46), rng.random(46) ** 2.2)
    x = band(rng.standard_normal(len(t)), 60, 420) * crackle * np.exp(-t * 1.2) * 2.4
    x += band(rng.standard_normal(len(t)), 700, 6500) * np.exp(-t * 15) * 0.8
    x += np.sin(2 * np.pi * np.cumsum(30 + 40 * np.exp(-t * 5)) / RATE) * np.exp(-t * 2.2) * .7
    return reverb(stereo(norm(np.tanh(1.7 * x))), 2.4, 0.3, 3000)
