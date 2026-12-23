#!/usr/bin/env python3
"""Build (and optionally run) FFmpeg motion-blur commands.

accumulate   average an image sequence that was rendered at N sub-frames per
             output frame, in linear light, with a shutter window (tmix).
interpolate  synthesise sub-frames from ordinary footage with minterpolate,
             then average them. An approximation: inspect the result.

    python ffmpeg_blur.py accumulate --input sub/%05d.png --output out.mp4 --fps 24 --subframes 16
    python ffmpeg_blur.py interpolate --input clip.mp4 --output blurred.mp4 --fps 24 --subframes 8

Prints the command as JSON. Add --run to execute it. FFmpeg is taken from
--ffmpeg, then the FFMPEG environment variable, then PATH.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from accumulate import POSITIONS, first_offset, shutter_samples, window_weights  # noqa: E402

TO_LINEAR = ("if(lte(val/maxval\\,0.04045)\\,val/12.92\\,"
             "pow((val/maxval+0.055)/1.055\\,2.4)*maxval)+0.5")
TO_SRGB = ("if(lte(val/maxval\\,0.0031308)\\,val*12.92\\,"
           "(1.055*pow(val/maxval\\,1/2.4)-0.055)*maxval)+0.5")


def lut(expression: str) -> str:
    return f"lutrgb=r='{expression}':g='{expression}':b='{expression}'"


def mix_chain(subframes: int, angle: float, position: str, curve: str = "box",
              ramp: float = 0.25, linear: bool = True) -> list[str]:
    """Filters that turn a sub-frame stream into one blurred frame per N inputs.

    tmix outputs, at input n, the mix of inputs n-K+1 .. n and repeats the first
    frame while filling, so the frame for output f is at n = f*N + offset + K - 1.
    """
    count = shutter_samples(subframes, angle)
    if count > 1024:
        raise ValueError("tmix accepts at most 1024 frames")
    shift = first_offset(count, position) + count - 1
    weights = window_weights(count, curve, ramp)
    scale = max(weights)
    listed = " ".join(f"{w / scale:.6g}" for w in weights)
    chain = ["format=gbrp16le"]
    if linear:
        chain.append(lut(TO_LINEAR))
    if shift + 1 > subframes:
        chain.append(f"tpad=stop={shift + 1 - subframes}:stop_mode=clone")
    if count > 1:
        chain.append(f"tmix=frames={count}:weights='{listed}'")
    chain.append(f"select='gte(n\\,{shift})*not(mod(n-{shift}\\,{subframes}))'")
    if linear:
        chain.append(lut(TO_SRGB))
    return chain


def output_args(output: str) -> list[str]:
    suffix = Path(output).suffix.lower()
    if suffix in (".png", ".tif", ".tiff"):
        return ["-pix_fmt", "rgb24", "-start_number", "0", output]
    return ["-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart", output]


def untagged_hd(ffmpeg: str, source: str) -> bool:
    """True when ffprobe reports YUV video of 720 lines or more without a colour matrix tag.

    FFmpeg would decode it as BT.601, which shifts the colours of HD footage.
    """
    beside = Path(ffmpeg).with_name(Path(ffmpeg).name.replace("ffmpeg", "ffprobe"))
    probe = shutil.which(str(beside)) or shutil.which("ffprobe")
    if not probe or "%" in source:
        return False
    done = subprocess.run([probe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=pix_fmt,height,color_space", "-of", "json", source],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)
    streams = json.loads(done.stdout or "{}").get("streams") or [{}]
    return (streams[0].get("pix_fmt", "").startswith("yuv") and int(streams[0].get("height", 0)) >= 720
            and streams[0].get("color_space", "unknown") == "unknown")


def build(args) -> list[str]:
    fps = Fraction(args.fps)
    if fps <= 0:
        raise ValueError("fps must be positive")
    command = [args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
    chain: list[str] = []
    if args.mode == "accumulate":
        if "%" in args.input:
            command += ["-framerate", str(fps * args.subframes), "-start_number", str(args.start_number)]
        command += ["-i", args.input]
    else:
        command += ["-i", args.input]
        interpolation = f"minterpolate=fps={fps * args.subframes}:mi_mode={args.mi_mode}"
        if args.mi_mode == "mci":
            interpolation += ":mc_mode=aobmc:me_mode=bidir:vsbmc=1"
        if args.search_param:
            interpolation += f":search_param={args.search_param}"
        # minterpolate stops two source frames early. One padded source frame brings it to the
        # last real frame; holding that for N-1 sub-frames gives exactly N per source frame.
        chain += ["tpad=stop=1:stop_mode=clone", interpolation]
        if args.subframes > 1:
            chain.append(f"tpad=stop={args.subframes - 1}:stop_mode=clone")
    if args.input_matrix:
        chain.append(f"scale=in_color_matrix={args.input_matrix}")
    chain += mix_chain(args.subframes, args.angle, args.position, args.curve, args.ramp,
                       not args.encoded)
    chain.append(f"setpts=N/({fps})/TB")
    if Path(args.output).suffix.lower() not in (".png", ".tif", ".tiff"):
        chain.append("scale=out_color_matrix=bt709:out_range=tv")
        chain.append("format=yuv420p")
        # FFmpeg takes the encoder's colour tags from the frames, so tag them here.
        chain.append("setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709")
    command += ["-vf", ",".join(chain), "-r", str(fps), "-an"]
    if args.frames:
        command += ["-frames:v", str(args.frames)]
    return command + output_args(args.output)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build FFmpeg motion-blur commands.")
    sub = parser.add_subparsers(dest="mode", required=True)
    for name, help_ in (("accumulate", "average rendered sub-frames"),
                        ("interpolate", "synthesise blur on existing footage")):
        p = sub.add_parser(name, help=help_)
        p.add_argument("--input", required=True, help="video file or image pattern such as sub/%%05d.png")
        p.add_argument("--output", required=True)
        p.add_argument("--fps", required=True, help="delivery frame rate, e.g. 24 or 30000/1001")
        p.add_argument("--subframes", type=int, required=True, help="sub-frames per delivery frame (N)")
        p.add_argument("--angle", type=float, default=180.0)
        p.add_argument("--position", choices=POSITIONS, default="center")
        p.add_argument("--curve", choices=("box", "trapezoid", "triangle"), default="box")
        p.add_argument("--ramp", type=float, default=0.25)
        p.add_argument("--encoded", action="store_true", help="average code values, not linear light")
        p.add_argument("--frames", type=int, default=0, help="stop after this many output frames")
        p.add_argument("--start-number", type=int, default=0, help="first index of an image pattern")
        p.add_argument("--input-matrix", choices=("bt709", "bt601"),
                       help="YUV matrix of untagged input (default: the tag; bt709 if untagged and 720 lines or more)")
        p.add_argument("--ffmpeg", default=os.environ.get("FFMPEG", "ffmpeg"))
        p.add_argument("--run", action="store_true", help="execute the command")
        if name == "interpolate":
            p.add_argument("--mi-mode", choices=("mci", "blend", "dup"), default="mci")
            p.add_argument("--search-param", type=int, default=0,
                           help="minterpolate search range (FFmpeg default 32); larger is not always better")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.subframes < 1:
            raise ValueError("subframes must be 1 or more")
        if not args.input_matrix and untagged_hd(args.ffmpeg, args.input):
            args.input_matrix = "bt709"
            print("ffmpeg_blur: input has no colour matrix tag; assuming bt709", file=sys.stderr)
        command = build(args)
    except (ValueError, ZeroDivisionError) as problem:
        print(f"ffmpeg_blur: {problem}", file=sys.stderr)
        return 2
    print(json.dumps({"argv": command, "posix_shell": shlex.join(command),
                      "samples": shutter_samples(args.subframes, args.angle)}, indent=2))
    if not args.run:
        return 0
    if not shutil.which(args.ffmpeg):
        print("ffmpeg_blur: ffmpeg not found; add it to PATH or pass --ffmpeg", file=sys.stderr)
        return 3
    return subprocess.run(command, stdin=subprocess.DEVNULL).returncode


if __name__ == "__main__":
    sys.exit(main())
