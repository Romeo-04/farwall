"""The hotel room, and the film set it stands in. Metres, x right, y into the room, z up.

The phone's eye is at y = 0. Everything in the room keeps its place in a photo when all y values are
multiplied by the same number and the lens is made longer by that number. The site uses that.
"""

import math
import random

import bmesh
import bpy

import parts as p

WIDTH, DEPTH, HEIGHT = 2.9, 3.4, 2.5
SIDE = WIDTH / 2
EYE = 1.35
WINDOW = dict(y0=1.15, y1=2.35, z0=1.0, z1=2.2)
GROUND = -0.14
PLY, STUD = 0.018, 0.09


def paint():
    m = p.material
    return dict(
        far=m("far wall", "#F2A516", 0.92, grain=0.10, grain_size=24, vary=0.035),
        left=m("left wall", "#CCC5DA", 0.92, grain=0.10, grain_size=24, vary=0.03),
        right=m("right wall", "#AFA5C6", 0.92, grain=0.10, grain_size=24, vary=0.03),
        ceiling=m("ceiling", "#ECEAF2", 0.95, grain=0.05, grain_size=24),
        trim=m("trim", "#EDE8F4", 0.6),
        plum=m("plum velvet", "#4A2A5C", 0.95, grain=0.05, grain_size=300, sheen=0.4),
        base=m("bed base", "#3A2149", 0.95, grain=0.05, grain_size=300),
        linen=m("linen", "#EEE8EC", 0.95, grain=0.03, grain_size=420, sheen=0.15),
        throw=m("throw", "#6B3F80", 0.95, grain=0.12, grain_size=260, sheen=0.3),
        curtain=m("curtain", "#E9E2EE", 0.95, grain=0.04, grain_size=380),
        brass=m("brass", "#D3A14C", 0.5),
        opal=m("opal glass", "#FFE7C2", 0.5, glow=2.6),
        walnut=p.wood("walnut", "#7A4E33", "#4A2C1D", 2.2, "x"),
        pot=m("pot", "#EFE9F2", 0.8, grain=0.06),
        cactus=m("cactus", "#5E8A5C", 0.85, vary=0.12),
        soil=m("soil", "#3B2A24", 1.0, grain=0.5),
        case=m("suitcase", "#E8DFF0", 0.55),
        dark=m("dark", "#2A1836", 0.5),
        paper=m("paper", "#F7F4F9", 0.9),
        book1=m("book a", "#C65B4E", 0.8), book2=m("book b", "#E9DFF0", 0.8),
        ply=p.wood("plywood", "#E3C39A", "#CFA878", 1.0, "z", 0.8),
        pine=p.wood("pine", "#EBCF9F", "#D8B27D", 1.6, "z", 0.8),
        deck=p.wood("deck", "#D9B88C", "#C49B6A", 1.0, "x", 0.85),
        steel=m("steel", "#8C8796", 0.5),
        rubber=m("rubber", "#2B2533", 0.8),
        sandbag=m("sandbag", "#54406A", 0.95, grain=0.1, grain_size=200),
        lampbody=m("lamp body", "#3A2D47", 0.6),
        lens=m("lamp lens", "#FFF3D9", 0.3, glow=6.0),
        tile=tiles(),
    )


def tiles():
    """A checkered floor, six squares across and seven deep. A room that looks deeper than it is
    turns the squares into long rectangles, so they are the easiest place to see it."""
    mat = p.material("tile", "#C98A72", 0.75)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    place, scale = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeMapping")
    scale.inputs["Scale"].default_value = (6 / WIDTH, 7 / DEPTH, 1)
    scale.inputs["Location"].default_value = (0, 0, 0.5)
    links.new(place.outputs["Object"], scale.inputs["Vector"])
    check, joint = nodes.new("ShaderNodeTexChecker"), nodes.new("ShaderNodeTexBrick")
    check.inputs["Scale"].default_value = 1
    check.inputs["Color1"].default_value, check.inputs["Color2"].default_value = p.srgb("#F1E3DE"), p.srgb("#C4806A")
    joint.offset, joint.squash = 0.0, 1.0
    for name, value in (("Scale", 1), ("Brick Width", 1), ("Row Height", 1), ("Mortar Size", 0.008), ("Mortar Smooth", 0.2)):
        joint.inputs[name].default_value = value
    links.new(scale.outputs["Vector"], check.inputs["Vector"])
    links.new(scale.outputs["Vector"], joint.inputs["Vector"])
    cloud, worn = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeMixRGB")
    cloud.inputs["Scale"].default_value, cloud.inputs["Detail"].default_value = 5, 6
    links.new(place.outputs["Object"], cloud.inputs["Vector"])
    worn.blend_type, worn.inputs["Fac"].default_value = "OVERLAY", 0.22
    links.new(check.outputs["Color"], worn.inputs["Color1"])
    links.new(cloud.outputs["Fac"], worn.inputs["Color2"])
    line = nodes.new("ShaderNodeMixRGB")
    line.inputs["Color2"].default_value = p.srgb("#B99A92")
    links.new(joint.outputs["Fac"], line.inputs["Fac"])
    links.new(worn.outputs["Color"], line.inputs["Color1"])
    links.new(line.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    return mat


def panel(name, u_cuts, v_cuts, holes, place, mat):
    """A flat wall from a grid of cuts, with some cells left open. `place(u, v)` gives the 3D spot."""
    bm = bmesh.new()
    grid = [[bm.verts.new(place(u, v)) for u in u_cuts] for v in v_cuts]
    for r in range(len(v_cuts) - 1):
        for c in range(len(u_cuts) - 1):
            if (c, r) not in holes:
                bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
    return p.add(name, bm, mat)


def walls(m):
    """Left wall with its window, right wall, floor and ceiling. Apart, so the set can be opened."""
    w = WINDOW
    left = [panel("left", [0, w["y0"], w["y1"], DEPTH], [0, w["z0"], w["z1"], HEIGHT], {(1, 1)},
                  lambda u, v: (-SIDE, u, v), m["left"])]
    thick = PLY + STUD
    middle_y, middle_z = (w["y0"] + w["y1"]) / 2, (w["z0"] + w["z1"]) / 2
    long, tall = w["y1"] - w["y0"], w["z1"] - w["z0"]
    for name, size, at in (  # The four faces of the window opening.
            ("sill", (thick, long, 0.01), (-SIDE - thick / 2, middle_y, w["z0"] - 0.005)),
            ("head", (thick, long, 0.01), (-SIDE - thick / 2, middle_y, w["z1"] + 0.005)),
            ("near", (thick, 0.01, tall), (-SIDE - thick / 2, w["y0"] - 0.005, middle_z)),
            ("away", (thick, 0.01, tall), (-SIDE - thick / 2, w["y1"] + 0.005, middle_z))):
        left.append(p.box(name, size, at, m["trim"]))
    x, bar = -SIDE - 0.05, 0.032
    left += [p.box("bar up", (bar, bar, tall), (x, middle_y, middle_z), m["trim"], 0.004, 2),
             p.box("bar across", (bar, long, bar), (x, middle_y, middle_z + 0.12), m["trim"], 0.004, 2)]
    left += [p.box("frame up", (bar * 1.3, bar, tall), (x, y, middle_z), m["trim"], 0.004, 2)
             for y in (w["y0"] + bar / 2, w["y1"] - bar / 2)]
    left += [p.box("frame across", (bar * 1.3, long, bar), (x, middle_y, z), m["trim"], 0.004, 2)
             for z in (w["z0"] + bar / 2, w["z1"] - bar / 2)]
    right = [panel("right", [0, DEPTH], [0, HEIGHT], (), lambda u, v: (SIDE, DEPTH - u, v), m["right"])]
    for side, wall, mat in ((-1, left, m["left"]), (1, right, m["right"])):
        wall.append(p.box("skirting", (0.014, DEPTH, 0.09), (side * (SIDE - 0.007), DEPTH / 2, 0.045), mat, 0.004, 2))
    floor = panel("floor", [0, WIDTH], [0, DEPTH], (), lambda u, v: (u, v, 0), m["tile"])
    floor.location.x = -SIDE
    ceiling = panel("ceiling", [0, WIDTH], [0, DEPTH], (), lambda u, v: (u - SIDE, DEPTH - v, HEIGHT), m["ceiling"])
    return dict(left=p.join("left", left), right=p.join("right", right), floor=floor, ceiling=ceiling)


def far_wall(m):
    return panel("far", [0, WIDTH], [0, HEIGHT], (), lambda u, v: (u - SIDE, DEPTH, v), m["far"])


def lid(m):
    top = p.box("lid ply", (WIDTH + 0.22, DEPTH + 0.11, PLY), (0, DEPTH / 2 + 0.055, HEIGHT + PLY / 2 + 0.002), m["ply"])
    beams = [p.box("beam", (WIDTH + 0.22, 0.045, 0.07), (0, y, HEIGHT + PLY + 0.037), m["pine"], 0.003, 1)
             for y in (0.05, 0.9, 1.75, 2.6, 3.4)]
    return p.join("lid", [top, *beams])


def bed(m):
    long, wide, top = 2.0, 1.6, 0.54
    foot = DEPTH - 0.09 - long
    middle = foot + long / 2
    base = p.box("base", (wide + 0.02, long, 0.24), (0, middle, 0.20), m["base"], 0.02)
    plinth = p.box("plinth", (wide - 0.2, long - 0.16, 0.09), (0, middle + 0.02, 0.045), m["dark"])
    mattress = p.box("mattress", (wide, long, 0.23), (0, middle, top - 0.115), m["linen"], 0.05, 4)

    # The duvet: a real sheet of cloth, dropped on the bed.
    stop = p.box("stop", (wide - 0.02, long - 0.02, top - 0.03), (0, middle, (top - 0.03) / 2), None, 0.05, 4)
    ground = p.box("stop floor", (6, 6, 0.1), (0, middle, -0.05), None)
    for thing in (stop, ground):
        p.solid(thing, 0.012)
    duvet = p.sheet("duvet", wide + 0.72, long * 0.70 + 0.30, 96, 72, (0, foot - 0.30 + (long * 0.70 + 0.30) / 2, top + 0.05))
    duvet = p.drop([duvet], 46, mass=0.55, stiff=22, bend=3.0, steps=8)[0]
    duvet = p.finish_cloth(duvet, m["linen"], thick=0.028, rounder=0, crumple=0.030, crumple_size=0.32)
    p.solid(duvet, 0.010)
    fold = foot + long * 0.70
    band = p.sheet("turned back", wide + 0.62, 0.40, 90, 20, (0, fold - 0.06, top + 0.10))
    band = p.drop([band], 40, mass=0.6, stiff=24, bend=4.0, steps=8)[0]
    band = p.finish_cloth(band, m["linen"], thick=0.040, rounder=1, crumple=0.034, crumple_size=0.20, seed=2)
    duvet.modifiers.clear()
    for thing in (stop, ground):
        bpy.data.objects.remove(thing)

    # One pillow blown up like a bag, then used four times.
    pillow = p.bag("pillow", 0.72, 0.48, 40, 28)
    pillow = p.drop([pillow], 32, mass=0.25, stiff=16, bend=0.4, pressure=7.0, self_touch=False, gravity=0.0, steps=8)[0]
    pillow = p.finish_cloth(pillow, m["linen"], rounder=1, crumple=0.012, crumple_size=0.14)
    head = DEPTH - 0.09
    lean = math.radians(66)
    pillows = [p.copy(pillow, "pillow a", (-0.39, head - 0.13, top + 0.235), (lean, 0.02, 0.03)),
               p.copy(pillow, "pillow b", (0.39, head - 0.13, top + 0.235), (lean, -0.03, -0.02), mirror=True),
               p.copy(pillow, "pillow c", (-0.37, head - 0.36, top + 0.175), (math.radians(44), 0.03, -0.04), mirror=True),
               p.copy(pillow, "pillow d", (0.38, head - 0.36, top + 0.175), (math.radians(46), -0.02, 0.05))]
    bpy.data.objects.remove(pillow)

    channels, tall = 15, 1.12
    step = WIDTH / channels
    board = [p.box("board", (WIDTH - 0.01, 0.03, tall - 0.02), (0, DEPTH - 0.017, tall / 2 + 0.02), m["plum"])]
    board += [p.box("channel", (step - 0.004, 0.085, tall), (-SIDE + step * (i + 0.5), DEPTH - 0.05, tall / 2 + 0.03),
                    m["plum"], 0.04, 5) for i in range(channels)]

    strip = p.sheet("throw", wide + 0.60, 0.52, 90, 22, (0, foot + 0.36, top + 0.20))
    p.solid(duvet, 0.006)
    ground = p.box("stop floor", (6, 6, 0.1), (0, middle, -0.05), None)
    p.solid(ground)
    strip = p.drop([strip], 40, mass=0.4, stiff=20, bend=1.2, steps=8)[0]
    strip = p.finish_cloth(strip, m["throw"], thick=0.012, rounder=0, crumple=0.008, crumple_size=0.12)
    bpy.data.objects.remove(ground)
    duvet.modifiers.clear()
    return p.join("bed", [base, plinth, mattress, duvet, band, *pillows, *board, strip])


def nightstand(m, side):
    x, y = side * 1.135, DEPTH - 0.09 - 0.20
    things = [p.box("stand", (0.46, 0.38, 0.30), (x, y, 0.36), m["walnut"], 0.012),
              p.box("gap", (0.42, 0.004, 0.006), (x, y - 0.190, 0.43), m["dark"]),
              p.turned("knob", [(0, 0), (0.012, 0), (0.012, 0.012), (0, 0.014)], (x, y - 0.190, 0.35), m["brass"], 20,
                       (math.radians(90), 0, 0))]
    foot = 0.51
    stem = [(0, 0), (0.075, 0), (0.078, 0.008), (0.070, 0.016), (0.012, 0.022), (0.009, 0.05), (0.009, 0.24), (0, 0.24)]
    shade = [(0, 0.225), (0.06, 0.222), (0.115, 0.232), (0.135, 0.255), (0.130, 0.290), (0.105, 0.330), (0.06, 0.352), (0, 0.358)]
    things += [p.turned("lamp stem", stem, (x - 0.02 * side, y + 0.03, foot), m["brass"]),
               p.turned("lamp shade", p.rounder(shade), (x - 0.02 * side, y + 0.03, foot), m["opal"])]
    if side > 0:
        things += [p.box("book a", (0.15, 0.21, 0.024), (x + 0.12, y - 0.05, foot + 0.012), m["book1"], 0.003, 1, (0, 0, 0.2)),
                   p.box("book b", (0.14, 0.19, 0.018), (x + 0.12, y - 0.05, foot + 0.034), m["book2"], 0.003, 1, (0, 0, -0.12))]
    else:
        glass = [(0, 0), (0.030, 0), (0.034, 0.10), (0.031, 0.10), (0.028, 0.008), (0, 0.008)]
        things.append(p.turned("cup", glass, (x - 0.13, y - 0.08, foot), m["pot"], 32))
    return things


def cactus(m, at):
    """Ribbed columns in a round pot."""
    x, y = at
    things = [p.turned("pot", [(0, 0), (0.135, 0), (0.155, 0.03), (0.175, 0.24), (0.185, 0.26), (0.178, 0.275),
                               (0.160, 0.27), (0.155, 0.235), (0, 0.235)], (x, y, 0), m["pot"], 56),
              p.turned("soil", [(0, 0.238), (0.156, 0.236)], (x, y, 0.002), m["soil"], 40)]
    for dx, dy, tall, wide, tilt in ((0.0, 0.02, 1.12, 0.070, 0.02), (-0.085, -0.02, 0.74, 0.055, -0.05),
                                     (0.085, -0.03, 0.52, 0.052, 0.07), (0.01, -0.09, 0.30, 0.045, 0.0)):
        bm, ribs, around, straight, dome = bmesh.new(), 9, 72, 8, 11
        rings, cap = [], wide * 1.15
        for r in range(straight + dome + 1):
            if r < straight:  # The column, a little thinner where it leaves the soil.
                height, swell = (tall - cap) * r / straight, 0.8 + 0.2 * min(1, r / 2)
            else:  # The round top.
                turn = math.pi / 2 * (r - straight) / dome
                height, swell = tall - cap + cap * math.sin(turn), math.cos(turn)
            ring = []
            for a in range(around):
                turn = 2 * math.pi * a / around
                radius = wide * max(0.02, swell) * (1 + 0.16 * abs(math.cos(ribs * turn / 2)) ** 0.7 - 0.08)
                ring.append(bm.verts.new((radius * math.cos(turn), radius * math.sin(turn), height)))
            rings.append(ring)
        for low, high in zip(rings, rings[1:]):
            for a in range(around):
                b = (a + 1) % around
                bm.faces.new((low[a], low[b], high[b], high[a]))
        bm.faces.new(rings[-1])
        things.append(p.add("column", bm, m["cactus"], True, (x + dx, y + dy, 0.23), (0, tilt, 0)))
    return things


def suitcase(m, at, turn):
    x, y = at
    body = p.box("case", (0.40, 0.24, 0.55), (0, 0, 0.335), m["case"], 0.045, 6)
    things = [body]
    for i in range(7):
        for side in (-1, 1):
            things.append(p.box("rib", (0.014, 0.008, 0.47), (-0.15 + 0.05 * i, side * 0.121, 0.335), m["case"], 0.004, 2))
    things += [p.box("seam", (0.404, 0.010, 0.554), (0, 0, 0.335), m["dark"], 0.004, 2)]
    for dx in (-0.075, 0.075):
        things.append(p.tube("pole", [(dx, 0.07, 0.60), (dx, 0.07, 0.94)], 0.008, m["steel"]))
    things.append(p.box("grip", (0.18, 0.026, 0.026), (0, 0.07, 0.945), m["dark"], 0.012, 3))
    for dx in (-0.16, 0.16):
        for dy in (-0.075, 0.075):
            things.append(p.turned("wheel", [(0, -0.012), (0.026, -0.012), (0.028, 0), (0.026, 0.012), (0, 0.012)],
                                   (dx, dy, 0.030), m["rubber"], 20, (0, math.radians(90), 0)))
            things.append(p.box("fork", (0.030, 0.030, 0.026), (dx, dy, 0.052), m["dark"], 0.004, 1))
    case = p.join("suitcase", things)
    case.location, case.rotation_euler = (x, y, 0), (0, 0, turn)
    return case


def picture(m):
    """The mark: a room drawn as a rectangle inside a rectangle. The inner one is the far wall."""
    y, z, wide, tall = 1.55, 1.52, 0.62, 0.80
    x = SIDE - 0.012
    things = [p.box("frame", (0.022, wide, tall), (x, y, z), m["brass"], 0.004, 2),
              p.box("sheet", (0.004, wide - 0.05, tall - 0.05), (x - 0.0115, y, z), m["paper"])]
    fx = x - 0.0145
    a, b = 0.19, 0.24
    inner = 0.42
    things.append(p.box("far", (0.002, 2 * a * inner, 2 * b * inner), (fx, y, z), m["far"]))
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for i, (s, t) in enumerate(corners):
        s2, t2 = corners[(i + 1) % 4]
        things.append(p.tube("line", [(fx, y + s * a, z + t * b), (fx, y + s2 * a, z + t2 * b)], 0.0028, m["dark"], 8))
        things.append(p.tube("line", [(fx, y + s * a, z + t * b), (fx, y + s * a * inner, z + t * b * inner)], 0.0028, m["dark"], 8))
    return p.join("picture", things)


def furniture(m):
    w = WINDOW
    things = nightstand(m, -1) + nightstand(m, 1) + cactus(m, (-1.12, 0.86)) + [suitcase(m, (1.10, 1.02), 0.32)]
    x = -SIDE + 0.075
    things.append(p.tube("rod", [(x, w["y0"] - 0.42, 2.38), (x, w["y1"] + 0.42, 2.38)], 0.011, m["brass"]))
    for y in (w["y0"] - 0.44, w["y1"] + 0.44):
        things.append(p.turned("rod end", [(0, -0.022), (0.016, -0.016), (0.022, 0), (0.016, 0.016), (0, 0.022)], (x, y, 2.38),
                               m["brass"], 24))
    for y, seed in ((w["y0"] - 0.20, 3), (w["y1"] + 0.21, 8)):
        curtain = p.hanging("curtain", 0.40, 2.33, 6, 0.034, m["curtain"], seed, 96, 14)
        curtain.location = (x, y, 0.035)
        things.append(curtain)
    return p.join("furniture", things)


# --- the film set around the room -----------------------------------------------------------------

def framed_wall(m, long, tall, gap=0.58):
    """The back of a set wall: plywood with timber behind it. Lies in x and z, back toward +y."""
    things = [p.box("ply", (long, PLY, tall), (0, PLY / 2 + 0.002, tall / 2), m["ply"])]
    y = PLY + STUD / 2 + 0.002
    count = max(2, round(long / gap))
    for i in range(count + 1):
        x = -long / 2 + 0.0225 + (long - 0.045) * i / count
        things.append(p.box("stud", (0.045, STUD, tall - 0.09), (x, y, tall / 2), m["pine"], 0.003, 1))
    for z in (0.0225, tall - 0.0225):
        things.append(p.box("plate", (long, STUD, 0.045), (0, y, z), m["pine"], 0.003, 1))
    for i in range(count):
        x = -long / 2 + 0.0225 + (long - 0.045) * (i + 0.5) / count
        things.append(p.box("nogging", ((long - 0.045) / count - 0.045, STUD, 0.045), (x, y, tall * (0.46 if i % 2 else 0.52)),
                            m["pine"], 0.003, 1))
    return things


def brace(m, x, back, tall):
    """A leaning prop with a sandbag on its foot."""
    y0 = PLY + STUD
    foot = [p.box("foot", (0.045, back, 0.045), (x, y0 + back / 2, 0.0225), m["pine"], 0.003, 1)]
    way = math.atan2(tall - 0.1, back - 0.08)
    long = math.hypot(tall - 0.1, back - 0.08)
    foot.append(p.box("prop", (0.045, long, 0.045), (x, y0 + (back - 0.05) / 2, tall / 2), m["pine"], 0.003, 1, (-way, 0, 0)))
    bag = p.box("sandbag", (0.24, 0.36, 0.13), (x, y0 + back * 0.68, 0.11), m["sandbag"], 0.06, 4, (0, 0, 0.12))
    return foot + [bag]


def around(m):
    """Everything that stands behind the walls."""
    tall = HEIGHT + 0.0
    groups = {}
    far = framed_wall(m, WIDTH + 0.02, tall) + brace(m, -0.85, 0.85, 1.9) + brace(m, 0.85, 0.85, 1.9)
    far += [p.box("dolly", (WIDTH + 0.02, 0.12, 0.05), (0, 0.06, -0.026), m["pine"], 0.004, 1),
            p.box("dolly back", (WIDTH + 0.02, 0.08, 0.05), (0, 0.92, -0.026), m["pine"], 0.004, 1)]
    for x in (-0.85, 0.85):
        far.append(p.box("dolly rail", (0.09, 0.92, 0.05), (x, 0.48, -0.026), m["pine"], 0.004, 1))
        for y in (0.10, 0.88):
            far.append(p.turned("castor", [(0, -0.016), (0.040, -0.016), (0.044, 0), (0.040, 0.016), (0, 0.016)],
                                (x, y, GROUND + 0.046), m["rubber"], 28, (0, math.radians(90), 0)))
            far.append(p.box("castor fork", (0.05, 0.05, 0.045), (x, y, GROUND + 0.092), m["steel"], 0.004, 1))
    groups["back_far"] = back = p.join("back_far", far)
    back.location = (0, DEPTH, 0)
    for side in (-1, 1):
        if side > 0:
            wall = framed_wall(m, DEPTH, tall)
        else:
            wall = window_back(m, tall)
        wall += brace(m, -1.0, 0.8, 1.9) + brace(m, 1.0, 0.8, 1.9)
        name = "back_right" if side > 0 else "back_left"
        groups[name] = thing = p.join(name, wall)
        thing.rotation_euler = (0, 0, -side * math.pi / 2)
        thing.location = (side * SIDE, DEPTH / 2, 0)
    deck = [p.box("deck", (WIDTH + 0.24, DEPTH, 0.03), (0, DEPTH / 2, -0.0165), m["deck"]),
            p.box("deck edge", (WIDTH + 0.24, 0.045, 0.10), (0, 0.0225, -0.082), m["pine"], 0.003, 1)]
    for side in (-1, 1):
        deck.append(p.box("deck side", (0.045, DEPTH, 0.10), (side * (SIDE + 0.09), DEPTH / 2, -0.082), m["pine"], 0.003, 1))
    for x in (-0.72, 0, 0.72):
        deck.append(p.box("joist", (0.045, DEPTH - 0.1, 0.10), (x, DEPTH / 2 + 0.04, -0.082), m["pine"]))
    groups["deck"] = p.join("deck", deck)
    return groups


def window_back(m, tall):
    """The left wall's back, with the opening. Built in x (along the wall), then turned."""
    w, half = WINDOW, DEPTH / 2
    # After the turn, larger x is nearer the front.
    a, b = half - w["y1"], half - w["y0"]
    cells = [(-half, half, 0, w["z0"]), (-half, half, w["z1"], tall), (-half, a, w["z0"], w["z1"]), (b, half, w["z0"], w["z1"])]
    things = [p.box("ply", (x1 - x0, PLY, z1 - z0), ((x0 + x1) / 2, PLY / 2 + 0.002, (z0 + z1) / 2), m["ply"])
              for x0, x1, z0, z1 in cells]
    y = PLY + STUD / 2 + 0.002
    for x in (-half + 0.0225, a - 0.0225, b + 0.0225, half - 0.0225):
        things.append(p.box("stud", (0.045, STUD, tall - 0.09), (x, y, tall / 2), m["pine"], 0.003, 1))
    things.append(p.box("stud", (0.045, STUD, w["z0"] - 0.09), ((a + b) / 2, y, w["z0"] / 2), m["pine"], 0.003, 1))
    for z in (0.0225, tall - 0.0225):
        things.append(p.box("plate", (DEPTH, STUD, 0.045), (0, y, z), m["pine"], 0.003, 1))
    for z in (w["z0"] - 0.0325, w["z1"] + 0.0325):
        things.append(p.box("lintel", (b - a, STUD, 0.045), ((a + b) / 2, y, z), m["pine"], 0.003, 1))
    return things


def rails(m):
    things = []
    for x in (-0.85, 0.85):
        things.append(p.box("rail", (0.05, 5.4, 0.012), (x, DEPTH + 2.6, GROUND + 0.006), m["steel"], 0.003, 1))
    for i in range(10):
        things.append(p.box("tie", (1.95, 0.07, 0.008), (0, DEPTH + 0.25 + 0.56 * i, GROUND + 0.004), m["ply"], 0.002, 1))
    return p.join("rails", things)


def sun_lamp(m):
    """The 'sun': a film lamp on a stand, shining through the window."""
    at = (-SIDE - 1.55, 0.79, 2.02)
    aim = (-SIDE, (WINDOW["y0"] + WINDOW["y1"]) / 2, (WINDOW["z0"] + WINDOW["z1"]) / 2)
    outline = [(0, -0.30), (0.13, -0.30), (0.17, -0.26), (0.17, -0.22), (0.19, -0.21), (0.19, -0.16), (0.17, -0.15), (0.17, -0.10),
               (0.19, -0.09), (0.19, -0.04), (0.17, -0.03), (0.17, 0.02), (0.205, 0.04), (0.205, 0.10), (0.185, 0.10), (0.18, 0.075), (0, 0.075)]
    body = p.turned("lamp", outline, (0, 0, 0), m["lampbody"], 56)
    glass = p.turned("lamp lens", [(0, 0.105), (0.08, 0.100), (0.15, 0.090), (0.178, 0.078)], (0, 0, 0), m["lens"], 56)
    doors = []
    for turn in range(4):
        door = p.box("door", (0.30, 0.006, 0.20), (0, 0, 0), m["lampbody"], 0.002, 1)
        door.rotation_euler = (math.radians(-28), 0, 0)
        door.location = (0, 0.255, 0.19)
        holder = p.join("door", [door])
        holder.rotation_euler = (0, 0, turn * math.pi / 2)
        doors.append(p.join("door", [holder]))
    head = p.join("lamp head", [body, glass, *doors])
    from mathutils import Vector
    way = Vector(aim) - Vector(at)
    head.rotation_euler = way.to_track_quat("Z", "Y").to_euler()
    head.location = at
    stand = [p.tube("post", [(at[0], at[1], GROUND + 0.35), (at[0], at[1], at[2] - 0.27)], 0.017, m["steel"]),
             p.tube("yoke", [(at[0] - 0.10, at[1] - 0.20, at[2]), (at[0] - 0.10, at[1] - 0.20, at[2] - 0.25),
                             (at[0] + 0.10, at[1] + 0.20, at[2] - 0.25), (at[0] + 0.10, at[1] + 0.20, at[2])], 0.011, m["steel"])]
    for i in range(3):
        turn = math.radians(20 + 120 * i)
        stand.append(p.tube("leg", [(at[0], at[1], GROUND + 0.72), (at[0] + 0.55 * math.cos(turn), at[1] + 0.55 * math.sin(turn), GROUND + 0.015)],
                            0.012, m["steel"]))
        stand.append(p.tube("strut", [(at[0], at[1], GROUND + 0.38), (at[0] + 0.28 * math.cos(turn), at[1] + 0.28 * math.sin(turn), GROUND + 0.37)],
                            0.007, m["steel"]))
    return p.join("sun lamp", [head, *stand])


def tripod(m):
    """Holds the phone with its eye at y = 0. Stands in front of the deck."""
    x, y = 0.0, -0.42
    things = [p.tube("post", [(x, y, 0.62), (x, y, EYE - 0.16)], 0.013, m["dark"]),
              p.tube("arm", [(x, y, EYE - 0.15), (x, -0.045, EYE - 0.075)], 0.010, m["dark"]),
              p.turned("hub", [(0, -0.05), (0.034, -0.05), (0.038, 0), (0.034, 0.05), (0, 0.05)], (x, y, 0.66), m["dark"], 32),
              p.turned("ball", [(0, -0.024), (0.018, -0.018), (0.024, 0), (0.018, 0.018), (0, 0.024)], (x, -0.035, EYE - 0.068), m["steel"], 24),
              p.box("clamp", (0.040, 0.030, 0.050), (x, -0.012, EYE - 0.050), m["dark"], 0.006, 2)]
    for i in range(3):
        turn = math.radians(-90 + 120 * i)
        # The two rear legs stay short of the deck.
        reach = 0.42 if i == 0 else 0.40
        things.append(p.tube("leg", [(x, y, 0.66), (x + reach * math.cos(turn), y + reach * math.sin(turn), GROUND + 0.012)], 0.011, m["dark"]))
    return p.join("tripod", things)


def phone(m):
    """Lying on its side, screen toward us. The picture itself is drawn by the site."""
    body = p.box("phone body", (0.158, 0.0082, 0.076), (0, -0.0041, EYE), m["dark"], 0.0038, 4)
    corners = p.box("phone glass", (0.150, 0.0006, 0.068), (0, -0.0083, EYE), m["rubber"], 0.0002, 1)
    return p.join("phone", [body, corners])


def build():
    """Every part by name, standing where it belongs."""
    p.clear()
    random.seed(4)
    m = paint()
    parts = dict(far=far_wall(m), **walls(m), bed=bed(m), furniture=furniture(m), picture=picture(m), **around(m),
                 lid=lid(m), rails=rails(m), lamp=sun_lamp(m), tripod=tripod(m), phone=phone(m))
    for name, part in parts.items():
        part.name = part.data.name = name
        p.settle(part)
    return parts
