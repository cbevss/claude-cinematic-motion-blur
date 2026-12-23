#!/usr/bin/env python3
"""Configure Blender motion blur from a shutter angle and audit the steps a scene needs.

    blender -b -t 4 scene.blend --python-exit-code 1 --python blender_motion_blur.py -- \
        --angle 180 --audit-frames 1,12,24 --report blur.json --save configured.blend

The audit samples the camera and each object across the shutter interval, compares the
true screen path with the path the renderer builds from its motion steps, and chooses
the fewest steps that stay within --tolerance-px. It raises steps that are too low and
leaves higher ones alone. Model, measured in Blender 5.3.1:

  Cycles  motion_steps = s gives 2**s segments; between samples the origin moves in a
          straight line and rotation is spherically interpolated. The camera object has
          its own motion_steps and follows the same rule.
  EEVEE   motion_blur_steps = n behaves like about 2n straight segments.

The pure functions below import without Blender.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

PRESETS_FILE = Path(__file__).resolve().parent.parent / "templates" / "motion-blur-presets.json"
SAMPLES = 256  # segments used to trace the true path; divisible by every Cycles segment count
RENDERABLE = {"MESH", "CURVE", "CURVES", "SURFACE", "FONT", "META", "POINTCLOUD"}
MAX_INSTANCES = 12  # per instancer, farthest from its origin first
EEVEE_CHOICES = (1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64)
POSITIONS = ("START", "CENTER", "END")


def shutter_window(frame: float, angle: float, position: str) -> tuple[float, float]:
    """Open and close times, in frames, matching Blender's Position setting."""
    length = angle / 360.0
    if position == "START":
        return frame, frame + length
    if position == "CENTER":
        return frame - length / 2.0, frame + length / 2.0
    if position == "END":
        return frame - length, frame
    raise ValueError(f"position must be one of {POSITIONS}")


def key_indices(segments: int, samples: int = SAMPLES) -> list[int]:
    return [round(i * samples / segments) for i in range(segments + 1)]


def path_length(points: list[tuple[float, float]]) -> float:
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def fewest_steps(choices, error_for, tolerance_px: float):
    """First choice whose error is within tolerance, else the last. Returns (choice, error)."""
    for choice in choices:
        error = error_for(choice)
        if error <= tolerance_px:
            break
    return choice, error


def script_args(argv: list[str]) -> list[str]:
    return argv[argv.index("--") + 1:] if "--" in argv else argv


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="blender_motion_blur.py",
                                     description="Set up and audit Blender motion blur.")
    shutter = parser.add_mutually_exclusive_group()
    shutter.add_argument("--angle", type=float, help="shutter angle in degrees (default 180)")
    shutter.add_argument("--preset", help="name from templates/motion-blur-presets.json")
    parser.add_argument("--position", choices=POSITIONS, help="default CENTER, or the preset's")
    parser.add_argument("--engine", choices=("CYCLES", "BLENDER_EEVEE"), help="default: keep the file's")
    parser.add_argument("--mode", choices=("render", "vector"), default="render",
                        help="render-time blur, or the Vector pass with a compositor Vector Blur node")
    parser.add_argument("--steps", default="auto",
                        help="'auto' raises steps where the audit needs it; a number sets every object and the camera")
    parser.add_argument("--tolerance-px", type=float, default=0.5)
    parser.add_argument("--audit-frames", help="comma-separated frames (default: the current frame)")
    parser.add_argument("--disable", action="append", default=[], metavar="OBJECT",
                        help="turn off Cycles motion blur for this object (repeatable)")
    parser.add_argument("--report", type=Path, help="write the audit as JSON")
    parser.add_argument("--save", type=Path, help="save the configured .blend")
    parser.add_argument("--render", type=Path, help="render one still to this path")
    parser.add_argument("--frame", type=int, help="frame to render (default: current)")
    return parser


def resolve_shutter(args) -> tuple[float, str]:
    angle, position = args.angle, args.position
    if args.preset:
        presets = json.loads(PRESETS_FILE.read_text(encoding="utf-8"))
        if args.preset not in presets:
            raise SystemExit(f"unknown preset {args.preset!r}; choose from {', '.join(presets)}")
        angle = presets[args.preset]["angle"]
        position = position or presets[args.preset]["position"]
    angle = 180.0 if angle is None else angle
    if angle < 0:
        raise SystemExit("--angle must be zero or more")
    return angle, position or "CENTER"


def _corners(depsgraph, objects) -> dict:
    """(offset matrix, corner) pairs per object: its own bounding box, then those it instances.

    Cycles interpolates each instance about the instance's own origin, so the offset from the
    instancer matters. The chord error grows with that offset: only the farthest are kept.
    """
    from mathutils import Matrix, Vector

    pairs = {o.name: [(Matrix(), Vector(c)) for c in o.evaluated_get(depsgraph).bound_box]
             if o.type in RENDERABLE else [] for o in objects}
    instances: dict = {}
    for instance in depsgraph.object_instances:
        if instance.is_instance and instance.parent and instance.object.type in RENDERABLE:
            offset = instance.parent.matrix_world.inverted_safe() @ instance.matrix_world
            instances.setdefault(instance.parent.original.name, []).append(
                (offset, [Vector(c) for c in instance.object.bound_box]))
    for name, found in instances.items():
        if name in pairs:
            found.sort(key=lambda item: -item[0].translation.length)
            pairs[name] += [(offset, c) for offset, box in found[:MAX_INSTANCES] for c in box]
    return pairs


def _scenery(scene, depsgraph, camera_world, projection):
    """World points seen through a grid of pixels: (object name or None, point) pairs.

    Rays that hit nothing give a point at the far clip distance if the world has a texture that
    would streak, and are ignored otherwise.
    """
    world = scene.world
    textured = bool(world and world.node_tree and not scene.render.film_transparent
                    and any(n.type.startswith("TEX_") for n in world.node_tree.nodes))
    from_clip = projection.inverted()
    points = []
    for row in range(5):
        for column in range(9):
            ndc = (-0.95 + 1.9 * column / 8, -0.95 + 1.9 * row / 4)
            near, far = (from_clip @ _vector4(*ndc, z, 1.0) for z in (-1.0, 1.0))
            near, far = (camera_world @ (p.xyz / p.w) for p in (near, far))
            hit, location, _, _, obj, _ = scene.ray_cast(depsgraph, near, (far - near).normalized())
            if hit:
                points.append((obj.name, location.copy()))
            elif textured:
                points.append((None, far))
    return points


def _vector4(*values):
    from mathutils import Vector
    return Vector(values)


def audit(scene, frames, angle, position, engine, tolerance_px) -> dict:
    """Screen travel and required steps for the camera and every renderable object. Needs Blender.

    Object steps are judged with the exact camera; camera steps are judged on static scenery
    visible in the frame. Nothing in the scene is modified.
    """
    import bpy

    camera = scene.camera
    if camera is None:
        raise SystemExit("the scene has no camera")
    if camera.data.type not in ("PERSP", "ORTHO"):
        raise SystemExit("the audit handles perspective and orthographic cameras only")
    render = scene.render
    width = render.resolution_x * render.resolution_percentage / 100.0
    height = render.resolution_y * render.resolution_percentage / 100.0
    aspect = {"scale_x": render.pixel_aspect_x, "scale_y": render.pixel_aspect_y}
    objects = [o for o in scene.objects if not o.hide_render and
               (o.type in RENDERABLE or o.instance_type != "NONE")]

    def new_entry():
        return {"travel_px": 0.0, "steps": 1, "error_px": 0.0}

    def update(entry, travel, choice, error):
        entry["travel_px"] = max(entry["travel_px"], travel)
        if choice > entry["steps"] or (choice == entry["steps"] and error > entry["error_px"]):
            entry["steps"], entry["error_px"] = choice, error

    def moving(track):
        return any(m != track[0] for m in track)

    results = {o.name: new_entry() | {"moves": False} for o in objects}
    camera_entry = new_entry() | {"moves": False}
    choices = range(1, 8) if engine == "CYCLES" else EEVEE_CHOICES
    current = (scene.frame_current, scene.frame_subframe)

    def set_time(time):
        whole = math.floor(time)
        scene.frame_set(whole, subframe=time - whole)
        return bpy.context.evaluated_depsgraph_get()

    for frame in frames:
        opened, closed = shutter_window(frame, angle, position)
        tracks = {o.name: [] for o in objects}
        cameras, lenses = [], []
        depsgraph = set_time(frame)
        scenery = _scenery(scene, depsgraph, camera.matrix_world.copy(),
                           camera.calc_matrix_camera(depsgraph, x=int(width), y=int(height), **aspect))
        corners = _corners(depsgraph, objects)
        for i in range(SAMPLES + 1):
            depsgraph = set_time(opened + (closed - opened) * i / SAMPLES)
            for o in objects:
                tracks[o.name].append(o.matrix_world.copy())
            cameras.append(camera.matrix_world.copy())
            lenses.append(camera.calc_matrix_camera(depsgraph, x=int(width), y=int(height), **aspect))
        views = [m.inverted() for m in cameras]

        def project(i, point, view=None):
            """Pixel position at sample i, or None behind the camera."""
            seen = (view or views[i]) @ point
            if seen.z >= 0:
                return None
            clip = lenses[i] @ seen.to_4d()
            return (clip.x / clip.w * 0.5 + 0.5) * width, (clip.y / clip.w * 0.5 + 0.5) * height

        def judge(paths, predict):
            """Fewest steps for true screen `paths`; predict(path index, a, b, i) gives a position."""
            def error_for(choice):
                keys = key_indices(2 ** choice if engine == "CYCLES" else 2 * choice)
                worst = 0.0
                for n, path in paths.items():
                    for a, b in zip(keys, keys[1:]):
                        for i in range(a + 1, b):
                            guess = predict(n, a, b, i)
                            worst = max(worst, math.dist(path[i], guess) if guess else math.inf)
                return worst
            choice, error = fewest_steps(choices, error_for, tolerance_px)
            return max(path_length(p) for p in paths.values()), choice, error

        def screen_paths(points_at):
            """Paths that stay in front of the camera for the whole exposure."""
            paths = {}
            for n, at in enumerate(points_at):
                path = [project(i, at(i)) for i in range(SAMPLES + 1)]
                if None not in path:
                    paths[n] = path
            return paths

        def screen_lerp(paths):  # EEVEE: straight on screen between scene evaluations
            def predict(n, a, b, i):
                t, (ax, ay), (bx, by) = (i - a) / (b - a), paths[n][a], paths[n][b]
                return ax + (bx - ax) * t, ay + (by - ay) * t
            return predict

        for name, track in tracks.items():
            points = corners[name]
            if not points or not moving(track):
                continue
            results[name]["moves"] = True
            paths = screen_paths([lambda i, m=m, c=c, track=track: track[i] @ (m @ c) for m, c in points])
            if not paths:
                continue

            def cycles_object(n, a, b, i, track=track, points=points):
                offset, corner = points[n]
                between = (track[a] @ offset).lerp(track[b] @ offset, (i - a) / (b - a))
                return project(i, between @ corner)

            update(results[name], *judge(paths, cycles_object if engine == "CYCLES" else screen_lerp(paths)))

        if moving(cameras) or moving(lenses):
            camera_entry["moves"] = True
            still = [p for name, p in scenery if not (name in results and results[name]["moves"])]
            fixed = still or [p for _, p in scenery]
            paths = screen_paths([lambda i, p=p: p for p in fixed])
            if paths:
                inverse_cache = {}

                def cycles_camera(n, a, b, i):
                    if (a, b, i) not in inverse_cache:
                        inverse_cache[a, b, i] = cameras[a].lerp(cameras[b], (i - a) / (b - a)).inverted()
                    return project(i, fixed[n], inverse_cache[a, b, i])

                update(camera_entry, *judge(paths, cycles_camera if engine == "CYCLES" else screen_lerp(paths)))
    scene.frame_set(current[0], subframe=current[1])
    for entry in (*results.values(), camera_entry):
        entry["within_tolerance"] = entry["error_px"] <= tolerance_px
        entry["travel_px"] = round(entry["travel_px"], 2)
        entry["error_px"] = round(entry["error_px"], 3) if math.isfinite(entry["error_px"]) else None
    return {"camera": camera_entry, "objects": results}


def vector_setup(scene, angle: float) -> None:
    """Sharp render plus compositor Vector Blur (Blender 5.x node groups)."""
    import bpy

    if not hasattr(scene, "compositing_node_group"):
        raise SystemExit("--mode vector needs Blender 5.0 or newer")
    if scene.compositing_node_group is not None:
        raise SystemExit("the scene already has a compositor tree; add the Vector Blur node by hand")
    scene.render.use_motion_blur = False  # the Vector pass is empty while this is on
    layer = scene.view_layers[0]
    layer.use_pass_vector = True
    layer.use_pass_z = True
    tree = bpy.data.node_groups.new("Vector Motion Blur", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    source = tree.nodes.new("CompositorNodeRLayers")
    source.scene, source.layer = scene, layer.name
    blur = tree.nodes.new("CompositorNodeVecBlur")
    output = tree.nodes.new("NodeGroupOutput")
    tree.links.new(source.outputs["Image"], blur.inputs["Image"])
    tree.links.new(source.outputs["Vector"], blur.inputs["Speed"])
    tree.links.new(source.outputs["Depth"], blur.inputs["Z"])
    blur.inputs["Shutter"].default_value = angle / 360.0  # in frames, whatever the manual says
    blur.inputs["Samples"].default_value = 64
    tree.links.new(blur.outputs["Image"], output.inputs[0])
    scene.compositing_node_group = tree


def configure(args) -> dict:
    import bpy

    scene = bpy.context.scene
    if args.engine:
        scene.render.engine = args.engine
    engine = scene.render.engine
    if engine not in ("CYCLES", "BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        raise SystemExit(f"motion blur is set up for Cycles and EEVEE, not {engine}")
    engine = "CYCLES" if engine == "CYCLES" else "BLENDER_EEVEE"
    angle, position = resolve_shutter(args)
    scene.render.use_motion_blur = angle > 0
    scene.render.motion_blur_position = position
    scene.render.motion_blur_shutter = angle / 360.0

    if args.disable and engine != "CYCLES":
        raise SystemExit("--disable is a Cycles object setting")
    fixed = None if args.steps == "auto" else int(args.steps)
    missing = [name for name in args.disable if name not in scene.objects]
    if missing:
        raise SystemExit(f"--disable: no such object: {', '.join(missing)}")
    frames = ([int(f) for f in args.audit_frames.split(",")] if args.audit_frames
              else [scene.frame_current])
    found = audit(scene, frames, angle, position, engine, args.tolerance_px) if angle > 0 else {
        "camera": {}, "objects": {}}
    audited = [e for e in (found["camera"], *found["objects"].values()) if e]

    longest = max((e["travel_px"] for e in audited), default=0.0)
    report = {"blender": bpy.app.version_string, "engine": engine, "mode": args.mode,
              "shutter_angle": angle, "shutter_frames": angle / 360.0, "position": position,
              "audit_frames": frames, "longest_travel_px": longest, **found}
    if engine == "CYCLES":
        for obj, entry in ((scene.camera, found["camera"]),
                           *((scene.objects[n], e) for n, e in found["objects"].items())):
            if entry:
                entry["previous_steps"] = obj.cycles.motion_steps
                obj.cycles.motion_steps = fixed or max(entry["steps"], obj.cycles.motion_steps)
                entry["applied_steps"] = obj.cycles.motion_steps
        for name in args.disable:
            scene.objects[name].cycles.use_motion_blur = False
    else:
        needed = max((e["steps"] for e in audited), default=1)
        scene.eevee.motion_blur_steps = fixed or max(needed, scene.eevee.motion_blur_steps)
        scene.eevee.motion_blur_max = min(2048, max(32, math.ceil(longest)))
        report["eevee_steps"] = scene.eevee.motion_blur_steps
        report["eevee_max_blur_px"] = scene.eevee.motion_blur_max
    if args.mode == "vector":
        vector_setup(scene, angle)
    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(script_args(sys.argv if argv is None else argv))
    try:
        import bpy
    except ImportError:
        print("blender_motion_blur: run inside Blender (blender -b --python this_file -- ...)", file=sys.stderr)
        return 3
    report = configure(args)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("MOTION_BLUR " + json.dumps(report))
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=str(args.save.resolve()), copy=True)
    if args.render:
        if args.frame is not None:
            bpy.context.scene.frame_set(args.frame)
        bpy.context.scene.render.filepath = str(args.render.resolve())
        bpy.ops.render.render(write_still=True)
    return 0


if __name__ == "__main__":
    if "--help" in script_args(sys.argv) or "-h" in script_args(sys.argv):
        build_parser().print_help()
        sys.exit(0)
    code = main()
    if code:
        sys.exit(code)
