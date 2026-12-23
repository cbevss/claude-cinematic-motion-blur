# Changelog

All notable changes to this skill are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/).

## [1.0.0] - 2026-12-22

### Added

- Skill manual covering shutter angle choice, pixel blur lengths, renderer selection, workflow and acceptance criteria.
- `shutter.py`: exposure, blur length, sample count, pan judder, rotation aliasing, flicker-free angles, plate matching and shot-list evaluation.
- `accumulate.py`: sub-frame accumulation in linear light with premultiplied alpha, shutter window position and shape.
- `ffmpeg_blur.py`: aligned `tmix` accumulation and `minterpolate` synthesis commands.
- `blender_motion_blur.py`: shutter setup, camera and per-object motion-step audit for Cycles and EEVEE, Vector Blur compositor setup.
- Reference files on fundamentals, workflows, advanced techniques, compatibility, troubleshooting, quality control and sources.
- Examples for shot planning, accumulation against `tmix`, the speed limit of `minterpolate`, a Blender comparison scene and Remotion component timing.
- Shot list and shutter preset templates, tests and rendered previews.
