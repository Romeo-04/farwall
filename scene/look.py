"""Quick test pictures.   blender --background --factory-startup --python scene/look.py -- OUT_DIR [names]"""

import pathlib
import sys

import bpy
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import grade  # noqa: E402
import light  # noqa: E402
import parts as p  # noqa: E402
import room  # noqa: E402

VIEWS = {  # name: lens, shape, size, inside?, camera, target
    "near": (26, 1.6, (960, 600), True, (0, 0, room.EYE), None),
    "wide": (13, 4 / 3, (960, 720), True, (0, 0, room.EYE), None),
    "left": (40, 1.6, (960, 600), False, (-5.0, -6.4, 5.6), (0.1, 1.7, 0.7)),
    "right": (40, 1.6, (960, 600), False, (5.4, -6.0, 5.4), (0.0, 1.8, 0.7)),
}

args = sys.argv[sys.argv.index("--") + 1:]
out, wanted = pathlib.Path(args[0]), args[1:] or list(VIEWS)
things = room.build()
print("faces:", {name: len(t.data.polygons) for name, t in things.items()}, flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out / "room.blend"))
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, room.GROUND))
ground = bpy.context.object
ground.data.materials.append(p.material("studio", "#E2DCEC", 0.95))
scene = bpy.context.scene
for name in wanted:
    lens, shape, size, from_inside, at, target = VIEWS[name]
    light.renderer(64, size, gpu=True)
    (light.inside if from_inside else light.outside)()
    for part in things.values():
        part.hide_render = False
    for part in ("lamp", "tripod", "phone", "back_left") if from_inside else ("lid", "ceiling"):
        things[part].hide_render = True
    if name == "right":
        for part in ("right", "back_right", "picture"):
            things[part].hide_render = True
    light.camera(at, target, lens, shape)
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.filepath = str(out / f"{name}.exr")
    bpy.ops.render.render(write_still=True)
    shot = bpy.data.images.load(str(out / f"{name}.exr"))
    raw = np.empty(size[0] * size[1] * 4, np.float32)
    shot.pixels.foreach_get(raw)
    done = np.ones((size[1], size[0], 4), np.float32)
    done[..., :3] = grade.screen(raw.reshape(size[1], size[0], 4))
    picture = bpy.data.images.new(name, *size)
    picture.pixels.foreach_set(done.ravel())
    picture.filepath_raw, picture.file_format = str(out / f"{name}.png"), "PNG"
    picture.save()
    print("made", name, flush=True)
