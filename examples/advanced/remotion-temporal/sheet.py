#!/usr/bin/env python3
"""Lay the frame-10 stills out in a grid, with blue ticks at the sharp bar's centre (Pillow).

    python sheet.py --output remotion-window.png
"""
from __future__ import annotations

import argparse
from pathlib import Path

PANELS = (
    ("sharp frame 10", "sharp.png"),
    ("HtmlInCanvasMotionBlur 180, 24 samples", "canvas-blur.png"),
    ("CameraMotionBlur 180, 10 samples", "camera-blur.png"),
    ("CameraMotionBlur, timeline shifted", "camera-blur-shifted.png"),
    ("16x oversampled + accumulate.py", "acc/frame_0002.png"),
)
CROP = (420, 100, 640, 178)
BAR_CENTRE = 40 + 48 * 10 + 8  # left edge, travel to frame 10, half width


def main() -> int:
    parser = argparse.ArgumentParser(description="Compose the Remotion timing comparison.")
    parser.add_argument("--input", type=Path, default=Path("out"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from PIL import Image, ImageDraw, ImageFont

    width, height = 480, 170
    canvas = Image.new("RGB", (width * 2, (height + 24) * -(-len(PANELS) // 2)), (40, 40, 48))
    draw, font = ImageDraw.Draw(canvas), ImageFont.load_default(size=16)
    for i, (label, name) in enumerate(PANELS):
        crop = Image.open(args.input / name).convert("RGB").crop(CROP).resize((440, 156), Image.Resampling.NEAREST)
        x, y = (i % 2) * width, (i // 2) * (height + 24)
        draw.text((x + 8, y + 3), label, fill=(255, 255, 255), font=font)
        canvas.paste((0, 0, 0), (x, y + 24, x + width - 2, y + height + 24))
        canvas.paste(crop, (x + 20, y + 32))
        tick = x + 20 + (BAR_CENTRE - CROP[0]) * 2
        for top in (24, 189):
            draw.line([tick, y + top, tick, y + top + 6], fill=(90, 200, 255), width=2)
    canvas.save(args.output, optimize=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
