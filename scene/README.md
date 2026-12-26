# The room

A hotel room 2.9 m wide, 3.4 m deep and 2.5 m high, built as a film set, plus the crew's lamp, tripod
and phone. Everything is made by the scripts in this folder. No downloaded models or pictures.

The site needs the room to change length while someone scrolls, on a phone, at 60 frames a second. So
the light is worked out once, slowly, in Blender and painted into the pictures. The browser only draws
the painted shapes and never lights them.

| File | What it does |
|---|---|
| `parts.py` | Small shapes: boxes with soft edges, turned shapes, cloth |
| `room.py` | Builds the room, the set around it and the crew's gear |
| `light.py` | The sun, the sky, the two lamps |
| `look.py` | Renders test pictures, to judge the room before a long bake |
| `bake.py` | Works out light and paint for every surface, writes `room.glb` |
| `grade.py` | Turns light into screen colours |
| `finish.py` | Writes the pictures the site loads |

## Make it again

Needs Blender 4.5 LTS and the Python environment in `ml/.venv` (NumPy, OpenCV, Pillow). About seven
minutes on a laptop with a small graphics card.

```sh
blender --background --factory-startup --python scene/bake.py -- BAKE_DIR --samples 256
ml/.venv/Scripts/python scene/finish.py BAKE_DIR web/public/set
cd web
npx gltf-transform weld BAKE_DIR/room.glb BAKE_DIR/welded.glb
npx gltf-transform meshopt BAKE_DIR/welded.glb public/set/room.glb --level high --quantize-texcoord 14 --quantize-position 14
```

For a colour change, edit `grade.py` and rerun `finish.py` alone. For a fast try, add
`--samples 6 --scale 0.125` to the bake.

The site shows this room in still pictures too: on the page without 3D, and when a link is shared. After a change here
or in `web/src/scene/`, run `npm run stills` in `web/`. It draws them all again.

`finish.py` also writes `wall.webp`, the far wall alone. It hangs behind the photo checker, and the way there from the
landing page ends on the same wall in 3D. Both must have the proportions of the real one, 2.9 to 2.5
(`WALL_SHAPE`), or the picture jumps between the two pages.

## Easy to get wrong

- Blender counts y into the room and z up. The site counts y up and −z into the room.
- Parts that move are baked twice where it matters. The outside of the set is lit as it looks when the
  lid, the ceiling and the right wall are away, because that is when it is seen.
- The room's own light has a fixed exposure. An automatic one was fooled by the dark headboard and
  washed out the bed.
- Thinning the bedding below about 36,000 triangles lets the cloth cut through itself and leaves black
  specks.
- Painted light cannot follow the room when it is pulled to twice its length. The shadows stretch with
  it. That is on purpose: the photo must stay the same.
