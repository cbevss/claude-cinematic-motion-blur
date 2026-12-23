#!/usr/bin/env python3
"""Measure how fast an object can move before minterpolate stops tracking it.

    python interpolation_limit.py --work out

Draws a striped block moving at several speeds, interpolates 24 fps to 192 fps
and reports the distance between where the block is and where it should be.
Needs numpy, Pillow and FFmpeg (PATH or the FFMPEG environment variable).
"""
from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

SOURCE_FRAMES, FACTOR = 6, 8


def main() -> int:
    parser = argparse.ArgumentParser(description="Position error of minterpolate against speed.")
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    import numpy as np
    from PIL import Image, ImageDraw

    ffmpeg = os.environ.get("FFMPEG", "ffmpeg")
    print("speed px/frame   mean error px   max error px")
    for speed in (8, 16, 32, 64):
        source, result = args.work / f"src{speed}", args.work / f"mi{speed}"
        source.mkdir(parents=True, exist_ok=True)
        result.mkdir(parents=True, exist_ok=True)
        for f in range(SOURCE_FRAMES):
            image = Image.new("RGB", (480, 128), (20, 20, 24))
            draw = ImageDraw.Draw(image)
            for i in range(0, 48, 12):
                x = 20 + speed * f + i
                draw.rectangle([x, 30, x + 7, 100], fill=(255, 210, 60))
            image.save(source / f"{f:04d}.png")
        subprocess.run(
            [ffmpeg, "-v", "error", "-y", "-framerate", "24", "-i", str(source / "%04d.png"), "-vf",
             f"tpad=stop=1:stop_mode=clone,minterpolate=fps={24 * FACTOR}:mi_mode=mci:mc_mode=aobmc"
             ":me_mode=bidir:vsbmc=1", "-fps_mode", "passthrough", "-start_number", "0",
             str(result / "%04d.png")], check=True, stdin=subprocess.DEVNULL)
        errors = []
        for k in range(FACTOR, (SOURCE_FRAMES - 1) * FACTOR - FACTOR + 1):
            row = np.asarray(Image.open(result / f"{k:04d}.png").convert("RGB"), dtype=float)[60, :, 0]
            weight = np.clip(row - 40, 0, None)
            centre = (weight * np.arange(row.size)).sum() / max(weight.sum(), 1e-9)
            errors.append(abs(centre - (20 + speed * k / FACTOR + 21.5)))
        print(f"{speed:14d}   {np.mean(errors):13.1f}   {max(errors):12.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
