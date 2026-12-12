"""
MILKGUARD — 40 second commercial.

Opens MILKGUARD.blend and authors a full 8-act product commercial:
  01 DROP      a single drop breaks an endless milk surface
  02 BOOT      the display ignites, camera pulls back
  03 REVEAL    cap lifts, focus racks to the glowing pH bulb
  04 DIP       the probe goes into a sample cup, display scans
  05 VERDICT   the reading comes back DILUTED / WATER 14%
  06 PURE      a second sample reads 6.72 / PURE MILK
  07 ORBIT     hero orbit, mint pulses
  08 FEATURES  three one-second hardware cuts
  09 LOCKUP    taglines, end fade

Run:
  blender -b -P commercial.py -- --test     # framing stills
  blender -b -P commercial.py -- --render   # full commercial
"""

import bpy
import math
import os
import sys
from mathutils import Vector, Matrix

HERE = r"C:\Users\shour\milkguard"
RD = os.path.join(HERE, "renders")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
TEST = "--test" in ARGS
RENDER = "--render" in ARGS
os.makedirs(RD, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "MILKGUARD.blend"))
sc = bpy.context.scene
LF = 250.0
FPS = 24

# ---------------------------------------------------------------------------
# act plan (frames)
# ---------------------------------------------------------------------------
A2 = 121     # boot
A3 = 237     # cap reveal
A4A = 385    # dip into sample 1
A4B = 457    # display macro, bad reading
A5A = 529    # dip into sample 2
A5B = 589    # display macro, good reading
A6 = 649     # hero orbit
A7A = 769    # collar macro
A7B = 793    # dock ring
A7C = 817    # silhouette
A8 = 841     # lockup
LAST = 960

# ---------------------------------------------------------------------------
# wipe old animation
# ---------------------------------------------------------------------------
for ob in bpy.data.objects:
    if ob.animation_data:
        ob.animation_data_clear()
for mat in bpy.data.materials:
    if mat.use_nodes and mat.node_tree.animation_data:
        mat.node_tree.animation_data_clear()
sc.timeline_markers.clear()

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def srgb(r, g, b):
    def c(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (c(r), c(g), c(b))


def set_input(node, name, value):
    if name in node.inputs:
        node.inputs[name].default_value = value


def make_mat(name, base=(0.5, 0.5, 0.5), metallic=0.0, rough=0.5, ior=1.45,
             emission=None, emission_strength=0.0, coat=0.0, coat_rough=0.03,
             transmission=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    set_input(b, "Base Color", (*base, 1.0))
    set_input(b, "Metallic", metallic)
    set_input(b, "Roughness", rough)
    set_input(b, "IOR", ior)
    set_input(b, "Coat Weight", coat)
    set_input(b, "Coat Roughness", coat_rough)
    set_input(b, "Transmission Weight", transmission)
    set_input(b, "Alpha", alpha)
    if emission is not None:
        set_input(b, "Emission Color", (*emission, 1.0))
        set_input(b, "Emission Strength", emission_strength)
    return m


def bsdf_of(mat):
    return mat.node_tree.nodes["Principled BSDF"]


def key_socket(sock, pairs):
    for f, v in pairs:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=f)


def key_energy(light, pairs):
    for f, v in pairs:
        light.data.energy = v
        light.data.keyframe_insert("energy", frame=f)


def key_scale(ob, pairs, z=None):
    for f, s in pairs:
        ob.scale = (s, s, s if z is None else z)
        ob.keyframe_insert("scale", frame=f)


def fcurves_of(id_data):
    ad = id_data.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    out = []
    try:
        return list(act.fcurves)
    except Exception:
        pass
    for layer in act.layers:
        for strip in layer.strips:
            for cb in getattr(strip, "channelbags", []):
                out += list(cb.fcurves)
    return out


def vis(ob, windows, scale=1.0):
    """Constant-interpolated scale pops so nothing trails across a cut."""
    marks = {1: 0.0}
    for s, e in windows:
        marks[s - 1] = 0.0
        marks[s] = scale
        marks[e] = scale
        marks[e + 1] = 0.0
    for f in sorted(marks):
        ob.scale = (marks[f],) * 3
        ob.keyframe_insert("scale", frame=f)
    for fc in fcurves_of(ob):
        if fc.data_path == "scale":
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'


def place(cam, az, el, dist, target):
    az = math.radians(az)
    el = math.radians(el)
    cam.location = (
        target[0] + math.sin(az) * math.cos(el) * dist,
        target[1] - math.cos(az) * math.cos(el) * dist,
        target[2] + math.sin(el) * dist,
    )
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


bsdf_of(bpy.data.materials["Body / Soft-touch Cream"]).inputs["Base Color"].default_value = (
    *srgb(228, 222, 210), 1.0)
bsdf_of(bpy.data.materials["Body / Soft-touch Cream"]).inputs["Roughness"].default_value = 0.48

col_dev = bpy.data.collections["MILKGUARD / Device"]
col_dock = bpy.data.collections["MILKGUARD / Dock"]

col_cine = bpy.data.collections.new("Commercial")
sc.collection.children.link(col_cine)

# ---------------------------------------------------------------------------
# milk material
# ---------------------------------------------------------------------------
MAT_MILK = make_mat("Milk / Fresh", srgb(186, 181, 170), rough=0.34, coat=0.6,
                    coat_rough=0.06)
mb = bsdf_of(MAT_MILK)
try:
    set_input(mb, "Subsurface Weight", 0.7)
    set_input(mb, "Subsurface Radius", (0.8, 0.62, 0.45))
    set_input(mb, "Subsurface Scale", 0.06)
except Exception:
    pass

_nt = MAT_MILK.node_tree
_noise = _nt.nodes.new("ShaderNodeTexNoise")
_noise.inputs["Scale"].default_value = 22.0
_noise.inputs["Detail"].default_value = 3.0
_noise.inputs["Roughness"].default_value = 0.6
_bump = _nt.nodes.new("ShaderNodeBump")
_bump.inputs["Strength"].default_value = 0.2
_bump.inputs["Distance"].default_value = 0.04
_nt.links.new(_noise.outputs["Fac"], _bump.inputs["Height"])

_big = _nt.nodes.new("ShaderNodeTexNoise")
_big.inputs["Scale"].default_value = 1.6
_big.inputs["Detail"].default_value = 2.0
_big.inputs["Roughness"].default_value = 0.5
_bump2 = _nt.nodes.new("ShaderNodeBump")
_bump2.inputs["Strength"].default_value = 0.7
_bump2.inputs["Distance"].default_value = 0.25
_nt.links.new(_big.outputs["Fac"], _bump2.inputs["Height"])
_nt.links.new(_bump.outputs["Normal"], _bump2.inputs["Normal"])
_nt.links.new(_bump2.outputs["Normal"], mb.inputs["Normal"])

MAT_SLATE = make_mat("Cine / Slate", srgb(18, 20, 24), metallic=0.55, rough=0.16,
                     coat=0.5, coat_rough=0.05)
MAT_FLAG = make_mat("Cine / Backdrop", srgb(13, 15, 19), rough=0.55)
MAT_CUPGLASS = make_mat("Cine / Sample Glass", srgb(238, 244, 242), rough=0.035,
                        ior=1.46, transmission=0.97, coat=0.4, coat_rough=0.02)


def prim_cylinder(name, radius, depth, loc, mat, coll, verts=160, open_ends=False):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=verts, radius=radius, depth=depth, location=loc,
        end_fill_type='NOTHING' if open_ends else 'NGON')
    ob = bpy.context.active_object
    ob.name = name
    ob.data.name = name
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    coll.objects.link(ob)
    ob.data.materials.append(mat)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.shade_smooth()
    return ob


# ---------------------------------------------------------------------------
# act 1 set: endless milk + droplet + ripples
# ---------------------------------------------------------------------------
pool = prim_cylinder("CINE_MilkPool", 60.0, 0.2, (0, 0, -4.76), MAT_MILK,
                     col_cine, verts=200)

bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=0.16,
                                     location=(0, 0, -3.6))
drop = bpy.context.active_object
drop.name = "CINE_MilkDrop"
drop.data.name = "CINE_MilkDrop"
for c in list(drop.users_collection):
    c.objects.unlink(drop)
col_cine.objects.link(drop)
drop.data.materials.append(MAT_MILK)
bpy.context.view_layer.objects.active = drop
bpy.ops.object.shade_smooth()

ripple_mats, ripples = [], []
for i in range(3):
    m = make_mat("Milk / Ripple %d" % (i + 1), srgb(250, 248, 242), rough=0.1,
                 coat=0.4, alpha=0.0)
    ripple_mats.append(m)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.024,
                                     major_segments=160, minor_segments=10,
                                     location=(0, 0, -4.64))
    r = bpy.context.active_object
    r.name = "CINE_Ripple%d" % (i + 1)
    r.data.name = r.name
    for c in list(r.users_collection):
        c.objects.unlink(r)
    col_cine.objects.link(r)
    r.data.materials.append(m)
    bpy.context.view_layer.objects.active = r
    bpy.ops.object.shade_smooth()
    ripples.append(r)

# ---------------------------------------------------------------------------
# act 4/5 set: slate table, sample cup, milk, bubbles
# ---------------------------------------------------------------------------
table = prim_cylinder("CINE_TestTable", 9.0, 0.4, (0, 0, -4.86), MAT_SLATE,
                      col_cine, verts=160)

cup = prim_cylinder("CINE_SampleCup", 4.4, 2.2, (0, 0, -3.56), MAT_CUPGLASS,
                    col_cine, verts=200, open_ends=True)
sol = cup.modifiers.new("Wall", 'SOLIDIFY')
sol.thickness = 0.14
sol.offset = 1.0
bpy.context.view_layer.objects.active = cup
bpy.ops.object.modifier_apply(modifier=sol.name)

cupmilk = prim_cylinder("CINE_CupMilk", 4.28, 1.85, (0, 0, -3.675), MAT_MILK,
                        col_cine, verts=200)

bubbles = []
for i in range(8):
    ang = i * 2.399
    rad = 0.6 + (i % 4) * 0.75
    bx = math.cos(ang) * rad
    by = math.sin(ang) * rad
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16,
                                         radius=0.055 + 0.02 * (i % 3),
                                         location=(bx, by, -4.1))
    b = bpy.context.active_object
    b.name = "CINE_Bubble%d" % (i + 1)
    b.data.name = b.name
    for c in list(b.users_collection):
        c.objects.unlink(b)
    col_cine.objects.link(b)
    b.data.materials.append(MAT_MILK)
    bpy.context.view_layer.objects.active = b
    bpy.ops.object.shade_smooth()
    bubbles.append(b)

# ---------------------------------------------------------------------------
# backdrop, back glow, practicals
# ---------------------------------------------------------------------------
bpy.ops.mesh.primitive_plane_add(size=280, location=(0, 26, 40))
backdrop = bpy.context.active_object
backdrop.name = "CINE_Backdrop"
backdrop.data.name = "CINE_Backdrop"
backdrop.rotation_euler = (math.radians(90), 0, 0)
for c in list(backdrop.users_collection):
    c.objects.unlink(backdrop)
col_cine.objects.link(backdrop)
backdrop.data.materials.append(MAT_FLAG)

bpy.ops.object.light_add(type='AREA', location=(11, 8, 16))
bglo = bpy.context.active_object
bglo.name = "CINE_BackGlow"
bglo.data.shape = 'DISK'
bglo.data.size = 26
bglo.data.color = srgb(150, 235, 225)
bglo.rotation_euler = (Vector((0, 26, 13)) - bglo.location).to_track_quat('-Z', 'Y').to_euler()
for c in list(bglo.users_collection):
    c.objects.unlink(bglo)
col_cine.objects.link(bglo)

bpy.ops.object.light_add(type='POINT', location=(0, -2.8, 6.9))
pract = bpy.context.active_object
pract.name = "CINE_MintPractical"
pract.data.energy = 45
pract.data.color = srgb(90, 255, 205)
pract.data.shadow_soft_size = 2.0
for c in list(pract.users_collection):
    c.objects.unlink(pract)
col_cine.objects.link(pract)

bpy.ops.object.light_add(type='POINT', location=(0, -3.2, 6.6))
amber = bpy.context.active_object
amber.name = "CINE_AmberPractical"
amber.data.energy = 0.0
amber.data.color = srgb(255, 158, 60)
amber.data.shadow_soft_size = 2.0
for c in list(amber.users_collection):
    c.objects.unlink(amber)
col_cine.objects.link(amber)

bpy.ops.object.light_add(type='AREA', location=(4, -10, -0.5))
plo = bpy.context.active_object
plo.name = "CINE_PoolLight"
plo.data.shape = 'DISK'
plo.data.size = 14
plo.data.color = (1.0, 0.97, 0.92)
plo.rotation_euler = (Vector((0, 0, -4.66)) - plo.location).to_track_quat('-Z', 'Y').to_euler()
for c in list(plo.users_collection):
    c.objects.unlink(plo)
col_cine.objects.link(plo)

bpy.ops.object.light_add(type='AREA', location=(0, 24, 5))
mrim = bpy.context.active_object
mrim.name = "CINE_MilkRim"
mrim.data.shape = 'RECTANGLE'
mrim.data.size = 34.0
mrim.data.size_y = 3.0
mrim.data.color = srgb(150, 255, 232)
mrim.rotation_euler = (Vector((0, -2, -4.62)) - mrim.location).to_track_quat('-Z', 'Y').to_euler()
for c in list(mrim.users_collection):
    c.objects.unlink(mrim)
col_cine.objects.link(mrim)

bpy.ops.object.light_add(type='AREA', location=(-34, 40, 22))
rs = bpy.context.active_object
rs.name = "CINE_RimStreak"
rs.data.shape = 'RECTANGLE'
rs.data.size = 5.0
rs.data.size_y = 70.0
rs.data.color = (0.84, 1.0, 0.97)
rs.rotation_euler = (Vector((0, 0, 3)) - rs.location).to_track_quat('-Z', 'Y').to_euler()
for c in list(rs.users_collection):
    c.objects.unlink(rs)
col_cine.objects.link(rs)

# soft key that lives over the sample cup
bpy.ops.object.light_add(type='AREA', location=(4.5, -4.5, 2.2))
cuplight = bpy.context.active_object
cuplight.name = "CINE_CupLight"
cuplight.data.shape = 'DISK'
cuplight.data.size = 5.0
cuplight.data.color = srgb(235, 255, 248)
cuplight.rotation_euler = (Vector((0, 0, -3.2)) - cuplight.location).to_track_quat('-Z', 'Y').to_euler()
cuplight.data.energy = 0.0
for c in list(cuplight.users_collection):
    c.objects.unlink(cuplight)
col_cine.objects.link(cuplight)

# ---------------------------------------------------------------------------
# device root: lets the whole instrument dip into the sample
# ---------------------------------------------------------------------------
root = bpy.data.objects.new("MG_Root", None)
root.empty_display_size = 3.0
col_dev.objects.link(root)
for ob in list(col_dev.objects):
    if ob is not root and ob.parent is None:
        ob.parent = root
        ob.matrix_parent_inverse = Matrix.Identity(4)

root.location = (0, 0, 0)
for f, z in [(1, 0.0), (A4A - 1, 0.0), (A4A, 1.35), (A4A + 22, 0.0),
             (A5A - 1, 0.0), (A5A, 0.55), (A5A + 16, 0.0),
             (LAST, 0.0)]:
    root.location = (0, 0, z)
    root.keyframe_insert("location", frame=f)

# hide the device during the cold open
vis(root, [(A2, LAST)])

# ---------------------------------------------------------------------------
# display UI overlays (parented to the device)
# ---------------------------------------------------------------------------
FONT_D = bpy.data.fonts.load(os.path.join(r"C:\Windows\Fonts", "bahnschrift.ttf"))
FONT_B = None
try:
    FONT_B = bpy.data.fonts.load(os.path.join(r"C:\Windows\Fonts", "segoeuib.ttf"))
except Exception:
    FONT_B = FONT_D

MAT_AMBER = make_mat("UI / Amber", srgb(255, 150, 50), rough=0.4,
                     emission=srgb(255, 146, 44), emission_strength=0.0)
MAT_AMBER_DIM = make_mat("UI / Amber Dim", srgb(220, 120, 40), rough=0.4,
                         emission=srgb(255, 132, 40), emission_strength=0.0)


def ui_text(name, body, size, loc, mat, spacing=1.02, extrude=0.004, font=None):
    bpy.ops.object.text_add(location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.name = name
    ob.data.body = body
    ob.data.size = size
    ob.data.extrude = extrude
    ob.data.space_character = spacing
    ob.data.align_x = 'CENTER'
    ob.data.align_y = 'CENTER'
    ob.data.font = font or FONT_D
    ob.rotation_euler = (math.pi / 2, 0, 0)   # face -Y, like the etched display
    ob.visible_shadow = False
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col_cine.objects.link(ob)
    ob.data.materials.append(mat)
    ob.parent = root
    ob.matrix_parent_inverse = Matrix.Identity(4)
    return ob


PZ = 6.72
YF = -1.358
ui_scan = ui_text("UI_Scan", "SCANNING", 0.105, (0, YF, PZ - 0.89),
                  bpy.data.materials["Emissive / Mint Dim"], spacing=1.6)
ui_bad_value = ui_text("UI_BadValue", "6.41", 0.64, (0, YF, PZ + 0.17), MAT_AMBER,
                       spacing=1.02)
ui_bad_verdict = ui_text("UI_BadVerdict", "DILUTED", 0.115, (0, YF, PZ - 0.89),
                         MAT_AMBER, spacing=1.55)
ui_bad_sub = ui_text("UI_BadSub", "WATER 14%", 0.06, (0, YF, PZ - 1.12), MAT_AMBER_DIM,
                     spacing=1.4)
ui_good_value = ui_text("UI_GoodValue", "6.72", 0.64, (0, YF, PZ + 0.17),
                        bpy.data.materials["Emissive / Mint"], spacing=1.02)

for ob in (ui_scan, ui_bad_value, ui_bad_verdict, ui_bad_sub, ui_good_value):
    ob.scale = (0, 0, 0)
    ob.keyframe_insert("scale", frame=1)

readout = bpy.data.objects["MG_Readout"]
fresh = bpy.data.objects["MG_Fresh"]

# ---------------------------------------------------------------------------
# taglines (camera-parented, so they always sit in the frame)
# ---------------------------------------------------------------------------
MAT_CARD = make_mat("Cine / Title", srgb(246, 242, 232), rough=0.35,
                    emission=srgb(255, 250, 240), emission_strength=0.0)
MAT_CARD_DIM = make_mat("Cine / Title Dim", srgb(150, 205, 195), rough=0.35,
                        emission=srgb(120, 230, 205), emission_strength=0.0)


def card_text(name, body, size, loc, mat, font=None, align='LEFT'):
    bpy.ops.object.text_add(location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.name = name
    ob.data.body = body
    ob.data.size = size
    ob.data.extrude = 0.0
    ob.data.align_x = align
    ob.data.align_y = 'CENTER'
    if font:
        ob.data.font = font
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col_cine.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


# ---------------------------------------------------------------------------
# visibility windows
# ---------------------------------------------------------------------------
DOCK = [bpy.data.objects["DK_Body"], bpy.data.objects["DK_LightRing"],
        bpy.data.objects["DK_USBC"]]
for ob in DOCK:
    vis(ob, [(A2, A4A - 1), (A6, LAST)])

vis(pool, [(1, A2 - 1)])
vis(table, [(A4A, A5B)])
vis(cupmilk, [(A4A, A5B)])
vis(cup, [(A4A, A5B)])

cap = bpy.data.objects["MG_ProtectiveCap"]
# cap: on for the open, lifted off during the reveal, back for the beauty beats
vis(cap, [(1, A4A - 1), (A6, A7A - 1), (A7C, LAST)])

# device display contents
vis(readout, [(1, A4A - 1), (A5B, LAST)])
vis(fresh, [(1, A4A - 1), (A5B, LAST)])
vis(ui_scan, [(A4A + 1, A4B + 12), (A5A + 1, A5A + 24)])
vis(ui_bad_value, [(A4B, A5B - 1)])
vis(ui_bad_verdict, [(A4B + 6, A5B - 1)])
vis(ui_bad_sub, [(A4B + 6, A5B - 1)])
vis(ui_good_value, [(A5B, LAST)])

# ---------------------------------------------------------------------------
# droplet + ripples (act 1)
# ---------------------------------------------------------------------------
for f, s in [(1, 0.0), (46, 0.0), (50, 0.6), (60, 1.8), (86, 1.8),
             (90, 2.7), (92, 3.4), (93, 0.0)]:
    drop.scale = (s, s, s * (0.8 if f > 86 else 1.4))
    drop.keyframe_insert("scale", frame=f)
for f, z in [(1, -3.30), (46, -3.35), (50, -3.42), (60, -3.60),
             (74, -3.95), (84, -4.40), (90, -4.66), (93, -4.66)]:
    drop.location = (0, 0, z)
    drop.keyframe_insert("location", frame=f)

for i, r in enumerate(ripples):
    base = 90 + i * 5
    key_scale(r, [(1, 0.0), (base - 1, 0.0), (base, 0.45),
                  (base + 14, 1.7 - i * 0.15), (A2 - 1, 3.0 + i * 0.5)], z=0.4)
    key_socket(bsdf_of(ripple_mats[i]).inputs["Alpha"],
               [(1, 0.0), (base - 1, 0.0), (base + 2, 0.8 - i * 0.2),
                (base + 30, 0.0), (A2 - 1, 0.0)])

# bubbles rise while the probe is in sample 1
for i, b in enumerate(bubbles):
    s0 = A4A + 4 + i * 3
    s1 = s0 + 26
    for f, s in [(1, 0.0), (s0 - 1, 0.0), (s0 + 2, 1.0), (s1 - 2, 1.0), (s1, 0.0)]:
        b.scale = (s, s, s)
        b.keyframe_insert("scale", frame=f)
    z0 = -4.25 + 0.05 * i
    for f, z in [(s0, z0), (s1, -2.85)]:
        b.location = (b.location.x, b.location.y, z)
        b.keyframe_insert("location", frame=f)

# ---------------------------------------------------------------------------
# display emission + halo
# ---------------------------------------------------------------------------
mint = bpy.data.materials["Emissive / Mint"]
mint_dim = bpy.data.materials["Emissive / Mint Dim"]
etch = bpy.data.materials["UI / Etched Light"]
amb = bpy.data.materials["Emissive / Mint Ambient"]
tipmat = bpy.data.materials["Emissive / Probe Tip"]

# the halo gets its own material so it can turn amber on a bad reading
halo = bpy.data.objects["MG_DisplayHalo"]
halo_mat = amb.copy()
halo_mat.name = "Emissive / Halo"
halo.data.materials[0] = halo_mat
hb = bsdf_of(halo_mat)
MINT_C = (*srgb(64, 235, 184), 1.0)
AMBER_C = (*srgb(255, 122, 34), 1.0)

key_socket(hb.inputs["Emission Strength"],
           [(1, 0.0), (A2, 0.0), (A2 + 3, 7.0), (A2 + 6, 1.2),
            (A2 + 9, 7.0), (A2 + 16, 4.8), (A4B, 7.5), (A5B - 1, 7.5),
            (A5B, 5.2), (A6, 5.0), (A6 + 8, 7.4), (A6 + 40, 5.6), (LAST, 6.0)])
for f, c in [(1, MINT_C), (A4B - 1, MINT_C), (A4B, AMBER_C),
             (A5B - 1, AMBER_C), (A5B, MINT_C), (LAST, MINT_C)]:
    hb.inputs["Emission Color"].default_value = c
    hb.inputs["Emission Color"].keyframe_insert("default_value", frame=f)

key_socket(bsdf_of(mint).inputs["Emission Strength"],
           [(1, 0.0), (A2, 0.0), (A2 + 4, 9.0), (A2 + 6, 0.8), (A2 + 9, 8.0),
            (A2 + 11, 2.0), (A2 + 15, 7.0), (A2 + 24, 5.8),
            (A4A, 5.8), (A5B, 6.4), (A6, 7.6), (LAST, 6.4)])
key_socket(bsdf_of(mint_dim).inputs["Emission Strength"],
           [(1, 0.0), (A2 + 8, 0.0), (A2 + 11, 3.8), (A2 + 13, 0.9),
            (A2 + 16, 3.4), (A2 + 22, 2.6), (A5B, 4.2), (A5B + 12, 3.4),
            (A6, 2.6), (LAST, 2.6)])
key_socket(bsdf_of(etch).inputs["Emission Strength"],
           [(1, 0.0), (A2 + 18, 0.0), (A2 + 24, 0.9), (LAST, 0.55)])
key_socket(bsdf_of(amb).inputs["Emission Strength"],
           [(1, 0.0), (A2, 0.0), (A2 + 3, 7.0), (A2 + 6, 1.2),
            (A2 + 9, 7.0), (A2 + 16, 4.8), (A6, 5.0), (A6 + 8, 7.4),
            (A6 + 40, 5.6), (LAST, 6.0)])
key_socket(bsdf_of(tipmat).inputs["Emission Strength"],
           [(1, 0.0), (A3, 0.0), (A3 + 34, 2.0), (A3 + 60, 12.0),
            (A4A, 14.0), (A5B, 9.0), (A6, 2.0), (LAST, 2.0)])

# amber glow only while the bad reading is up
key_socket(bsdf_of(MAT_AMBER).inputs["Emission Strength"],
           [(1, 0.0), (A4B, 6.5), (A4B + 8, 4.4), (A4B + 16, 6.8),
            (A5B - 1, 6.8), (A5B, 0.0), (LAST, 0.0)])
key_socket(bsdf_of(MAT_AMBER_DIM).inputs["Emission Strength"],
           [(1, 0.0), (A4B + 4, 3.2), (A5B - 1, 3.2), (A5B, 0.0), (LAST, 0.0)])
key_energy(amber, [(1, 0.0), (A4B, 240.0), (A5B - 1, 240.0), (A5B, 0.0),
                   (LAST, 0.0)])

halo = bpy.data.objects["MG_DisplayHalo"]
for f, s in [(1, 0.02), (A2 + 4, 0.02), (A2 + 12, 1.10), (A2 + 18, 1.0),
             (A5B, 1.0), (A5B + 4, 1.16), (A5B + 14, 1.0), (LAST, 1.0)]:
    halo.scale = (s, s, s)
    halo.keyframe_insert("scale", frame=f)

# ---------------------------------------------------------------------------
# lights across the acts
# ---------------------------------------------------------------------------
key_light = bpy.data.objects["Key_Softbox"]
rim_light = bpy.data.objects["Rim_Strip"]
fill_light = bpy.data.objects["Fill_Cool"]
top_light = bpy.data.objects["Top_Hair"]
bg_light = bpy.data.objects["Backdrop_Pool"]
K, R, F, T, B = (key_light.data.energy, rim_light.data.energy,
                 fill_light.data.energy, top_light.data.energy,
                 bg_light.data.energy)

key_energy(key_light, [(1, 0.30 * K), (A2 - 1, 0.26 * K), (A2, 0.05 * K),
                       (A2 + 14, 0.14 * K), (A2 + 40, 1.0 * K),
                       (A4A, 0.85 * K), (A4B, 0.6 * K), (A5A, 0.85 * K),
                       (A5B, 0.62 * K), (A6, 1.15 * K), (A6 + 20, 1.35 * K),
                       (A7A, 0.8 * K), (A7B, 1.0 * K), (A7C, 0.5 * K),
                       (A8, 1.0 * K), (LAST, 0.9 * K)])
key_energy(rim_light, [(1, 0.95 * R), (A2, 0.0), (A2 + 24, 0.35 * R),
                       (A2 + 48, 1.0 * R), (A4A, 0.9 * R),
                       (A4B, 0.55 * R), (A5B, 0.75 * R),
                       (A6, 1.35 * R), (A7A, 1.5 * R), (A7B, 1.1 * R),
                       (A7C, 1.9 * R), (A8, 1.15 * R), (LAST, 1.25 * R)])
key_energy(fill_light, [(1, 0.12 * F), (A2, 0.08 * F), (A2 + 34, 0.38 * F),
                        (A4A, 0.3 * F), (A4B, 0.16 * F), (A5B, 0.2 * F),
                        (A6, 0.4 * F), (A7A, 0.12 * F), (A7C, 0.1 * F),
                        (A8, 0.36 * F), (LAST, 0.34 * F)])
key_energy(top_light, [(1, 0.22 * T), (A2, 0.05 * T), (A2 + 40, 1.0 * T),
                       (A4A, 0.75 * T), (A4B, 0.2 * T), (A5B, 0.25 * T),
                       (A6, 1.05 * T), (A7A, 0.35 * T), (A7C, 0.25 * T),
                       (A8, 1.0 * T), (LAST, 0.95 * T)])
key_energy(bg_light, [(1, 0.25 * B), (A2, 0.22 * B), (A2 + 44, 0.45 * B),
                      (A4A, 0.4 * B), (A6, 0.5 * B), (A7C, 0.6 * B),
                      (A8, 0.48 * B), (LAST, 0.45 * B)])
key_energy(plo, [(1, 9000.0), (A2 - 1, 9000.0), (A2, 0.0), (LAST, 0.0)])
key_energy(mrim, [(1, 110000.0), (A2 - 1, 110000.0), (A2, 0.0),
                  (A7B, 0.0), (LAST, 0.0)])
key_energy(cuplight, [(1, 0.0), (A4A, 0.0), (A4A + 12, 900.0),
                      (A5B - 1, 700.0), (A5B, 0.0), (LAST, 0.0)])
key_energy(bglo, [(1, 2200.0), (LAST, 2200.0)])
key_energy(rs, [(1, 0.7 * 3200 * LF), (A6, 1.0 * 3200 * LF),
                (A7C, 1.4 * 3200 * LF), (LAST, 1.0 * 3200 * LF)])

# practicals follow the display
key_energy(pract, [(1, 0.0), (A2, 0.0), (A2 + 6, 55.0), (A2 + 14, 20.0),
                   (A2 + 30, 60.0), (A4B, 30.0), (A5B, 48.0), (A6, 62.0),
                   (LAST, 58.0)])

# sweeps
key_rig = bpy.data.objects["RIG_KeySweep"]
rim_rig = bpy.data.objects["RIG_RimSweep"]
for fr, ang in [(1, -2.4), (A2, -2.0), (A3, -0.6), (A4A, 0.4),
                (A5A, 1.6), (A6, -1.2), (A6 + 24, 3.4), (A7A, 2.2),
                (A8, 0.4), (LAST, -0.2)]:
    key_rig.rotation_euler.z = math.radians(ang)
    key_rig.keyframe_insert("rotation_euler", index=2, frame=fr)
for fr, ang in [(1, 2.0), (A2, 1.4), (A3, 0.2), (A4A, -0.8),
                (A5A, -1.8), (A6, 1.2), (A6 + 26, -3.2), (A7A, -2.0),
                (A8, 0.6), (LAST, 0.4)]:
    rim_rig.rotation_euler.z = math.radians(ang)
    rim_rig.keyframe_insert("rotation_euler", index=2, frame=fr)

# exposure: fade up at the open, fade down at the end
for f, v in [(1, -4.5), (10, -0.2), (16, 0.0), (940, 0.0), (LAST, -7.0)]:
    sc.view_settings.exposure = v
    sc.view_settings.keyframe_insert("exposure", frame=f)

# ---------------------------------------------------------------------------
# cap choreography
# ---------------------------------------------------------------------------
def cap_key(frame, loc, rot):
    cap.location = loc
    cap.rotation_euler = tuple(math.radians(a) for a in rot)
    cap.keyframe_insert("location", frame=frame)
    cap.keyframe_insert("rotation_euler", frame=frame)


cap_key(1, (0, 0, 0), (0, 0, 0))
cap_key(A3, (0, 0, 0), (0, 0, 0))
cap_key(A3 + 12, (0.1, -0.15, 0.35), (3, -3, -5))
cap_key(A3 + 30, (0.2, -0.35, 0.95), (8, -6, -12))
cap_key(A3 + 50, (0.3, -0.55, 1.65), (14, -10, -20))
cap_key(A3 + 75, (0.35, -0.7, 2.6), (20, -14, -28))
cap_key(A4A - 1, (0.35, -0.75, 3.4), (24, -17, -34))
cap_key(A6, (0, 0, 0), (0, 0, 0))
cap_key(LAST, (0, 0, 0), (0, 0, 0))

# ---------------------------------------------------------------------------
# cameras
# ---------------------------------------------------------------------------
def new_cam(name, lens, fstop, shift_x=0.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.sensor_fit = 'HORIZONTAL'
    cd.shift_x = shift_x
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = fstop
    cd.dof.aperture_blades = 7
    cd.clip_start = 0.2
    cd.clip_end = 10000.0
    ob = bpy.data.objects.new(name, cd)
    col_cine.objects.link(ob)
    tgt = bpy.data.objects.new(name + "_Focus", None)
    tgt.empty_display_size = 0.6
    col_cine.objects.link(tgt)
    cd.dof.focus_object = tgt
    return ob, tgt


def key_cam(cam, tgt, frame, az, el, dist, target, focus=None):
    place(cam, az, el, dist, target)
    cam.keyframe_insert("location", frame=frame)
    cam.keyframe_insert("rotation_euler", frame=frame)
    fp = target if focus is None else focus
    tgt.location = fp
    tgt.keyframe_insert("location", frame=frame)


shot_cams = []

# 01 drop
c1, t1 = new_cam("CAM_A1_Drop", 135.0, 2.0)
key_cam(c1, t1, 1, 26, 6, 21, (0, 0, -4.50))
key_cam(c1, t1, 60, 20, 5.5, 20, (0, 0, -4.52))
key_cam(c1, t1, A2 - 1, 12, 7, 32, (0, 0, -4.55))

# 02 boot
c2, t2 = new_cam("CAM_A2_Boot", 85.0, 5.6)
key_cam(c2, t2, A2, 10, 2, 44, (0, 0, 6.72), focus=(0, -1.35, 6.72))
key_cam(c2, t2, A2 + 40, 15, 4, 78, (0, 0, 3.4))
key_cam(c2, t2, A3 - 1, 19, 6, 96, (0, 0, 2.4))

# 03 reveal
c3, t3 = new_cam("CAM_A3_Reveal", 135.0, 2.8)
key_cam(c3, t3, A3, -12, 0, 50, (0, 0, -2.45),
        focus=(0, 0, -1.9))
key_cam(c3, t3, A3 + 70, -8, 0, 46, (0, 0, -2.5))
key_cam(c3, t3, A4A - 1, -4, 0, 42, (0, 0, -2.5))
t3.location = (0, 0, -1.9)
t3.keyframe_insert("location", frame=A3 + 40)
t3.location = (0, 0, -3.35)
t3.keyframe_insert("location", frame=A3 + 80)

# 04a dip, sample one
c4a, t4a = new_cam("CAM_A4_Dip", 135.0, 2.8)
key_cam(c4a, t4a, A4A, 24, 10, 38, (0, 0, -3.05))
key_cam(c4a, t4a, A4A + 40, 20, 8, 34, (0, 0, -3.1))

# 04b display, bad
c4b, t4b = new_cam("CAM_A4_Display", 135.0, 2.8)
key_cam(c4b, t4b, A4B, 11, 3, 34, (0, 0, 6.55))
key_cam(c4b, t4b, A5A - 1, 7, 2, 31, (0, 0, 6.6))

# 05a dip, sample two
c5a, t5a = new_cam("CAM_A5_Dip", 135.0, 2.8)
key_cam(c5a, t5a, A5A, -22, 9, 36, (0, 0, -3.05))
key_cam(c5a, t5a, A5B - 1, -18, 7, 32, (0, 0, -3.1))

# 05b display, good
c5b, t5b = new_cam("CAM_A5_Display", 135.0, 2.8)
key_cam(c5b, t5b, A5B, -9, 2, 32, (0, 0, 6.55))
key_cam(c5b, t5b, A6 - 1, -5, 1, 29, (0, 0, 6.6))

# 06 orbit
c6, t6 = new_cam("CAM_A6_Orbit", 85.0, 8.0)
key_cam(c6, t6, A6, 28, 3, 108, (0, 0, 1.9))
key_cam(c6, t6, A6 + 50, 8, 9, 98, (0, 0, 2.3))
key_cam(c6, t6, A7A - 1, -10, 6, 92, (0, 0, 2.1))

# 07a collar macro
c7a, t7a = new_cam("CAM_A7_Collar", 135.0, 2.2)
key_cam(c7a, t7a, A7A, 21, -12, 15.5, (0, 0, -1.15))
key_cam(c7a, t7a, A7B - 1, 14, -8, 13.5, (0, 0, -1.3))

# 07b dock ring
c7b, t7b = new_cam("CAM_A7_Dock", 135.0, 2.4)
key_cam(c7b, t7b, A7B, 24, 26, 17, (0, 0, -3.5))
key_cam(c7b, t7b, A7C - 1, 16, 20, 15, (0, 0, -3.6))

# 07c silhouette
c7c, t7c = new_cam("CAM_A7_Silhouette", 85.0, 6.0)
key_cam(c7c, t7c, A7C, -44, 10, 82, (0, 0, 3.0))
key_cam(c7c, t7c, A8 - 1, -36, 8, 78, (0, 0, 3.2))

# 08 lockup
c8, t8 = new_cam("CAM_A8_Lockup", 85.0, 8.0, shift_x=0.20)
key_cam(c8, t8, A8, 10, 4, 96, (0, 0, 2.6))
key_cam(c8, t8, LAST, 7, 3, 108, (0, 0, 2.9))

shots = [(1, c1, "S1_DROP"), (A2, c2, "S2_BOOT"), (A3, c3, "S3_REVEAL"),
         (A4A, c4a, "S4_DIP"), (A4B, c4b, "S5_BAD"), (A5A, c5a, "S6_DIP2"),
         (A5B, c5b, "S7_GOOD"), (A6, c6, "S8_ORBIT"), (A7A, c7a, "S9_COLLAR"),
         (A7B, c7b, "S10_DOCK"), (A7C, c7c, "S11_SILHOUETTE"),
         (A8, c8, "S12_LOCKUP")]
for frame, cam, nm in shots:
    m = sc.timeline_markers.new(nm, frame=frame)
    m.camera = cam

# ---------------------------------------------------------------------------
# end card taglines (children of the lockup camera)
# ---------------------------------------------------------------------------
CAM_W, CAM_H = 36.0, 36.0 * 380.0 / 900.0


def make_line(name, body, size, x, y, mat, appear, font=None):
    ob = card_text(name, body, size, (x, y, -100.0), mat, font=font)
    ob.parent = c8
    ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.location = (x, y, -100.0)
    ob.rotation_euler = (0, 0, 0)
    ob.scale = (0, 0, 0)
    ob.keyframe_insert("scale", frame=1)
    ob.keyframe_insert("scale", frame=appear - 1)
    ob.scale = (1, 1, 1)
    ob.keyframe_insert("scale", frame=appear)
    for fc in fcurves_of(ob):
        if fc.data_path == "scale":
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'
    return ob


line1 = make_line("END_Line1", "ONE DIP.", 2.2, 5.5, 4.2, MAT_CARD, A8 + 14)
line2 = make_line("END_Line2", "EIGHT SECONDS.", 2.2, 5.5, 1.2, MAT_CARD, A8 + 30)
line3 = make_line("END_Line3", "KNOW YOUR MILK.", 3.4, 5.5, -3.4, MAT_CARD, A8 + 50,
                  font=FONT_B)
line4 = make_line("END_Brand", "MILKGUARD", 1.1, 5.5, -6.3, MAT_CARD_DIM, A8 + 62,
                  font=FONT_B)

key_socket(bsdf_of(MAT_CARD).inputs["Emission Strength"],
           [(1, 0.0), (A8 + 13, 0.0), (A8 + 20, 1.0), (LAST, 1.15)])
key_socket(bsdf_of(MAT_CARD_DIM).inputs["Emission Strength"],
           [(1, 0.0), (A8 + 61, 0.0), (A8 + 68, 1.0), (LAST, 1.1)])

# ---------------------------------------------------------------------------
# render setup
# ---------------------------------------------------------------------------
sc.render.engine = 'CYCLES'
sc.cycles.device = 'GPU'
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = 'OPTIX'
prefs.get_devices()
for d in prefs.devices:
    d.use = (d.type == 'OPTIX')
sc.cycles.samples = 10 if not TEST else 8
sc.cycles.use_denoising = True
sc.cycles.denoiser = 'OPENIMAGEDENOISE'
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = 0.05
sc.cycles.max_bounces = 8
sc.cycles.transmission_bounces = 8
sc.cycles.transparent_max_bounces = 8
sc.cycles.caustics_reflective = False
sc.cycles.caustics_refractive = False

sc.render.use_motion_blur = True
sc.render.motion_blur_shutter = 0.35
sc.render.use_persistent_data = True
sc.render.use_compositing = True
sc.view_settings.view_transform = 'AgX'
try:
    sc.view_settings.look = "AgX - Punchy"
except Exception:
    pass

try:
    ng = sc.compositing_node_group
    bloom = None
    out_node = None
    for n in list(ng.nodes):
        if n.bl_idname == "CompositorNodeGlare":
            bloom = n
        elif n.bl_idname == "NodeGroupOutput":
            out_node = n
    if bloom:
        bloom.inputs["Size"].default_value = 0.45
        bloom.inputs["Strength"].default_value = 0.5
    if bloom and out_node:
        g2 = ng.nodes.new("CompositorNodeGlare")
        g2.location = (-220, -260)
        try:
            g2.inputs["Type"].default_value = 'Streaks'
            g2.inputs["Quality"].default_value = 'High'
            g2.inputs["Threshold"].default_value = 1.4
            g2.inputs["Strength"].default_value = 0.12
            if "Streaks" in g2.inputs:
                g2.inputs["Streaks"].default_value = 2
        except Exception as e:
            print("streak inputs:", e)
            g2 = None
        if g2:
            for l in list(out_node.inputs["Image"].links):
                ng.links.remove(l)
            ng.links.new(bloom.outputs["Image"], g2.inputs["Image"])
            ng.links.new(g2.outputs["Image"], out_node.inputs["Image"])
except Exception as e:
    print("glare tweak skipped:", e)

sc.render.resolution_percentage = 100
sc.render.fps = FPS
sc.frame_start = 1
sc.frame_end = LAST
sc.frame_set(1)
sc.camera = c1

sc.render.image_settings.media_type = 'IMAGE'
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "MILKGUARD_COMMERCIAL.blend"))
print("COMMERCIAL SCENE SAVED")

# ---------------------------------------------------------------------------
# stills
# ---------------------------------------------------------------------------
if TEST:
    frames = [(55, c1, "a1_drop"), (100, c1, "a1_ripple"),
              (A2 + 20, c2, "a2_boot"), (A2 + 70, c2, "a2_wide"),
              (A3 + 30, c3, "a3_cap"), (A3 + 95, c3, "a3_probe"),
              (A4A + 26, c4a, "a4_dip"), (A4B + 20, c4b, "a4_bad"),
              (A5A + 20, c5a, "a5_dip2"), (A5B + 18, c5b, "a5_good"),
              (A6 + 40, c6, "a6_orbit"), (A7A + 8, c7a, "a7_collar"),
              (A7B + 8, c7b, "a7_dock"), (A7C + 8, c7c, "a7_sil"),
              (A8 + 70, c8, "a8_lockup")]
    sc.render.resolution_x = 512
    sc.render.resolution_y = 216
    sc.cycles.samples = 8
    for f, cam, nm in frames:
        sc.frame_set(f)
        sc.camera = cam
        sc.render.filepath = os.path.join(RD, "com_test_%s.png" % nm)
        bpy.ops.render.render(write_still=True)
        print("WROTE", sc.render.filepath)
    print("TEST DONE")

# ---------------------------------------------------------------------------
# final
# ---------------------------------------------------------------------------
if RENDER:
    sc.render.resolution_x = 900
    sc.render.resolution_y = 380
    sc.cycles.samples = 8
    sc.cycles.adaptive_threshold = 0.06
    sc.frame_set(1)
    sc.render.image_settings.media_type = 'VIDEO'
    sc.render.image_settings.file_format = 'FFMPEG'
    sc.render.ffmpeg.format = 'MPEG4'
    sc.render.ffmpeg.codec = 'H264'
    sc.render.ffmpeg.constant_rate_factor = 'HIGH'
    sc.render.ffmpeg.ffmpeg_preset = 'GOOD'
    sc.render.ffmpeg.audio_codec = 'NONE'
    sc.render.filepath = os.path.join(RD, "MILKGUARD_commercial.mp4")
    bpy.ops.render.render(animation=True)
    print("COMMERCIAL DONE")
