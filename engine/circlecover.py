"""the owner's cover style (Dec 28): a face, a hand-drawn red circle round it, one heavy word.
circlecover.py ART OUT WORD CX CY R     CX CY R are fractions of the cover width/height (R of width)."""
import math, random, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

art, out, word = sys.argv[1:4]
cx, cy, r = map(float, sys.argv[4:7])
W, H = 1080, 1920
im = Image.open(art).convert("RGB")
k = max(W / im.width, H / im.height)
im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
im = im.crop(((im.width - W) // 2, (im.height - H) // 2, (im.width + W) // 2, (im.height + H) // 2))
im = ImageEnhance.Color(ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(1.12)).enhance(1.15)).enhance(1.25)

big = im.resize((W * 2, H * 2))          # draw at twice the size for smooth edges
d = ImageDraw.Draw(big)
random.seed(4)
x, y, R = cx * W * 2, cy * H * 2, r * W * 2
pts = []
for i in range(0, 431, 3):               # a loop that overshoots, like a marker
    a = math.radians(i - 120)
    q = R * (1 + .06 * i / 430 + random.uniform(-.006, .006))
    pts.append((x + q * math.cos(a), y + q * 1.12 * math.sin(a)))
d.line(pts, fill=(235, 30, 30), width=52, joint="curve")
im = big.resize((W, H), Image.LANCZOS)

d = ImageDraw.Draw(im)
font_file = str(Path(__file__).resolve().parent.parent / "studio_old/fonts/anton.ttf")
size = 330
while size > 100:
    f = ImageFont.truetype(font_file, size)
    if d.textlength(word, font=f) <= W - 100:
        break
    size -= 6
d.text((W / 2, H * .75), word, font=f, fill="white", anchor="mm", stroke_width=20, stroke_fill="black")
im.save(out, quality=92)
