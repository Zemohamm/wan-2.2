"""Mix voice, music and effects, then master to a level that suits phones."""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

sys.path.insert(0, str(Path(__file__).parent))
from sound import RATE, band  # noqa: E402


def level_curve(voice, seconds=0.06):
    n = int(seconds * RATE)
    return np.sqrt(np.maximum(uniform_filter1d(voice ** 2, n), 0))


def duck(music, voice, depth_db=9.0, hold=0.28, release=0.35):
    """Pull the music down while someone speaks, and let it breathe back in the gaps."""
    level = level_curve(voice)
    talking = (level > 10 ** (-38 / 20)).astype(np.float64)
    talking = maximum_filter1d(talking, int(hold * RATE))
    talking = uniform_filter1d(talking, int(release * RATE))
    return music * (10 ** (-depth_db * talking / 20))[:, None]


def loudness(audio):
    """Integrated loudness and true peak, measured by ffmpeg."""
    done = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-", "-af", "ebur128=peak=true", "-f", "null", "-"],
                          input=np.float32(audio).tobytes(), capture_output=True)
    text = done.stderr.decode()[-900:]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", text)[1]), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", text)[1])


def master(mix, target=-14.5, ceiling=-1.5):
    """Raise to the target loudness through a gentle look-ahead limiter. Returns audio and its readings."""
    mix = band(mix, low=28)
    gain = target - loudness(mix)[0]
    for _ in range(3):
        done = subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-",
             "-af", f"volume={gain:.2f}dB,aresample=192000,alimiter=limit={10 ** (ceiling / 20):.4f}:attack=4:release=60:level=false,aresample={RATE}",
             "-f", "f32le", "-ac", "2", "-"], input=np.float32(mix).tobytes(), capture_output=True, check=True)
        out = np.frombuffer(done.stdout, np.float32).reshape(-1, 2).astype(np.float64)
        now, peak = loudness(out)
        if abs(now - target) < 0.3:
            break
        gain += target - now
    return out, dict(lufs=now, true_peak=peak)
