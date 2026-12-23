# Advanced techniques

## Break 180 per element, not per film

Accumulation and layered renders let one frame hold different shutters: product at 90 so its label survives the move, background at 180 or 270 to sell speed, liquid at 90 so droplets stay as droplets. Keep Position the same on every layer or edges separate. State the choice in the shot list; a reviewer will otherwise read it as an error.

## Whip pans as transitions

A whip that hides a cut needs streaks long enough to destroy detail: 100 px or more at 1920 wide, which at 180 means about three frame widths per second or faster (3 widths per second is 240 px per frame and 120 px of blur). Use 270 to 360 for the two or three frames around the cut only (animate `motion_blur_shutter`, or vary `--angle` per accumulation segment), match direction and speed on both sides, and cut at the fastest frame. Designing the move belongs to `cinematic-camera-movement`.

## Moving type

Blur length competes with stroke width. A 6 px stem with 15 px of blur loses contrast to roughly 6/15 of its value. Keep L under about half the stem width while the viewer must read, or move in, stop, and let them read. 90 degrees halves L without changing the timing.

## Strobing without slowing down

- Camera follows the subject: its screen speed, and blur, drop to near zero while the background streaks. The viewer watches the subject.
- Shallow focus softens the background that would otherwise judder (`cinematic-depth-of-field`).
- Higher delivery frame rate halves per-frame displacement; it also changes the look.

## Sample budget in Cycles

Blurred pixels integrate over time as well as space and are usually noisier in proportion to streak length. Let adaptive sampling spend samples there and judge noise inside streaks, not on static parts. Denoisers can soften streak texture; compare with and without on the fastest frame. Sampling settings belong to `blender-cycles-rendering`.

## Order of operations in a composite

1. Render or generate with blur (or sharp plus vectors).
2. Composite in linear with premultiplied alpha.
3. Depth of field and motion blur interact: render both together in the renderer where possible; a post defocus after a post motion blur gives hard streak sides.
4. Add grain after blur. Grain is a property of the captured frame and must stay sharp.
5. Titles that are not part of the photographed world go on after blur, unblurred unless they move.

## Speed ramps

Decide the retime curve first. For renders, evaluate animation at the retimed time and keep the shutter a fraction of the delivered frame, so blur shortens automatically in slow motion, like a camera whose angle is constant at the delivery rate. Footage shot high-speed carries short blur; for the fast parts of a ramp, average several source frames (`ffmpeg_blur.py accumulate`), with the limits in the workflows file. The ramp itself belongs to `speed-ramping`.

## Deliberate artefacts

- Echo trails (Remotion `Trail`, `tmix` with decaying weights such as `weights='1 2 4 8'` and no frame selection) are a graphic effect: no shutter produces discrete fading copies. Label them as such.
- Rolling shutter (Cycles `TOP`) skews verticals under fast lateral motion. Use it to match a CMOS plate, not by default.
