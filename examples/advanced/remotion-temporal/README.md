# Advanced: Remotion, where the blur lands in time

A bar moving 48 px per frame, rendered sharp, with `HtmlInCanvasMotionBlur`, with the older `CameraMotionBlur` as it comes and time-shifted, and oversampled 16 times for `accumulate.py`.

```bash
cd examples/advanced/remotion-temporal
npm install
npm run stills
npm run subframes
python ../../../scripts/accumulate.py --input out/sub --output out/acc --subframes 16 --angle 180
python measure.py out/sharp.png out/canvas-blur.png out/camera-blur.png out/camera-blur-shifted.png out/acc/frame_0002.png
python sheet.py --output sheet.png
```

`npm run subframes` renders oversampled frames 128 to 207, which are delivery frames 8 to 12, so `out/acc/frame_0002.png` is delivery frame 10. To use an installed Chrome instead of Remotion's downloaded headless shell, append `--browser-executable=PATH --chrome-mode=chrome-for-testing` to each `remotion` command.

Result here:

| still | centre offset from sharp | extent | peak red |
|---|---|---|---|
| HtmlInCanvasMotionBlur 180, 24 samples | 0.0 px | 40 px | 169 |
| CameraMotionBlur 180, 10 samples | +34.8 px (0.725 frame) | 38 px | 175 |
| same, time-shifted | 0.0 px | 38 px | 175 |
| 16x oversampled, accumulated | -1.5 px (half a sub-frame) | 37 px | 225 |

`HtmlInCanvasMotionBlur` (4.0.529 or later, marked experimental) is centred and accumulates in floating point, but it averages encoded values: a 16 px bar over a 24 px streak should peak at 2/3 of its light, which is code 213, and it gives 169. Bright streaks on dark therefore look dimmer than the accumulated version. At the very first frame its window is clamped to the composition, so the streak is shorter there.

The `CameraMotionBlur` offset follows from the component's sample times, `frame + 1 - s * i / samples`; the wrapper in `src/Root.jsx` subtracts `1 - s * (samples + 1) / (2 * samples)`. Its low peak also comes from averaging encoded values. The component drops samples while `frame < angle / 360 * samples` (the first five frames at the defaults): time-shifted frame 0 had no blur and frame 2 was 2.8 px off, so start the visible move later than that. Check the offset again after upgrading Remotion: if it has been changed upstream, the wrapper must go.

Remotion has its own licence with a paid tier for larger companies; see `references/compatibility.md`.

Status: Tested, Remotion 4.0.551 and Python 3.13. The `remotion` commands were run with the two browser options above, using an installed Chrome in headless mode; the default download of the headless shell was not exercised.
