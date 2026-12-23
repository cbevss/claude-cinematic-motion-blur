#!/usr/bin/env python3
"""Draw a test sequence at N sub-frames per delivery frame (numpy and Pillow).

A bright bar crossing the frame and a six-spoke wheel, both defined as functions
of continuous time, so any sub-frame rate can be drawn exactly.

    python make_subframes.py --output sub --frames 12 --subframes 32
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

WIDTH, HEIGHT, SUPER = 480, 270, 3
BAR_PX_PER_FRAME = 64.0
WHEEL_DEG_PER_FRAME = 50.0


def draw(t: float):
    """Frame at time t, measured in delivery frames."""
    from PIL import Image, ImageDraw
    s = SUPER
    image = Image.new("RGB", (WIDTH * s, HEIGHT * s), (18, 20, 26))
    d = ImageDraw.Draw(image)
    x = 40 + BAR_PX_PER_FRAME * (t % 7)
    d.rectangle([x * s, 30 * s, (x + 12) * s, 100 * s], fill=(255, 214, 64))
    cx, cy, r = 240, 185, 68
    d.ellipse([(cx - r) * s, (cy - r) * s, (cx + r) * s, (cy + r) * s], outline=(90, 200, 255), width=5 * s)
    for spoke in range(6):
        a = math.radians(spoke * 60 + WHEEL_DEG_PER_FRAME * t)
        colour = (255, 90, 90) if spoke == 0 else (230, 236, 245)
        d.line([cx * s, cy * s, (cx + r * math.cos(a)) * s, (cy + r * math.sin(a)) * s], fill=colour, width=5 * s)
    return image.resize((WIDTH, HEIGHT), Image.Resampling.BOX)


def main() -> int:
    parser = argparse.ArgumentParser(description="Draw an oversampled test sequence.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--frames", type=int, default=12, help="delivery frames covered")
    parser.add_argument("--subframes", type=int, default=32, help="sub-frames per delivery frame")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for k in range(args.frames * args.subframes):
        draw(k / args.subframes).save(args.output / f"{k:05d}.png")
    print(f"wrote {args.frames * args.subframes} images to {args.output.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
