"""Small modelling helpers for Blender. Metres, x right, y into the room, z up."""

import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def srgb(hex_code):
    """A web colour as linear values, which is what Blender mixes light in."""
    parts = [int(hex_code.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts) + (1.0,)


def material(name, color, rough=0.9, grain=0.0, grain_size=60.0, metal=0.0, glow=0.0, vary=0.0, sheen=0.0):
    """Painted plaster, cloth, wood or metal, depending on the numbers."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    surface = nodes["Principled BSDF"]
    surface.inputs["Base Color"].default_value = srgb(color)
    surface.inputs["Roughness"].default_value = rough
    surface.inputs["Metallic"].default_value = metal
    surface.inputs["Sheen Weight"].default_value = sheen
    if glow:
        surface.inputs["Emission Color"].default_value = srgb(color)
        surface.inputs["Emission Strength"].default_value = glow
    if grain or vary:
        place = nodes.new("ShaderNodeTexCoord")
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = grain_size
        noise.inputs["Detail"].default_value = 6
        links.new(place.outputs["Object"], noise.inputs["Vector"])
        if grain:
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = grain
            bump.inputs["Distance"].default_value = 0.01
            links.new(noise.outputs["Fac"], bump.inputs["Height"])
            links.new(bump.outputs["Normal"], surface.inputs["Normal"])
        if vary:
            wide = nodes.new("ShaderNodeTexNoise")
            wide.inputs["Scale"].default_value = 2.2
            wide.inputs["Detail"].default_value = 5
            links.new(place.outputs["Object"], wide.inputs["Vector"])
            shade = nodes.new("ShaderNodeHueSaturation")
            shade.inputs["Color"].default_value = srgb(color)
            span = nodes.new("ShaderNodeMapRange")
            span.inputs["From Min"].default_value, span.inputs["From Max"].default_value = 0.3, 0.7
            span.inputs["To Min"].default_value, span.inputs["To Max"].default_value = 1 - vary, 1 + vary
            links.new(wide.outputs["Fac"], span.inputs["Value"])
            links.new(span.outputs["Result"], shade.inputs["Value"])
            links.new(shade.outputs["Color"], surface.inputs["Base Color"])
    return mat


def wood(name, light, dark, scale=3.0, along="x", rough=0.55):
    """Straight grain: a stretched noise between two colours."""
    mat = material(name, light, rough)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    place, move, noise, mix = (nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeMapping",
                                                      "ShaderNodeTexNoise", "ShaderNodeValToRGB"))
    stretch = {"x": (0.6, 9, 9), "y": (9, 0.6, 9), "z": (9, 9, 0.6)}[along]
    move.inputs["Scale"].default_value = [s * scale for s in stretch]
    noise.inputs["Detail"].default_value, noise.inputs["Distortion"].default_value = 7, 0.6
    mix.color_ramp.elements[0].color, mix.color_ramp.elements[1].color = srgb(dark), srgb(light)
    mix.color_ramp.elements[0].position, mix.color_ramp.elements[1].position = 0.34, 0.62
    links.new(place.outputs["Object"], move.inputs["Vector"])
    links.new(move.outputs["Vector"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], mix.inputs["Fac"])
    links.new(mix.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    return mat


def add(name, bm, mat, smooth=False, at=(0, 0, 0), turn=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    if mat:
        mesh.materials.append(mat)
    if smooth:
        mesh.shade_smooth()
    thing.location, thing.rotation_euler = at, turn
    return thing


def box(name, size, at, mat, soft=0.0, steps=3, turn=(0, 0, 0)):
    """A box centred at `at`. `soft` rounds every edge."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if soft:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(soft, min(size) / 2.02), segments=steps, profile=0.5,
                        affect="EDGES")
    return add(name, bm, mat, smooth=bool(soft), at=at, turn=turn)


def turned(name, outline, at, mat, sides=48, turn=(0, 0, 0)):
    """Turn a list of (radius, height) points around the upright axis, like a lathe."""
    bm = bmesh.new()
    rings = []
    for radius, height in outline:
        if radius < 1e-5:
            rings.append([bm.verts.new((0, 0, height))])
        else:
            rings.append([bm.verts.new((radius * math.cos(a), radius * math.sin(a), height))
                          for a in (2 * math.pi * i / sides for i in range(sides))])
    for low, high in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            corners = [low[i % len(low)], low[j % len(low)], high[j % len(high)], high[i % len(high)]]
            corners = [c for n, c in enumerate(corners) if c not in corners[:n]]
            if len(corners) > 2:
                bm.faces.new(corners)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return add(name, bm, mat, smooth=True, at=at, turn=turn)


def rounder(outline, times=2):
    """Cut the corners of an outline, so it turns into a smooth curve."""
    for _ in range(times):
        cut = [outline[0]]
        for (r0, h0), (r1, h1) in zip(outline, outline[1:]):
            cut += [(r0 * 0.75 + r1 * 0.25, h0 * 0.75 + h1 * 0.25), (r0 * 0.25 + r1 * 0.75, h0 * 0.25 + h1 * 0.75)]
        outline = [*cut, outline[-1]]
    return outline


def tube(name, points, radius, mat, sides=12):
    """A round bar through a list of points."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", radius, max(1, sides // 4 - 1)
    curve.use_fill_caps = True
    line = curve.splines.new("POLY")
    line.points.add(len(points) - 1)
    for spot, point in zip(line.points, points):
        spot.co = (*point, 1)
    thing = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(thing)
    curve.materials.append(mat)
    return to_mesh(thing)


def to_mesh(thing):
    """Freeze modifiers and curves into a plain mesh."""
    seen = thing.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = bpy.data.meshes.new_from_object(seen)
    solid = bpy.data.objects.new(thing.name, mesh)
    solid.matrix_world = thing.matrix_world.copy()
    bpy.context.scene.collection.objects.link(solid)
    name = thing.name
    bpy.data.objects.remove(thing)
    solid.name = name
    return solid


def copy(thing, name, at=None, turn=None, mirror=False):
    new = thing.copy()
    new.data = thing.data.copy()
    new.name = name
    bpy.context.scene.collection.objects.link(new)
    if at is not None:
        new.location = at
    if turn is not None:
        new.rotation_euler = turn
    if mirror:
        new.data.transform(Matrix.Scale(-1, 4, (1, 0, 0)))
        new.data.flip_normals()
    return new


def join(name, things):
    """One object out of many, keeping materials."""
    things = [t for t in things if t]
    bpy.ops.object.select_all(action="DESELECT")
    for thing in things:
        thing.select_set(True)
    bpy.context.view_layer.objects.active = things[0]
    bpy.ops.object.join()
    whole = bpy.context.view_layer.objects.active
    whole.name = whole.data.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return whole


def settle(thing):
    """Write the object's place and turn into its points, so its own origin is the phone's eye line."""
    bpy.ops.object.select_all(action="DESELECT")
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


# --- cloth ----------------------------------------------------------------------------------------

def sheet(name, across, along, columns, rows, at):
    bm = bmesh.new()
    grid = [[bm.verts.new(((c / columns - 0.5) * across, (r / rows - 0.5) * along, 0)) for c in range(columns + 1)]
            for r in range(rows + 1)]
    for r in range(rows):
        for c in range(columns):
            bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
    return add(name, bm, None, smooth=True, at=at)


def bag(name, across, along, columns, rows):
    """A flat closed bag: two sheets sewn at the edge. Blown up, it becomes a pillow."""
    bm = bmesh.new()
    def spot(c, r, z):
        edge = c in (0, columns) or r in (0, rows)
        x, y = (c / columns - 0.5) * across, (r / rows - 0.5) * along
        pinch = 1 - 0.05 * (abs(2 * c / columns - 1) * abs(2 * r / rows - 1)) ** 4
        return bm.verts.new((x * pinch, y * pinch, 0 if edge else z))
    top = [[spot(c, r, 0.012) for c in range(columns + 1)] for r in range(rows + 1)]
    low = [[top[r][c] if c in (0, columns) or r in (0, rows) else spot(c, r, -0.012) for c in range(columns + 1)]
           for r in range(rows + 1)]
    for r in range(rows):
        for c in range(columns):
            bm.faces.new((top[r][c], top[r][c + 1], top[r + 1][c + 1], top[r + 1][c]))
            bm.faces.new((low[r][c], low[r + 1][c], low[r + 1][c + 1], low[r][c + 1]))
    return add(name, bm, None, smooth=True)


def solid(thing, gap=0.004, friction=12.0):
    mod = thing.modifiers.new("Collision", "COLLISION")
    thing.collision.thickness_outer = gap
    thing.collision.cloth_friction = friction
    return mod


def drop(cloths, frames, mass=0.35, stiff=12.0, bend=0.6, pressure=0.0, self_touch=True, gravity=1.0, steps=8):
    """Let cloth fall for a number of frames, then freeze it."""
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, frames
    for thing in cloths:
        mod = thing.modifiers.new("Cloth", "CLOTH")
        rule = mod.settings
        rule.quality, rule.mass = steps, mass
        rule.tension_stiffness = rule.compression_stiffness = stiff
        rule.shear_stiffness, rule.bending_stiffness = stiff * 0.6, bend
        rule.air_damping, rule.effector_weights.gravity = 1.5, gravity
        rule.tension_damping = rule.compression_damping = 8
        if pressure:
            rule.use_pressure, rule.uniform_pressure_force = True, pressure
        mod.collision_settings.distance_min = 0.006
        mod.collision_settings.collision_quality = 3
        mod.collision_settings.use_self_collision = self_touch
        mod.collision_settings.self_distance_min = 0.006
        mod.point_cache.frame_start, mod.point_cache.frame_end = 1, frames
    for frame in range(1, frames + 1):
        scene.frame_set(frame)
    return [to_mesh(thing) for thing in cloths]


def finish_cloth(thing, mat, thick=0.0, rounder=1, crumple=0.0, crumple_size=0.25, seed=0):
    """Give cloth thickness, soft creases and a smoother surface."""
    if crumple:
        texture = bpy.data.textures.new(thing.name, "CLOUDS")
        texture.noise_scale, texture.noise_depth = crumple_size, 3
        mod = thing.modifiers.new("Crumple", "DISPLACE")
        mod.texture, mod.strength, mod.mid_level, mod.texture_coords = texture, crumple, 0.5, "LOCAL"
    if thick:
        mod = thing.modifiers.new("Thick", "SOLIDIFY")
        mod.thickness, mod.offset, mod.use_rim = thick, 1, True
    if rounder:
        mod = thing.modifiers.new("Round", "SUBSURF")
        mod.levels = mod.render_levels = rounder
    thing = to_mesh(thing)
    thing.data.materials.clear()
    thing.data.materials.append(mat)
    thing.data.shade_smooth()
    return thing


def hanging(name, width, height, folds, depth, mat, seed=1, columns=140, rows=36):
    """A curtain: folds that open a little toward the hem."""
    chance = random.Random(seed)
    phase = [chance.uniform(-0.5, 0.5) for _ in range(folds * 2 + 3)]
    bm = bmesh.new()
    grid = []
    for r in range(rows + 1):
        fall = r / rows
        line = []
        for c in range(columns + 1):
            u = c / columns
            wave = u * folds * 2
            lean = phase[int(wave)] * (1 - wave % 1) + phase[int(wave) + 1] * (wave % 1)
            swing = math.sin(math.pi * wave + lean * 0.9 * fall)
            line.append(bm.verts.new((swing * depth * (0.55 + 0.45 * fall),
                                      (u - 0.5) * width * (1 + 0.05 * fall) + 0.006 * math.sin(5 * fall + 9 * u),
                                      height * (1 - fall))))
        grid.append(line)
    for r in range(rows):
        for c in range(columns):
            bm.faces.new((grid[r][c], grid[r + 1][c], grid[r + 1][c + 1], grid[r][c + 1]))
    return add(name, bm, mat, smooth=True)


def look_at(thing, target):
    way = Vector(target) - thing.location
    thing.rotation_euler = way.to_track_quat("-Z", "Y").to_euler()
