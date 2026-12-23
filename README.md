<p align="center">
  <img src="assets/banner.svg" alt="Cinematic Motion Blur: Shutter angle, sub-frames and blur that reads as cinema" width="100%">
</p>

# Cinematic Motion Blur

> With this skill installed, Claude can choose a shutter angle, predict the blur in pixels, set up Blender, FFmpeg or web rendering to produce it, and check the result.

[![Validate](https://github.com/cbevss/claude-cinematic-motion-blur/actions/workflows/validate.yml/badge.svg)](https://github.com/cbevss/claude-cinematic-motion-blur/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/cbevss/claude-cinematic-motion-blur?sort=semver)](https://github.com/cbevss/claude-cinematic-motion-blur/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-informational)](https://agentskills.io)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-skill-8A63D2)](https://code.claude.com/docs/en/skills)

Motion blur goes wrong in specific ways: an orbit that streaks as two straight lines, a camera move that bends every streak, ghost copies from too few samples, streaks dimmed by averaging in the wrong colour space, a web layer that blurs most of a frame ahead of the rest. This skill gives Claude the arithmetic, the tools and the checks for each.

![The same Blender shot at six shutter settings](assets/previews/shutter-angles.jpg)

*Rendered by `examples/advanced/spin_scene.py` and laid out by `contact_sheet.py` (Blender 5.3.1, Cycles CPU, 48 samples, denoised). The orbiting ball is left at one motion step, which is why its path bends in a straight-sided V.*

## What it does

- Converts between shutter angle, exposure, Blender's frame value and blur length, including pans, rotors, plate matching and flicker-free angles.
- Sets Blender motion blur from an angle and audits how many motion steps the camera and each object need to keep curved paths within half a pixel.
- Builds a Vector Blur compositor setup when blur must stay adjustable, and states where it fails.
- Averages oversampled image sequences in linear light with a chosen shutter window.
- Builds FFmpeg commands that pick the right frame out of each `tmix` group, and synthesises blur on sharp footage with `minterpolate`.
- Chooses between Remotion's blur components and oversampling, with measurements of where each puts the streak and how bright it is.

## Use cases

- A product orbit whose highlights streak in straight segments.
- A social advert with a whip transition that needs long blur only around the cut.
- Matching CG to a plate shot at 1/50 second.
- Kinetic type that becomes unreadable while it moves.
- Turning a 120 fps render into 24 fps frames with film-like blur.
- Deciding whether a camera move will judder before rendering it.

## Install

Requires [Claude Code](https://code.claude.com/docs/en/setup). The commands use the [`skills` CLI](https://github.com/vercel-labs/skills), which needs Node.js 22.20 or newer.

Every project on this machine:

```bash
npx skills add cbevss/claude-cinematic-motion-blur --agent claude-code --global --yes
```

One project (run in the project root):

```bash
npx skills add cbevss/claude-cinematic-motion-blur --agent claude-code --yes
```

Without Node.js, clone the repository into your skills folder under the skill's name:

```bash
git clone https://github.com/cbevss/claude-cinematic-motion-blur.git ~/.claude/skills/cinematic-motion-blur
```

On Windows PowerShell use `git clone https://github.com/cbevss/claude-cinematic-motion-blur.git "$HOME\.claude\skills\cinematic-motion-blur"`. For a single project, clone into `.claude/skills/cinematic-motion-blur` inside it.

Start a new Claude Code session, or run `/reload-skills`, then type `/cinematic-motion-blur`.

To update: `npx skills update cinematic-motion-blur --global`. To remove: `npx skills remove cinematic-motion-blur --global --agent claude-code`.

To install the whole collection, see [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Use

Claude loads the skill when a request matches its description, or type `/cinematic-motion-blur` followed by the task.

```text
The satellite in my product render streaks as a V instead of an arc. Fix it.
What shutter angle and blur length should this 4 second, 90 degree pan have on a 35 mm lens?
Add motion blur to these 120 fps rendered frames and deliver 24 fps.
The Remotion title blur sits ahead of the logo. Why, and fix it.
Match the CG bottle's blur to this plate; the streak is 30 px and it moves 62 px per frame.
The wheels look like they spin backwards at 24 fps. What rpm would read correctly?
Set up vector blur for this animation so I can adjust it in compositing.
```

## Example output

Cycles samples a moving object at `2^motion_steps + 1` instants and joins them. Above, the same orbit at 360 degrees with 1 and 5 steps; below, render-time blur beside the compositor's Vector Blur.

![Motion steps and Vector Blur compared](assets/previews/steps-and-vector.jpg)

*`examples/advanced/spin_scene.py`, Blender 5.3.1.*

The audit of that scene at 180 degrees, one frame, from `scripts/blender_motion_blur.py`:

| object | travel in shutter, px | motion steps | path error, px |
|---|---|---|---|
| orbiter | 138.25 | 3 | 0.31 |
| rotor | 79.65 | 1 | 0.0 |
| slider | 28.67 | 1 | 0.0 |

Accumulation with too few samples, enough samples, the wrong colour space and other windows:

![Accumulation settings compared](assets/previews/accumulation-sheet.png)

*`examples/intermediate/compare.py`, numpy 2.5.5 and Pillow 13.0.0. FFmpeg 9.1 `tmix`, driven by `ffmpeg_blur.py`, matched these frames within 1 code value.*

Where Remotion places the blur (the blue ticks mark the sharp bar's centre):

![The same bar blurred by Remotion's two components and by oversampling](assets/previews/remotion-window.png)

*Stills rendered by `examples/advanced/remotion-temporal/` (Remotion 4.0.551, headless Chrome), laid out by `sheet.py` with Pillow.*

## Compatibility

| Component | Status |
|---|---|
| Blender 5.3.1, Cycles CPU and EEVEE, Windows | Tested |
| Blender 4.2 LTS, render-time settings | Documented, not tested |
| Blender 4.x, `--mode vector` | Not supported (needs 5.0 or later) |
| FFmpeg 9.1 | Tested |
| FFmpeg 5.1 to 8 | Documented, not tested |
| Remotion 4.0.551 | Tested |
| macOS, Linux, GPU rendering | Documented, not tested |
| Three.js or canvas frame capture | Conceptual |

Details and differences from documentation: `references/compatibility.md`.

## Requirements

To use the guidance: Claude Code.

To run the scripts:

- Python 3.10 or newer (tested 3.13). `shutter.py` and `ffmpeg_blur.py` need only the standard library; `accumulate.py` needs numpy and Pillow.
- FFmpeg 5.1 or newer for `ffmpeg_blur.py` (tested 9.1).
- Blender 5.x for `blender_motion_blur.py` (tested 5.3.1).
- Node.js for the Remotion example. Remotion is separately licensed; larger companies need a paid licence.

## Repository structure

```text
SKILL.md                       working manual Claude follows
references/                    fundamentals, workflows, advanced, compatibility, troubleshooting, QC, sources
scripts/shutter.py             shutter and blur arithmetic
scripts/accumulate.py          sub-frame accumulation
scripts/ffmpeg_blur.py         FFmpeg command builder
scripts/blender_motion_blur.py Blender setup and audit
scripts/validate.py            repository checks
examples/basic/                shot-list planning
examples/intermediate/         accumulation against tmix, interpolation limit
examples/advanced/             Blender comparison scene, Remotion timing
templates/                     shot list and shutter presets
tests/                         pytest suite and Blender measurements
assets/previews/               output of the code above
```

## Testing and validation

```bash
python -m pip install -r tests/requirements.txt
python scripts/validate.py
python -m pytest tests -q
```

The tests cover known answers for the shutter arithmetic, linear and premultiplied averaging, `tmix` output against numpy, colour tags and untagged HD input, frame counts from the interpolation command, presets and the shot list, and every command-line `--help`. With Blender available (on `PATH`, or a command in `BLENDER_CMD`) they also render and measure streak length and position, object and camera orbits at 1 and 3 steps, the audit's choices and that it leaves the camera untouched, the empty Vector pass and Vector Blur's units.

Local result: 50 passed, 0 failed, with Blender 5.3.1 and FFmpeg 9.1 on Windows. CI runs the validator and the suite on Ubuntu without Blender, so those measurements (and the FFmpeg ones where FFmpeg is absent) are skipped there.

Not tested: playback judgement of judder, other operating systems, GPU rendering, deformation blur audit, rolling shutter, Blender 4.x.

## Troubleshooting

- **Orbit or swinging arm streaks as straight lines:** raise that object's `motion_steps`; the audit gives the number.
- **Everything streaks in bent lines during a camera orbit:** the camera object has its own `motion_steps`; the audit sets it.
- **Vector Blur does nothing:** turn scene motion blur off; the Vector pass is empty while it is on.
- **Separate copies instead of a streak:** too few sub-frames; aim for one per pixel of blur.
- **Effective angle is not what you asked for:** the sub-frame count cannot express it; use an even number for 180.
- **A Python error in Blender but exit code 0:** add `--python-exit-code 1`.

More in `references/troubleshooting.md`.

## FAQ

**Is 180 degrees mandatory?** No. It is the familiar default. Narrower for legibility or crisp action, wider for smear.

**Will blur fix a juddering pan?** Only partly. Slow the pan, follow the subject or raise the frame rate.

**Can I add blur afterwards to a sharp render?** With Vector Blur for simple motion, or `minterpolate` for footage. Rendering the blur is more accurate.

**Does a CG renderer get darker with a smaller shutter?** No. Only physical cameras lose light.

## Known limitations

- The Blender audit reads bounding-box corners at the frames you name. It does not follow deformation or motion inside an instanced collection or node tree, and needs a perspective or orthographic camera.
- The EEVEE step model (about two straight segments per step) is inferred from measurements, not documented.
- `ffmpeg_blur.py` works in RGB and drops alpha.
- `minterpolate` fails on fast, thin, repeating or occluding detail; the measured limit comes from one simple pattern.
- The Remotion measurements apply to 4.0.551. `HtmlInCanvasMotionBlur` is experimental, so recheck after upgrades.

## Related skills

- [speed-ramping](https://github.com/cbevss/claude-speed-ramping): retiming, speed curves and slow motion.
- [cinematic-camera-movement](https://github.com/cbevss/claude-cinematic-camera-movement): which move, how fast and how it settles.
- [cinematic-depth-of-field](https://github.com/cbevss/claude-cinematic-depth-of-field): focus and bokeh.
- [blender-cycles-rendering](https://github.com/cbevss/claude-blender-cycles-rendering): sampling, denoising and output.
- [video-compositing](https://github.com/cbevss/claude-video-compositing): alpha, passes and layer assembly.

The whole collection: [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to report problems and propose changes.

If this skill saves you time, a star helps other people find it.

## License

[MIT](LICENSE)
