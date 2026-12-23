#!/usr/bin/env python3
"""Report where the bar's light sits in each still, relative to the sharp frame (Pillow, numpy).

    python measure.py out/sharp.png out/camera-blur.png out/camera-blur-shifted.png
"""
from __future__ import annotations

import argparse

import numpy as np
from PIL import Image


def describe(path: str) -> tuple[float, int, int]:
    row = np.asarray(Image.open(path).convert("RGB"), dtype=float)[180, :, 0]
    lit = np.nonzero(row > 4)[0]
    return float((row * np.arange(row.size)).sum() / row.sum()), int(lit[-1] - lit[0] + 1), int(row.max())


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare the position and spread of the bar in stills.")
    parser.add_argument("stills", nargs="+", help="PNG files; the first is the reference")
    reference = None
    for path in parser.parse_args().stills:
        centre, extent, peak = describe(path)
        reference = centre if reference is None else reference
        print(f"{path}: centre offset {centre - reference:+.1f} px, extent {extent} px, peak red {peak}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
