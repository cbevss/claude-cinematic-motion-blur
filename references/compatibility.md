# Compatibility

Statuses: Tested (run here), Documented, not tested, Conceptual.

| Item | Version | Status |
|---|---|---|
| Configurator, Cycles audit and render | Blender 5.3.1, Windows, CPU | Tested |
| Configurator, EEVEE audit and render | Blender 5.3.1, Windows | Tested |
| Vector Blur setup | Blender 5.3.1 | Tested |
| `--mode vector` on Blender 4.x | 4.2 to 4.5 | Not supported: it requires `scene.compositing_node_group` (5.0 and later) and stops with a message |
| Render-time settings on Blender 4.2 LTS | 4.2 | Documented, not tested (EEVEE's engine identifier there is `BLENDER_EEVEE_NEXT`, which the script accepts) |
| `accumulate.py` | Python 3.13, numpy 2.5.5, Pillow 13.0.0 | Tested |
| `ffmpeg_blur.py accumulate`, matching numpy within 1 code value on the test sequence | FFmpeg 9.1 | Tested |
| `ffmpeg_blur.py interpolate` | FFmpeg 9.1 | Tested |
| FFmpeg 5.1 to 8 | | Documented, not tested |
| Remotion example, all three methods | remotion and @remotion/motion-blur 4.0.551, installed Chrome 159, headless | Tested |
| `HtmlInCanvasMotionBlur` on earlier versions | from 4.0.529 | Documented, not tested |
| Scripts on macOS and Linux | | Documented, not tested |
| Three.js or canvas sub-frame capture | | Conceptual: any capture that writes numbered PNGs at exact times works with `accumulate.py`; no capture code is bundled |
| GPU rendering | | Documented, not tested |

## Behaviour that differs from documentation or expectation (Blender 5.3.1)

| Documented | Observed |
|---|---|
| Object `Steps` "controls accuracy of deformation motion blur", with 2^(steps - 1) time steps | Also sets the path of a moving object or camera: `s` gives 2^s segments. The Cycles source allocates 2^s + 1 transforms |
| Vector Blur `Shutter` is in seconds | Same result at 24 and 48 fps: it behaves as frames |
| Camera motion blur does not work for orthographic cameras | A translating orthographic camera blurred |
| Vector pass disabled when motion blur is on | Socket remains but the pass renders as zero |

`Scene.compositing_node_group` raises a deprecation warning saying it is expected to be removed in Blender 6.0; the vector mode will need updating then. The example scene also triggers the `use_nodes` deprecation warnings for materials and worlds; they are harmless in 5.3.1.

## Licences

Remotion is not MIT. Its licence allows free use by individuals, for-profit organisations with up to 3 employees, non-profits and evaluation; other organisations need a company licence. The licence file announces changes for Remotion 5.0. Read it before commercial use: https://github.com/remotion-dev/remotion/blob/main/LICENSE.md

FFmpeg builds with `libx264` are GPL; check the build you redistribute. Blender is GPL; renders made with it are yours.
