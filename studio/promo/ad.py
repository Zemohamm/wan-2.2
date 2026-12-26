"""Voice, music and effects for one ad, then the finished video. Used by projects/ads/*/audio.py."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

STUDIO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(STUDIO), str(STUDIO / "voice")]
import mix  # noqa: E402
import sound as s  # noqa: E402
from join import join, load_choice  # noqa: E402

RATE = s.RATE


class Ad:
    def __init__(self, folder, takes, lead=0.0, tail=1.2, out=None):
        """takes: one dict per line, e.g. {'take': '00_1', 'gap': .15, 'speed': 1.04, 'longest': .3}"""
        self.home, self.cues = Path(folder).resolve(), {}
        self.out = Path(out).resolve() if out else self.home
        lines = json.loads((self.home / "lines.json").read_text())
        picks = []
        for t in takes:
            t = dict(t)
            picks.append(load_choice(self.home / t.pop("folder", "takes"), t.pop("take"), **t))
        self.voice, self.words, self.spans = join([p.pop("text", l) for p, l in zip(picks, lines)], picks, lead)
        self.length = round((self.spans[-1][1] + tail) * 30) / 30
        self.voice = np.pad(self.voice, (0, max(0, int((self.length + 1) * RATE) - len(self.voice))))[: int(self.length * RATE)]
        self.fx = np.zeros((int((self.length + 3) * RATE), 2))

    def at(self, word, nth=0, end=False):
        plain = lambda w: "".join(c for c in w.lower() if c.isalnum() or c == "'")
        return [w for w in self.words if plain(w["word"]) == plain(word)][nth]["end" if end else "start"]

    def line(self, n, end=False):
        return self.spans[n][1 if end else 0]

    def hit(self, sound, at, gain=0.4):
        s.place(self.fx, sound if sound.ndim == 2 else s.stereo(sound), at, gain)

    def finish(self, music, music_lufs=-21.5, duck=7.5, fx=1.0, name="mix.wav"):
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "words.json").write_text(json.dumps(dict(length=self.length, words=self.words, cues=self.cues), indent=0))
        n = int(self.length * RATE)
        music = music[:n] * 10 ** ((music_lufs - mix.loudness(music[:n])[0]) / 20)
        music = mix.duck(music, self.voice, duck, hold=0.2, release=0.3)
        out = self.voice[:, None] * 0.98 + music + self.fx[:n] * fx
        out[-int(0.25 * RATE):] *= np.linspace(1, 0, int(0.25 * RATE))[:, None]
        out, info = mix.master(out)
        sf.write(self.out / name, out[:n], RATE, subtype="PCM_24")
        voiced = [mix.loudness(np.stack([self.voice] * 2, 1))[0], mix.loudness(music)[0]]
        print(f"{self.out.name}: {self.length:.2f}s, {info}, voice {voiced[0]:.1f} LUFS, music under it {voiced[1]:.1f} LUFS")
        for i, (a, b) in enumerate(self.spans):
            print(f"  line {i}: {a:5.2f} to {b:5.2f}")
        return out


def movie(folder, fps=30, mixname="mix.wav", out=None, keep=False, pages=4):
    """Draw every frame and join them with the sound."""
    home = Path(folder).resolve()
    frames = home / "frames"
    subprocess.run(["rm", "-rf", str(frames)], check=True)
    subprocess.run(["node", str(STUDIO / "promo" / "capture.js"), str(home), "--fps", str(fps), "--pages", str(pages)], check=True)
    out = Path(out or home / f"{home.name}.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(fps), "-i", str(frames / "f_%05d.jpg"), "-i", str(home / mixname), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    if not keep:
        subprocess.run(["rm", "-rf", str(frames)], check=True)
    print(out, f"{out.stat().st_size / 1e6:.1f} MB")
    return out


def sheet(folder, times, out, width=300, columns=6, loose=False):
    """Frames at chosen moments on one picture."""
    home, spot = Path(folder).resolve(), Path(out).with_suffix("")
    subprocess.run(["rm", "-rf", str(spot)], check=True)
    subprocess.run(["node", str(STUDIO / "promo" / "capture.js"), str(home), "--times", ",".join(f"{t:.3f}" for t in times), "--out", str(spot)] + (["--loose"] if loose else []), check=True)
    rows = -(-len(times) // columns)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(spot / "f_%05d.jpg"), "-vf", f"scale={width}:-1,tile={columns}x{rows}:padding=6:color=white", "-frames:v", "1", str(out)], check=True)


if __name__ == "__main__":
    movie(sys.argv[1])
