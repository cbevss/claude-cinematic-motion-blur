# Advanced: shutter angles, motion steps and Vector Blur on one Blender shot

A three-blade rotor (turning about its own origin, 70 degrees per frame), a ball orbiting an empty (150 degrees per frame) and a sliding block, rendered with Cycles at 480x270.

```bash
blender -b -t 4 --factory-startup --python-exit-code 1 --python examples/advanced/spin_scene.py -- --output out/spin
python examples/advanced/contact_sheet.py --input out/spin --output-dir out/sheets
```

Then audit the saved scene:

```bash
blender -b -t 4 out/spin/scene.blend --python-exit-code 1 --python scripts/blender_motion_blur.py -- --angle 180 --audit-frames 10 --report out/blur.json
```

Expected:

- Angle sheet: streaks lengthen with the angle. The orbiting ball is left at the default 1 motion step on purpose, so from 180 up its path is visibly two straight lines. The rotor's arcs stay round.
- Steps sheet: `motion_steps` 1 against 5, and render-time blur against Vector Blur, which collapses the orbit and ragged-edges the rotor.
- Audit at 180: orbiter 3 steps (error 0.31 px), rotor and slider 1. At 360 the orbiter needs 4. With `--engine BLENDER_EEVEE` at 360 the rotor needs 4 steps and the orbiter 8.

The `remotion-temporal/` folder covers the web renderer.

Status: Tested, Blender 5.3.1, Cycles CPU and EEVEE; contact sheet with Pillow 13.0.0.
