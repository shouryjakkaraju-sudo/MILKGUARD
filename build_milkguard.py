"""
MILKGUARD — compact dairy adulteration analyzer (pH sensor)
Procedural Blender model, studio stills + hero animation.

Run:
  blender -b -P build_milkguard.py -- --preview
  blender -b -P build_milkguard.py -- --stills
  blender -b -P build_milkguard.py -- --anim
  blender -b -P build_milkguard.py -- --all
"""

import bpy
import bmesh
import math
import os
import sys
from mathutils import Vector

# ----------------------------------------------------------------------------
# config
# ----------------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PREVIEW = "--preview" in ARGS
DO_STILLS = "--stills" in ARGS or "--all" in ARGS or PREVIEW
DO_ANIM = "--anim" in ARGS or "--all" in ARGS
RENDER_DIR = os.path.join(HERE, "renders")
os.makedirs(RENDER_DIR, exist_ok=True)

FONT_DIR = r"C:\Windows\Fonts"
FONT_DISPLAY = os.path.join(FONT_DIR, "bahnschrift.ttf")
FONT_BRAND = os.path.join(FONT_DIR, "segoeuib.ttf")

FPS = 24
LAST = 192          # 8 s loop (frame 193 == frame 1)

# light strength multiplier: scene is modelled in cm but light physics is in m
LF = 250.0


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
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
             transmission=0.0, bump=0.0, bump_scale=300.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    set_input(bsdf, "Base Color", (*base, 1.0))
    set_input(bsdf, "Metallic", metallic)
    set_input(bsdf, "Roughness", rough)
    set_input(bsdf, "IOR", ior)
    set_input(bsdf, "Coat Weight", coat)
    set_input(bsdf, "Coat Roughness", coat_rough)
    set_input(bsdf, "Transmission Weight", transmission)
    if emission is not None:
        set_input(bsdf, "Emission Color", (*emission, 1.0))
        set_input(bsdf, "Emission Strength", emission_strength)
    if bump > 0.0:
        nt = m.node_tree
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.location = (-600, -200)
        tex.inputs["Scale"].default_value = bump_scale
        tex.inputs["Detail"].default_value = 5.0
        tex.inputs["Roughness"].default_value = 0.55
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.location = (-350, -200)
        bmp.inputs["Strength"].default_value = bump
        bmp.inputs["Distance"].default_value = 0.01
        nt.links.new(tex.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def smooth(obj, angle=35.0):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()
    try:
        bpy.ops.object.shade_auto_smooth(angle=math.radians(angle))
    except Exception:
        pass
    obj.select_set(False)


def bevel(obj, width, segments=6, angle=30.0, harden=True):
    m = obj.modifiers.new("Bevel", 'BEVEL')
    m.width = width
    m.segments = segments
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    m.harden_normals = harden
    m.miter_outer = 'MITER_ARC'
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=m.name)


def superellipse(n, a, b, power):
    pts = []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        x = a * math.copysign(abs(c) ** (2.0 / power), c)
        y = b * math.copysign(abs(s) ** (2.0 / power), s)
        pts.append((x, y))
    return pts


def mesh_from_rings(name, rings, mat, coll, cap_start=True, cap_end=True):
    bm = bmesh.new()
    vrings = []
    for ring in rings:
        vrings.append([bm.verts.new(p) for p in ring])
    n = len(rings[0])
    for i in range(len(vrings) - 1):
        r0, r1 = vrings[i], vrings[i + 1]
        for j in range(n):
            bm.faces.new((r0[j], r0[(j + 1) % n], r1[(j + 1) % n], r1[j]))
    if cap_start:
        bm.faces.new(list(reversed(vrings[0])))
    if cap_end:
        bm.faces.new(vrings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat:
        over = ob.modifiers.new("WeightedNormal", 'WEIGHTED_NORMAL')
        over.keep_sharp = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=over.name)
        ob.data.materials.append(mat)
    return ob


def body_ring(n, sx, sy, z, power=7.5, a=1.95, b=1.25):
    pts = []
    for (x, y) in superellipse(n, a, b, power):
        pts.append((x * sx, y * sy, z))
    return pts


def morph_ring(n, r, u, z, a=1.95, b=1.25, power=7.5, sx=0.82):
    pts = []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        xs = a * sx * math.copysign(abs(c) ** (2.0 / power), c)
        ys = b * sx * math.copysign(abs(s) ** (2.0 / power), s)
        xc, yc = r * c, r * s
        pts.append((xs * (1 - u) + xc * u, ys * (1 - u) + yc * u, z))
    return pts


def circle_ring(n, r, z, flare=0.0, flutes=0):
    pts = []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        rr = r * (1.0 + flare * math.cos(flutes * t)) if flutes else r
        pts.append((rr * math.cos(t), rr * math.sin(t), z))
    return pts


def rounded_box(name, dims, loc, mat, coll, radius=0.1, segments=6, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (dims[0], dims[1], dims[2])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    coll.objects.link(ob)
    bevel(ob, radius, segments)
    ob.data.materials.append(mat)
    ob.data.name = name
    smooth(ob, 30)
    return ob


def add_text(name, body, size, loc, mat, coll, font=None, extrude=0.008,
             spacing=1.0, rot=(math.pi / 2, 0, 0), align_y='CENTER'):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.align_x = 'CENTER'
    cu.align_y = align_y
    cu.space_character = spacing
    cu.resolution_u = 8
    if font and os.path.exists(font):
        try:
            cu.font = bpy.data.fonts.load(font)
        except Exception:
            pass
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target='MESH')
    ob = bpy.context.active_object
    ob.data.materials.append(mat)
    ob.data.name = name
    ob.visible_shadow = False
    smooth(ob, 30)
    return ob


def aim(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def add_area(name, loc, target, power, size, color=(1, 1, 1), shape='SQUARE',
             size_y=None, coll=None):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = power
    ld.shape = shape
    ld.size = size
    if size_y is not None:
        ld.size_y = size_y
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    coll.objects.link(ob)
    ob.location = loc
    aim(ob, target)
    return ob


def keyframe_socket(socket, frames_values):
    for f, v in frames_values:
        socket.default_value = v
        socket.keyframe_insert("default_value", frame=f)


# ----------------------------------------------------------------------------
# scene reset
# ----------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.01

col_dev = bpy.data.collections.new("MILKGUARD / Device")
col_dock = bpy.data.collections.new("MILKGUARD / Dock")
col_studio = bpy.data.collections.new("Studio")
for c in (col_dev, col_dock, col_studio):
    scene.collection.children.link(c)


# ----------------------------------------------------------------------------
# materials
# ----------------------------------------------------------------------------
MAT_BODY = make_mat("Body / Soft-touch Cream", srgb(236, 231, 221), rough=0.42,
                    coat=0.3, coat_rough=0.22, bump=0.02, bump_scale=650)
MAT_GRAPHITE = make_mat("Graphite", srgb(40, 42, 47), metallic=0.2, rough=0.4,
                        coat=0.3)
MAT_TEAL = make_mat("Teal / Anodized", srgb(10, 128, 117), metallic=0.85,
                    rough=0.24, coat=0.7, coat_rough=0.05)
MAT_STEEL = make_mat("Stainless Steel", srgb(200, 203, 207), metallic=1.0,
                     rough=0.2)
MAT_STEEL_BRUSH = make_mat("Brushed Steel", srgb(174, 177, 182), metallic=1.0,
                           rough=0.31, bump=0.03, bump_scale=900)
MAT_STEEL_DARK = make_mat("Dock / Dark Metal", srgb(46, 50, 56), metallic=1.0,
                          rough=0.3, bump=0.02, bump_scale=500)
MAT_GLASS_PANEL = make_mat("Glass / Smoked Black", srgb(11, 13, 16),
                           rough=0.05, ior=1.52, coat=1.0, coat_rough=0.02)
MAT_GLASS_CAP = make_mat("Glass / Smoked Cap", (0.25, 0.52, 0.48),
                         rough=0.06, ior=1.46, transmission=0.97, coat=0.8,
                         coat_rough=0.03)
MAT_PROBE = make_mat("Probe / pH Glass", srgb(198, 230, 210),
                     rough=0.03, ior=1.5, transmission=0.9,
                     emission=srgb(40, 70, 55), emission_strength=0.03)
MAT_EMIT_MINT = make_mat("Emissive / Mint", srgb(70, 245, 190),
                         emission=srgb(70, 245, 190), emission_strength=6.0)
MAT_EMIT_GLOW = make_mat("Emissive / Mint Ambient", srgb(64, 235, 184),
                         emission=srgb(64, 235, 184), emission_strength=4.0)
MAT_EMIT_DIM = make_mat("Emissive / Mint Dim", srgb(48, 176, 140),
                        emission=srgb(48, 176, 140), emission_strength=2.4)
MAT_PROBE_TIP = make_mat("Emissive / Probe Tip", srgb(70, 245, 190),
                         emission=srgb(70, 245, 190), emission_strength=0.0)
MAT_UI = make_mat("UI / Etched Light", srgb(196, 208, 206), metallic=0.1,
                  rough=0.28, emission=srgb(150, 175, 170), emission_strength=0.55)
MAT_SEAM = make_mat("Body / Seam Shadow", srgb(196, 191, 181), rough=0.5)
MAT_SCREEN = make_mat("Screen / Deep Glass", srgb(7, 10, 11),
                      rough=0.04, ior=1.5, coat=1.0, coat_rough=0.02)
MAT_BLACK = make_mat("Black / Port", srgb(8, 9, 11), rough=0.5)
MAT_BACKDROP = make_mat("Studio / Cyc", srgb(10, 11, 14), rough=0.3)

N = 160

# ----------------------------------------------------------------------------
# DEVICE — body
# ----------------------------------------------------------------------------
stations = [
    (0.00, 0.820), (0.08, 0.878), (0.20, 0.930), (0.38, 0.968),
    (0.62, 0.990), (1.00, 1.000), (1.80, 1.002), (3.00, 1.005),
    (4.50, 1.005), (6.40, 1.002), (8.20, 0.996), (9.20, 0.988),
    (9.70, 0.972), (9.95, 0.945), (10.09, 0.905), (10.17, 0.850),
    (10.20, 0.790),
]
body = mesh_from_rings("MG_Body",
                       [body_ring(N, s, s, z) for (z, s) in stations],
                       MAT_BODY, col_dev)
smooth(body, 55)

seam = mesh_from_rings("MG_Seam", [
    body_ring(N, 1.0015, 1.0015, 2.875),
    body_ring(N, 1.0045, 1.0045, 2.893),
    body_ring(N, 1.0045, 1.0045, 2.917),
    body_ring(N, 1.0015, 1.0015, 2.935),
], MAT_SEAM, col_dev)
smooth(seam, 50)

# ----------------------------------------------------------------------------
# DEVICE — front glass panel + display
# ----------------------------------------------------------------------------
PANEL_Z = 6.72
panel = rounded_box("MG_FrontPanel", (3.16, 0.34, 4.64),
                    (0.0, -1.165, PANEL_Z), MAT_GLASS_PANEL, col_dev,
                    radius=0.16, segments=8)

bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.16, depth=0.02,
                                    location=(0, -1.334, PANEL_Z),
                                    rotation=(math.pi / 2, 0, 0))
disp = bpy.context.active_object
disp.name = "MG_DisplayGlass"
disp.data.name = "MG_DisplayGlass"
for c in list(disp.users_collection):
    c.objects.unlink(disp)
col_dev.objects.link(disp)
disp.data.materials.append(MAT_SCREEN)
smooth(disp, 40)

bpy.ops.mesh.primitive_torus_add(major_radius=1.20, minor_radius=0.022,
                                 major_segments=128, minor_segments=16,
                                 location=(0, -1.344, PANEL_Z),
                                 rotation=(math.pi / 2, 0, 0))
halo = bpy.context.active_object
halo.name = "MG_DisplayHalo"
halo.data.name = "MG_DisplayHalo"
for c in list(halo.users_collection):
    c.objects.unlink(halo)
col_dev.objects.link(halo)
halo.data.materials.append(MAT_EMIT_GLOW)
smooth(halo, 55)

add_text("MG_Readout", "6.72", 0.64, (0, -1.356, PANEL_Z + 0.17), MAT_EMIT_MINT,
         col_dev, font=FONT_DISPLAY, extrude=0.004, spacing=1.02)
add_text("MG_Unit", "pH", 0.24, (0, -1.354, PANEL_Z - 0.60), MAT_EMIT_DIM,
         col_dev, font=FONT_DISPLAY, extrude=0.003, spacing=1.35)
add_text("MG_Fresh", "PURE MILK", 0.105, (0, -1.352, PANEL_Z - 0.89),
         MAT_EMIT_DIM, col_dev, font=FONT_DISPLAY, extrude=0.002, spacing=1.7)

add_text("MG_PanelBrand", "MILKGUARD", 0.19, (0, -1.352, PANEL_Z - 1.73),
         MAT_UI, col_dev, font=FONT_BRAND, extrude=0.003, spacing=1.45)
add_text("MG_PanelSub", "SMART pH ANALYZER", 0.080,
         (0, -1.351, PANEL_Z - 1.96), MAT_UI, col_dev, font=FONT_DISPLAY,
         extrude=0.002, spacing=1.7)

# ----------------------------------------------------------------------------
# DEVICE — branding + details
# ----------------------------------------------------------------------------
add_text("MG_Brand", "MILKGUARD", 0.36, (0, -1.268, 3.56), MAT_GRAPHITE,
         col_dev, font=FONT_BRAND, extrude=0.008, spacing=1.25)
add_text("MG_Descriptor", "DAIRY ADULTERATION ANALYZER", 0.12,
         (0, -1.263, 3.18), MAT_GRAPHITE, col_dev, font=FONT_DISPLAY,
         extrude=0.003, spacing=1.5)

bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.085, depth=0.035,
                                    location=(0, -1.238, 9.46),
                                    rotation=(math.pi / 2, 0, 0))
led = bpy.context.active_object
led.name = "MG_LED"
led.data.name = "MG_LED"
for c in list(led.users_collection):
    c.objects.unlink(led)
col_dev.objects.link(led)
led.data.materials.append(MAT_EMIT_GLOW)
smooth(led, 40)

rounded_box("MG_PowerButton", (0.24, 0.82, 1.55), (1.935, -0.10, 8.42),
            MAT_GRAPHITE, col_dev, radius=0.10, segments=6)

# ----------------------------------------------------------------------------
# DEVICE — bottom assembly
# ----------------------------------------------------------------------------
bumper = mesh_from_rings("MG_AccentBumper", [
    body_ring(N, 0.826, 0.826, -0.20),
    body_ring(N, 0.860, 0.860, -0.08),
    body_ring(N, 0.868, 0.868, 0.00),
    body_ring(N, 0.860, 0.860, 0.07),
    body_ring(N, 0.826, 0.826, 0.16),
], MAT_TEAL, col_dev)
smooth(bumper, 50)

adapter_rings = []
steps = 14
for i in range(steps + 1):
    f = i / steps
    z = -0.12 - f * 1.06
    u = f * f * (3 - 2 * f)
    r = 1.00 - 0.02 * f
    adapter_rings.append(morph_ring(N, r, min(u * 1.25, 1.0), z))
adapter_rings += [
    circle_ring(N, 0.985, -1.20),
    circle_ring(N, 0.955, -1.26),
    circle_ring(N, 0.870, -1.31),
    circle_ring(N, 0.700, -1.35),
    circle_ring(N, 0.430, -1.375),
]
adapter = mesh_from_rings("MG_SensorCollar", adapter_rings, MAT_STEEL_BRUSH,
                          col_dev)
smooth(adapter, 45)

kring = mesh_from_rings("MG_CollarKnurl", [
    circle_ring(N, 0.975, -1.25, flare=0.012, flutes=52),
    circle_ring(N, 0.992, -1.21, flare=0.012, flutes=52),
    circle_ring(N, 0.992, -0.98, flare=0.012, flutes=52),
    circle_ring(N, 0.968, -0.94, flare=0.012, flutes=52),
], MAT_STEEL, col_dev)
smooth(kring, 40)

# ----------------------------------------------------------------------------
# DEVICE — pH probe + cap
# ----------------------------------------------------------------------------
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.235, depth=2.45,
                                    location=(0, 0, -2.10))
shaft = bpy.context.active_object
shaft.name = "MG_ProbeShaft"
shaft.data.name = "MG_ProbeShaft"
for c in list(shaft.users_collection):
    c.objects.unlink(shaft)
col_dev.objects.link(shaft)
shaft.data.materials.append(MAT_STEEL)
smooth(shaft, 40)

bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=48, radius=0.305,
                                     location=(0, 0, -3.44))
bulb = bpy.context.active_object
bulb.name = "MG_ProbeBulb"
bulb.data.name = "MG_ProbeBulb"
bulb.scale = (1.0, 1.0, 1.12)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
for c in list(bulb.users_collection):
    c.objects.unlink(bulb)
col_dev.objects.link(bulb)
bulb.data.materials.append(MAT_PROBE)
smooth(bulb, 55)

probe_ring = mesh_from_rings("MG_ProbeRing", [
    circle_ring(64, 0.262, -2.78), circle_ring(64, 0.278, -2.72),
    circle_ring(64, 0.278, -2.64), circle_ring(64, 0.262, -2.58),
], MAT_STEEL, col_dev)
smooth(probe_ring, 45)

bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=0.065,
                                     location=(0, 0, -3.62))
tip = bpy.context.active_object
tip.name = "MG_ProbeTipGlow"
tip.data.name = "MG_ProbeTipGlow"
for c in list(tip.users_collection):
    c.objects.unlink(tip)
col_dev.objects.link(tip)
tip.data.materials.append(MAT_PROBE_TIP)
smooth(tip, 50)

CAP_TOP = -1.22
cap_rings = [
    circle_ring(96, 0.720, CAP_TOP),
    circle_ring(96, 0.738, CAP_TOP + 0.10),
    circle_ring(96, 0.738, -2.90),
    circle_ring(96, 0.724, -3.34),
    circle_ring(96, 0.700, -3.50),
    circle_ring(96, 0.645, -3.63),
    circle_ring(96, 0.552, -3.74),
    circle_ring(96, 0.412, -3.82),
    circle_ring(96, 0.246, -3.865),
    circle_ring(96, 0.000, -3.88),
]
cap = mesh_from_rings("MG_ProtectiveCap", cap_rings, MAT_GLASS_CAP, col_dev,
                      cap_start=False, cap_end=False)
solid = cap.modifiers.new("Solidify", 'SOLIDIFY')
solid.thickness = 0.048
solid.offset = -1.0
solid.use_rim = True
bpy.context.view_layer.objects.active = cap
bpy.ops.object.modifier_apply(modifier=solid.name)
smooth(cap, 35)

capband = mesh_from_rings("MG_CapBand", [
    circle_ring(96, 0.742, -1.36), circle_ring(96, 0.748, -1.33),
    circle_ring(96, 0.748, -1.16), circle_ring(96, 0.736, -1.13),
], MAT_STEEL, col_dev)
smooth(capband, 45)
capband.parent = cap

# ----------------------------------------------------------------------------
# DOCK
# ----------------------------------------------------------------------------
DOCK_TOP = -3.93
dock = mesh_from_rings("DK_Body", [
    circle_ring(160, 2.02, -4.86),
    circle_ring(160, 2.16, -4.84),
    circle_ring(160, 2.20, -4.78),
    circle_ring(160, 2.20, -4.05),
    circle_ring(160, 2.16, -4.00),
    circle_ring(160, 2.06, -3.96),
    circle_ring(160, 1.80, -3.945),
    circle_ring(160, 1.30, -3.955),
    circle_ring(160, 1.10, -3.975),
    circle_ring(160, 1.05, -3.985),
], MAT_STEEL_DARK, col_dock)
smooth(dock, 40)

bpy.ops.mesh.primitive_torus_add(major_radius=1.62, minor_radius=0.032,
                                 major_segments=160, minor_segments=16,
                                 location=(0, 0, DOCK_TOP + 0.012))
dockled = bpy.context.active_object
dockled.name = "DK_LightRing"
dockled.data.name = "DK_LightRing"
for c in list(dockled.users_collection):
    c.objects.unlink(dockled)
col_dock.objects.link(dockled)
dockled.data.materials.append(MAT_EMIT_GLOW)
smooth(dockled, 55)

rounded_box("DK_USBC", (0.05, 0.52, 0.17), (2.185, 0.0, -4.42),
            MAT_BLACK, col_dock, radius=0.055, segments=5)

# ----------------------------------------------------------------------------
# studio
# ----------------------------------------------------------------------------
prof = []
for i in range(24):
    prof.append((-150 + (i / 23) * 180, -4.86))
prof.append((30, -4.86))
arc_c = (30.0, 17.6)
for i in range(1, 25):
    a = (math.pi / 2) * i / 24
    prof.append((arc_c[0] + math.sin(a) * 22.4, arc_c[1] - math.cos(a) * 22.4))
prof.append((52.4, 90.0))

bm = bmesh.new()
left = [bm.verts.new((-160, y, z)) for (y, z) in prof]
right = [bm.verts.new((160, y, z)) for (y, z) in prof]
for i in range(len(prof) - 1):
    bm.faces.new((left[i], left[i + 1], right[i + 1], right[i]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
cyc_me = bpy.data.meshes.new("Studio_Cyc")
bm.to_mesh(cyc_me)
bm.free()
cyc = bpy.data.objects.new("Studio_Cyc", cyc_me)
col_studio.objects.link(cyc)
cyc.data.materials.append(MAT_BACKDROP)
smooth(cyc, 40)

# aim rigs (for animated light sweeps)
def add_rig(name, loc):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 5
    col_studio.objects.link(e)
    e.location = loc
    return e


key_rig = add_rig("RIG_KeySweep", (0, 0, 2))
rim_rig = add_rig("RIG_RimSweep", (0, 0, 3))

key = add_area("Key_Softbox", (-58, -60, 56), (0, 0, 2.0), 2600 * LF, 55,
               color=(1.0, 0.965, 0.91), coll=col_studio)
key.parent = key_rig
key.matrix_parent_inverse = key_rig.matrix_world.inverted()

add_area("Fill_Cool", (66, -52, 14), (0, 0, 2.0), 250 * LF, 70,
         color=(0.78, 0.89, 1.0), coll=col_studio)

rim = add_area("Rim_Strip", (18, 56, 44), (0, 0, 2.0), 7000 * LF, 26,
               color=(0.84, 1.0, 0.96), shape='RECTANGLE', size_y=120,
               coll=col_studio)
rim.parent = rim_rig
rim.matrix_parent_inverse = rim_rig.matrix_world.inverted()

add_area("Top_Hair", (0, -6, 72), (0, 0, 3.0), 1000 * LF, 40,
         color=(1.0, 0.99, 0.96), coll=col_studio)
add_area("Backdrop_Pool", (0, 30, 34), (0, 0, 7.0), 180 * LF, 45,
         color=(0.66, 0.86, 1.0), coll=col_studio)

world = bpy.data.worlds.new("Studio_World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (*srgb(11, 13, 16), 1.0)
bg.inputs[1].default_value = 0.12

# ----------------------------------------------------------------------------
# cameras
# ----------------------------------------------------------------------------
def add_camera(name, loc, target, lens, fstop=8.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = fstop
    ob = bpy.data.objects.new(name, cd)
    col_studio.objects.link(ob)
    ob.location = loc
    aim(ob, target)
    tgt = bpy.data.objects.new(name + "_Focus", None)
    tgt.empty_display_size = 0.5
    col_studio.objects.link(tgt)
    tgt.location = target
    cd.dof.focus_object = tgt
    return ob


def place_cam(cam, azimuth, elevation, dist, target):
    az = math.radians(azimuth)
    el = math.radians(elevation)
    cam.location = (
        target[0] + math.sin(az) * math.cos(el) * dist,
        target[1] - math.cos(az) * math.cos(el) * dist,
        target[2] + math.sin(el) * dist,
    )
    aim(cam, target)
    focus = cam.data.dof.focus_object
    if focus:
        focus.location = target


cam_hero = add_camera("CAM_Hero", (0, -1, 0), (0, 0, 1.9), 105, 6.3)
cam_front = add_camera("CAM_Front", (0, -1, 0), (0, 0, 5.5), 120, 5.6)
cam_macro = add_camera("CAM_Macro", (0, -1, 0), (0, 0, -2.6), 100, 4.5)
cam_detail = add_camera("CAM_Detail", (0, -1, 0), (0, 0, 7.0), 135, 4.0)
cam_film = add_camera("CAM_Film", (0, -1, 0), (0, 0, 1.9), 105, 6.3)

# ----------------------------------------------------------------------------
# render settings
# ----------------------------------------------------------------------------
scene.render.engine = 'CYCLES'
scene.cycles.samples = 24 if PREVIEW else 96
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.03
try:
    scene.cycles.max_bounces = 8
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
except Exception:
    pass

try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == 'OPTIX')
    scene.cycles.device = 'GPU'
    print("GPU devices:", [(d.name, d.type, d.use) for d in prefs.devices])
except Exception as e:
    print("GPU setup failed -> CPU:", e)
    scene.cycles.device = 'CPU'

scene.render.film_transparent = False
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.view_settings.view_transform = 'AgX'
for look in ("AgX - Punchy", "AgX - Medium High Contrast", "AgX - Base Contrast"):
    try:
        scene.view_settings.look = look
        break
    except Exception:
        continue
scene.view_settings.exposure = 0.15
scene.render.fps = FPS
scene.frame_start = 1
scene.frame_end = LAST
scene.render.use_persistent_data = True

# compositor bloom (Blender 5.1 API)
try:
    ng = bpy.data.node_groups.new("MG_Compositing", "CompositorNodeTree")
    scene.compositing_node_group = ng
    ng.interface.new_socket(name="Image", in_out='OUTPUT',
                            socket_type='NodeSocketColor')
    rl = ng.nodes.new("CompositorNodeRLayers")
    rl.location = (-500, 0)
    gl = ng.nodes.new("CompositorNodeGlare")
    gl.location = (-200, 0)
    out = ng.nodes.new("NodeGroupOutput")
    out.location = (200, 0)
    gl.inputs["Type"].default_value = 'Bloom'
    gl.inputs["Quality"].default_value = 'High'
    gl.inputs["Threshold"].default_value = 1.1
    gl.inputs["Strength"].default_value = 0.42
    gl.inputs["Size"].default_value = 0.55
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
    ng.links.new(gl.outputs["Image"], out.inputs["Image"])
except Exception as e:
    print("compositor skipped:", e)

# ----------------------------------------------------------------------------
# animation
# ----------------------------------------------------------------------------
def cap_pose(frame, loc, rot_deg):
    cap.location = loc
    cap.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    cap.keyframe_insert("location", frame=frame)
    cap.keyframe_insert("rotation_euler", frame=frame)


# cap reveal
cap_pose(1, (0, 0, 0), (0, 0, 0))
cap_pose(46, (0, 0, 0), (0, 0, 0))
cap_pose(58, (0.6, -1.35, 1.15), (7, -7, -7))
cap_pose(76, (4.15, -2.6, 2.85), (17, -16, -28))
cap_pose(116, (4.35, -2.7, 3.0), (20, -19, -32))
cap_pose(146, (0.6, -1.3, 1.0), (6, -6, -6))
cap_pose(158, (0, 0, 0), (0, 0, 0))
cap_pose(LAST + 1, (0, 0, 0), (0, 0, 0))

# probe tip glow fades in only while cap is off
tip_socket = MAT_PROBE_TIP.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
keyframe_socket(tip_socket, [(1, 3.0), (58, 3.0), (74, 9.0), (134, 9.0),
                             (150, 3.0), (LAST + 1, 3.0)])

# ambient mint pulse
glow_socket = MAT_EMIT_GLOW.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
keyframe_socket(glow_socket, [(1, 3.6), (49, 4.8), (97, 3.6), (145, 4.8),
                              (LAST + 1, 3.6)])

# light sweep
for fr, ang in [(1, -2.4), (97, 2.4), (LAST + 1, -2.4)]:
    key_rig.rotation_euler.z = math.radians(ang)
    key_rig.keyframe_insert("rotation_euler", index=2, frame=fr)
for fr, ang in [(1, 2.0), (97, -2.0), (LAST + 1, 2.0)]:
    rim_rig.rotation_euler.z = math.radians(ang)
    rim_rig.keyframe_insert("rotation_euler", index=2, frame=fr)

# camera move
film_frames = [
    (1, 17.0, 5.6, 52.0, (0, 0, 1.9)),
    (49, 22.0, 7.2, 51.0, (0, 0, 2.0)),
    (97, 27.0, 8.8, 50.0, (0, 0, 2.2)),
    (145, 22.0, 7.2, 51.0, (0, 0, 2.0)),
    (LAST + 1, 17.0, 5.6, 52.0, (0, 0, 1.9)),
]
for fr, az, el, dist, tgt in film_frames:
    place_cam(cam_film, az, el, dist, tgt)
    cam_film.keyframe_insert("location", frame=fr)
    cam_film.keyframe_insert("rotation_euler", frame=fr)
    cam_film.data.dof.focus_object.location = tgt
    cam_film.data.dof.focus_object.keyframe_insert("location", frame=fr)

# stills keep the cap on for frames 1..46
scene.frame_set(1)
scene.camera = cam_hero

# ----------------------------------------------------------------------------
# save
# ----------------------------------------------------------------------------
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "MILKGUARD.blend"))

# ----------------------------------------------------------------------------
# still renders
# ----------------------------------------------------------------------------
def render_still(cam, az, el, dist, target, res, fname, frame=1):
    scene.frame_set(frame)
    place_cam(cam, az, el, dist, target)
    scene.camera = cam
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = os.path.join(RENDER_DIR, fname)
    bpy.ops.render.render(write_still=True)
    print("WROTE", scene.render.filepath)


if DO_STILLS:
    if PREVIEW:
        render_still(cam_hero, 22, 7, 52, (0, 0, 1.9), (600, 750),
                     "preview_hero.png")
    else:
        render_still(cam_hero, 28, 8, 51, (0, 0, 1.9), (1200, 1500),
                     "01_hero.png")
        render_still(cam_front, 0, 2, 40, (0, 0, 5.6), (1200, 1500),
                     "02_front.png")
        render_still(cam_detail, 16, 0, 19.5, (0, 0, 7.0), (1200, 1200),
                     "03_display.png")
        render_still(cam_macro, -18, 4, 21, (0.4, 0, -2.55), (1200, 1500),
                     "04_sensor.png", frame=100)
        render_still(cam_hero, -24, 8, 82, (0, 0, 2.1), (1600, 1000),
                     "05_three_quarter.png")
# ----------------------------------------------------------------------------
# animation render
# ----------------------------------------------------------------------------
if DO_ANIM:
    scene.frame_set(1)
    scene.camera = cam_film
    scene.render.resolution_x = 480 if PREVIEW else 640
    scene.render.resolution_y = 600 if PREVIEW else 800
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 20 if PREVIEW else 24
    scene.render.image_settings.media_type = 'VIDEO'
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
    scene.render.ffmpeg.audio_codec = 'NONE'
    scene.frame_end = LAST if not PREVIEW else 12
    scene.render.filepath = os.path.join(RENDER_DIR, "milkguard_loop.mp4")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "MILKGUARD.blend"))
    bpy.ops.render.render(animation=True)
    print("ANIM DONE")

# ----------------------------------------------------------------------------
# glb export
# ----------------------------------------------------------------------------
try:
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for c in (col_dev, col_dock):
        for o in c.objects:
            o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "MILKGUARD.glb"),
                              export_format='GLB', use_selection=True,
                              export_apply=True, export_animations=False)
    print("GLB exported")
except Exception as e:
    print("glb skipped:", e)

print("DONE")
