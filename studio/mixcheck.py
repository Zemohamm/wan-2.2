"""Measure the finished sound: python mixcheck.py video.mp4 [...]. Loudness, sound on frame one, a music bed that never drops out, and enough hits."""
import re, subprocess, sys
import numpy as np


def check(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "24000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32)
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-map", "a:0", "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"], capture_output=True, text=True).stderr
    lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1]); peak = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)[-1])
    n = 1200; e = np.sqrt((a[:len(a) // n * n].reshape(-1, n) ** 2).mean(1) + 1e-12); db = 20 * np.log10(e)   # 50 ms steps
    run = best = 0
    for q in db < -50: run = run + 1 if q else 0; best = max(best, run)
    f = np.fft.rfftfreq(n, 1 / 24000); low = np.abs(np.fft.rfft(a[:len(a) // n * n].reshape(-1, n), axis=1))[:, (f > 25) & (f < 110)].sum(1)   # hits live down here, voices do not
    rise = low[1:] / (np.median(low) + 1e-9) - low[:-1] / (np.median(low) + 1e-9); t = np.where(rise > 1.5)[0]; hits = [x for i, x in enumerate(t) if i == 0 or x - t[i - 1] > 6]
    per = len(hits) / (len(a) / 24000) * 10
    return {"loudness -16 to -13 LUFS": (-16 <= lufs <= -13, lufs), "peak under -1 dB": (peak <= -.9, peak), "sound in the first 0.1 s": (db[:2].max() > -40, round(float(db[:2].max()), 1)),
            "music never drops out over 0.8 s": (best * .05 <= .8, round(best * .05, 2)), "3+ sound hits per 10 s": (per >= 3, round(per, 1))}


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(p.split("/")[-1]); [print("  ", "ok  " if ok else "FIX ", k, v) for k, (ok, v) in check(p).items()]
