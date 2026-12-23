# Workflows

Commands assume the current folder is the skill folder; from elsewhere prefix `${CLAUDE_SKILL_DIR}/`.

## 1. Blender, render-time blur

1. Keys must exist across the shutter interval, including the frames before the first and after the last rendered frame; otherwise the object is still there and the first frame is half blurred. Bake simulations and particles first (the Cycles manual says to).
2. Apply and audit:
   `blender -b -t 4 shot.blend --python-exit-code 1 --python scripts/blender_motion_blur.py -- --angle 180 --audit-frames 1,37,80 --report blur.json --save shot_mb.blend`
3. Read `blur.json`. `travel_px` is the screen path of the fastest bounding-box corner in the shutter; `steps` is what keeps the path within tolerance and `applied_steps` what was set (never lower than before). Instanced collections and node instances are judged through their instancer (the 12 instances farthest from its origin), and steps set on the instancer work. `camera` is judged separately, on scenery sampled through a 9 x 5 grid of pixels; its steps fix bent streaks across the whole frame. `within_tolerance: false` means even 7 steps (128 segments) is not enough: the motion is too fast to matter, or the keys are wrong.
4. Static or nearly static heavy meshes: `--disable name` turns their object motion blur off and saves memory. It does not remove blur caused by the camera. Naming the camera object turns camera blur off.
5. Render one frame at the fastest moment: add `--render test.png --frame 37`.

Settings reference (Python):

| Setting | Meaning |
|---|---|
| `scene.render.use_motion_blur` | on or off |
| `scene.render.motion_blur_shutter` | frames open; 0.5 = 180 |
| `scene.render.motion_blur_position` | `START`, `CENTER`, `END` |
| `scene.render.motion_blur_shutter_curve` | openness over time; default flat |
| `object.cycles.use_motion_blur` | object's own motion |
| `object.cycles.motion_steps` | 1 to 7; 2^s segments; also exists on, and matters for, the camera object |
| `object.cycles.use_deform_motion` | deformation; disable where topology changes |
| `scene.cycles.rolling_shutter_type`, `..._duration` | `NONE` or `TOP`; duration 0 is pure rolling shutter, 1 pure motion blur |
| `scene.eevee.motion_blur_steps` | accumulation steps; each re-evaluates the scene |
| `scene.eevee.motion_blur_max` | post-blur limit in px (default 32) |
| `scene.eevee.motion_blur_depth_scale` | "Bleeding Bias": lower reduces background bleeding over foreground |

Limits from the Cycles manual: motion of lights is not taken into account, so a moving light does not smear and moving the camera together with lights blurs wrongly; the manual also says camera motion blur does not work for orthographic cameras, although a translating orthographic camera did blur in a 5.3.1 test here.

## 2. Blender, Vector Blur in compositing

Use for simple, mostly translating motion where the blur amount must stay adjustable.

1. `... -- --mode vector --angle 180 --save shot_vec.blend` turns scene motion blur off, enables the Vector and Depth passes and wires Render Layers to Vector Blur. It refuses to overwrite an existing compositor tree.
2. The node's Shutter is in frames (0.5 = 180); changing fps does not change the result in 5.3.1, whatever the manual's "seconds" suggests.
3. Put moving foreground and background on separate view layers and blur each before combining; a 2D filter has no information behind an object.
4. It draws straight lines from the neighbouring frames: orbits, fast rotors, crossing objects, reflections, shadows and transparency come out wrong. Compare against one render-time frame before committing a sequence.

## 3. Anything you can render at arbitrary time (web, canvas, Three.js, procedural)

1. Make the animation a pure function of time in seconds. No `requestAnimationFrame` accumulation, no random state advanced per frame.
2. Choose N from the fastest streak: N * angle / 360 >= blur length in px. At 180 and 32 px, N = 64 gives 1 px spacing and N = 32 gives 2 px.
3. Render frames k = 0, 1, ... at time k / (fps * N) as numbered PNGs.
4. `python scripts/accumulate.py --input sub --output frames --subframes N --angle 180 --position center`
   or `python scripts/ffmpeg_blur.py accumulate --input sub/%05d.png --output shot.mp4 --fps 24 --subframes N --run`
5. The JSON reports `effective_angle`: K is a whole number, so 180 with N = 5 is really 216. Use even N for 180, multiples of 4 for 90.

With `center`, an even K places the window centre half a sub-frame early (`window_centre_frames`), which is negligible from N = 16.

## 4. Remotion

1. Default, 4.0.529 or later: `<HtmlInCanvasMotionBlur width height shutterAngle={180} samples={N}>` from `@remotion/motion-blur`, N = blur length in px, 1 to 64. `useCurrentFrame()` must be called in a child component, not beside the wrapper. It is experimental; previewing needs Chrome.
2. Older versions: `CameraMotionBlur` inside the time-shift wrapper in `examples/advanced/remotion-temporal/`. It drops samples in the first `angle / 360 * samples` frames, so keep fast moves out of them.
3. In both, `<Video>`, `<Gif>` and `<AnimatedImage>` share one media frame between samples (4.0.545 and later): footage gets blur from its transform, not from the motion inside it.
4. Both average encoded values. For bright streaks on dark, streaks over 64 px or anything that must match a linear renderer: register a second composition at N times the fps whose animation reads time in seconds, render a PNG sequence and accumulate.

## 5. High-frame-rate source to delivery rate

`N = source_fps / delivery_fps` must be a whole number. 120 to 24 gives N = 5: at 180, K = 3 (216 degrees effective). The source's own shutter leaves gaps inside each sub-frame interval: footage shot at 120 fps with 180 degrees averaged this way shows stepped streaks. Shoot (or render) sub-frames with 360 when they are meant to be averaged.

## 6. Sharp footage that needs blur

1. `python scripts/ffmpeg_blur.py interpolate --input clip.mp4 --output blurred.mp4 --fps 24 --subframes 8 --run`
2. `--fps` is the delivery rate. Duration is kept when the source rate differs (a 2 s, 30 fps clip gave 48 frames at 24), but confirm the frame count. Audio is dropped; mux it back from the source.
3. Untagged HD video would be decoded as BT.601 and shift in colour. The script assumes BT.709 when ffprobe finds no tag at 720 lines or more; override with `--input-matrix`.
4. Inspect frame by frame at cuts, thin objects, repeating patterns, occlusions and text. In the test in `examples/intermediate/`, position error stayed under 2 px up to 32 px per frame and reached 12 px at 64. Raising `--search-param` made the 64 px case worse, not better.
5. Split the clip at cuts before processing.

## 7. CG into a plate

1. Get fps, angle and rolling-shutter behaviour from the camera report; if absent, measure with `shutter.py match`.
2. Apply the same angle and position to CG, mattes and any 2D elements.
3. Compare a fast CG edge with a fast plate edge at 100 percent; adjust angle, not a post blur.
