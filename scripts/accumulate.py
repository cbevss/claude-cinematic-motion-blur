#!/usr/bin/env python3
"""Motion blur by sub-frame accumulation of an oversampled image sequence.

Render or capture the animation at N times the delivery frame rate (sub-frame k
shows time k / (fps * N)), then average, for each output frame f, the K
sub-frames that fall inside the shutter window, where K = round(N * angle / 360).
Averaging is done in linear light with premultiplied alpha.

    python accumulate.py --input subframes --output frames --subframes 16 --angle 180

Needs numpy and Pillow (pip install numpy pillow).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

POSITIONS = ("start", "center", "end")
CURVES = ("box", "trapezoid", "triangle")
SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp"}


def _deps():
    try:
        import numpy as np
        from PIL import Image
    except ImportError as problem:
        raise SystemExit(f"accumulate: needs numpy and Pillow ({problem}); pip install numpy pillow")
    return np, Image


def shutter_samples(subframes: int, angle: float) -> int:
    if subframes < 1:
        raise ValueError("subframes must be 1 or more")
    if angle < 0:
        raise ValueError("angle must be zero or more")
    return max(1, int(subframes * angle / 360.0 + 0.5))


def first_offset(count: int, position: str) -> int:
    """Index of the first sub-frame used, relative to f * N."""
    if position == "start":
        return 0
    if position == "center":
        return -(count // 2)
    if position == "end":
        return -(count - 1)
    raise ValueError(f"position must be one of {POSITIONS}")


def window_weights(count: int, curve: str = "box", ramp: float = 0.25) -> list[float]:
    """Normalised shutter-openness weights, sampled at the centre of each of `count` slots."""
    if curve not in CURVES:
        raise ValueError(f"curve must be one of {CURVES}")
    if not 0.0 < ramp <= 0.5:
        raise ValueError("ramp must be in (0, 0.5]")
    if curve == "box":
        raw = [1.0] * count
    else:
        edge = 0.5 if curve == "triangle" else ramp
        raw = [min(1.0, (i + 0.5) / count / edge, (1.0 - (i + 0.5) / count) / edge) for i in range(count)]
    total = sum(raw)
    return [w / total for w in raw]


def plan(total_subframes: int, subframes: int, angle: float, position: str = "center",
         edge: str = "clamp", curve: str = "box", ramp: float = 0.25) -> dict:
    """Which input indices and weights make each output frame."""
    count = shutter_samples(subframes, angle)
    offset = first_offset(count, position)
    weights = window_weights(count, curve, ramp)
    frames = []
    for f in range(total_subframes // subframes):
        wanted = [f * subframes + offset + i for i in range(count)]
        if edge == "skip" and (wanted[0] < 0 or wanted[-1] >= total_subframes):
            continue
        frames.append({"frame": f, "inputs": [min(max(i, 0), total_subframes - 1) for i in wanted]})
    return {"samples": count, "effective_angle": count * 360.0 / subframes,
            "window_centre_frames": (offset + (count - 1) / 2.0) / subframes,
            "weights": weights, "frames": frames}


def srgb_to_linear(v):
    np, _ = _deps()
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(v):
    np, _ = _deps()
    v = np.clip(v, 0.0, 1.0)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1.0 / 2.4) - 0.055)


def average(images, weights, space: str = "linear"):
    """Weighted average of uint8 RGB or RGBA arrays (straight alpha). Returns uint8."""
    np, _ = _deps()
    colour = alpha = None
    for image, weight in zip(images, weights):
        data = image.astype(np.float64) / 255.0
        rgb = data[..., :3]
        a = data[..., 3:4] if data.shape[-1] == 4 else np.ones(data.shape[:2] + (1,))
        if space == "linear":
            rgb = srgb_to_linear(rgb)
        if colour is None:
            colour, alpha = rgb * a * weight, a * weight
        else:
            colour += rgb * a * weight
            alpha += a * weight
    straight = np.divide(colour, alpha, out=np.zeros_like(colour), where=alpha > 1e-9)
    if space == "linear":
        straight = linear_to_srgb(straight)
    if images[0].shape[-1] == 4:
        straight = np.concatenate([straight, alpha], axis=-1)
    return (np.clip(straight, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


def natural_key(path: Path) -> list:
    """Sort key that puts f2.png before f10.png."""
    return [(0, int(part), "") if part.isdigit() else (1, 0, part.lower())
            for part in re.split(r"(\d+)", path.name)]


def run(source: Path, target: Path, subframes: int, angle: float, position: str = "center",
        edge: str = "clamp", curve: str = "box", ramp: float = 0.25, space: str = "linear") -> dict:
    np, Image = _deps()
    files = sorted((p for p in source.iterdir() if p.suffix.lower() in SUFFIXES), key=natural_key)
    if len(files) < subframes:
        raise ValueError(f"{source}: found {len(files)} images, need at least {subframes}")
    job = plan(len(files), subframes, angle, position, edge, curve, ramp)
    target.mkdir(parents=True, exist_ok=True)
    cache: dict = {}

    def load(index):
        if index not in cache:
            with Image.open(files[index]) as im:
                mode = "RGBA" if ("A" in im.mode or "transparency" in im.info) else "RGB"
                cache[index] = np.asarray(im.convert(mode))
        return cache[index]

    for item in job["frames"]:
        result = average([load(i) for i in item["inputs"]], job["weights"], space)
        Image.fromarray(result).save(target / f"frame_{item['frame']:04d}.png")
        for index in [i for i in cache if i < item["inputs"][0]]:
            del cache[index]
    return {"input_images": len(files), "unused_tail_images": len(files) % subframes,
            "output_frames": len(job["frames"]), "samples": job["samples"],
            "effective_angle": job["effective_angle"],
            "window_centre_frames": job["window_centre_frames"], "space": space, "curve": curve}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Average an oversampled image sequence into motion-blurred frames.")
    parser.add_argument("--input", type=Path, required=True, help="folder of numbered sub-frames")
    parser.add_argument("--output", type=Path, required=True, help="folder for frame_0000.png ...")
    parser.add_argument("--subframes", type=int, required=True, help="sub-frames per output frame (N)")
    parser.add_argument("--angle", type=float, default=180.0, help="shutter angle, degrees (default 180)")
    parser.add_argument("--position", choices=POSITIONS, default="center")
    parser.add_argument("--edge", choices=("clamp", "skip"), default="clamp",
                        help="frames whose window leaves the sequence: repeat the end image, or drop")
    parser.add_argument("--curve", choices=CURVES, default="box", help="shutter openness over the window")
    parser.add_argument("--ramp", type=float, default=0.25, help="open/close fraction for trapezoid")
    parser.add_argument("--space", choices=("linear", "encoded"), default="linear",
                        help="average in linear light (correct) or on sRGB code values (for comparison)")
    args = parser.parse_args(argv)
    try:
        report = run(args.input, args.output, args.subframes, args.angle, args.position,
                     args.edge, args.curve, args.ramp, args.space)
    except (ValueError, OSError) as problem:
        print(f"accumulate: {problem}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
