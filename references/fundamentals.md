# Fundamentals

## Shutter angle and exposure

A film camera's rotary disc exposes each frame for a fraction of the frame interval. The angle of the open sector names that fraction, and the term is used for electronic shutters too.

- exposure in seconds = angle / 360 / fps
- angle = exposure * fps * 360
- shutter speed "1/x": x = fps * 360 / angle
- Blender's shutter value is in frames: angle / 360

Real light: halving the angle halves the light, one stop. Stops relative to 180 = log2(angle / 180). Renderers normalise exposure, so changing shutter in Blender or in accumulation changes blur only.

## Screen speed

Blur is computed from movement on screen, in output pixels per delivery frame.

- Object crossing the frame in T seconds: speed = width / (T * fps).
- Camera pan, rectilinear lens: focal_px = width * focal_mm / sensor_width_mm; speed at frame centre = focal_px * pan_rate_rad_per_s / fps. A static point at horizontal angle q from the axis moves 1/cos(q)^2 times faster, so frame edges blur more than the centre.
- Dolly or push-in: speed grows with distance from the focus of expansion and falls with depth; take it from the Vector pass or by projecting a few points on two frames.

Blur length L = speed * angle / 360. The unexposed gap between successive frames is speed - L; at 180 it equals L.

A sharp object of size w moving at constant speed covers w + L. Pixel coverage ramps over the first and last min(w, L) pixels, and when L exceeds w its peak brightness falls to w / L. That is why a thin fast highlight fades as it streaks.

## Matching a plate

On a plate, measure the streak of a small sharp feature (streak minus sharp size = L) and its movement between two consecutive frames (v). Angle = 360 * L / v (`shutter.py match`). Repeat on two or three features; a changing answer means the feature was accelerating or rotating.

## Judder

At 24 fps the eye tracking a moving scene sees discrete positions. Blur bridges some of it; speed causes the rest. RED's panning guideline: no faster than one image width every seven seconds at 24 fps with 180 degrees. `shutter.py` scales it to other frame rates by equal displacement per frame (3.5 s at 48 fps), which is an extrapolation. It is a guideline for static scenes and constant movement, not a threshold; a tracked subject that stays still on screen hides the background's judder.

## Rotation and aliasing

- degrees per frame = rpm * 6 / fps
- degrees during exposure = that * angle / 360
- an n-bladed object repeats every 360/n degrees. It reads correctly only while the per-frame turn is under 180/n. The apparent turn is ((d + p/2) mod p) - p/2 with p = 360/n: negative means apparent reversal, zero means apparently frozen.
- once the exposure sweep reaches 360/n the blades merge into a disc and direction is carried only by any asymmetric mark.

At 24 fps and 3 blades, 90 degrees per frame (360 rpm) appears to turn 30 degrees backwards.

## Sampling a moving shape

Any renderer approximates the integral over the shutter with samples in time.

- Distributed samples (Cycles): each path picks a time, so noise, not ghosting, is the failure. The object's position at that time comes from its motion steps, so the path shape is still quantised.
- Discrete sub-frames (accumulation, EEVEE steps, Remotion samples): copies spaced L / N apart. N = ceil(L / gap) with gap 1 px for hard edges.

For an arc of radius r and sweep s split into n chords, the largest departure is r * (1 - cos(s / 2n)). Solve for n with a tolerance of 0.5 px.

## Linear light

Exposure adds light, which is linear. Convert sRGB to linear, average, convert back. For alpha, average premultiplied colour and alpha separately, then un-premultiply.

## Flicker

Many lamps pulse at twice the mains frequency (100 or 120 per second). Exposures that hold a whole number of pulses, k / (2 * mains), give equal light on every frame. At 24 fps: 50 Hz gives 86.4, 172.8, 259.2, 345.6 degrees; 60 Hz gives 72, 144, 216, 288, 360. This matters when shooting plates and when matching them, not for CG lights unless a flicker is animated. LED drivers can use other frequencies, so test.

## Shutter shape

A rotary or electronic shutter is close to open or closed (box weighting). Real mechanical shutters have short transitions; a trapezoid weighting softens streak ends. Triangle weighting looks softer and shorter than its nominal angle. Use box to match a plate unless its streak ends visibly taper.
