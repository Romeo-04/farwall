"""Paint the light into textures and write the models the site loads.

    blender --background --factory-startup --python scene/bake.py -- OUT_DIR [--scale 1.0] [--samples 256] [--only bed]

Writes OUT_DIR/room.glb (shapes only) and one `NAME.light.npy` per texture, still as linear light.
`finish.py` turns those into the final pictures, so colours can change without baking again.

Light and paint are baked apart. The light is smooth, so its noise can be cleaned hard. The paint has
no noise, so tile edges and wood grain stay sharp. Final colour = light x paint + glow.
"""

import argparse
import math
import pathlib
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import light  # noqa: E402
import parts as p  # noqa: E402
import room  # noqa: E402

TEXTURES = {  # name: size, light, parts
    "far": (1024, "inside", ["far"]),
    "walls": (2048, "inside", ["left", "right", "floor", "ceiling"]),
    "bed": (2048, "inside", ["bed"]),
    "things": (2048, "inside", ["furniture", "picture"]),
    "set": (2048, "outside", ["back_far", "back_left", "back_right", "deck", "lid", "rails", "lamp", "tripod", "phone"]),
}
FACES = {"bed": 36000, "furniture": 26000}  # Thinner cloth would cut through itself and show dark specks.
OPENED = ("right", "back_right", "picture", "lid", "ceiling")  # What the page takes away to open the set.
SHADOW_SIZE = 16.0  # The ground that catches shadows, in metres across.


def seen_from(all_around):
    """Spots a visitor can look from: the phone's eye, near it, and around the set from low to high."""
    spots = [] if all_around else [(0, 0, room.EYE), (0, -1.5, 1.4), (0.8, 0.1, 1.5), (-0.8, 0.1, 1.5), (0, 1.0, 1.9)]
    for turn in range(-180, 180, 20) if all_around else range(-100, 101, 20):
        for up in (4, 20, 38, 58, 78):
            a, e = math.radians(turn), math.radians(up)
            spots.append((9 * math.sin(a) * math.cos(e), 1.7 - 9 * math.cos(a) * math.cos(e), 0.8 + 9 * math.sin(e)))
    return [Vector(s) for s in spots]


def drop_hidden(things, names, blockers=None, all_around=False):
    """Delete faces nobody can ever see, such as the underside of the duvet, so they take no texture space.

    `blockers` are the parts that can stand in the way. Without them, a part only blocks itself and the
    wall it carries, because the set can be opened."""
    carries = dict(back_far="far", back_left="left", back_right="right", deck="floor", lid="ceiling")
    trees = {}
    for name in things:
        bm = bmesh.new()
        bm.from_mesh(things[name].data)
        trees[name] = BVHTree.FromBMesh(bm)
        bm.free()
    spots = seen_from(all_around)
    for name in names:
        near = [trees[n] for n in (blockers or [name, *([carries[name]] if name in carries else [])])]
        bm = bmesh.new()
        bm.from_mesh(things[name].data)
        keep = {face for face in bm.faces if can_be_seen(face, spots, near)}
        for _ in range(2):  # Two rings of small neighbours, so no gap opens where things touch.
            keep |= {other for face in keep for edge in face.edges for other in edge.link_faces if other.calc_area() < 0.002}
        before = len(bm.faces)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep], context="FACES")
        print(f"{name}: {before} faces, {len(bm.faces)} can be seen", flush=True)
        bm.to_mesh(things[name].data)
        bm.free()


def can_be_seen(face, spots, trees):
    """Tries the middle of the face. For a large face also its corners and edges, just inside the rim."""
    middle = face.calc_center_median()
    points = [middle]
    if face.calc_area() > 0.002:
        corners = [v.co for v in face.verts]
        points += [c.lerp(middle, 0.06) for c in corners]
        points += [((a + b) / 2).lerp(middle, 0.06) for a, b in zip(corners, corners[1:] + corners[:1])]
    for point in points:
        start = point + face.normal * 0.004
        for spot in spots:
            way = spot - start
            if face.normal.dot(way) <= 0:
                continue
            far = way.length
            way.normalize()
            if all(tree.ray_cast(start, way, far)[0] is None for tree in trees):
                return True
    return False


def thin(thing, target):
    triangles = sum(len(f.vertices) - 2 for f in thing.data.polygons)
    if triangles > target:
        mod = thing.modifiers.new("Thin", "DECIMATE")
        mod.ratio = target / triangles
    name, thing = thing.name, p.to_mesh(thing)
    thing.name = thing.data.name = name
    return thing


def merge(things, name, members):
    """Join parts that share a texture. Each face remembers its part, to be split again later."""
    for number, member in enumerate(members):
        mesh = things[member].data
        tag = mesh.attributes.new("part", "INT", "FACE")
        tag.data.foreach_set("value", np.full(len(mesh.polygons), number, np.int32))
    whole = p.join(name, [things[m] for m in members])
    while whole.data.uv_layers:
        whole.data.uv_layers.remove(whole.data.uv_layers[0])
    whole.data.uv_layers.new(name="bake")
    if name == "far":
        lay_flat(whole)
    else:
        bpy.ops.object.select_all(action="DESELECT")
        whole.select_set(True)
        bpy.context.view_layer.objects.active = whole
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0025, area_weight=0.6)
        bpy.ops.object.mode_set(mode="OBJECT")
    return whole


def lay_flat(wall):
    """The far wall fills its own texture edge to edge, so the site can also use it as a flat picture."""
    uv = wall.data.uv_layers["bake"].data
    for loop in wall.data.loops:
        x, _, z = wall.data.vertices[loop.vertex_index].co
        uv[loop.index].uv = ((x + room.SIDE) / room.WIDTH, z / room.HEIGHT)


def split(whole, members):
    """Back to one object per part, now with texture places."""
    made = {}
    for number, member in enumerate(members):
        piece = p.copy(whole, member)
        bm = bmesh.new()
        bm.from_mesh(piece.data)
        tag = bm.faces.layers.int["part"]
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[tag] != number], context="FACES")
        bm.to_mesh(piece.data)
        bm.free()
        piece.data.attributes.remove(piece.data.attributes["part"])
        piece["texture"] = whole.name
        made[member] = piece
    bpy.data.objects.remove(whole)
    for member, piece in made.items():
        piece.name = piece.data.name = member
    return made


def bake(thing, size, kind, samples, passes=(), margin=12):
    picture = bpy.data.images.new("bake", size, size, alpha=False, float_buffer=True)
    picture.colorspace_settings.name = "Non-Color"
    spots = []
    for slot in thing.material_slots:
        nodes = slot.material.node_tree.nodes
        node = nodes.new("ShaderNodeTexImage")
        node.image = picture
        nodes.active = node
        spots.append((nodes, node))
    bpy.ops.object.select_all(action="DESELECT")
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.context.scene.cycles.samples = samples
    bpy.ops.object.bake(type=kind, pass_filter=set(passes), margin=margin, margin_type="EXTEND", use_clear=True)
    for nodes, node in spots:
        nodes.remove(node)
    raw = np.empty(size * size * 4, np.float32)
    picture.pixels.foreach_get(raw)
    bpy.data.images.remove(picture)
    return raw.reshape(size, size, 4)[::-1, :, :3].copy()


def clean(noisy, out):
    """Intel's denoiser, run on the light alone."""
    height, width = noisy.shape[:2]
    scene = bpy.data.scenes.new("clean")
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.camera = bpy.data.objects.new("none", bpy.data.cameras.new("none"))
    scene.collection.objects.link(scene.camera)
    picture = bpy.data.images.new("noisy", width, height, alpha=False, float_buffer=True)
    picture.colorspace_settings.name = "Non-Color"
    full = np.ones((height, width, 4), np.float32)
    full[..., :3] = noisy[::-1]
    picture.pixels.foreach_set(full.ravel())
    picture.update()
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()
    source, denoise, end = (tree.nodes.new(k) for k in ("CompositorNodeImage", "CompositorNodeDenoise", "CompositorNodeComposite"))
    source.image, denoise.use_hdr = picture, True
    tree.links.new(source.outputs["Image"], denoise.inputs["Image"])
    tree.links.new(denoise.outputs["Image"], end.inputs["Image"])
    scene.view_settings.view_transform = "Raw"
    scene.render.image_settings.file_format, scene.render.image_settings.color_depth = "OPEN_EXR", "32"
    scene.render.filepath = str(out / "clean.exr")
    bpy.ops.render.render(write_still=True, scene=scene.name)
    done = bpy.data.images.load(scene.render.filepath)
    done.colorspace_settings.name = "Non-Color"
    raw = np.empty(width * height * 4, np.float32)
    done.pixels.foreach_get(raw)
    for image in (done, picture):
        bpy.data.images.remove(image)
    bpy.data.scenes.remove(scene)
    (out / "clean.exr").unlink()
    return raw.reshape(height, width, 4)[::-1, :, :3].copy()


def light_paint_glow(thing, size, args):
    """`paint` stays close to its own shapes, so it also says which spots belong to them."""
    lit = clean(bake(thing, size, "DIFFUSE", args.samples, ("DIRECT", "INDIRECT")), args.out)
    return lit, bake(thing, size, "DIFFUSE", 8, ("COLOR",), margin=2), bake(thing, size, "EMIT", 4)


def outside(pieces, name, size, members, args):
    """People see the set open, so what stays is lit without the parts that are taken away."""
    groups = ([m for m in members if m in OPENED], ()), ([m for m in members if m not in OPENED], OPENED)
    whole = None
    for group, away in groups:
        one = p.join("group", [p.copy(pieces[m], f"{m} copy") for m in group])
        show(pieces, hidden=(*group, *away))
        one.hide_render = False
        maps = light_paint_glow(one, size, args)
        bpy.data.objects.remove(one)
        mine = maps[1].sum(-1, keepdims=True) > 0
        whole = maps if whole is None else [np.where(mine, new, old) for new, old in zip(maps, whole)]
    return whole


def show(things, hidden=()):
    for name, thing in things.items():
        thing.hide_render = name in hidden


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=pathlib.Path)
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--samples", type=int, default=256)
    parser.add_argument("--only", nargs="*", default=[*TEXTURES, "shadows"])
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.out.mkdir(parents=True, exist_ok=True)

    things = room.build()
    inner = ["bed", "furniture", "picture"]
    drop_hidden(things, inner, ["left", "floor", "far", *inner])
    drop_hidden(things, TEXTURES["set"][2], all_around=True)
    for name, target in FACES.items():
        things[name] = thin(things[name], target)
    print("triangles:", {n: sum(len(f.vertices) - 2 for f in t.data.polygons) for n, t in things.items()}, flush=True)
    whole = {name: merge(things, name, members) for name, (_, _, members) in TEXTURES.items()}

    light.renderer(args.samples, gpu=True)
    bpy.context.scene.cycles.use_denoising = False
    pieces, wanted = {}, {name: spec for name, spec in TEXTURES.items() if name in args.only}
    for name, (size, mood, _) in wanted.items():
        if mood == "inside":
            light.inside()
            show(whole, hidden=("set",))
            write(args.out, name, light_paint_glow(whole[name], int(size * args.scale), args))
    for name, (_, _, members) in TEXTURES.items():
        pieces |= split(whole[name], members)
    for name, (size, mood, members) in wanted.items():
        if mood == "outside":
            light.outside()
            write(args.out, name, outside(pieces, name, int(size * args.scale), members, args))
    if "shadows" in args.only:
        shadows(pieces, args)
    bpy.ops.object.select_all(action="DESELECT")
    for piece in pieces.values():
        piece.data.materials.clear()
        piece.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(args.out / "room.glb"), use_selection=True, export_format="GLB",
                              export_materials="NONE", export_normals=False, export_extras=True, export_yup=True)
    print("done", flush=True)


def write(out, name, maps):
    for kind, values in zip(("light", "paint", "glow"), maps):
        np.save(out / f"{name}.{kind}.npy", values.astype(np.float16))
    lit = maps[0]
    print("baked", name, f"light {np.percentile(lit[lit.sum(-1) > 0], [5, 50, 95]).round(2)}", flush=True)


def shadows(pieces, args):
    """How much light each spot of ground loses, once for the room and once for the gear around it."""
    size = int(1024 * args.scale)
    bpy.ops.mesh.primitive_plane_add(size=SHADOW_SIZE, location=(0, room.DEPTH / 2, room.GROUND))
    ground = bpy.context.object
    ground.data.materials.append(p.material("ground", "#FFFFFF", 1.0))
    light.outside()
    gear = ("rails", "lamp", "tripod", "phone")
    show(pieces, hidden=pieces)
    empty = bake(ground, 64, "DIFFUSE", args.samples, ("DIRECT", "INDIRECT")).mean()
    (args.out / "ground-level.txt").write_text(f"{empty:.4f}")  # Open ground, so finish.py can match the page colour.
    for name, hidden in (("room", (*gear, *OPENED)), ("gear", tuple(n for n in pieces if n not in gear))):
        show(pieces, hidden=hidden)
        lit = clean(bake(ground, size, "DIFFUSE", args.samples, ("DIRECT", "INDIRECT")), args.out)
        np.save(args.out / f"shadow-{name}.light.npy", (lit / empty).astype(np.float16))
        print("baked shadow", name, flush=True)
    bpy.data.objects.remove(ground)


main()
