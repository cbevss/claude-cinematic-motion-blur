# Sources

| Source | URL | Version or date of the source | Used for | Checked |
|---|---|---|---|---|
| Blender manual source, Cycles motion blur | https://projects.blender.org/blender/blender-manual/raw/branch/main/manual/render/cycles/render_settings/motion_blur.rst | main branch | Position, shutter, rolling shutter, limitations | 2026-12-22 |
| Blender manual source, Cycles object settings | https://projects.blender.org/blender/blender-manual/raw/branch/main/manual/render/cycles/object_settings/object_data.rst | main branch | Object motion blur, steps, deformation | 2026-12-22 |
| Blender manual source, EEVEE motion blur | https://projects.blender.org/blender/blender-manual/raw/branch/main/manual/render/eevee/render_settings/motion_blur.rst | main branch | Steps, Max Blur, Bleeding Bias | 2026-12-22 |
| Blender manual source, Vector Blur node | https://projects.blender.org/blender/blender-manual/raw/branch/main/manual/compositing/types/filter/blur/vector_blur.rst | main branch | Inputs, limitations | 2026-12-22 |
| Blender manual source, render passes | https://projects.blender.org/blender/blender-manual/raw/branch/main/manual/render/layers/passes.rst | main branch | Vector pass and motion blur | 2026-12-22 |
| FFmpeg filter documentation source | https://raw.githubusercontent.com/FFmpeg/FFmpeg/n9.1/doc/filters.texi | n9.1 | tmix, minterpolate options | 2026-12-22 |
| FFmpeg tmix implementation | https://raw.githubusercontent.com/FFmpeg/FFmpeg/n9.1/libavfilter/vf_mix.c | n9.1 | Start-up frame repetition and alignment | 2026-12-22 |
| Remotion CameraMotionBlur documentation | https://www.remotion.dev/docs/motion-blur/camera-motion-blur | 4.x | Props, defaults, colour warning | 2026-12-22 |
| Remotion CameraMotionBlur source | https://raw.githubusercontent.com/remotion-dev/remotion/main/packages/motion-blur/src/CameraMotionBlur.tsx | main; matches package 4.0.551 | Sample times | 2026-12-22 |
| Remotion HtmlInCanvasMotionBlur documentation | https://www.remotion.dev/docs/motion-blur/html-in-canvas-motion-blur | updated 2026-12-21 | Recommended component, props, version, frame reuse | 2026-12-22 |
| Remotion HtmlInCanvasMotionBlur source | https://raw.githubusercontent.com/remotion-dev/remotion/main/packages/motion-blur/src/HtmlInCanvasMotionBlur.tsx | main | Sample times and averaging | 2026-12-22 |
| Cycles source, object motion steps | https://projects.blender.org/blender/blender/raw/branch/main/intern/cycles/blender/util.h | main | Number of motion samples, instancer steps | 2026-12-22 |
| Cycles source, camera sync | https://projects.blender.org/blender/blender/raw/branch/main/intern/cycles/blender/camera.cpp | main | Camera uses its own motion steps | 2026-12-22 |
| Remotion Trail source | https://raw.githubusercontent.com/remotion-dev/remotion/main/packages/motion-blur/src/Trail.tsx | main | Trail is an echo effect | 2026-12-22 |
| Remotion licence | https://raw.githubusercontent.com/remotion-dev/remotion/main/LICENSE.md | main | Eligibility | 2026-12-22 |
| RED, shutter angle tutorial | https://www.reddigitalcinema.com/red-101/shutter-angle-tutorial | undated | Definition, look of narrow and wide angles | 2026-12-22 |
| RED, camera panning speed | https://www.reddigitalcinema.com/red-101/camera-panning-speed | undated | Seven-second guideline | 2026-12-22 |
| RED, flicker-free video | https://www.reddigitalcinema.com/red-101/flicker-free-video-tutorial | undated | Light pulses and exposure | 2026-12-22 |
| Neil Oseman, shutter maths | https://neiloseman.com/shutter-maths-flicker-free-screens-and-exposure-compensation/ | undated | 172.8 degrees, exposure compensation | 2026-12-22 |
| Wikipedia, rotary disc shutter | https://en.wikipedia.org/wiki/Rotary_disc_shutter | live page | Exposure formula | 2026-12-22 |

Measured claims (motion steps, Vector Blur units, Remotion offset, minterpolate limit) come from running the code in `tests/` and `examples/`, not from these pages.

Craft guidance not taken from a source above (angle choices for products and type, ghosting spacing, legibility limit) is the author's working recommendation.
