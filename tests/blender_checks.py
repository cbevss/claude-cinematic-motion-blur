"""Measurements run inside Blender by tests/test_blender.py. Argument after --: a work folder."""
import json
import math
import os
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import blender_motion_blur as mb  # noqa: E402

here = sys.argv[sys.argv.index("--") + 1]


def fresh(width=640, height=200):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    camera = bpy.data.cameras.new("c")
    camera.type, camera.ortho_scale = "ORTHO", width / 100
    obj = bpy.data.objects.new("c", camera)
    obj.location = (0, 0, 10)
    scene.collection.objects.link(obj)
    scene.camera = obj
    scene.view_settings.view_transform = "Raw"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.cycles.samples = 128
    scene.cycles.use_denoising = False
    scene.cycles.seed = 1
    return scene


def square(size=0.5):
    mesh = bpy.data.meshes.new("q")
    h = size / 2
    mesh.from_pydata([(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [], [(0, 1, 2, 3)])
    obj = bpy.data.objects.new("q", mesh)
    bpy.context.scene.collection.objects.link(obj)
    material = bpy.data.materials.new("e")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    emission = nodes.new("ShaderNodeEmission")
    output = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(emission.outputs[0], output.inputs[0])
    mesh.materials.append(material)
    return obj


def linear_keys(obj):
    for layer in obj.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = "LINEAR"


def mover():
    obj = square()
    for frame in (0, 2):
        obj.location = (frame - 1, 0, 0)
        obj.keyframe_insert("location", frame=frame)
    linear_keys(obj)
    bpy.context.scene.frame_set(1)
    return obj


def render(scene, name):
    scene.render.filepath = os.path.join(here, name)
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(scene.render.filepath)
    width, height = image.size
    return np.array(image.pixels[:], dtype=np.float32).reshape(height, width, 4)[:, :, 0]


def extent_and_centroid(pixels):
    row = pixels[pixels.shape[0] // 2]
    lit = np.nonzero(row > 0.02)[0]
    centre = (row * np.arange(row.size)).sum() / row.sum()
    return {"extent": int(lit[-1] - lit[0] + 1), "centroid": float(centre - (row.size - 1) / 2)}


def orbit_scene(steps):
    scene = fresh(640, 640)
    obj = square(0.3)
    pivot = bpy.data.objects.new("pivot", None)
    scene.collection.objects.link(pivot)
    obj.parent, obj.location = pivot, (2, 0, 0)
    for frame in (0, 2):
        pivot.rotation_euler = (0, 0, math.pi * (frame - 1) + math.pi / 2)
        pivot.keyframe_insert("rotation_euler", frame=frame)
    linear_keys(pivot)
    scene.frame_set(1)
    obj.cycles.motion_steps = steps
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 1.0
    return scene, obj


def vector_tree(scene, to_output):
    tree = bpy.data.node_groups.new("t", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers = tree.nodes.new("CompositorNodeRLayers")
    layers.scene = scene
    output = tree.nodes.new("NodeGroupOutput")
    tree.links.new(layers.outputs[to_output], output.inputs[0])
    scene.compositing_node_group = tree


results = {}
for position in ("START", "CENTER", "END"):
    scene = fresh()
    mover()
    scene.render.use_motion_blur = True
    scene.render.motion_blur_position = position
    scene.render.motion_blur_shutter = 0.5
    results[position.lower()] = extent_and_centroid(render(scene, f"{position}.png"))

for steps in (1, 3):
    scene, _ = orbit_scene(steps)
    pixels = render(scene, f"orbit{steps}.png")
    y, x = np.nonzero(pixels > 0.02)
    radius = np.hypot(x - 319.5, y - 319.5)
    results[f"orbit_{steps}"] = float((radius * pixels[y, x]).sum() / pixels[y, x].sum())

scene, obj = orbit_scene(1)
results["audit_orbit_steps"] = mb.audit(scene, [1], 360.0, "CENTER", "CYCLES", 5.0)["objects"][obj.name]["steps"]

# The same mesh reached through a collection instance on the rotating pivot.
collection = bpy.data.collections.new("asset")
scene.collection.objects.unlink(obj)
collection.objects.link(obj)
pivot, obj.parent, obj.location = obj.parent, None, (2, 0, 0)
pivot.instance_type, pivot.instance_collection = "COLLECTION", collection
bpy.context.view_layer.update()
results["instance_steps"] = mb.audit(scene, [1], 360.0, "CENTER", "CYCLES", 5.0)["objects"]["pivot"]["steps"]
pivot.cycles.motion_steps = 3  # set on the instancer, not on the mesh, which stays at 1
pixels = render(scene, "orbit_instance.png")
y, x = np.nonzero(pixels > 0.02)
results["orbit_instance"] = float((np.hypot(x - 319.5, y - 319.5) * pixels[y, x]).sum() / pixels[y, x].sum())


def camera_orbit_scene(steps):
    """Static square, 200 px off axis, seen by a perspective camera parented to a turning pivot."""
    scene = fresh(640, 640)
    camera = scene.camera
    camera.data.type, camera.data.lens = "PERSP", 36 * 10 / 6.4
    square(0.3).location = (0, 0, 0)
    pivot = bpy.data.objects.new("pivot", None)
    scene.collection.objects.link(pivot)
    camera.parent, camera.location = pivot, (2, 0, 10)
    for frame in (0, 2):
        pivot.rotation_euler = (0, 0, math.pi * (frame - 1))
        pivot.keyframe_insert("rotation_euler", frame=frame)
    linear_keys(pivot)
    scene.frame_set(1)
    camera.cycles.motion_steps = steps
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 1.0
    return scene, camera


for steps in (1, 3):
    scene, camera = camera_orbit_scene(steps)
    pixels = render(scene, f"camera_orbit{steps}.png")
    y, x = np.nonzero(pixels > 0.02)
    radius = np.hypot(x - 319.5, y - 319.5)
    results[f"camera_orbit_{steps}"] = float((radius * pixels[y, x]).sum() / pixels[y, x].sum())

scene, camera = camera_orbit_scene(1)
square(6.0).location = (0, 0, -0.01)  # backdrop, so that the frame has scenery to sample
bpy.context.view_layer.update()
basis = camera.matrix_basis.copy()
found = mb.audit(scene, [1], 360.0, "CENTER", "CYCLES", 5.0)
results["audit_camera"] = [found["camera"]["steps"], max(e["steps"] for e in found["objects"].values())]
results["audit_keeps_camera"] = camera.matrix_basis == basis
camera.cycles.motion_steps = 5
mb.configure(mb.build_parser().parse_args(["--angle", "180"]))
results["audit_keeps_higher_steps"] = camera.cycles.motion_steps == 5

for blurred, key in ((True, "with_blur"), (False, "without_blur")):
    scene = fresh()
    mover()
    scene.cycles.samples = 8
    scene.render.use_motion_blur = blurred
    scene.view_layers[0].use_pass_vector = True
    vector_tree(scene, "Vector")
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.filepath = os.path.join(here, f"vector_{key}.exr")
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(scene.render.filepath)
    values = np.array(image.pixels[:], dtype=np.float32).reshape(-1, 4)[:, :3]
    results[f"vector_pass_max_{key}"] = float(np.abs(values).max())

for fps in (24, 48):
    scene = fresh()
    mover()
    scene.cycles.samples = 16
    scene.render.fps = fps
    mb.vector_setup(scene, 180.0)
    results[f"vector_blur_extent_fps{fps}"] = extent_and_centroid(render(scene, f"vb{fps}.png"))["extent"]

print("CHECKS " + json.dumps(results), flush=True)
