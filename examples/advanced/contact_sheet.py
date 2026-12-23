#!/usr/bin/env python3
"""Lay out the renders from spin_scene.py as two labelled sheets (Pillow).

    python contact_sheet.py --input out --output-dir sheets
"""
from __future__ import annotations

import argparse
from pathlib import Path


def sheet(panels, columns, target: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    images = [(label, Image.open(path).convert("RGB")) for label, path in panels]
    w, h = images[0][1].size
    rows = -(-len(images) // columns)
    canvas = Image.new("RGB", (w * columns, (h + 24) * rows), (0, 0, 0))
    draw, font = ImageDraw.Draw(canvas), ImageFont.load_default(size=16)
    for i, (label, image) in enumerate(images):
        x, y = (i % columns) * w, (i // columns) * (h + 24)
        draw.text((x + 8, y + 3), label, fill=(255, 255, 255), font=font)
        canvas.paste(image, (x, y + 24))
    target.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(target, quality=90)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compose shutter comparison sheets.")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    src = args.input
    labels = {0: "motion blur off", 45: "45 deg", 90: "90 deg", 180: "180 deg", 270: "270 deg", 360: "360 deg"}
    panels = [(text, src / f"angle_{a:03d}.png") for a, text in labels.items()]
    sheet(panels, 2, args.output_dir / "shutter-angles.jpg")
    sheet([("orbit, 360 deg, motion_steps 1: chords", src / "orbit_steps_1.png"),
           ("orbit, 360 deg, motion_steps 5: arc", src / "orbit_steps_5.png"),
           ("Cycles render-time blur, 180 deg", src / "angle_180.png"),
           ("compositor Vector Blur, shutter 0.5", src / "vector_180.png")],
          2, args.output_dir / "steps-and-vector.jpg")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
