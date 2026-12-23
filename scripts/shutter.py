#!/usr/bin/env python3
"""Shutter and motion-blur arithmetic, as a library and a command-line tool.

Conventions: shutter angle in degrees of a 360 degree frame interval; blur length
is the distance a point travels while the shutter is open, in output pixels.

    python shutter.py calc --fps 24 --angle 180 --speed-px 96
    python shutter.py pan --fps 24 --width 1920 --focal 35 --sensor 36 --degrees 90 --seconds 4
    python shutter.py rotate --fps 24 --rpm 600 --blades 3 --radius-px 300
    python shutter.py flicker --fps 24 --mains 50
    python shutter.py match --blur-px 30 --speed-px 62
    python shutter.py batch shot-list.json

Standard library only. Add --json to any subcommand for machine-readable output.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

JUDDER_TRAVERSE_SECONDS = 7.0  # RED guideline: one image width per 7 s at 24 fps, 180 degrees
MAX_CYCLES_MOTION_STEPS = 7    # hard limit of Object.cycles.motion_steps in Blender 5.3


def judder_limit_seconds(fps: float) -> float:
    """Shortest comfortable time to cross the frame.

    RED states the rule for 24 fps only. Other rates keep the same displacement per
    frame, which is an extrapolation.
    """
    _positive("fps", fps)
    return JUDDER_TRAVERSE_SECONDS * 24.0 / fps


def _positive(name: str, value: float) -> None:
    if not (value > 0 and math.isfinite(value)):
        raise ValueError(f"{name} must be a positive number, got {value!r}")


def _angle(angle: float) -> None:
    if not (angle >= 0 and math.isfinite(angle)):
        raise ValueError(f"shutter angle must be zero or more degrees, got {angle!r}")


def exposure_seconds(fps: float, angle: float) -> float:
    _positive("fps", fps)
    _angle(angle)
    return angle / 360.0 / fps


def angle_from_exposure(fps: float, seconds: float) -> float:
    _positive("fps", fps)
    _positive("exposure", seconds)
    return seconds * fps * 360.0


def blender_shutter(angle: float) -> float:
    """Blender's motion_blur_shutter is measured in frames."""
    _angle(angle)
    return angle / 360.0


def blur_px(speed_px_per_frame: float, angle: float) -> float:
    _angle(angle)
    return abs(speed_px_per_frame) * angle / 360.0


def samples_for(blur: float, max_gap_px: float = 1.0, cap: int = 256) -> int:
    """Sub-frame samples so that neighbouring copies are at most max_gap_px apart."""
    _positive("max gap", max_gap_px)
    return min(cap, max(1, math.ceil(abs(blur) / max_gap_px - 1e-9)))


def match_angle(blur: float, speed_px_per_frame: float) -> float:
    """Shutter angle of a plate, from a measured blur length and the speed of the same feature."""
    _positive("speed", speed_px_per_frame)
    if blur < 0:
        raise ValueError("blur length must be zero or more")
    return 360.0 * blur / speed_px_per_frame


def exposure_stops(angle: float, reference: float = 180.0) -> float:
    """Light change against the reference angle for a physical camera. Renderers normalise it away."""
    _positive("angle", angle)
    _positive("reference", reference)
    return math.log2(angle / reference)


def focal_px(width_px: float, focal_mm: float, sensor_width_mm: float) -> float:
    _positive("width", width_px)
    _positive("focal length", focal_mm)
    _positive("sensor width", sensor_width_mm)
    return width_px * focal_mm / sensor_width_mm


def pan(fps: float, width_px: float, focal_mm: float, sensor_mm: float,
        degrees: float, seconds: float, angle: float = 180.0) -> dict:
    """Constant-speed yaw of a rectilinear camera, distant static scene."""
    _positive("seconds", seconds)
    f = focal_px(width_px, focal_mm, sensor_mm)
    hfov = 2.0 * math.degrees(math.atan(sensor_mm / (2.0 * focal_mm)))
    rate = abs(degrees) / seconds
    centre = f * math.radians(rate) / _checked_fps(fps)
    edge = centre / math.cos(math.radians(hfov / 2.0)) ** 2
    traverse = hfov / rate if rate else math.inf
    return {
        "horizontal_fov_deg": hfov,
        "pan_deg_per_s": rate,
        "px_per_frame_centre": centre,
        "px_per_frame_edge": edge,
        "blur_px_centre": blur_px(centre, angle),
        "blur_px_edge": blur_px(edge, angle),
        "seconds_to_cross_frame": traverse,
        "judder_risk": traverse < judder_limit_seconds(fps),
        "slowest_recommended_seconds_for_this_arc": abs(degrees) / hfov * judder_limit_seconds(fps),
    }


def _checked_fps(fps: float) -> float:
    _positive("fps", fps)
    return fps


def segments_for_arc(radius_px: float, sweep_deg: float, tolerance_px: float = 0.5) -> int:
    """Straight segments needed so that a chord strays at most tolerance_px from the arc."""
    _positive("tolerance", tolerance_px)
    sweep = math.radians(abs(sweep_deg))
    if radius_px <= tolerance_px or sweep == 0:
        return 1
    widest = 2.0 * math.acos(1.0 - tolerance_px / radius_px)
    return max(1, math.ceil(sweep / widest - 1e-9))


def cycles_motion_steps(segments: int) -> int:
    """Smallest Cycles motion_steps value giving at least `segments` segments.

    Measured in Blender 5.3.1: motion_steps = s samples the object at 2**s + 1
    times across the shutter, giving 2**s segments.
    """
    steps = 1
    while 2 ** steps < segments and steps < MAX_CYCLES_MOTION_STEPS:
        steps += 1
    return steps


def apparent_rotation(deg_per_frame: float, blades: int) -> float:
    """Per-frame rotation a viewer is likely to read on an n-fold symmetric object."""
    if blades < 1:
        raise ValueError("blades must be 1 or more")
    period = 360.0 / blades
    return (deg_per_frame + period / 2.0) % period - period / 2.0


def rotate(fps: float, rpm: float, angle: float = 180.0, radius_px: float = 0.0,
           blades: int = 1, tolerance_px: float = 0.5) -> dict:
    per_frame = rpm * 6.0 / _checked_fps(fps)
    sweep = per_frame * angle / 360.0
    seen = apparent_rotation(per_frame, blades)
    if math.isclose(abs(per_frame), 0.0, abs_tol=1e-9):
        reading = "static"
    elif abs(per_frame) < 180.0 / blades:
        reading = "true direction"
    elif math.isclose(seen, 0.0, abs_tol=1e-6):
        reading = "appears frozen"
    elif math.isclose(abs(seen), 180.0 / blades, abs_tol=1e-6):
        reading = "direction ambiguous"
    elif seen * per_frame < 0:
        reading = "appears to run backwards"
    else:
        reading = "appears slower than it is"
    chord = segments_for_arc(radius_px, sweep, tolerance_px) if radius_px else 1
    own_axis = math.floor(abs(sweep) / 180.0) + 1  # each segment must turn less than 180 degrees
    needed = max(chord, own_axis)
    return {
        "deg_per_frame": per_frame,
        "deg_during_exposure": sweep,
        "blade_period_deg": 360.0 / blades,
        "apparent_deg_per_frame": seen,
        "reading": reading,
        "blur_covers_blade_gap": abs(sweep) >= 360.0 / blades,
        "tip_blur_arc_px": radius_px * math.radians(abs(sweep)),
        "cycles_steps_spinning_on_own_origin": cycles_motion_steps(own_axis),
        "cycles_steps_origin_on_an_arc": cycles_motion_steps(needed),
        "eevee_steps": max(1, math.ceil(needed / 2)),
        "cycles_limit_exceeded": needed > 2 ** MAX_CYCLES_MOTION_STEPS,
    }


def flicker_free_angles(fps: float, mains_hz: float) -> list[dict]:
    """Angles whose exposure is a whole number of light pulses (two per mains cycle)."""
    _checked_fps(fps)
    _positive("mains frequency", mains_hz)
    pulses = 2.0 * mains_hz
    result = []
    k = 1
    while k / pulses <= 1.0 / fps + 1e-12:
        angle = 360.0 * fps * k / pulses
        result.append({"angle": round(angle, 2), "exposure_s": f"{k}/{pulses:g}",
                       "stops_vs_180": round(exposure_stops(angle), 2)})
        k += 1
    return result


def calc(fps: float, angle: float, speed_px: float | None = None, max_gap_px: float = 1.0) -> dict:
    out = {
        "fps": fps,
        "shutter_angle": angle,
        "exposure_s": exposure_seconds(fps, angle),
        "shutter_speed": f"1/{1.0 / exposure_seconds(fps, angle):g}" if angle else "0",
        "blender_shutter_frames": blender_shutter(angle),
        "stops_vs_180": exposure_stops(angle) if angle else None,
    }
    if speed_px is not None:
        length = blur_px(speed_px, angle)
        out.update({"speed_px_per_frame": speed_px, "blur_px": length,
                    "gap_px_between_frames_unexposed": abs(speed_px) - length,
                    "subframe_samples": samples_for(length, max_gap_px)})
    return out


def batch(shot_list: dict) -> list[dict]:
    """Evaluate a shot list (see templates/shot-list.json)."""
    fps = float(shot_list["fps"])
    width = float(shot_list["width_px"])
    rows = []
    for shot in shot_list["shots"]:
        angle = float(shot.get("shutter_angle", shot_list.get("shutter_angle", 180)))
        speed = float(shot["speed_px_per_frame"]) if "speed_px_per_frame" in shot else (
            width * float(shot["frame_widths_per_second"]) / fps)
        length = blur_px(speed, angle)
        flags = []
        if shot.get("camera_pan") and speed > width / (judder_limit_seconds(fps) * fps):
            flags.append(f"pan crosses the frame in under {judder_limit_seconds(fps):.3g} s: judder risk")
        limit = shot.get("max_blur_px")
        if limit is not None and length > float(limit):
            flags.append(f"blur {length:.1f} px exceeds the {float(limit):g} px legibility limit")
        rows.append({"id": shot["id"], "shutter_angle": angle, "speed_px_per_frame": round(speed, 2),
                     "blur_px": round(length, 2), "subframe_samples": samples_for(length),
                     "flags": flags})
    return rows


def _print(data, as_json: bool) -> None:
    if as_json:
        print(json.dumps(data, indent=2))
        return
    rows = data if isinstance(data, list) else [data]
    for row in rows:
        for key, value in row.items():
            if isinstance(value, float):
                value = f"{value:.4g}"
            elif isinstance(value, list):
                value = "; ".join(map(str, value)) or "none"
            print(f"{key:42} {value}")
        if len(rows) > 1:
            print()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Shutter angle and motion-blur calculator.")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name, help_):
        p = sub.add_parser(name, help=help_)
        p.add_argument("--json", action="store_true", help="print JSON")
        return p

    p = add("calc", "exposure, shutter speed, blur length and sample count")
    p.add_argument("--fps", type=float, required=True)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--angle", type=float, help="shutter angle in degrees (default 180)")
    group.add_argument("--speed", type=float, help="shutter speed as the N in 1/N second")
    p.add_argument("--speed-px", type=float, help="screen speed of the feature, pixels per frame")
    p.add_argument("--max-gap", type=float, default=1.0, help="largest gap between sub-frame copies, px")

    p = add("pan", "screen speed, blur and judder risk of a camera pan")
    p.add_argument("--fps", type=float, default=24)
    p.add_argument("--width", type=float, default=1920)
    p.add_argument("--focal", type=float, required=True, help="focal length, mm")
    p.add_argument("--sensor", type=float, default=36.0, help="sensor width, mm")
    p.add_argument("--degrees", type=float, required=True, help="pan arc")
    p.add_argument("--seconds", type=float, required=True, help="pan duration")
    p.add_argument("--angle", type=float, default=180.0)

    p = add("rotate", "wheels and propellers: strobing, blur arc, Cycles motion steps")
    p.add_argument("--fps", type=float, default=24)
    p.add_argument("--rpm", type=float, required=True)
    p.add_argument("--angle", type=float, default=180.0)
    p.add_argument("--blades", type=int, default=1, help="rotational symmetry (spokes, blades)")
    p.add_argument("--radius-px", type=float, default=0.0, help="tip radius on screen")
    p.add_argument("--tolerance-px", type=float, default=0.5)

    p = add("flicker", "shutter angles that integrate whole light pulses")
    p.add_argument("--fps", type=float, default=24)
    p.add_argument("--mains", type=float, required=True, help="mains frequency, 50 or 60 Hz")

    p = add("match", "shutter angle of footage from a measured streak")
    p.add_argument("--blur-px", type=float, required=True,
                   help="streak length minus the sharp size of the object")
    p.add_argument("--speed-px", type=float, required=True, help="movement between frames, px")

    p = add("batch", "evaluate a shot list JSON file")
    p.add_argument("shot_list", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "calc":
            angle = args.angle
            if args.speed is not None:
                angle = angle_from_exposure(args.fps, 1.0 / args.speed)
            data = calc(args.fps, 180.0 if angle is None else angle, args.speed_px, args.max_gap)
        elif args.command == "pan":
            data = pan(args.fps, args.width, args.focal, args.sensor, args.degrees, args.seconds, args.angle)
        elif args.command == "rotate":
            data = rotate(args.fps, args.rpm, args.angle, args.radius_px, args.blades, args.tolerance_px)
        elif args.command == "match":
            angle = match_angle(args.blur_px, args.speed_px)
            data = {"shutter_angle": angle, "blender_shutter_frames": angle / 360.0}
        elif args.command == "flicker":
            data = flicker_free_angles(args.fps, args.mains)
        else:
            data = batch(json.loads(args.shot_list.read_text(encoding="utf-8")))
    except (ValueError, KeyError, ZeroDivisionError, OSError) as problem:
        print(f"shutter: {problem!r}" if isinstance(problem, KeyError) else f"shutter: {problem}", file=sys.stderr)
        return 2
    _print(data, args.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
