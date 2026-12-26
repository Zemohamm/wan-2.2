"""An original dark-Christmas score: music box, sleigh bells, low strings and drums in D minor.

sections: list of (start, end, mood). Moods: hook, sneaky, alarm, xmas, hush, chase, wind_down.
Each section starts its own bar, so musical hits land on picture cuts.
"""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import sound as s  # noqa: E402

BEAT = 60 / 112
CHORDS = {"Dm": ("D", ["D5", "F5", "A5", "D6", "C#6", "A5", "F5", "E5"], "D2"), "Bb": ("Bb", ["D5", "F5", "Bb5", "D6", "C6", "Bb5", "F5", "D5"], "Bb1"),
          "Gm": ("G", ["D5", "G5", "Bb5", "D6", "C6", "Bb5", "G5", "F5"], "G1"), "A": ("A", ["E5", "A5", "C#6", "E6", "D6", "C#6", "Bb5", "G5"], "A1")}
ROUND = ["Dm", "Bb", "Gm", "A"]


@lru_cache(maxsize=None)
def box(name, vel=1.0):
    return s.stereo(s.musicbox(s.note(name), 1.7, vel), 0.25)


@lru_cache(maxsize=None)
def string(name, seconds, octave=0, seed=0):
    return s.stereo(s.bow(s.note(name) * 2 ** octave, seconds, 1.0, 9, seed), -0.2)


@lru_cache(maxsize=None)
def kit(kind):
    return {"low": lambda: s.stereo(s.drum(46, 125, 1.0, 0.3, 1)), "mid": lambda: s.stereo(s.drum(82, 190, 0.5, 0.5, 2), 0.2),
            "bell": lambda: s.stereo(s.sleigh(1.0, 0), 0.35), "bell2": lambda: s.stereo(s.sleigh(1.0, 1), -0.35)}[kind]()


def lay(track, start, end, mood):
    bars = int(np.ceil((end - start) / (BEAT * 4)))
    fits = lambda t: start <= t < end - 0.02
    for bar in range(bars):
        root, tune, bass = CHORDS[ROUND[bar % 4]]
        t0 = start + bar * BEAT * 4
        for step in range(8):
            t = t0 + step * BEAT / 2
            if not fits(t):
                continue
            strong = step in (0, 4)
            if mood == "hook" and step % 2 == 0:
                s.place(track, box(tune[step], 1.0), t, 0.22)
            if mood in ("sneaky", "xmas", "chase"):
                s.place(track, box(tune[step], 1.0), t, {"sneaky": 0.20, "xmas": 0.27, "chase": 0.15}[mood] * (1.15 if strong else 0.85))
            if mood == "sneaky" and step % 2 == 0:
                s.place(track, string(bass, 0.26, 1), t, 0.26 if strong else 0.17)
            if mood == "xmas":
                s.place(track, kit("bell" if step % 2 else "bell2"), t, 0.13 if step % 2 == 0 else 0.075)
                if step in (0, 3, 6):
                    s.place(track, string(bass, 0.34, 1), t, 0.25)
                if step in (0, 4):
                    s.place(track, kit("low"), t, 0.30 if step == 0 else 0.20)
            if mood == "chase":
                s.place(track, string(bass, 0.20, 1, step % 3), t, 0.36 if strong else 0.25)
                s.place(track, kit("bell"), t, 0.06)
                if step in (0, 3, 6):
                    s.place(track, kit("low"), t, 0.44 if step == 0 else 0.30)
                if step in (2, 7):
                    s.place(track, kit("mid"), t, 0.22)
            if mood == "alarm" and step == 0:
                s.place(track, kit("low"), t, 0.4)
            if mood == "wind_down" and step % 2 == 0:
                s.place(track, box(tune[step], 1.0), t + 0.012 * step, 0.24)
        if fits(t0) and mood in ("xmas", "chase"):
            high = s.stereo(s.bow(s.note(tune[2]), BEAT * 3.6, 1, 7, bar), 0.1)
            s.place(track, high[: int((end - t0) * s.RATE)], t0, 0.05)


def score(sections, length):
    track = np.zeros((int((length + 3) * s.RATE), 2))
    pads = {"hook": 0.13, "sneaky": 0.06, "alarm": 0.17, "xmas": 0.05, "hush": 0.10, "chase": 0.10, "wind_down": 0.12}
    for number, (start, end, mood) in enumerate(sections):
        lay(track, start, end, mood)
        pad = s.fade(s.drone(s.note("D2"), end - start + 0.25, number), 0.25, 0.3)
        pad += 0.4 * s.fade(s.drone(s.note("A2" if mood != "alarm" else "G#2"), end - start + 0.25, number + 9), 0.4, 0.3)
        s.place(track, pad, start, pads[mood])
    wet = s.reverb(track, 1.9, 0.24, 5200)[: int(length * s.RATE)]
    return wet
