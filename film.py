"""
MILKGUARD — cinematic product film.

Opens MILKGUARD.blend, re-authors all animation as a 5-shot film, saves
MILKGUARD_FILM.blend and renders a graded H.264 MP4.

Run:
  blender -b -P film.py -- --test     # 5 framing stills
  blender -b -P film.py -- --render   # full film
"""

import bpy
import math
import os
import sys
from mathutils import Vector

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
CUT2 = 57
CUT3 = 125
CUT4 = 201
CUT5 = 257
LAST = 288

# ----------------------------------------------------------------------------
# wipe old animation so the film can be authored cleanly
# ----------------------------------------------------------------------------
for ob in bpy.data.objects:
    if ob.animation_data:
        ob.animation_data_clear()
for mat in bpy.data.materials:
    if mat.use_nodes and mat.node_tree.animation_data:
        mat.node_tree.animation_data_clear()
sc.timeline_markers.clear()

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
col_studio = bpy.data.collections["Studio"]

col_cine = bpy.data.collections.new("Cinematic")
sc.collection.children.link(col_cine)

# ----------------------------------------------------------------------------
# new set pieces: milk table, pool, droplet, ripples
# ----------------------------------------------------------------------------
MAT_MILK = make_mat("Milk / Fresh", srgb(186, 181, 170), rough=0.34, coat=0.6,
                    coat_rough=0.06)
mb = bsdf_of(MAT_MILK)
try:
    set_input(mb, "Subsurface Weight", 0.7)
    set_input(mb, "Subsurface Radius", (0.8, 0.62, 0.45))
    set_input(mb, "Subsurface Scale", 0.06)
except Exception:
    pass
# fine milky micro-relief + broad surface undulation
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

MAT_TABLE = make_mat("Cine / Slate", srgb(18, 20, 24), metallic=0.55, rough=0.16,
                     coat=0.5, coat_rough=0.05)


def prim_cylinder(name, radius, depth, loc, mat, coll, verts=160):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius,
                                        depth=depth, location=loc)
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


table = prim_cylinder("CINE_Table", 26.0, 0.5, (0, 0, -4.66), MAT_TABLE, col_cine)
bpy.data.objects.remove(table, do_unlink=True)
table = None
pool = prim_cylinder("CINE_MilkPool", 60.0, 0.2, (0, 0, -4.76), MAT_MILK, col_cine)

# dark studio flag behind the product -> moody separation
import bmesh
bm = bmesh.new()
vs = [bm.verts.new((-140, 26, -7)), bm.verts.new((140, 26, -7)),
      bm.verts.new((140, 26, 95)), bm.verts.new((-140, 26, 95))]
bm.faces.new((vs[3], vs[2], vs[1], vs[0]))
bm.normal_update()
me = bpy.data.meshes.new("CINE_Backdrop")
bm.to_mesh(me)
bm.free()
backdrop = bpy.data.objects.new("CINE_Backdrop", me)
col_cine.objects.link(backdrop)
MAT_FLAG = make_mat("Cine / Backdrop", srgb(13, 15, 19), rough=0.55)
backdrop.data.materials.append(MAT_FLAG)

# soft pool of light on the backdrop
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
bglo.data.energy = 7000

# droplet
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=0.13,
                                     location=(0, 0, -3.88))
drop = bpy.context.active_object
drop.name = "CINE_MilkDrop"
drop.data.name = "CINE_MilkDrop"
for c in list(drop.users_collection):
    c.objects.unlink(drop)
col_cine.objects.link(drop)
drop.data.materials.append(MAT_MILK)
bpy.context.view_layer.objects.active = drop
bpy.ops.object.shade_smooth()

# ripples: three alpha-fading tori
ripple_mats = []
ripples = []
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

# ----------------------------------------------------------------------------
# visibility windows (integer-frame cuts -> clean pops)
# ----------------------------------------------------------------------------
DOCK = [bpy.data.objects["DK_Body"], bpy.data.objects["DK_LightRing"],
        bpy.data.objects["DK_USBC"]]
for ob in DOCK:
    key_scale(ob, [(1, 1.0), (CUT3 - 1, 1.0), (CUT3, 0.0),
                   (CUT4 - 1, 0.0), (CUT4, 1.0), (LAST, 1.0)])

for ob in (pool,):
    key_scale(ob, [(1, 0.0), (CUT3 - 1, 0.0), (CUT3, 1.0),
                   (CUT4 - 1, 1.0), (CUT4, 0.0), (LAST, 0.0)])

key_scale(drop, [(1, 0.0), (129, 0.0), (130, 0.01), (140, 0.45), (158, 1.0),
                 (168, 1.0), (172, 0.85), (176, 0.72), (180, 1.45),
                 (184, 1.95), (186, 0.0), (LAST, 0.0)])
for f, z in [(129, -3.80), (140, -3.86), (158, -3.95), (168, -4.05),
             (172, -4.20), (176, -4.42), (180, -4.645), (184, -4.66),
             (186, -4.66)]:
    drop.location = (0, 0, z)
    drop.keyframe_insert("location", frame=f)

for i, r in enumerate(ripples):
    base = 180 + i * 4
    key_scale(r, [(1, 0.0), (base - 1, 0.0), (base, 0.45),
                  (base + 6, 1.6 - i * 0.15), (LAST, 2.4 - i * 0.35)], z=0.4)
    key_socket(bsdf_of(ripple_mats[i]).inputs["Alpha"],
               [(1, 0.0), (base - 1, 0.0), (base + 1, 0.85 - i * 0.2),
                (base + 20, 0.0), (LAST, 0.0)])

# ----------------------------------------------------------------------------
# display boot + practical glow
# ----------------------------------------------------------------------------
key_socket(bsdf_of(bpy.data.materials["Emissive / Mint"]).inputs["Emission Strength"],
           [(1, 0.0), (6, 0.0), (8, 7.5), (10, 1.0), (12, 8.5), (14, 2.0),
            (18, 6.8), (24, 5.5), (LAST, 5.5)])

key_socket(bsdf_of(bpy.data.materials["Emissive / Mint Dim"]).inputs["Emission Strength"],
           [(1, 0.0), (14, 0.0), (16, 3.6), (18, 0.7), (20, 3.6), (26, 2.4),
            (LAST, 2.4)])

key_socket(bsdf_of(bpy.data.materials["UI / Etched Light"]).inputs["Emission Strength"],
           [(1, 0.0), (26, 0.0), (30, 0.9), (34, 0.55), (LAST, 0.55)])

key_socket(bsdf_of(bpy.data.materials["Emissive / Mint Ambient"]).inputs["Emission Strength"],
           [(1, 0.0), (8, 0.0), (10, 6.4), (13, 1.2), (16, 6.4), (22, 4.4),
            (CUT4, 4.4), (CUT4 + 5, 6.2), (CUT4 + 30, 4.6), (LAST, 5.4)])

key_socket(bsdf_of(bpy.data.materials["Emissive / Probe Tip"]).inputs["Emission Strength"],
           [(1, 0.0), (CUT2, 0.0), (64, 1.5), (78, 11.0), (CUT3, 12.0),
            (CUT3 + 3, 14.0), (168, 16.0), (179, 26.0), (190, 12.0),
            (CUT4 - 1, 8.0), (CUT4, 1.2), (LAST, 1.2)])

# halo draw-on
halo = bpy.data.objects["MG_DisplayHalo"]
key_scale(halo, [(1, 0.02), (12, 0.02), (20, 1.08), (26, 1.0), (LAST, 1.0)])

# ----------------------------------------------------------------------------
# lighting: dramatic ramp + moving rims
# ----------------------------------------------------------------------------
key_light = bpy.data.objects["Key_Softbox"]
rim_light = bpy.data.objects["Rim_Strip"]
fill_light = bpy.data.objects["Fill_Cool"]
top_light = bpy.data.objects["Top_Hair"]
bg_light = bpy.data.objects["Backdrop_Pool"]
K = key_light.data.energy
R = rim_light.data.energy
F = fill_light.data.energy
T = top_light.data.energy
B = bg_light.data.energy

key_energy(key_light, [(1, 0.05 * K), (10, 0.12 * K), (34, 1.0 * K),
                       (CUT3 - 1, 1.0 * K), (CUT3, 0.22 * K),
                       (CUT4 - 2, 0.18 * K), (CUT4, 1.0 * K),
                       (CUT4 + 5, 1.3 * K),
                       (CUT4 + 40, 1.05 * K), (LAST, 0.95 * K)])
key_energy(rim_light, [(1, 0.0), (24, 0.0), (46, 1.0 * R), (CUT3 - 1, 1.0 * R),
                       (CUT3, 0.18 * R), (CUT4 - 2, 0.18 * R), (CUT4, 1.0 * R),
                       (CUT4 + 6, 1.45 * R), (CUT4 + 40, 1.1 * R), (LAST, 1.2 * R)])
key_energy(fill_light, [(1, 0.08 * F), (34, 0.38 * F), (CUT3 - 1, 0.38 * F),
                        (CUT3, 0.08 * F), (CUT4 - 2, 0.08 * F),
                        (CUT4, 0.38 * F), (LAST, 0.38 * F)])
key_energy(top_light, [(1, 0.05 * T), (40, 1.0 * T), (CUT3 - 1, 1.0 * T),
                       (CUT3, 0.06 * T), (CUT4 - 2, 0.06 * T),
                       (CUT4, 1.0 * T), (LAST, 1.0 * T)])
key_energy(bg_light, [(1, 0.2 * B), (44, 1.0 * B), (LAST, 1.0 * B)])

# mint practical in front of the screen
bpy.ops.object.light_add(type='POINT', location=(0, -2.6, 6.9))
pract = bpy.context.active_object
pract.name = "CINE_MintPractical"
pract.data.energy = 45
pract.data.color = srgb(90, 255, 205)
pract.data.shadow_soft_size = 2.0
for c in list(pract.users_collection):
    c.objects.unlink(pract)
col_cine.objects.link(pract)

# low fill for the milk shot
bpy.ops.object.light_add(type='AREA', location=(4, -10, -0.5))
pl = bpy.context.active_object
pl.name = "CINE_PoolLight"
pl.data.shape = 'DISK'
pl.data.size = 14
pl.data.color = (1.0, 0.97, 0.92)
pl.rotation_euler = (Vector((0, 0, -4.66)) - pl.location).to_track_quat('-Z', 'Y').to_euler()
for c in list(pl.users_collection):
    c.objects.unlink(pl)
col_cine.objects.link(pl)
key_energy(pl, [(1, 0.0), (LAST, 0.0)])

# left-back rim streak
bpy.ops.object.light_add(type='AREA', location=(-34, 40, 22))
rs = bpy.context.active_object
rs.name = "CINE_RimStreak"
rs.data.shape = 'RECTANGLE'
rs.data.size = 5.0
rs.data.size_y = 70.0
rs.data.color = (0.84, 1.0, 0.97)
rs.data.energy = 3200 * LF
rs.rotation_euler = (Vector((0, 0, 3)) - rs.location).to_track_quat('-Z', 'Y').to_euler()
for c in list(rs.users_collection):
    c.objects.unlink(rs)
col_cine.objects.link(rs)

# mint practical at the probe tip for the milk shot
bpy.ops.object.light_add(type='POINT', location=(0, 0, -3.7))
tl = bpy.context.active_object
tl.name = "CINE_TipLight"
tl.data.color = srgb(90, 255, 205)
tl.data.shadow_soft_size = 0.55
tl.data.energy = 0.0
for c in list(tl.users_collection):
    c.objects.unlink(tl)
col_cine.objects.link(tl)
key_energy(tl, [(1, 0.0), (CUT3 - 1, 0.0), (CUT3 + 2, 520.0),
                (176, 620.0), (180, 1100.0), (190, 480.0),
                (CUT4 - 1, 340.0), (CUT4, 0.0), (LAST, 0.0)])

# light sweeps
key_rig = bpy.data.objects["RIG_KeySweep"]
rim_rig = bpy.data.objects["RIG_RimSweep"]
for fr, ang in [(1, -2.6), (56, -0.5), (CUT3, 1.2), (CUT4, -1.0),
                (CUT4 + 10, 3.6), (CUT5, 0.4), (LAST, -0.2)]:
    key_rig.rotation_euler.z = math.radians(ang)
    key_rig.keyframe_insert("rotation_euler", index=2, frame=fr)
for fr, ang in [(1, 2.2), (56, 0.2), (CUT3, -1.4), (CUT4, 1.0),
                (CUT4 + 12, -3.2), (CUT5, -0.2), (LAST, 0.6)]:
    rim_rig.rotation_euler.z = math.radians(ang)
    rim_rig.keyframe_insert("rotation_euler", index=2, frame=fr)

# exposure fade in / out
for f, v in [(1, -3.5), (14, 0.0), (280, 0.0), (LAST, -6.0)]:
    sc.view_settings.exposure = v
    sc.view_settings.keyframe_insert("exposure", frame=f)

# ----------------------------------------------------------------------------
# cap choreography (lift, float away, return off-screen)
# ----------------------------------------------------------------------------
cap = bpy.data.objects["MG_ProtectiveCap"]


def cap_key(frame, loc, rot):
    cap.location = loc
    cap.rotation_euler = tuple(math.radians(a) for a in rot)
    cap.keyframe_insert("location", frame=frame)
    cap.keyframe_insert("rotation_euler", frame=frame)


cap_key(1, (0, 0, 0), (0, 0, 0))
cap_key(60, (0, 0, 0), (0, 0, 0))
cap_key(66, (0, 0, 0.8), (0, 0, 9))
cap_key(74, (-0.4, -0.6, 2.6), (16, -12, -18))
cap_key(88, (-3.6, -1.6, 5.2), (22, -18, -34))
cap_key(104, (-4.2, -1.8, 5.5), (26, -20, -40))
cap_key(CUT3 - 1, (-4.4, -1.9, 5.6), (27, -21, -42))
cap_key(CUT4, (0, 0, 0), (0, 0, 0))
cap_key(LAST, (0, 0, 0), (0, 0, 0))
key_scale(cap, [(1, 1.0), (CUT3 - 1, 1.0), (CUT3, 0.0),
                (CUT4 - 1, 0.0), (CUT4, 1.0), (LAST, 1.0)])

# ----------------------------------------------------------------------------
# cameras + shot markers
# ----------------------------------------------------------------------------
def new_cam(name, lens, fstop):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.sensor_fit = 'HORIZONTAL'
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


cam1, t1 = new_cam("CAM_Cine_Open", 85, 5.6)
key_cam(cam1, t1, 1, 10, 2, 52, (0, 0, 6.72))
key_cam(cam1, t1, 22, 13, 2.5, 62, (0, 0, 6.2))
key_cam(cam1, t1, CUT2 - 1, 20, 6, 96, (0, 0, 2.3))

cam2, t2 = new_cam("CAM_Cine_Cap", 135, 2.8)
key_cam(cam2, t2, CUT2, -16, -3, 58, (0, 0, -1.8))
key_cam(cam2, t2, 90, -8, -1, 54, (0, 0, -2.0))
key_cam(cam2, t2, CUT3 - 1, -2, 0, 50, (0, 0, -2.2))
# focus rack cap -> glass bulb
t2.location = (0, 0, -1.9)
t2.keyframe_insert("location", frame=92)
t2.location = (0, 0, -3.35)
t2.keyframe_insert("location", frame=112)

cam3, t3 = new_cam("CAM_Cine_Milk", 135, 5.6)
key_cam(cam3, t3, CUT3, 24, 6, 40, (0, 0, -4.35))
key_cam(cam3, t3, 180, 18, 4, 34, (0, 0, -4.38))
key_cam(cam3, t3, CUT4 - 1, 15, 3, 31, (0, 0, -4.38))

cam4, t4 = new_cam("CAM_Cine_Hero", 85, 8.0)
key_cam(cam4, t4, CUT4, 26, 3, 106, (0, 0, 1.9))
key_cam(cam4, t4, CUT4 + 28, 6, 9, 96, (0, 0, 2.3))
key_cam(cam4, t4, CUT5 - 1, -10, 6, 90, (0, 0, 2.1))

cam5, t5 = new_cam("CAM_Cine_End", 100, 5.6)
key_cam(cam5, t5, CUT5, 12, 5, 112, (0, 0, 2.6))
key_cam(cam5, t5, LAST, 8, 4, 122, (0, 0, 2.9))

for frame, cam, nm in [(1, cam1, "S1_BOOT"), (CUT2, cam2, "S2_REVEAL"),
                       (CUT3, cam3, "S3_MILK"), (CUT4, cam4, "S4_ORBIT"),
                       (CUT5, cam5, "S5_LOCK")]:
    m = sc.timeline_markers.new(nm, frame=frame)
    m.camera = cam

# ----------------------------------------------------------------------------
# render setup
# ----------------------------------------------------------------------------
sc.render.engine = 'CYCLES'
sc.cycles.device = 'GPU'
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = 'OPTIX'
prefs.get_devices()
for d in prefs.devices:
    d.use = (d.type == 'OPTIX')
sc.cycles.samples = 12 if not TEST else 8
sc.cycles.use_denoising = True
sc.cycles.denoiser = 'OPENIMAGEDENOISE'
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = 0.04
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
        ok = True
        try:
            g2.inputs["Type"].default_value = 'Streaks'
            g2.inputs["Quality"].default_value = 'High'
            g2.inputs["Threshold"].default_value = 1.4
            g2.inputs["Strength"].default_value = 0.14
            if "Streaks" in g2.inputs:
                g2.inputs["Streaks"].default_value = 2
            if "Angle Offset" in g2.inputs:
                g2.inputs["Angle Offset"].default_value = 0.0
        except Exception as e:
            print("streak inputs:", e)
            ok = False
        if ok:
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
sc.camera = cam1

sc.render.image_settings.media_type = 'IMAGE'
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "MILKGUARD_FILM.blend"))
print("FILM SCENE SAVED")

# ----------------------------------------------------------------------------
# test stills
# ----------------------------------------------------------------------------
if TEST:
    shots = [(24, cam1, "t1_boot"), (72, cam2, "t2_cap"),
             (98, cam2, "t2_reveal"),
             (160, cam3, "t3_milk"), (185, cam3, "t3_impact"),
             (230, cam4, "t4_orbit"), (275, cam5, "t5_end")]
    sc.render.resolution_x = 512
    sc.render.resolution_y = 216
    sc.cycles.samples = 8
    for f, cam, nm in shots:
        sc.frame_set(f)
        sc.camera = cam
        sc.render.filepath = os.path.join(RD, "film_test_%s.png" % nm)
        bpy.ops.render.render(write_still=True)
        print("WROTE", sc.render.filepath)
    print("TEST DONE")

# ----------------------------------------------------------------------------
# final film
# ----------------------------------------------------------------------------
if RENDER:
    sc.render.resolution_x = 900
    sc.render.resolution_y = 380
    sc.cycles.samples = 10
    sc.cycles.adaptive_threshold = 0.05
    sc.frame_set(1)
    sc.render.image_settings.media_type = 'VIDEO'
    sc.render.image_settings.file_format = 'FFMPEG'
    sc.render.ffmpeg.format = 'MPEG4'
    sc.render.ffmpeg.codec = 'H264'
    sc.render.ffmpeg.constant_rate_factor = 'HIGH'
    sc.render.ffmpeg.ffmpeg_preset = 'GOOD'
    sc.render.ffmpeg.audio_codec = 'NONE'
    sc.render.filepath = os.path.join(RD, "MILKGUARD_cinematic.mp4")
    bpy.ops.render.render(animation=True)
    print("FILM DONE")
