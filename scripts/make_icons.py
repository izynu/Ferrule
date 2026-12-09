#!/usr/bin/env python3
"""Generate PNG site icons from the SVG mark, with no third-party rasterizer.

Draws the same geometry as site/assets/favicon.svg with Pillow at 4x supersampling
and downsamples with Lanczos, which gives clean edges at icon sizes.

    python3 scripts/make_icons.py
"""

from __future__ import annotations

import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "site", "assets")

BG = (11, 12, 17, 255)
INK = (233, 231, 226, 255)
ROSE = (196, 112, 127, 255)
GOLD = (198, 161, 91, 255)


def cubic(p0, p1, p2, p3, steps=48):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def draw_mark(size: int) -> Image.Image:
    ss = 4
    S = size * ss
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def s(v):
        return v / 64.0 * S

    d.rounded_rectangle([0, 0, S - 1, S - 1], radius=s(14), fill=BG)
    d.rounded_rectangle([1, 1, S - 1, S - 1], radius=s(13), outline=(255, 255, 255, 31), width=max(1, S // 128))

    d.rounded_rectangle([s(18), s(10), s(46), s(54)], radius=s(6), outline=(233, 231, 226, 82), width=max(1, round(s(1.5))))

    w = max(1, round(s(2.6)))
    wave_top = (
        cubic((18, 25), (24, 25), (25, 30), (32, 30))
        + cubic((39, 30), (40, 25), (46, 25), (46, 25))
    )
    d.line([(s(x), s(y)) for x, y in wave_top], fill=ROSE, width=w, joint="curve")
    wave_bot = (
        cubic((18, 39), (24, 39), (25, 44), (32, 44))
        + cubic((39, 44), (40, 39), (46, 39), (46, 39))
    )
    d.line([(s(x), s(y)) for x, y in wave_bot], fill=GOLD, width=w, joint="curve")

    d.line([(s(26), s(18)), (s(38), s(18))], fill=(233, 231, 226, 140), width=max(1, round(s(2))))

    return img.resize((size, size), Image.LANCZOS)


def main():
    jobs = [
        ("favicon-32.png", 32),
        ("apple-touch-icon.png", 180),
        ("icon-192.png", 192),
        ("icon-512.png", 512),
        ("og.png", 1200),
    ]
    for name, size in jobs:
        if name == "og.png":
            continue
        draw_mark(size).save(os.path.join(ASSETS, name))
        print("wrote", name, size)

    # Open Graph card: 1200 x 630, mark plus wordmark drawn as shapes only.
    og = Image.new("RGBA", (1200, 630), (8, 9, 13, 255))
    od = ImageDraw.Draw(og)
    od.ellipse([-260, -300, 520, 380], fill=(30, 17, 21, 255))
    od.ellipse([820, -260, 1500, 320], fill=(30, 26, 16, 255))
    mark = draw_mark(180)
    og.alpha_composite(mark, (96, 96))
    # hairline signature under the mark
    od.line([(96, 320), (420, 320)], fill=(198, 161, 91, 120), width=2)
    od.line([(96, 330), (360, 330)], fill=(196, 112, 127, 120), width=2)
    # simple geometric wordmark: three strokes suggesting a bound word
    for i, (x0, x1) in enumerate([(96, 540), (96, 470), (96, 400)]):
        od.line([(x0, 400 + i * 54), (x1, 400 + i * 54)], fill=(233, 231, 226, 230 - i * 40), width=10)
    od.line([(96, 560), (300, 560)], fill=(198, 161, 91, 200), width=4)
    og.convert("RGB").save(os.path.join(ASSETS, "og.png"))
    print("wrote og.png 1200x630")


if __name__ == "__main__":
    main()
