"""Two light set-ups: one for looking into the room, one for looking at the set from outside."""

import math

import bpy
from mathutils import Vector

import parts as p
import room


def lamp(name, kind, strength, color="#FFFFFF", at=(0, 0, 0), way=None, **more):
    data = bpy.data.lights.new(name, kind)
    data.energy, data.color = strength, p.srgb(color)[:3]
    for key, value in more.items():
        setattr(data, key, value)
    thing = bpy.data.objects.new(name, data)
    thing.location = at
    if way:
        thing.rotation_euler = Vector(way).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(thing)
    return thing


def dome(color, strength):
    world = bpy.data.worlds.new("dome")
    world.use_nodes = True
    ground = world.node_tree.nodes["Background"]
    ground.inputs["Color"].default_value, ground.inputs["Strength"].default_value = p.srgb(color), strength
    bpy.context.scene.world = world


def clear():
    for thing in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(thing)


def inside():
    """Low sun through the window, a wide soft open front, and the two bedside lamps."""
    clear()
    dome("#EDE8F6", 0.9)
    lamp("sun", "SUN", 7.5, "#FFE6C0", way=(1, 0.62, -0.27), angle=math.radians(0.6))
    # Far back, so the bed's near end is not much brighter than the far wall. Off to one side, so folds show.
    front = lamp("front", "AREA", 1900, "#F4F1FF", at=(-5.0, -10.5, 3.6), way=(0.36, 1, -0.17), shape="RECTANGLE", size=4.5)
    front.data.size_y = 4.0
    front.visible_camera = False
    for side in (-1, 1):
        lamp("bedside", "POINT", 2.6, "#FFC98A", at=(side * 1.115, room.DEPTH - 0.27, 0.90), shadow_soft_size=0.10)


def outside():
    """A high, soft sun from the same side, so the set throws one short clear shadow."""
    clear()
    dome("#EFEAF8", 0.75)
    lamp("sun", "SUN", 1.6, "#FFF1DA", way=(1, 0.55, -1.15), angle=math.radians(2.2))


def renderer(samples, size=(960, 600), gpu=False):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_adaptive_sampling = samples, True
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces = 8, 6
    scene.cycles.use_denoising = True
    scene.cycles.caustics_reflective = scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 6.0
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.view_settings.view_transform = "Raw"  # Colours are graded once, in grade.py.
    if gpu:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for device in prefs.devices:
            device.use = device.type == "OPTIX"
        scene.cycles.device = "GPU"
    else:
        scene.cycles.device = "CPU"
        scene.render.threads_mode, scene.render.threads = "FIXED", 12


def camera(at, target=None, lens=26.0, shape=4 / 3):
    """A camera with a 35 mm-equivalent lens, measured across the picture's diagonal like a phone's."""
    data = bpy.data.cameras.new("camera")
    thing = bpy.data.objects.new("camera", data)
    thing.location = at
    bpy.context.scene.collection.objects.link(thing)
    p.look_at(thing, target or (at[0], at[1] + 1, at[2]))
    half_diagonal = 43.267 / 2 / lens
    data.sensor_fit = "HORIZONTAL"
    data.angle = 2 * math.atan(half_diagonal * shape / math.hypot(shape, 1))
    data.clip_start = 0.01
    bpy.context.scene.camera = thing
    return thing
