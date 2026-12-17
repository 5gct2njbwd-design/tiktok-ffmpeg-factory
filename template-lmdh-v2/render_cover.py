"""Cinematic Edition V2. Original artwork, framed for the 3:4 profile."""

import argparse, random, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter, ImageChops

p = argparse.ArgumentParser()
p.add_argument("background")
p.add_argument("output")
p.add_argument("--title", required=True)
p.add_argument("--impact", required=True)
p.add_argument("--footer", required=True)
p.add_argument("--bridge", default="")
p.add_argument("--profile")
p.add_argument("--bounds")
a = p.parse_args()
W, H = 1080, 1920
im = ImageOps.fit(
    Image.open(a.background).convert("RGB"), (W, H), centering=(0.5, 0.4)
).convert("RGBA")
shade = Image.new("RGBA", (W, H))
d = ImageDraw.Draw(shade)
for y in range(H):
    d.line(
        (0, y, W, y),
        fill=(
            0,
            0,
            0,
            int(
                min(
                    235,
                    220 * max(0, 1 - y / 220) + 100 * max(0, 1 - abs(y - 1370) / 520),
                )
            ),
        ),
    )
im = Image.alpha_composite(im, shade)
# Keep the original text, brush and shadows together. Fit the two groups
# independently so that neither the 9:16 master nor a central 3:4 crop clips them.
background = im
im = Image.new("RGBA", (W, H))
base = str(Path(__file__).resolve().parent / "fonts") + "/"
bounds = {}


def place(group, name, scale, top):
    box = group.getbbox()
    block = group.crop(box)
    scale = min(scale, 858 / block.width, (1534 - top) / block.height)
    w, h = round(block.width * scale), round(block.height * scale)
    x = (W - w) // 2
    if not (x >= 110 and x + w <= 970 and top >= 385 and top + h <= 1535):
        raise ValueError(f"{name} outside the central safe region")
    bounds[name] = [x, top, x + w, top + h]
    background.alpha_composite(block.resize((w, h), Image.Resampling.LANCZOS), (x, top))


heavy = base + "NotoSansDisplay-ExtraCondensedBlackItalic.ttf"
regular = base + "NotoSans-Bold.ttf"
r = random.Random(33)


def paint(mask, color):
    global im
    layer = Image.new("RGBA", (W, H), color)
    layer.putalpha(mask)
    im = Image.alpha_composite(im, layer)


def text(t, y, size, maxw, fill, font=heavy, shadow=True, angle=3, tracking=0):
    t = t.upper()
    f = ImageFont.truetype(font, size)
    while size > 28 and f.getlength(t) + tracking * len(t) > maxw:
        size -= 1
        f = ImageFont.truetype(font, size)
    m = Image.new("L", (W, H))
    d = ImageDraw.Draw(m)
    if tracking:
        x = (W - f.getlength(t) - tracking * (len(t) - 1)) / 2
        for c in t:
            d.text((x, y), c, font=f, anchor="lm", fill=255)
            x += f.getlength(c) + tracking
    else:
        d.text((W / 2, y), t, font=f, anchor="mm", fill=255)
    if size < 28 or not m.getbbox() or m.getbbox()[0] == 0 or m.getbbox()[2] == W:
        raise ValueError("Cover text too long")
    if angle:
        m = m.rotate(angle, center=(W / 2, y), resample=Image.Resampling.BICUBIC)
    if shadow:
        s = ImageChops.offset(m, 5, 12)
        paint(
            s.filter(ImageFilter.MaxFilter(19)).filter(ImageFilter.GaussianBlur(24)),
            "#080503",
        )
        paint(s.filter(ImageFilter.GaussianBlur(5)), "#120b08")
        paint(m.filter(ImageFilter.MaxFilter(5)), "#2b211b")
    paint(m, fill)


d = ImageDraw.Draw(im)
for x in (100, 132, 164):
    d.polygon([(x, 54), (x + 25, 54), (x + 8, 106), (x - 17, 106)], fill="#ffdc00")
f = ImageFont.truetype(regular, 36)
d.text((205, 80), "LES MARGES DE L’HISTOIRE", font=f, anchor="lm", fill="white")
d.rectangle((95, 126, 985, 130), fill="#ffdc00")
place(im, "brand", 0.92, 400)
im = Image.new("RGBA", (W, H))
text(a.title, 1110, 222, 960, "#fffdf7")
if a.bridge:
    text(a.bridge, 1280, 145, 850, "#fffdf7")
m = Image.new("L", (W, H))
d = ImageDraw.Draw(m)
for y in range(1350, 1570):
    x1 = 60 + r.randint(-15, 28)
    x2 = 1020 + r.randint(-28, 15)
    d.line((x1, y, x2, y), fill=255, width=1)
for _ in range(260):
    y = r.randrange(1340, 1580)
    x = r.choice([r.randrange(35, 90), r.randrange(990, 1045)])
    d.line(
        (x, y, x + r.randrange(3, 38), y),
        fill=r.choice([0, 255]),
        width=r.randrange(1, 4),
    )
m = m.rotate(4, center=(540, 1460), resample=Image.Resampling.BICUBIC)
paint(m.filter(ImageFilter.GaussianBlur(12)), "#51330a")
paint(m, "#ffdb00")
text(a.impact, 1460, 245, 910, "#10100e", shadow=False, angle=4)
text(a.footer, 1650, 48, 740, "#fffdf7", regular, angle=0, tracking=8)
d = ImageDraw.Draw(im)
d.rectangle((80, 1648, 155, 1653), fill="#ffdc00")
d.rectangle((925, 1648, 1000, 1653), fill="#ffdc00")
place(im, "title", 0.79, 925)
master = background.convert("RGB")
master.save(a.output, quality=95, subsampling=0)
if a.profile:
    master.crop((0, 240, 1080, 1680)).save(a.profile, quality=95, subsampling=0)
if a.bounds:
    Path(a.bounds).write_text(json.dumps(bounds))
