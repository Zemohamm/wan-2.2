"""Edit a vertical Short: camera moves on clips and stills, stickers, stamps, captions, transitions.

A project script builds a list of Shot objects and calls render(). Every frame is drawn at 1080 x 1920.
"""
import json
import math
import os
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 24
FONTS = Path(__file__).parent / "fonts"
GREEN, WHITE, RED, INK = (64, 230, 92), (255, 255, 255), (235, 40, 44), (14, 16, 20)


# ---- easing ------------------------------------------------------------------

def clamp(x, low=0.0, high=1.0):
    return max(low, min(high, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def out(x, power=3):
    return 1 - (1 - clamp(x)) ** power


def spring(x, bounce=0.28):
    """0 to 1 with one small overshoot."""
    x = clamp(x)
    return 1 - math.exp(-6.5 * x) * math.cos(9.5 * x) * (1 - x) if x < 1 else 1.0


# ---- pictures ----------------------------------------------------------------

@lru_cache(maxsize=48)
def still(path):
    return cv2.cvtColor(cv2.imread(str(path), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)


@lru_cache(maxsize=6)
def footage(path):
    """Decode a whole clip once."""
    info = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "json", str(path)],
        capture_output=True, check=True).stdout)["streams"][0]
    width, height = info["width"], info["height"]
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, height, width, 3)


def view(picture, zoom=1.0, at=(0.5, 0.5), turn=0.0, shift=(0, 0), size=(W, H)):
    """Fill the frame from a picture. zoom 1 = just fills. at = the point of the picture held in the centre."""
    high, wide = picture.shape[:2]
    scale = max(size[0] / wide, size[1] / high) * zoom
    half_w, half_h = size[0] / 2 / scale, size[1] / 2 / scale
    # Stay inside the picture so no edge ever shows.
    x = clamp(at[0] * wide, half_w, wide - half_w) if wide > 2 * half_w else wide / 2
    y = clamp(at[1] * high, half_h, high - half_h) if high > 2 * half_h else high / 2
    grid = cv2.getRotationMatrix2D((x, y), turn, scale)
    grid[0, 2] += size[0] / 2 - x + shift[0]
    grid[1, 2] += size[1] / 2 - y + shift[1]
    source = picture
    if scale < 0.5:
        shrink = max(scale * 1.6, 0.05)
        source = cv2.resize(picture, None, fx=shrink, fy=shrink, interpolation=cv2.INTER_AREA)
        grid[:, :2] /= shrink
    method = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_LINEAR
    return cv2.warpAffine(source, grid, size, flags=method, borderMode=cv2.BORDER_REFLECT_101)


def crisp(frame, amount=0.35):
    return cv2.addWeighted(frame, 1 + amount, cv2.GaussianBlur(frame, (0, 0), 1.6), -amount, 0)


def paste(frame, sprite, x, y, scale=1.0, turn=0.0, opacity=1.0):
    """Blend an RGBA sprite, centred at x, y."""
    if opacity <= 0 or scale <= 0.01:
        return frame
    high, wide = sprite.shape[:2]
    reach = int(math.hypot(high, wide) * scale / 2) + 3
    left, top = max(0, int(x) - reach), max(0, int(y) - reach)
    right, bottom = min(frame.shape[1], int(x) + reach), min(frame.shape[0], int(y) + reach)
    if right <= left or bottom <= top:
        return frame
    grid = cv2.getRotationMatrix2D((wide / 2, high / 2), turn, scale)
    grid[0, 2] += x - wide / 2 - left
    grid[1, 2] += y - high / 2 - top
    method = cv2.INTER_AREA if scale < 0.6 else cv2.INTER_LINEAR
    layer = cv2.warpAffine(sprite, grid, (right - left, bottom - top), flags=method, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    alpha = layer[..., 3:].astype(np.float32) * (opacity / 255)
    spot = frame[top:bottom, left:right]
    frame[top:bottom, left:right] = (spot * (1 - alpha) + layer[..., :3] * alpha).astype(np.uint8)
    return frame


# ---- stickers ----------------------------------------------------------------

@lru_cache(maxsize=200)
def face(name, size):
    return ImageFont.truetype(str(FONTS / f"{name}.ttf"), size)


@lru_cache(maxsize=400)
def label(text, size=92, font="montserrat", color=WHITE, edge=INK, stroke=None, shadow=10, spacing=0):
    """Outlined text with a soft shadow, as an RGBA sprite."""
    type_face, stroke = face(font, size), size // 9 if stroke is None else stroke
    box = ImageDraw.Draw(Image.new("L", (8, 8))).multiline_textbbox((0, 0), text, font=type_face, stroke_width=stroke, spacing=spacing, align="center")
    pad = shadow * 3 + 6
    size_px = (int(box[2] - box[0]) + pad * 2, int(box[3] - box[1]) + pad * 2)
    spot = (pad - box[0], pad - box[1])
    base = Image.new("RGBA", size_px, (0, 0, 0, 0))
    if shadow:
        dark = Image.new("L", size_px, 0)
        ImageDraw.Draw(dark).multiline_text((spot[0], spot[1] + shadow * 0.6), text, font=type_face, fill=210, stroke_width=stroke, stroke_fill=210, spacing=spacing, align="center")
        dark = dark.filter(ImageFilter.GaussianBlur(shadow * 0.8))
        base = Image.merge("RGBA", [Image.new("L", size_px, 0)] * 3 + [dark])
    ImageDraw.Draw(base).multiline_text(spot, text, font=type_face, fill=color + (255,), stroke_width=stroke, stroke_fill=edge + (255,), spacing=spacing, align="center")
    return np.asarray(base)


@lru_cache(maxsize=60)
def polaroid(path, box, width=760, height=760, note="", caption="", tint=None):
    """A printed photo with a white border. box = left, top, right, bottom as fractions of the picture."""
    photo = Image.open(path).convert("RGB")
    left, top, right, bottom = box
    photo = photo.crop((int(left * photo.width), int(top * photo.height), int(right * photo.width), int(bottom * photo.height)))
    want = width / height
    if photo.width / photo.height > want:
        trim = int((photo.width - photo.height * want) / 2)
        photo = photo.crop((trim, 0, photo.width - trim, photo.height))
    else:
        photo = photo.crop((0, 0, photo.width, int(photo.width / want)))
    photo = photo.resize((width, height), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2, 60, 2))
    side, foot, pad = 30, 120 if note else 40, 44
    card = Image.new("RGBA", (width + side * 2 + pad * 2, height + side + foot + pad * 2), (0, 0, 0, 0))
    dark = Image.new("L", card.size, 0)
    ImageDraw.Draw(dark).rectangle([pad, pad + 14, card.width - pad, card.height - pad + 14], fill=170)
    card.putalpha(dark.filter(ImageFilter.GaussianBlur(18)))
    draw = ImageDraw.Draw(card)
    draw.rectangle([pad, pad, card.width - pad, card.height - pad], fill=(246, 243, 235, 255))
    card.paste(photo, (pad + side, pad + side))
    if caption:
        small = face("montserrat", 21)
        length = draw.textlength(caption, font=small)
        at = (pad + side + width - length - 12, pad + side + height - 34)
        draw.text(at, caption, font=small, fill=(255, 255, 255, 235), stroke_width=2, stroke_fill=(0, 0, 0, 190))
    if note:
        big = face("permanent-marker", 74)
        draw.text((card.width / 2, pad + side + height + foot / 2), note, font=big, fill=(18, 112, 44, 255), anchor="mm")
    return np.asarray(card)


@lru_cache(maxsize=40)
def stamp(text, color=RED, size=120, font="anton"):
    """A rubber stamp with worn ink."""
    type_face = face(font, size)
    box = ImageDraw.Draw(Image.new("L", (8, 8))).multiline_textbbox((0, 0), text, font=type_face, align="center", spacing=8)
    pad = size // 3 + 14
    mask = Image.new("L", (int(box[2] - box[0]) + pad * 2, int(box[3] - box[1]) + pad * 2), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([6, 6, mask.width - 7, mask.height - 7], 20, outline=255, width=max(8, size // 11))
    draw.multiline_text((pad - box[0], pad - box[1]), text, font=type_face, fill=255, align="center", spacing=8)
    rng = np.random.default_rng(len(text) + size)
    worn = cv2.GaussianBlur(rng.random((mask.height, mask.width)).astype(np.float32), (0, 0), 1.6)
    blot = cv2.GaussianBlur(rng.random((mask.height, mask.width)).astype(np.float32), (0, 0), 16)
    level = (worn - worn.mean()) / worn.std() + 0.9 * (blot - blot.mean()) / blot.std()
    ink = np.asarray(mask, np.float32) * np.clip((level + 2.1) / 1.1, 0.12, 1)
    art = np.zeros((mask.height, mask.width, 4), np.uint8)
    art[..., :3], art[..., 3] = color, ink.astype(np.uint8)
    return art


def fitted(text, width, size, **style):
    """The biggest label up to `size` that is no wider than `width`."""
    while size > 40 and label(text, size=size, **style).shape[1] - 60 > width:
        size -= 4
    return label(text, size=size, **style)


# ---- shots -------------------------------------------------------------------

class Shot:
    """One camera move. extras are functions (frame, seconds since shot start, shot length) -> frame."""

    def __init__(self, start, source, zoom=(1.0, 1.1), at=((0.5, 0.5), None), turn=(0, 0), clip=None, enter="cut", shake=0.0,
                 extras=(), grade="warm", ease="linear", blur=0.0, dim=0.0, lift=1.0):
        self.start, self.source, self.zoom, self.turn = start, source, zoom, turn
        self.at = (at[0], at[1] or at[0])
        self.clip = dict(dict(start=0.0, speed=1.0, reverse=False), **(clip or {}))
        self.enter, self.shake, self.extras, self.grade, self.ease = enter, shake, extras, grade, ease
        self.blur, self.dim, self.lift = blur, dim, lift
        self.end = None

    def picture(self, t):
        if not str(self.source).endswith(".mp4"):
            return still(self.source)
        frames, how = footage(self.source), self.clip
        spot = (how["start"] + t * how["speed"]) * FPS
        if how.get("stop") is not None:
            spot = min(spot, how["stop"] * FPS)
        spot = clamp(spot, 0, len(frames) - 1)
        if how["reverse"]:
            spot = len(frames) - 1 - spot
        low = int(math.floor(spot))
        part = spot - low
        if part < 0.02 or low + 1 >= len(frames):
            return frames[low]
        return cv2.addWeighted(frames[low], 1 - part, frames[low + 1], part, 0)

    def draw(self, t):
        length = max(self.end - self.start, 1e-3)
        p = clamp(t / length)
        p = {"linear": p, "smooth": smooth(p), "out": out(p, 3), "in": p ** 2.2}[self.ease]
        zoom = self.zoom[0] * (self.zoom[1] / self.zoom[0]) ** p
        at = [a + (b - a) * p for a, b in zip(*self.at)]
        turn, shift = self.turn[0] + (self.turn[1] - self.turn[0]) * p, (0, 0)
        if self.enter == "punch":
            zoom *= 1 + 0.28 * math.exp(-t * 15)
        if self.enter == "drop":
            zoom *= 1 + 0.5 * math.exp(-t * 20)
        hard = self.shake * math.exp(-t * 7)
        if hard > 0.2:
            shift = (hard * math.sin(t * 91), hard * math.cos(t * 77))
            zoom *= 1 + abs(hard) / 500
        frame = view(self.picture(t), zoom, at, turn, shift)
        if str(self.source).endswith(".mp4"):
            frame = crisp(frame)
        if self.blur:
            frame = cv2.resize(cv2.GaussianBlur(cv2.resize(frame, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), self.blur / 4), (W, H), interpolation=cv2.INTER_LINEAR)
        if self.lift != 1 or self.dim:
            frame = np.clip(frame.astype(np.float32) * (self.lift * (1 - self.dim)), 0, 255).astype(np.uint8)
        frame = finish(frame, self.grade)
        frame = np.ascontiguousarray(frame)
        for extra in self.extras:
            frame = extra(frame, t, length)
        if self.enter == "flash":
            frame = cv2.addWeighted(frame, 1, np.full_like(frame, 255), 0.85 * math.exp(-t * 16), 0)
        if self.enter == "whip" and t < 0.17:
            k = max(3, int(220 * (1 - t / 0.17) ** 1.5)) | 1
            frame = cv2.blur(frame, (k, 1))
            frame = np.roll(frame, int(260 * (1 - out(t / 0.17, 2))), 1)
        return frame


GRADES = {
    "warm": ((1.04, 1.00, 0.95), 1.10, 1.08), "cold": ((0.95, 1.00, 1.07), 1.10, 1.02),
    "green": ((0.94, 1.05, 0.95), 1.12, 1.05), "plain": ((1, 1, 1), 1.03, 1.03),
}


@lru_cache(maxsize=8)
def _curve(grade):
    tint, contrast, _ = GRADES[grade]
    x = np.arange(256) / 255
    s = np.clip(0.5 + (x - 0.5) * contrast + 0.012, 0, 1)
    soft = s * 0.6 + (s * s * (3 - 2 * s)) * 0.4
    return np.stack([np.clip(soft * k * 255, 0, 255) for k in tint], 1).astype(np.uint8)[None]


@lru_cache(maxsize=2)
def _vignette():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = ((x / W - 0.5) / 0.75) ** 2 + ((y / H - 0.48) / 0.78) ** 2
    return np.repeat((255 * np.clip(1 - 0.52 * d ** 1.5, 0.35, 1)).astype(np.uint8)[..., None], 3, 2)


def finish(frame, grade):
    frame = cv2.LUT(frame, _curve(grade))
    pop = GRADES[grade][2]
    if pop != 1:
        gray = cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
        frame = cv2.addWeighted(frame, pop, gray, 1 - pop, 0)
    return cv2.multiply(frame, _vignette(), scale=1 / 255)


@lru_cache(maxsize=8)
def _film(seed):
    rng = np.random.default_rng(seed)
    small = rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32)
    return cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)[..., None] * 3.2


# ---- extras ------------------------------------------------------------------

def sticker(sprite, x, y, at=0.0, until=None, scale=1.0, turn=0.0, how="pop", drift=0.0, leave=0.12):
    """Put a sprite on screen from `at` seconds after the shot starts."""
    def extra(frame, t, length):
        age, last = t - at, (length if until is None else until) - t
        if age < 0 or last < 0:
            return frame
        size, angle, px, py, seen = scale * (1 + drift * age), turn, x, y, 1.0
        if how == "pop":
            size *= 0.55 + 0.45 * spring(age / 0.30)
            seen = clamp(age / 0.06)
        elif how == "slam":
            size *= 1 + 1.6 * (1 - out(age / 0.13, 3))
            seen = clamp(age / 0.05)
            angle += 5 * (1 - out(age / 0.2))
        elif how == "throw":
            go = out(age / 0.26, 3)
            px, py, angle = x + (1 - go) * 700, y + (1 - go) * 500, turn - 40 * (1 - go)
        elif how == "rise":
            go = out(age / 0.3)
            py, seen = y + 60 * (1 - go), go
        elif how == "fade":
            seen = clamp(age / 0.15)
        if until is not None:
            seen *= clamp(last / leave)
        return paste(frame, sprite, px, py, size, angle, seen)
    return extra


def darken(amount, at=0.0, ramp=0.2):
    def extra(frame, t, length):
        k = amount * clamp((t - at) / ramp)
        return frame if k <= 0 else cv2.convertScaleAbs(frame, alpha=1 - k)
    return extra


def tint(color, amount=0.25, pulse=0.0):
    def extra(frame, t, length):
        k = amount * (1 + pulse * math.sin(t * 22))
        return cv2.addWeighted(frame, 1 - k, np.full_like(frame, color), k, 0)
    return extra


# ---- captions ----------------------------------------------------------------

def caption_groups(words, longest=15, most=3, show=None, keys=()):
    """Split timed words into short groups that never cross a sentence or a clear pause."""
    show, groups, current = show or {}, [], []
    for i, word in enumerate(words):
        text = show.get((word["line"], word["word"]), show.get(word["word"], word["word"]))
        if text:
            current.append(dict(word, text=text))
        ahead = words[i + 1] if i + 1 < len(words) else None
        size = len(" ".join(w["text"] for w in current))
        next_text = show.get((ahead["line"], ahead["word"]), show.get(ahead["word"], ahead["word"])) if ahead else ""
        stop = (ahead is None or ahead["line"] != word["line"] or word["word"][-1] in ".,!?:" or ahead["start"] - word["end"] > 0.35
                or len(current) >= most or size + 1 + len(next_text) > longest)
        if current and stop:
            groups.append(current)
            current = []
    out_list = []
    for n, group in enumerate(groups):
        end = groups[n + 1][0]["start"] if n + 1 < len(groups) else group[-1]["end"] + 0.4
        end = min(end, group[-1]["end"] + 0.45)
        out_list.append(dict(start=group[0]["start"] - 0.03, end=end, words=[
            dict(text=w["text"].upper().rstrip(".,:").replace("...", ""), start=w["start"], key=any(k in w["word"].lower() for k in keys)) for w in group]))
    return out_list


@lru_cache(maxsize=300)
def caption_art(items, size):
    type_face, stroke, pad = face("montserrat", size), size // 7, 34
    draw = ImageDraw.Draw(Image.new("L", (8, 8)))
    space = draw.textlength(" ", font=type_face) * 1.05
    wide = sum(draw.textlength(t, font=type_face) for t, _ in items) + space * (len(items) - 1)
    art = Image.new("RGBA", (int(wide) + pad * 2 + stroke * 2, int(size * 1.35) + pad * 2), (0, 0, 0, 0))
    dark = Image.new("L", art.size, 0)
    for layer in ("shadow", "edge", "fill"):
        draw, x = ImageDraw.Draw(dark if layer == "shadow" else art), pad + stroke
        for text, key in items:
            if layer == "shadow":
                draw.text((x, pad + 8), text, font=type_face, fill=200, stroke_width=stroke, stroke_fill=200)
            elif layer == "edge":
                draw.text((x, pad), text, font=type_face, fill=(0, 0, 0, 255), stroke_width=stroke, stroke_fill=(8, 9, 12, 255))
            else:
                draw.text((x, pad), text, font=type_face, fill=(GREEN if key else WHITE) + (255,))
            x += draw.textlength(text, font=type_face) + space
        if layer == "shadow":
            dark = dark.filter(ImageFilter.GaussianBlur(9))
            art = Image.merge("RGBA", [Image.new("L", art.size, 0)] * 3 + [dark])
    return np.asarray(art)


def draw_caption(frame, groups, t, y=1290, size=98, widest=930):
    for group in groups:
        if group["start"] <= t < group["end"]:
            items = tuple((w["text"], w["key"]) for w in group["words"] if w["text"])
            if not items:
                return frame
            big = size
            while big > 50 and caption_art(items, big).shape[1] - 80 > widest:
                big -= 6
            grow = 0.72 + 0.28 * spring((t - group["start"]) / 0.24)
            return paste(frame, caption_art(items, big), W / 2, y, grow)
    return frame


# ---- output ------------------------------------------------------------------

def compose(shots, captions, t, caption_y=1290):
    shot = shots[0]
    for item in shots:
        if item.start <= t + 1e-6:
            shot = item
    frame = shot.draw(t - shot.start)
    grainy = frame.astype(np.float32) + _film(int(t * FPS) % 7)
    frame = np.clip(grainy, 0, 255).astype(np.uint8)
    place = getattr(shot, "caption_y", caption_y)
    return draw_caption(frame, captions, t, place) if place else frame


def _part(job):
    shots, captions, first, last, path, caption_y = job
    cv2.setNumThreads(1)
    pipe = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-profile:v", "high",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-threads", "1", path], stdin=subprocess.PIPE)
    for n in range(first, last):
        pipe.stdin.write(compose(shots, captions, n / FPS, caption_y).tobytes())
    pipe.stdin.close()
    if pipe.wait():
        raise RuntimeError(f"could not write {path}")
    return path


def close_shots(shots, length):
    for shot, after in zip(shots, shots[1:] + [None]):
        shot.end = after.start if after else length
    return shots


def render(shots, captions, length, target, workers=4, caption_y=1290):
    """Draw the silent picture track. Several processes each write one part."""
    close_shots(shots, length)
    total = int(round(length * FPS))
    size = math.ceil(total / (workers * 2))
    with tempfile.TemporaryDirectory() as folder:
        jobs = [(shots, captions, a, min(a + size, total), f"{folder}/{n:03d}.mp4", caption_y) for n, a in enumerate(range(0, total, size))]
        with ProcessPoolExecutor(workers, mp_context=get_context("fork")) as pool:
            parts = list(pool.map(_part, jobs))
        listing = Path(folder) / "parts.txt"
        listing.write_text("".join(f"file '{p}'\n" for p in parts))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(target) + ".part.mp4"], check=True)
    os.replace(str(target) + ".part.mp4", target)


def preview(shots, captions, length, moments, target, columns=6, width=270, caption_y=1290):
    """A contact sheet of chosen moments, for checking before the full render."""
    close_shots(shots, length)
    high = width * H // W
    rows = math.ceil(len(moments) / columns)
    sheet = np.zeros((rows * high, columns * width, 3), np.uint8)
    for n, t in enumerate(moments):
        small = cv2.resize(compose(shots, captions, t, caption_y), (width, high), interpolation=cv2.INTER_AREA)
        cv2.putText(small, f"{t:.1f}", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 0), 1, cv2.LINE_AA)
        r, c = divmod(n, columns)
        sheet[r * high:(r + 1) * high, c * width:(c + 1) * width] = small
    cv2.imwrite(str(target), cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR))
