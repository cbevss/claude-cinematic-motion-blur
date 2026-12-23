#!/usr/bin/env python3
"""Build a small motion test scene in Blender and render shutter comparisons.

    blender -b -t 4 --factory-startup --python-exit-code 1 --python spin_scene.py -- --output out

Contents: a three-blade rotor turning about its own origin, a ball whose origin
travels on an arc (parented to a rotating empty) and a block sliding sideways.
Writes scene.blend, one PNG per shutter angle, a Vector Blur render and two
orbit-only close views at motion steps 1 and 5.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
import blender_motion_blur as mb  # noqa: E402

ROTOR_DEG_PER_FRAME = 70.0
ORBIT_DEG_PER_FRAME = 150.0
SLIDE_PER_FRAME = 0.9


def material(name, colour, rough=0.35, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    shader = m.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*colour, 1.0)
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    return m


def add(obj, name, mat):
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def animate(obj, path, values):
    for frame, value in values:
        setattr(obj, path, value)
        obj.keyframe_insert(path, frame=frame)
    action = obj.animation_data.action
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = "LINEAR"


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.cycles.seed = 7
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 480, 270
    scene.render.fps = 24
    scene.world = bpy.data.worlds.new("w")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.012, 0.014, 0.02, 1)

    camera = bpy.data.cameras.new("cam")
    camera.lens = 50
    cam = bpy.data.objects.new("cam", camera)
    cam.location = (0, -11, 1.4)
    cam.rotation_euler = (math.radians(83), 0, 0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    for name, location, energy in (("key", (-4, -6, 6), 700), ("rim", (5, 2, 4), 500)):
        light = bpy.data.lights.new(name, "AREA")
        light.energy, light.size = energy, 3
        obj = bpy.data.objects.new(name, light)
        obj.location = location
        obj.rotation_euler = obj.location.to_track_quat("Z", "Y").to_euler()
        scene.collection.objects.link(obj)

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -2.2))
    add(bpy.context.object, "floor", material("floor", (0.03, 0.03, 0.035), 0.6))

    blades = []
    for i in range(3):
        a = i * math.tau / 3
        bpy.ops.mesh.primitive_cube_add(size=1, location=(math.cos(a) * 0.8, 0, math.sin(a) * 0.8))
        blade = bpy.context.object
        blade.scale, blade.rotation_euler = (1.5, 0.08, 0.26), (0, -a, 0)
        blades.append(add(blade, f"blade{i}", material(f"blade{i}", (0.8, 0.8, 0.82), 0.25, 1.0)))
    bpy.ops.object.select_all(action="DESELECT")
    for blade in blades:
        blade.select_set(True)
    bpy.context.view_layer.objects.active = blades[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    rotor = bpy.context.object
    rotor.name = "rotor"
    rotor.location = (-2.1, 0, 0.3)
    animate(rotor, "rotation_euler",
            [(f, (0, math.radians(ROTOR_DEG_PER_FRAME * f), 0)) for f in (8, 9, 10, 11, 12)])

    pivot = bpy.data.objects.new("pivot", None)
    pivot.location = (1.7, 0, 0.3)
    scene.collection.objects.link(pivot)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22, segments=48, ring_count=24)
    ball = add(bpy.context.object, "orbiter", material("red", (0.8, 0.04, 0.03), 0.2))
    bpy.ops.object.shade_smooth()
    ball.parent, ball.location = pivot, (1.45, 0, 0)
    animate(pivot, "rotation_euler",
            [(f, (0, math.radians(ORBIT_DEG_PER_FRAME * (f - 10) - 90), 0)) for f in (8, 9, 10, 11, 12)])

    bpy.ops.mesh.primitive_cube_add(size=0.55)
    block = add(bpy.context.object, "slider", material("amber", (0.9, 0.45, 0.04), 0.3))
    animate(block, "location", [(f, (SLIDE_PER_FRAME * (f - 10), -0.5, -1.45)) for f in (8, 9, 10, 11, 12)])
    scene.frame_set(10)
    return scene


def render(scene, path: Path) -> None:
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    parser = argparse.ArgumentParser(prog="spin_scene.py", description="Render motion blur comparisons.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--angles", default="0,45,90,180,270,360")
    args = parser.parse_args(mb.script_args(sys.argv))
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)

    scene = build()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "scene.blend"), copy=True)
    for angle in (float(a) for a in args.angles.split(",")):
        scene.render.use_motion_blur = angle > 0
        scene.render.motion_blur_shutter = angle / 360.0
        render(scene, out / f"angle_{int(angle):03d}.png")

    scene = build()
    mb.vector_setup(scene, 180.0)
    render(scene, out / "vector_180.png")

    for steps in (1, 5):
        scene = build()
        for name in ("rotor", "slider", "floor"):
            scene.objects[name].hide_render = True
        scene.objects["orbiter"].cycles.motion_steps = steps
        scene.render.use_motion_blur = True
        scene.render.motion_blur_shutter = 1.0
        render(scene, out / f"orbit_steps_{steps}.png")
    print("SPIN_SCENE done")


main()
