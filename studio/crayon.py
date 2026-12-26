"""Crayon and pencil lettering that looks drawn on paper."""
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from pathlib import Path

FONTS = Path(__file__).parent / "fonts"


def font(name, size):
    return ImageFont.truetype(str(FONTS / f"{name}.ttf"), size)


def grain(height, width, seed, angle=38, length=13):
    """Waxy texture with streaks along the drawing direction, 0 to 1."""
    rng = np.random.default_rng(seed)
    noise = rng.random((height, width)).astype(np.float32)
    kernel = np.zeros((length, length), np.float32)
    kernel[length // 2] = 1
    turn = cv2.getRotationMatrix2D((length // 2, length // 2), angle, 1)
    kernel = cv2.warpAffine(kernel, turn, (length, length))
    streaks = cv2.filter2D(noise, -1, kernel / kernel.sum())
    tooth = cv2.GaussianBlur(rng.random((height, width)).astype(np.float32), (0, 0), 1.1)
    level = lambda x: np.clip((x - x.mean()) / (4 * x.std()) + 0.5, 0, 1)
    return 0.6 * level(streaks) + 0.4 * level(tooth)


def write(size, items, seed=1, wobble=2.2, waxy=0.62):
    """Return an RGBA layer. Each item: text, x, y, size, font, color, weight, angle, strike."""
    width, height = size
    layer = np.zeros((height, width, 4), np.float32)
    rng = np.random.default_rng(seed)
    for number, item in enumerate(items):
        mask = Image.new("L", (width, height), 0)
        face = font(item.get("font", "gochi-hand"), item["size"])
        x, y = item["x"], item["y"]
        draw = ImageDraw.Draw(mask)
        for letter in item["text"]:
            tile = Image.new("L", (int(item["size"] * 1.9), int(item["size"] * 2.0)), 0)
            ImageDraw.Draw(tile).text((item["size"] * 0.35, item["size"] * 0.3), letter, font=face, fill=255,
                                      stroke_width=item.get("weight", 1), stroke_fill=255)
            tile = tile.rotate(rng.uniform(-wobble, wobble) * 1.6 + item.get("angle", 0), Image.BICUBIC, center=(item["size"] * 0.6, item["size"] * 0.8))
            spot = (int(x - item["size"] * 0.35), int(y - item["size"] * 0.3 + rng.uniform(-wobble, wobble) * item["size"] / 60))
            mask.paste(255, spot + (spot[0] + tile.width, spot[1] + tile.height), tile)
            x += face.getlength(letter) + rng.uniform(-0.5, 0.5) * item["size"] / 40
        if item.get("strike"):
            draw.line([(item["x"] - 8, y + item["size"] * .72), ((item["x"] + x) / 2, y + item["size"] * .6), (x + 8, y + item["size"] * .68)],
                      fill=255, width=max(3, item["size"] // 11), joint="curve")
        edge = np.asarray(mask.filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255
        tooth = grain(height, width, seed * 100 + number)
        cover = np.clip((tooth - 0.30) / 0.16, 0, 1)
        ink = np.clip(edge * (waxy * 0.55 + (1 - waxy * 0.55) * cover), 0, 1)
        color = np.array(item.get("color", (24, 118, 52)), np.float32)
        keep = ink[..., None]
        layer[..., :3] = layer[..., :3] * (1 - keep) + color * keep
        layer[..., 3] = np.maximum(layer[..., 3], ink)
    layer[..., :3] = np.where(layer[..., 3:] > 0, layer[..., :3] / np.maximum(layer[..., 3:], 1e-3), 0)
    out = np.dstack([np.clip(layer[..., :3], 0, 255), layer[..., 3] * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def on_paper(photo, layer):
    """Multiply the wax onto a paper photo so folds and light stay visible."""
    base = np.asarray(photo.convert("RGB"), np.float32)
    ink = np.asarray(layer.resize(photo.size, Image.LANCZOS), np.float32)
    alpha = ink[..., 3:] / 255
    shade = base / np.maximum(np.percentile(base, 92), 1)
    wax = ink[..., :3] * np.clip(shade.mean(-1, keepdims=True) * 1.12, 0.12, 1.12)
    return Image.fromarray(np.clip(base * (1 - alpha * 0.93) + wax * alpha * 0.93, 0, 255).astype(np.uint8))
