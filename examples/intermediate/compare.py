#!/usr/bin/env python3
"""Accumulate the test sequence several ways, check FFmpeg tmix against NumPy, draw a sheet.

    python compare.py --work out --sheet accumulation-sheet.png

Needs numpy, Pillow and FFmpeg (on PATH or in the FFMPEG environment variable).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(HERE))
import accumulate  # noqa: E402
import ffmpeg_blur  # noqa: E402
import make_subframes  # noqa: E402

FRAMES, N, SHOWN = 6, 32, 2


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare accumulation settings and tmix against NumPy.")
    parser.add_argument("--work", type=Path, required=True, help="folder for intermediate images")
    parser.add_argument("--sheet", type=Path, help="write a labelled comparison PNG here")
    args = parser.parse_args()
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    sub = args.work / "sub"
    sub.mkdir(parents=True, exist_ok=True)
    for k in range(FRAMES * N):
        make_subframes.draw(k / N).save(sub / f"{k:05d}.png")

    def numpy_run(name, **options):
        settings = {"subframes": N, "angle": 180.0, "position": "start"} | options
        accumulate.run(sub, args.work / name, **settings)
        return Image.open(args.work / name / f"frame_{SHOWN:04d}.png").convert("RGB")

    panels = [
        ("1 sample (no blur)", numpy_run("one", angle=360 / N)),
        ("180 deg, 4 samples: ghosting", None),
        ("180 deg, 16 samples", numpy_run("linear")),
        ("same, averaged on code values", numpy_run("encoded", space="encoded")),
        ("360 deg, 32 samples", numpy_run("full", angle=360.0)),
        ("180 deg, trapezoid shutter", numpy_run("trap", curve="trapezoid")),
    ]
    coarse = args.work / "sub8"
    coarse.mkdir(exist_ok=True)
    for k in range(FRAMES * 8):
        make_subframes.draw(k / 8).save(coarse / f"{k:05d}.png")
    accumulate.run(coarse, args.work / "coarse", subframes=8, angle=180.0, position="start")
    panels[1] = (panels[1][0], Image.open(args.work / "coarse" / f"frame_{SHOWN:04d}.png").convert("RGB"))

    ffmpeg = os.environ.get("FFMPEG", "ffmpeg")
    report = {"ffmpeg_checked": False}
    if shutil.which(ffmpeg):
        for name, position, angle in (("linear", "start", 180.0), ("center", "center", 180.0), ("end", "end", 180.0)):
            if name != "linear":
                numpy_run(name, position=position, angle=angle)
            out = args.work / f"ff_{name}"
            out.mkdir(exist_ok=True)
            options = ffmpeg_blur.build_parser().parse_args(
                ["accumulate", "--input", str(sub / "%05d.png"), "--output", str(out / "%04d.png"), "--fps", "24",
                 "--subframes", str(N), "--angle", str(angle), "--position", position,
                 "--frames", str(FRAMES), "--ffmpeg", ffmpeg])
            subprocess.run(ffmpeg_blur.build(options), check=True, stdin=subprocess.DEVNULL)
            differences = []
            for f in range(FRAMES):
                a = np.asarray(Image.open(args.work / name / f"frame_{f:04d}.png"), dtype=int)
                b = np.asarray(Image.open(out / f"{f:04d}.png").convert("RGB"), dtype=int)
                differences.append(np.abs(a - b))
            stack = np.stack(differences)
            report[name] = {"max_code_difference": int(stack.max()), "mean_code_difference": round(float(stack.mean()), 4)}
        report["ffmpeg_checked"] = True
    print(json.dumps(report, indent=2))

    if args.sheet:
        w, h = make_subframes.WIDTH, make_subframes.HEIGHT
        sheet = Image.new("RGB", (w * 2, (h + 24) * 3), (0, 0, 0))
        font = ImageFont.load_default(size=16)
        d = ImageDraw.Draw(sheet)
        for i, (label, image) in enumerate(panels):
            x, y = (i % 2) * w, (i // 2) * (h + 24)
            d.text((x + 8, y + 3), label, fill=(255, 255, 255), font=font)
            sheet.paste(image, (x, y + 24))
        args.sheet.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(args.sheet, optimize=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
