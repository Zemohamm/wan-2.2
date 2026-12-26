#!/usr/bin/env python3
"""Cut the main subject out of pictures or clip frames (IS-Net, Apache 2.0, runs on a plain CPU).

    python cutout.py in.png out.webp            one picture, trimmed to the subject
    python cutout.py in.png out.webp --full     keep the full frame
    python cutout.py frames_in/ frames_out/     every frame, full size, as .webp
"""
import json, sys
from pathlib import Path

import cv2, numpy as np, onnxruntime as ort

ROOT = Path(__file__).resolve().parent.parent
_net = None


def matte(rgb):
    """0..1 mask of the subject."""
    global _net
    if _net is None:
        o = ort.SessionOptions(); o.intra_op_num_threads = 3
        _net = ort.InferenceSession(str(ROOT / "matte-model" / "isnet-general-use.onnx"), o, providers=["CPUExecutionProvider"])
    small = cv2.resize(rgb, (1024, 1024), interpolation=cv2.INTER_AREA).astype(np.float32)
    x = (small / max(small.max(), 1e-6) - .5)[None].transpose(0, 3, 1, 2)
    m = _net.run(None, {_net.get_inputs()[0].name: x})[0][0, 0]
    m = (m - m.min()) / max(m.max() - m.min(), 1e-6)
    return np.clip(cv2.resize(m, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_CUBIC), 0, 1)


def key(rgb, lo=26, hi=70):
    """0..1 mask from the difference to a flat backdrop, read from the picture's corners."""
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    h, w = lab.shape[:2]; c = max(6, w // 40)
    back = np.median(np.concatenate([lab[:c, :c].reshape(-1, 3), lab[:c, -c:].reshape(-1, 3), lab[-c:, :c].reshape(-1, 3), lab[-c:, -c:].reshape(-1, 3)]), 0)
    d = np.sqrt((((lab - back) * [.5, 1.35, 1.35]) ** 2).sum(-1))
    return np.clip((d - lo) / (hi - lo), 0, 1), back


def key_blue(rgb):
    """0..1 mask and cleaned picture for an object on flat bright blue. Works for white dishes too: the backdrop has no red in it, a bluish shadow on white still does."""
    f = rgb.astype(np.float32); r, g, b = f[..., 0], f[..., 1], f[..., 2]
    blue = (b - r) / np.maximum(b, 40)
    a = 1 - np.clip((cv2.GaussianBlur(blue, (3, 3), 0) - .52) / .3, 0, 1)
    n, lab, stats, _ = cv2.connectedComponentsWithStats((a > .5).astype(np.uint8))
    if n > 1:  # keep the object and any big loose part, drop specks
        keep = np.isin(lab, [i for i in range(1, n) if stats[i, 4] > .01 * stats[1:, 4].max()]).astype(np.uint8)
        a = a * cv2.dilate(keep, np.ones((5, 5)))
    solid = (a > .5).astype(np.uint8); holes = cv2.morphologyEx(solid, cv2.MORPH_CLOSE, np.ones((9, 9))); a = np.maximum(a, cv2.erode(holes, np.ones((5, 5))))
    # blue light on white china becomes a neutral shade
    grey = (r * .3 + g * .4 + b * .3)[..., None] * np.array([1.0, 1.0, 1.03]); tint = np.clip((blue - .04) / .16, 0, 1) * np.clip((b - np.maximum(r, g * .9)) / 14, 0, 1)
    f = f * (1 - tint[..., None] * .85) + grey * tint[..., None] * .85
    return a, np.clip(f, 0, 255).astype(np.uint8)


def unspill(rgb, a, colour):
    """Take the backdrop colour out of soft edges and reflections."""
    out = rgb.astype(np.float32)
    r, g, b = out[..., 0], out[..., 1], out[..., 2]
    if colour == "green":
        out[..., 1] = np.minimum(g, np.maximum(r, b) * 1.02 + 4)
    if colour == "blue":
        out[..., 2] = np.minimum(b, np.maximum(r, g) * 1.02 + 4)
    return np.clip(out, 0, 255).astype(np.uint8)


def cut(src, dst, full=False, mode="net", spill=None, pad=6, tight=(.06, .94)):
    rgb = cv2.cvtColor(cv2.imread(str(src)), cv2.COLOR_BGR2RGB)
    if mode == "blue":
        a, rgb = key_blue(rgb)
    else:
        a = matte(rgb) if mode == "net" else key(rgb)[0]
    if mode == "both":
        a = np.minimum(a, np.clip(cv2.dilate(matte(rgb), np.ones((25, 25))) * 2, 0, 1))
    a = np.clip((a - tight[0]) / (tight[1] - tight[0]), 0, 1)
    if spill:
        rgb = unspill(rgb, a, spill)
    out = np.dstack([rgb[..., ::-1], (a * 255).round().astype(np.uint8)])
    if not full:
        ys, xs = np.where(a > .1)
        out = out[max(0, ys.min() - pad):ys.max() + pad, max(0, xs.min() - pad):xs.max() + pad]
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dst), out, [cv2.IMWRITE_WEBP_QUALITY, 96])
    return out.shape[1], out.shape[0]


if __name__ == "__main__":
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    if src.is_dir():
        files = sorted(src.glob("*.jpg")); dst.mkdir(parents=True, exist_ok=True)
        for f in files:
            cut(f, dst / (f.stem + ".webp"), full=True)
        (dst / "count.json").write_text(json.dumps(dict(count=len(files), ext="webp")))
        print(len(files), "frames")
    else:
        print(cut(src, dst, full="--full" in sys.argv))
