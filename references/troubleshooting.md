# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| First rendered frame of a sequence has half the blur | No animation before frame 1 | Extend keys one frame beyond both ends |
| Object teleports and the frame shows a long streak | A cut or visibility jump inside the shutter | Use constant interpolation on the jump key; for camera cuts, check the frame before and after, and use `START` if the jump sits at the frame boundary |
| Simulation or particles without blur or with wrong blur | Unbaked cache | Bake before rendering |
| Character motion not blurred | `use_deform_motion` off, or topology changes | Enable; disable only for changing topology |
| Moving light leaves no streak | Cycles ignores light motion | Accumulate sub-frames, or move geometry that emits |
| EEVEE streak stops short | `motion_blur_max` smaller than the streak | Set it to at least the streak length |
| EEVEE cross-shaped artefacts where objects cross | Post blur with few steps | Raise `motion_blur_steps` (manual's advice) |
| Every streak in the frame bends or kinks during a camera orbit | The camera object is at 1 motion step | Run the audit, or set `camera.cycles.motion_steps` |
| Audit says 1 step but the render kinks | Audited frame was not the fastest, or the motion is deformation | Audit more frames; raise deform steps by hand |
| `accumulate.py` reports an unexpected effective angle | K is rounded to whole sub-frames | Choose N so that N * angle / 360 is whole |
| Accumulated sequence is one frame shorter | `--edge skip`, or input count not a multiple of N | Render F * N images |
| Colours shift slightly after `interpolate` | HD source has no matrix tag and was read as BT.601 | `--input-matrix bt709` |
| FFmpeg output is washed out or crushed | Full-range or wrong matrix on an already converted input | Feed PNG (full-range RGB); the builder writes BT.709 limited range |
| FFmpeg result loses transparency | The chain is RGB only | Use `accumulate.py` for RGBA |
| `minterpolate` output loses the last frames | The filter stops two source frames early | The builder pads; do the same by hand with `tpad` |
| Interpolated frames smear a logo or fence | Block matching fails on repeats and occlusion | Re-render sub-frames, or `--mi-mode blend` for a soft dissolve-like result |
| Remotion blurred layer is ahead of the others | `CameraMotionBlur` samples after the current frame | `HtmlInCanvasMotionBlur`, or the time-shift wrapper |
| Remotion streaks look dull or thin | Both components average encoded values | Oversample and accumulate in linear |
| Remotion blur missing or uneven in the first frames | `CameraMotionBlur` reduces samples near frame 0 | `HtmlInCanvasMotionBlur`, or start the move later |
| Remotion wrapper changes nothing | `useCurrentFrame()` is called outside the wrapped child | Move the animation into a child component |
| Python in Blender failed but the command exited 0 | Missing `--python-exit-code 1` | Add it before `--python` |
