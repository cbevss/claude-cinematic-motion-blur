---
name: cinematic-motion-blur
description: "Set and fix motion blur: shutter angle, blur length in pixels, Blender motion steps and vector blur, sub-frame accumulation, Remotion, FFmpeg tmix and minterpolate. Use for strobing, judder, stuttery pans, ghosted or kinked blur, wagon-wheel effect, or matching a plate. Not for speed ramps (speed-ramping), camera moves (cinematic-camera-movement) or focus blur (cinematic-depth-of-field)."
license: MIT
compatibility: "Python 3.10+; numpy and Pillow for accumulation; FFmpeg 5.1+ for the command builder (tested 9.1); Blender 5.x for the configurator (tested 5.3.1); Node.js for the optional Remotion example."
metadata:
  author: cbevss
  version: "1.0.0"
  collection: cinematic-production-skills
  category: rendering
---

# Cinematic motion blur

Motion blur is the record of what moved while the shutter was open. Decide it as a number (shutter angle), turn it into pixels for each shot, then make whichever renderer is in use integrate that interval correctly: right length, right path, right time, in linear light.

`blur_px = screen_speed_px_per_frame * angle / 360` and `exposure_s = angle / 360 / fps`.

## Settle first

Inspect: delivery fps and size; renderer (Blender Cycles or EEVEE, web or Remotion, footage, mixed); fastest screen motion per shot in px per frame; spinning, orbiting or deforming things; live-action plates that CG must match; moving type that must stay readable.

Ask only if it changes the result: is the look ordinary film (180) or deliberately crisp or smeared; is there a plate to match (get its fps and shutter or a streak to measure); will any shot be retimed (blur must be made after the retime is decided).

## Choose the approach

| Need | Use | Avoid |
|---|---|---|
| Blender final frames | Render-time motion blur, shutter = angle/360, audited steps | Vector Blur on spinning or crossing objects |
| Blender, blur must be adjustable in comp, simple translation | Vector pass + Vector Blur, per layer | Enabling scene motion blur at the same time (Vector pass comes out black) |
| Anything you can render at any time value (web, canvas, Remotion, procedural) | Render N times fps, average with `scripts/accumulate.py` | Stacked CSS opacity copies for hero shots |
| Remotion, inside the composition | `HtmlInCanvasMotionBlur` (4.0.529+, experimental) | `CameraMotionBlur` unless on an older version, and then with the time-shift wrapper; `Trail` (an echo effect) |
| High-frame-rate renders or footage to delivery rate | `scripts/ffmpeg_blur.py accumulate` | `tmix` alone (wrong rate, wrong alignment, averages code values) |
| Sharp footage that needs blur, no source to re-render | `scripts/ffmpeg_blur.py interpolate`, then inspect | Trusting it above about 32 px per frame |

## Workflow

1. **Set the angle.** Default 180. Choose others from the table below. Exit: one angle per shot, with the reason if not 180.
2. **Quantify.** `python "${CLAUDE_SKILL_DIR}/scripts/shutter.py" batch shots.json` (format in `templates/shot-list.json`). Exit: blur length per shot; judder and legibility flags resolved.
3. **Configure the renderer** (`references/workflows.md`). Exit: for Blender, the audit reports the camera and every object within tolerance.
4. **Render a test frame at the fastest moment** of each shot, never a still moment. Exit: streak length equals predicted `blur_px` within 10 percent.
5. **Inspect at 100 percent**: ghost copies, straight streaks where the path curves, blur on the wrong side, blurred type. Exit: none, or a stated deliberate choice.
6. **Play at delivery rate** for pans and rotation. Stills cannot show judder or wagon-wheel reversal. Exit: watched, or reported as not watched.

## Shutter angle

| Angle | 24 fps exposure | Use |
|---|---|---|
| 45 | 1/192 | Staccato action, deliberately nervous |
| 90 | 1/96 | Spray, debris, sport; moving type and UI that must be read |
| 144 | 1/60 | Matching a 60 Hz-lit plate |
| 172.8 | 1/50 | Matching a 50 Hz-lit plate |
| 180 | 1/48 | Default |
| 270 | 1/32 | Softer, dreamlike, whip transitions |
| 360 | 1/24 | Maximum a real shutter gives at this rate; strong smear |

Higher fps shortens exposure at the same angle: 180 at 60 fps is 1/120 and reads as video. Do not "fix" that with a wider angle above 360 on a physical camera; in accumulation you can (angle above 360 overlaps neighbouring frames), and it should be a choice.

## Rules and reasons

- **Length is set by angle and screen speed, not by taste in a slider.** Compute it; a 3 frame-width-per-second whip at 1920 px is 120 px of blur at 180.
- **Position matters when anything else is timed to the frame.** Blender's Start, Center and End shift the streak by half its length. Keep Center unless matching a plate or tracked data that says otherwise, and use one setting for every element of a composite.
- **Cycles `motion_steps` affects moving objects, not only deformation.** `s` gives `2**s` straight segments for the object origin's path. An orbiting or parented object at the default 1 renders two chords instead of an arc.
- **The camera has its own `motion_steps`.** A camera on an orbit or path at the default 1 bends every streak in the frame. Set it on the camera object; the audit reports and raises it separately. For a collection instance, set the instancer (Cycles takes the larger of instancer and content).
- **Rotation about the object's own origin stays round in Cycles at any step count**, but each segment must turn less than 180 degrees or it goes the short way round.
- **EEVEE is different.** Even own-origin rotation becomes chords; `n` steps behave like about `2n` segments. Raise `motion_blur_steps` and keep Max Blur at least the longest streak.
- **Average in linear light, premultiplied.** Averaging sRGB values darkens bright streaks (a half black, half white pixel must be 188, not 128).
- **Sub-frame spacing decides ghosting.** Keep copies 1 px apart (2 px at most for soft shapes): samples = blur length in px.
- **Blur cannot cure judder from a fast pan.** RED's guideline at 24 fps and 180 degrees is at least 7 s for a point to cross the frame. Slow the pan, track the subject, or deliver a higher fps.
- **Spoked and bladed things alias.** With `n` blades, motion reads correctly only below `180/n` degrees per frame. Change rpm, not shutter; blur softens aliasing but does not remove it.
- **Retime first, blur second.** Blur baked at the source speed is wrong after a speed ramp.
- **Remotion components (4.0.551) average encoded values.** `HtmlInCanvasMotionBlur` is centred but dims bright streaks on dark; oversample and accumulate for those. `CameraMotionBlur` also samples `frame + 1 - s*i/samples`: at 180 and 10 samples its streak sits 0.725 frame ahead of unblurred layers. Wrap it (see `examples/advanced/remotion-temporal/`).

## Failure, cause, fix

| Failure | Cause | Fix |
|---|---|---|
| Straight or V-shaped streak on a curved path | Too few motion steps on the object, or on the camera if the whole frame bends | Run the audit; apply its steps |
| Rotor blurs the wrong way or barely | Segment turns over 180 degrees | Raise `motion_steps` |
| Separate ghost copies | Samples or EEVEE steps too few for the length | Raise to about one per px |
| No blur in Blender | Shutter 0, object motion blur off, or rendering without animation keys across the shutter | Check `render.use_motion_blur`, per-object flag, keys |
| Vector Blur does nothing | Scene motion blur left on; Vector pass is zero | Turn it off, re-render |
| Blur trails in front of or behind CG layers | Different Position, or CameraMotionBlur offset | One shutter window for all layers |
| Streaks dim and muddy | Averaged in gamma space or 8-bit stacking | Accumulate in linear |
| Interpolated blur vanishes or doubles | Motion too large or repetitive for block matching | Lower speed, or re-render sub-frames |
| Type unreadable while moving | Blur comparable to stroke width | 90 degrees, or slower, or hold before reading |

## Acceptance criteria

- Angle and position recorded per shot; all composited elements share them.
- Measured streak = predicted `blur_px` within 10 percent (min 1 px).
- Blender audit: the camera and every moving object `within_tolerance` at 0.5 px (or a justified tolerance).
- No visible separate copies at 100 percent.
- Pans either slower than 7 s per frame width (24 fps) or consciously accepted after playback.
- On-screen text readable at its fastest frame, or not meant to be read then.
- First and last frames checked: accumulation windows are clamped there.

## Scripts

| Script | Does | Command |
|---|---|---|
| `scripts/shutter.py` | calc, pan, rotate, flicker, match a plate, batch a shot list | `python "${CLAUDE_SKILL_DIR}/scripts/shutter.py" calc --fps 24 --angle 180 --speed-px 96` |
| `scripts/blender_motion_blur.py` | apply angle, audit steps for the camera and each object, or set up Vector Blur | `blender -b -t 4 scene.blend --python-exit-code 1 --python "${CLAUDE_SKILL_DIR}/scripts/blender_motion_blur.py" -- --angle 180 --audit-frames 1,24 --report blur.json --save out.blend` |
| `scripts/accumulate.py` | average sub-frames in linear light with a shutter window | `python "${CLAUDE_SKILL_DIR}/scripts/accumulate.py" --input sub --output frames --subframes 16 --angle 180` |
| `scripts/ffmpeg_blur.py` | build or run tmix and minterpolate commands | `python "${CLAUDE_SKILL_DIR}/scripts/ffmpeg_blur.py" accumulate --input sub/%05d.png --output out.mp4 --fps 24 --subframes 16 --run` |

The audit samples only the frames you name: include the fastest frame of every move. It evaluates the scene 257 times per frame, so name few frames in heavy scenes. It raises steps and never lowers them (`--steps N` forces a value). It reads bounding-box corners, so deformation and motion inside an instanced collection or node tree are not covered; set those by hand (start at 3 for limbs).

## Read when

| File | Open it when |
|---|---|
| `references/fundamentals.md` | Deriving numbers: exposure, screen speed, pans, rotation, flicker, sampling |
| `references/workflows.md` | Carrying out Blender, Vector Blur, web, Remotion, footage or plate-match jobs |
| `references/advanced-techniques.md` | Choosing non-default shutters, mixed media, curves, text, grain, speed ramps |
| `references/compatibility.md` | Another Blender, FFmpeg or Remotion version; licence questions |
| `references/troubleshooting.md` | Blur looks wrong and the table above is not enough |
| `references/quality-control.md` | Signing off shots |
| `references/sources.md` | A claim needs its source |
| `examples/basic/README.md` | Planning shutters for a shot list |
| `examples/intermediate/README.md` | Accumulating sub-frames or judging minterpolate |
| `examples/advanced/README.md` | Blender shutter and steps comparison |
| `examples/advanced/remotion-temporal/README.md` | Any Remotion motion blur |
| `templates/motion-blur-presets.json` | Picking a preset for `--preset` |
| `templates/shot-list.json` | Writing a shot list |

## Related skills

`speed-ramping` (retiming), `cinematic-camera-movement` (designing the move and its speed), `cinematic-depth-of-field` (focus blur), `blender-cycles-rendering` (sampling, denoising), `video-compositing` (alpha, passes, layer assembly). If one is not installed, say where the boundary is and carry on with the basics from this skill.
