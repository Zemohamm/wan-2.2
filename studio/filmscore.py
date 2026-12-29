"""A film-style score that plays from the first second to the last and follows the story.

    music = make(length, [(0, .9), (8, .4), (30, 1)], root="C", mood="chase")

The points are (second, intensity 0..1). Everything sits above 180 Hz as well as below it, so a phone speaker plays it.
"""
import numpy as np

import sound as s

R = s.RATE
# chords as semitones from the root: a four-bar loop with one memorable melody on top
MOODS = {
    "chase": dict(bpm=126, chords=[(0, 3, 7), (-4, 0, 3), (5, 8, 12), (-1, 2, 7)], tune=[7, None, 8, 7, 3, None, 2, 0, 3, None, 5, 3, 2, None, -1, None]),
    "mystery": dict(bpm=96, chords=[(0, 3, 7), (1, 5, 8), (0, 3, 7), (-1, 2, 6)], tune=[12, None, 11, None, 7, None, 8, None, 7, None, 3, 2, 0, None, -1, None]),
    "lullaby": dict(bpm=108, chords=[(0, 3, 7), (-4, 0, 3), (3, 7, 10), (-1, 2, 5)], tune=[12, 10, 7, None, 8, 7, 3, None, 10, 7, 3, None, 5, 2, -1, None]),
    "romance": dict(bpm=88, chords=[(0, 4, 7), (-3, 0, 4), (5, 9, 12), (-5, -1, 2)], tune=[7, None, 12, 11, 9, None, 7, 4, 9, None, 7, 5, 4, None, 2, None]),
    "sorrow": dict(bpm=76, chords=[(0, 3, 7), (-4, 0, 3), (3, 7, 10), (-2, 2, 5)], tune=[7, None, 10, 12, 8, None, 7, 3, 10, None, 7, 5, 5, None, 2, None]),
}


def piano(freq, seconds=1.4, vel=1.0):
    t = s.times(seconds)
    x = sum(np.sin(2 * np.pi * freq * k * (1 + .0004 * k * k) * t) * np.exp(-t * (1.6 + 1.1 * k)) / k ** 1.25 for k in range(1, 9) if freq * k < 9000)
    return s.fade(x * vel, .003, .08)


def strings(freqs, seconds, seed=0):
    """A held string section, wide and slowly moving."""
    rng, t, out = np.random.default_rng(seed), s.times(seconds), np.zeros((int(seconds * R) + 1, 2))
    for f0 in freqs:
        for side in (0, 1):
            for _ in range(3):
                f, vib = f0 * 2 ** (rng.normal(0, 5) / 1200), rng.uniform(4.6, 5.6)
                phase = 2 * np.pi * f * t + .35 * np.sin(2 * np.pi * vib * t + rng.uniform(0, 6))
                y = sum(np.sin(k * phase + rng.uniform(0, 6)) / k ** 1.35 for k in range(1, 10) if f * k < 7000)
                out[:len(y), side] += y[:len(out)]
    return s.fade(s.norm(out[:len(t)]), min(.35, seconds / 4), min(.45, seconds / 4))


def make(length, points, root="C", mood="mystery", seed=0):
    m, n = MOODS[mood], int(length * R)
    beat, bar = 60 / m["bpm"], 240 / m["bpm"]
    pad, keys, low, hits = (np.zeros((n + 6 * R, 2)) for _ in range(4))
    base = s.note(root + "4")
    hz = lambda semi, octave=0: base * 2 ** (semi / 12 + octave)
    at = lambda t: float(np.interp(t, [p[0] for p in points], [p[1] for p in points]))
    ch = {}
    for b in range(int(length / bar) + 1):
        t0, chord = b * bar, m["chords"][b % 4]
        if b % 4 not in ch:
            ch[b % 4] = strings([hz(chord[0], -1), hz(chord[1]), hz(chord[2])], bar + .45, b)
        s.place(pad, ch[b % 4], t0, .9)
        for e in range(8):                                  # the running figure
            t = t0 + e * beat / 2
            k = at(t)
            tone = chord[[0, 1, 2, 1, 0, 2, 1, 2][e]] + (12 if e in (2, 5, 7) else 0)
            s.place(keys, s.stereo(piano(hz(tone), 1.0, .5 + .25 * (e % 4 == 0)), .25 if e % 2 else -.25), t, .55 + .35 * k)
            if k > .35:
                s.place(low, s.stereo(s.bow(hz(chord[0], -1), beat * .55, 1, 12, e % 3)), t, .75 * k * (1 if e % 4 == 0 else .7))
        for e in range(4):                                  # the melody people remember
            note = m["tune"][(b % 4) * 4 + e]
            if note is not None:
                s.place(keys, s.stereo(s.musicbox(hz(note, 1 if note < 10 else 0), 1.8, .8)), t0 + e * beat, .6)
        for e in range(4):
            t = t0 + e * beat
            k = at(t)
            if k > .55 and e % 2 == 0:
                s.place(hits, s.stereo(s.drum(60, 190, .5, .5)), t, .9 * k)
            if k > .75 and e % 2 == 1:
                s.place(hits, s.stereo(s.drum(110, 320, .22, .8, e)), t, .5 * k)
    mix = .5 * pad + .62 * keys + .5 * low + .6 * hits
    mix = s.reverb(mix, 1.8, .22)[:n]
    curve = np.interp(np.arange(n) / R, [p[0] for p in points], [.62 + .38 * p[1] for p in points])
    return s.fade(s.norm(mix) * curve[:, None], .01, .5)


def under(mix_module, music, voice, below=10.0, dip=3.0):
    """Set the score `below` dB under the voice, measured on what a phone speaker can play, and dip it a little under words."""
    heard = np.stack([s.band(music[:, c], 200, 9000) for c in (0, 1)], 1)
    words = np.stack([s.band(voice, 200, 9000)] * 2, 1)
    gain = mix_module.loudness(words)[0] - below - mix_module.loudness(heard)[0]
    return mix_module.duck(music * 10 ** (gain / 20), voice, dip, hold=.15, release=.35)
