"""CS-R0001 Biological Containment Laboratory: modular kit generator (trusted script, Blender 4.x/5.x headless).

    blender -b --factory-startup -P room_kit.py -- out_dir [--lights-samples N]

Conventions (docs/architecture/PROCGEN_ASSET_INTERFACE.md on astra/integration-log):
  * 1 m grid, Unity Y-up / +Z-forward after import. Authored in Blender as X right, Y forward, Z up; FBX exported with Blender's Unity-compatible
    axis settings (-Z forward, Y up, bake_space_transform) so the import needs identity root rotation and scale 1 (NOT verified in Unity here).
  * Module origin = floor minimum corner; walkable surface at local Z=0 (Unity Y=0); 0.20 m slab below.
  * Door portal: 2.0 m clear opening, lintel at 2.2 m, door root at threshold centre (+Y through the doorway), child hinge pivot at the real hinge.
  * Equipment: root at footprint centre; collider inside footprint; interaction socket on the access face.
  * Annex capsule 1.8 m high, 0.30 m radius for clearance validation.
Everything here is geometry authored by code; nothing is produced by a language model at run time.
"""
import bpy, bmesh, sys, os, json, math, pathlib, time
from mathutils import Vector, Matrix, Euler

OUT = None
WALL_H = 4.5; WALL_T = 0.30; SLAB = 0.20; OPEN_W = 2.0; LINTEL = 2.2
MATS = {}


# ------------------------------------------------------------------ materials (shared, factor-only PBR; no textures yet)
def mat(name, base, metal=0.0, rough=0.5, emit=None, alpha=1.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    if emit: b.inputs["Emission Color"].default_value = (*emit[:3], 1); b.inputs["Emission Strength"].default_value = emit[3]
    if alpha < 1: b.inputs["Alpha"].default_value = alpha; m.blend_method = "BLEND" if hasattr(m, "blend_method") else None
    MATS[name] = m; return m


def make_materials():
    mat("CS_PaintedSteel", (0.30, 0.36, 0.36), 0.7, 0.45); mat("CS_Concrete", (0.46, 0.45, 0.42), 0.0, 0.92); mat("CS_Glass", (0.75, 0.88, 0.9), 0.0, 0.05, alpha=0.25)
    mat("CS_Rubber", (0.03, 0.03, 0.035), 0.0, 0.85); mat("CS_Plastic", (0.62, 0.64, 0.6), 0.0, 0.4); mat("CS_DarkMetal", (0.08, 0.085, 0.09), 0.85, 0.5)
    mat("CS_Hazard", (0.85, 0.62, 0.05), 0.0, 0.5); mat("CS_Indicator", (0.1, 0.9, 0.2), 0.0, 0.3, emit=(0.1, 0.9, 0.2, 0.0))
    mat("CS_Sign", (0.9, 0.85, 0.2), 0.0, 0.55)


# ------------------------------------------------------------------ geometry builder
class B:
    """Accumulates boxes/cylinders into one mesh with per-material slots and world-metre box UVs."""
    def __init__(self): self.bm = bmesh.new(); self.mats = []

    def mi(self, m):
        if m not in self.mats: self.mats.append(m)
        return self.mats.index(m)

    def box(self, lo, hi, m, bevel=0.0):
        lo = Vector(lo); hi = Vector(hi); c = (lo + hi) / 2; s = hi - lo
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=Matrix.Translation(c) @ Matrix.Diagonal((s.x, s.y, s.z, 1)))
        for f in {f for v in r["verts"] for f in v.link_faces}: f.material_index = self.mi(m)
        return self

    def cyl(self, c, r, h, axis, m, seg=24, r2=None):
        rot = {"z": Matrix.Identity(4), "x": Matrix.Rotation(math.pi / 2, 4, "Y"), "y": Matrix.Rotation(-math.pi / 2, 4, "X")}[axis]
        mx = Matrix.Translation(Vector(c)) @ rot
        r = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h, matrix=mx)
        for f in {f for v in r["verts"] for f in v.link_faces}: f.material_index = self.mi(m)
        return self

    def build(self, name, origin=(0, 0, 0)):
        bm = self.bm; bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv = bm.loops.layers.uv.verify()
        for f in bm.faces:
            n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
            for l in f.loops:
                p = l.vert.co; a = [(1, 2), (0, 2), (0, 1)][ax]; l[uv].uv = (p[a[0]] * 0.5, p[a[1]] * 0.5)
        for v in bm.verts: v.co -= Vector(origin)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        for m in self.mats: me.materials.append(m)
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
        for p in me.polygons: p.use_smooth = False
        return o


def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None); e.empty_display_type = "ARROWS"; e.empty_display_size = 0.2; bpy.context.scene.collection.objects.link(e)
    e.location = loc
    if parent: e.parent = parent
    return e


# ------------------------------------------------------------------ piece registry
PIECES = {}


def piece(name, kind, fp, height, **meta):
    def deco(fn): PIECES[name] = dict(fn=fn, kind=kind, footprint=fp, height=height, **meta); return fn
    return deco


ST, CO, GL, RU, PL, DM, HZ, IN, SG = ("CS_PaintedSteel", "CS_Concrete", "CS_Glass", "CS_Rubber", "CS_Plastic", "CS_DarkMetal", "CS_Hazard", "CS_Indicator", "CS_Sign")
def M(n): return MATS[n]


def new_piece():
    return dict(parts=[], colliders=[], sockets=[], notes=[])


def part(P, name, builder, role="static", parent=None, origin=(0, 0, 0)):
    o = builder.build(name, origin); P["parts"].append(dict(obj=o, role=role, parent=parent)); return o


@piece("floor_3x3", "floor", (3, 3), 0.0, gap="shell")
def floor_3x3(drain=False, damaged=False):
    P = new_piece(); b = B()
    b.box((0, 0, -SLAB), (3, 3, -0.02), M(CO))
    if not drain:
        b.box((0.05, 0.05, -0.02), (2.95, 2.95, 0.0), M(DM))
    else:
        for lo, hi in (((0.05, 0.05), (2.95, 1.2)), ((0.05, 1.8), (2.95, 2.95)), ((0.05, 1.2), (1.2, 1.8)), ((1.8, 1.2), (2.95, 1.8))): b.box((*lo, -0.02), (*hi, 0.0), M(DM))
        for i in range(5): b.box((1.2, 1.26 + i * 0.12, -0.05), (1.8, 1.32 + i * 0.12, -0.0), M(DM))
    if damaged: b.box((0.5, 0.5, -0.02), (1.4, 1.1, 0.04), M(CO))
    part(P, "floor_3x3", b); P["colliders"].append(((0, 0, -SLAB), (3, 3, 0.0))); return P


@piece("floor_drain_3x3", "floor", (3, 3), 0.0, gap="shell")
def floor_drain(): return floor_3x3(drain=True)


@piece("floor_damaged_3x3", "floor", (3, 3), 0.1, gap="damaged")
def floor_dmg(): return floor_3x3(damaged=True)


def wall_profile(b, x0, x1, door=False, window=False, damaged=False):
    """wall segment: concrete plinth 0..1.0, painted steel panels above, 0.3 m thick (y 0..0.3)."""
    t = WALL_T
    if door:
        ox0, ox1 = 0.5, 0.5 + OPEN_W
        b.box((0, 0, 0), (ox0 - 0.15, t, WALL_H), M(CO)); b.box((ox1 + 0.15, 0, 0), (3, t, WALL_H), M(CO))
        b.box((ox0 - 0.15, 0, 0), (ox0, t, LINTEL), M(ST)); b.box((ox1, 0, 0), (ox1 + 0.15, t, LINTEL), M(ST))
        b.box((ox0 - 0.15, 0, LINTEL), (ox1 + 0.15, t, WALL_H), M(ST))
        b.box((ox0, 0.02, LINTEL - 0.1), (ox1, t - 0.02, LINTEL), M(ST))  # lintel trim
    elif window:
        b.box((0, 0, 0), (3, t, 1.0), M(CO)); b.box((0, 0, 3.2), (3, t, WALL_H), M(ST))
        b.box((0, 0, 1.0), (0.3, t, 3.2), M(ST)); b.box((2.7, 0, 1.0), (3, t, 3.2), M(ST))
        b.box((0.3, 0, 1.0), (2.7, t, 1.1), M(ST)); b.box((0.3, 0, 3.1), (2.7, t, 3.2), M(ST))
        b.box((0.3, 0.05, 1.1), (0.4, 0.25, 3.1), M(ST)); b.box((2.6, 0.05, 1.1), (2.7, 0.25, 3.1), M(ST)); b.box((1.45, 0.1, 1.1), (1.55, 0.2, 3.1), M(ST))
    else:
        b.box((0, 0, 0), (3, t, 1.0), M(CO)); b.box((0, 0, 1.0), (3, t - 0.04, WALL_H), M(ST))
        for x in (0.47, 1.47, 2.47): b.box((x, t - 0.04, 1.0), (x + 0.06, t, WALL_H - 0.1), M(ST))
        b.box((0, t - 0.04, 1.0), (3, t, 1.08), M(ST))


@piece("wall_3m", "wall", (3, 0.3), WALL_H, gap="shell")
def wall_3m():
    P = new_piece(); b = B(); wall_profile(b, 0, 3); part(P, "wall_3m", b); P["colliders"].append(((0, 0, 0), (3, WALL_T, WALL_H))); return P


@piece("wall_door_3m", "wall", (3, 0.3), WALL_H, gap="shell", portal=dict(width=OPEN_W, lintel=LINTEL, center_x=1.5))
def wall_door():
    P = new_piece(); b = B(); wall_profile(b, 0, 3, door=True); part(P, "wall_door_3m", b)
    P["colliders"] += [((0, 0, 0), (0.35, WALL_T, WALL_H)), ((2.65, 0, 0), (3, WALL_T, WALL_H)), ((0.35, 0, LINTEL), (2.65, WALL_T, WALL_H))]
    P["sockets"].append(("SOCKET_door_threshold", (1.5, 0.15, 0.0))); return P


@piece("wall_window_3m", "wall", (3, 0.3), WALL_H, gap="shell")
def wall_window():
    P = new_piece(); b = B(); wall_profile(b, 0, 3, window=True); part(P, "wall_window_3m", b)
    g = B().box((0.4, 0.12, 1.1), (2.6, 0.18, 3.1), M(GL)); part(P, "glass_pane", g, role="glass")
    P["colliders"] += [((0, 0, 0), (3, WALL_T, 1.0)), ((0, 0, 3.2), (3, WALL_T, WALL_H)), ((0, 0, 1.0), (0.3, WALL_T, 3.2)), ((2.7, 0, 1.0), (3, WALL_T, 3.2)), ((0.4, 0.1, 1.1), (2.6, 0.2, 3.1))]
    return P


@piece("wall_window_broken_3m", "wall", (3, 0.3), WALL_H, gap="breach")
def wall_window_broken():
    P = new_piece(); b = B(); wall_profile(b, 0, 3, window=True); part(P, "wall_window_broken_3m", b)
    g = B()
    for lo, hi in (((0.4, 0.12, 1.1), (0.9, 0.18, 1.6)), ((2.0, 0.12, 1.1), (2.6, 0.18, 1.9)), ((0.4, 0.12, 2.6), (1.2, 0.18, 3.1)), ((1.9, 0.12, 2.4), (2.6, 0.18, 3.1))): g.box(lo, hi, M(GL))
    part(P, "glass_shards", g, role="glass")
    P["colliders"] += [((0, 0, 0), (3, WALL_T, 1.0)), ((0, 0, 3.2), (3, WALL_T, WALL_H)), ((0, 0, 1.0), (0.3, WALL_T, 3.2)), ((2.7, 0, 1.0), (3, WALL_T, 3.2))]; return P


@piece("corner_post", "wall", (0.3, 0.3), WALL_H, gap="shell")
def corner_post():
    P = new_piece(); b = B().box((0, 0, 0), (0.3, 0.3, WALL_H), M(CO)).box((0, 0, 1.0), (0.3, 0.3, WALL_H), M(ST)); part(P, "corner_post", b)
    P["colliders"].append(((0, 0, 0), (0.3, 0.3, WALL_H))); return P


@piece("ceiling_3x3", "ceiling", (3, 3), 0.3, gap="shell")
def ceiling():
    P = new_piece(); b = B().box((0, 0, WALL_H - 0.3), (3, 3, WALL_H - 0.12), M(CO))
    for x in (0.0, 1.425, 2.85): b.box((x, 0, WALL_H - 0.45), (x + 0.15, 3, WALL_H - 0.3), M(DM))
    part(P, "ceiling_3x3", b); P["colliders"].append(((0, 0, WALL_H - 0.3), (3, 3, WALL_H))); return P


@piece("vent_duct_3m", "duct", (3, 0.6), 0.6, gap="mep", mount_z=3.5)
def vent_duct():
    P = new_piece(); b = B().box((0, 0.03, 3.53), (3, 0.57, 4.07), M(ST))
    for x in (0.0, 1.45, 2.9): b.box((x, 0.0, 3.5), (x + 0.1, 0.6, 4.1), M(DM))
    b.box((1.0, 0.1, 3.5), (2.0, 0.5, 3.54), M(DM)); part(P, "vent_duct_3m", b); P["colliders"].append(((0, 0, 3.5), (3, 0.6, 4.1))); return P


@piece("pipe_straight_3m", "pipe", (3, 0.3), 0.3, gap="mep", mount_z=3.0)
def pipe_straight():
    P = new_piece(); b = B().cyl((1.5, 0.15, 3.15), 0.1, 3.0, "x", M(DM), seg=20)
    for x in (0.2, 1.5, 2.8): b.cyl((x, 0.15, 3.15), 0.13, 0.08, "x", M(ST), seg=20)
    for x in (0.7, 2.3): b.box((x - 0.05, 0.1, 3.0), (x + 0.05, 0.2, 3.5), M(ST))
    part(P, "pipe_straight_3m", b); P["colliders"].append(((0, 0.05, 3.05), (3, 0.25, 3.25))); return P


@piece("pipe_elbow", "pipe", (0.6, 0.6), 0.6, gap="mep", mount_z=3.0)
def pipe_elbow():
    P = new_piece(); b = B().cyl((0.15, 0.3, 3.15), 0.1, 0.3, "x", M(DM), seg=20).cyl((0.3, 0.3, 3.15), 0.1, 0.3, "x", M(DM), seg=20)
    b.cyl((0.3, 0.45, 3.15), 0.1, 0.3, "y", M(DM), seg=20); part(P, "pipe_elbow", b); P["colliders"].append(((0.05, 0.2, 3.05), (0.4, 0.6, 3.25))); return P


@piece("pipe_broken", "pipe", (3, 0.3), 0.3, gap="damaged", mount_z=3.0)
def pipe_broken():
    P = new_piece(); b = B().cyl((0.6, 0.15, 3.15), 0.1, 1.2, "x", M(DM), seg=20).cyl((2.4, 0.15, 3.1), 0.1, 1.2, "x", M(DM), seg=20, r2=0.1)
    b.box((1.2, 0.05, 2.9), (1.3, 0.25, 3.0), M(DM)); b.box((1.6, 0.05, 2.6), (1.75, 0.25, 2.7), M(DM)); part(P, "pipe_broken", b)
    P["colliders"].append(((0, 0.05, 3.05), (1.2, 0.25, 3.25))); P["colliders"].append(((1.8, 0.05, 3.0), (3, 0.25, 3.2))); return P


@piece("valve_wheel", "interactive", (0.5, 0.5), 0.5, gap="interactive", mount_z=1.0)
def valve():
    P = new_piece(); b = B().cyl((0.25, 0.25, 1.2), 0.07, 0.5, "z", M(DM), seg=16).box((0.08, 0.08, 0.95), (0.42, 0.42, 1.0), M(ST)).box((0.15, 0.15, 0.9), (0.35, 0.35, 0.95), M(DM))
    body = part(P, "valve_body", b)
    h = B().cyl((0, 0, 0), 0.17, 0.03, "z", M(HZ), seg=24).cyl((0, 0, 0.0), 0.02, 0.1, "z", M(DM), seg=8)
    for a in range(4): h.box((-0.17, -0.015, -0.015), (0.17, 0.015, 0.015), M(HZ))
    ho = part(P, "valve_handle", h, role="handle", parent="valve_body", origin=(0, 0, 0)); ho.location = (0.25, 0.25, 1.48)
    P["sockets"].append(("SOCKET_interact", (0.25, 0.0, 1.3))); P["colliders"].append(((0.05, 0.05, 0.9), (0.45, 0.45, 1.6))); return P


@piece("emergency_light", "light", (0.4, 0.2), 0.25, gap="lighting", mount_z=3.8)
def emergency_light():
    P = new_piece(); b = B().box((0, 0, 3.8), (0.4, 0.2, 3.95), M(DM)); part(P, "emergency_light_housing", b)
    l = B().box((0.04, 0.02, 3.7), (0.36, 0.18, 3.8), M(IN)); part(P, "emergency_light_lens", l, role="indicator", parent="emergency_light_housing"); return P


@piece("warning_sign", "decor", (0.5, 0.05), 0.35, gap="signage", mount_z=1.8)
def warning_sign():
    P = new_piece(); b = B().box((0, 0, 1.8), (0.5, 0.03, 2.15), M(SG)).box((0.03, 0.03, 1.83), (0.47, 0.035, 2.12), M(DM)); part(P, "warning_sign", b); return P


@piece("electrical_cabinet", "equipment", (1, 0.6), 2.0, gap="equipment")
def cabinet(damaged=False):
    P = new_piece(); b = B().box((0.04, 0.08, 0), (0.96, 0.52, 2.0), M(ST)).box((0, 0.05, 0), (1, 0.55, 0.05), M(ST))
    if damaged: b.box((0.04, 0.08, 1.7), (0.96, 0.52, 2.0), M(ST))
    body = part(P, "cabinet_body", b, origin=(0.5, 0.3, 0))
    d = B().box((0, -0.02, 0), (0.9, 0.02, 1.8), M(ST)).box((0.72, -0.06, 0.9), (0.84, 0.04, 1.0), M(ST))
    do = part(P, "cabinet_door", d, role="door", parent="cabinet_body"); do.location = (-0.45, -0.24, 0.1); do.rotation_euler = (0, 0, math.radians(35 if damaged else 0))
    s = B().box((-0.04, -0.02, -0.08), (0.04, 0.04, 0.08), M(DM)).box((-0.015, -0.06, -0.03), (0.015, 0.0, 0.03), M(DM))
    so = part(P, "cabinet_switch", s, role="handle", parent="cabinet_body"); so.location = (0.0, -0.22, 1.5)
    i = B().box((-0.03, -0.01, -0.03), (0.03, 0.01, 0.03), M(IN)); io = part(P, "cabinet_indicator", i, role="indicator", parent="cabinet_body"); io.location = (0.3, -0.23, 1.7)
    P["sockets"].append(("SOCKET_interact", (0.0, -0.3, 1.0))); P["colliders"].append(((-0.5, -0.3, 0), (0.5, 0.3, 2.0))); return P


@piece("electrical_cabinet_damaged", "equipment", (1, 0.6), 2.0, gap="damaged")
def cabinet_dmg(): return cabinet(damaged=True)


@piece("research_station", "equipment", (2, 1), 1.5, gap="equipment")
def station():
    P = new_piece(); b = B().box((-1.0, -0.5, 0.0), (1.0, 0.5, 0.05), M(ST)).box((-0.95, -0.45, 0.05), (-0.85, 0.45, 0.8), M(ST)).box((0.85, -0.45, 0.05), (0.95, 0.45, 0.8), M(ST))
    b.box((-0.95, -0.5, 0.8), (0.95, 0.5, 0.86), M(PL)).box((-0.9, 0.3, 0.86), (0.9, 0.5, 1.05), M(ST)).box((-0.5, 0.2, 0.86), (0.5, 0.26, 1.45), M(ST))
    b.box((-0.3, -0.3, 0.86), (0.3, -0.05, 0.89), M(ST)); part(P, "research_station", b)
    sc = B().box((-0.45, 0.19, 0.92), (0.45, 0.2, 1.4), M(IN)); part(P, "station_screen", sc, role="indicator", parent="research_station")
    P["sockets"].append(("SOCKET_interact", (0.0, -0.5, 0.9))); P["colliders"].append(((-1, -0.5, 0), (1, 0.5, 1.45))); return P


@piece("storage_rack", "equipment", (2, 0.6), 2.0, gap="equipment")
def rack(fallen=False):
    P = new_piece(); b = B()
    for x in (-0.95, 0.9): b.box((x, -0.3, 0), (x + 0.05, 0.3, 2.0), M(ST))
    for z in (0.15, 0.7, 1.25, 1.8): b.box((-0.95, -0.28, z), (0.95, 0.28, z + 0.04), M(ST))
    for x0, z in ((-0.8, 0.19), (0.1, 0.19), (-0.7, 0.74), (0.3, 1.29), (-0.2, 1.29)): b.box((x0, -0.2, z), (x0 + 0.5, 0.2, z + 0.35), M(PL))
    part(P, "storage_rack", b); P["colliders"].append(((-1, -0.3, 0), (1, 0.3, 2.0))); P["sockets"].append(("SOCKET_interact", (0, -0.3, 1.0))); return P


@piece("containment_chamber", "equipment", (4, 4), 4.0, gap="hero")
def chamber():
    P = new_piece(); b = B().box((-2, -2, 0), (2, 2, 0.35), M(CO)).box((-1.9, -1.9, 0.35), (1.9, 1.9, 0.4), M(DM)).box((-2, -2, 3.8), (2, 2, 4.0), M(ST))
    for sx in (-1, 1):
        for sy in (-1, 1): b.box((sx * 1.9 - 0.1, sy * 1.9 - 0.1, 0.35), (sx * 1.9 + 0.1, sy * 1.9 + 0.1, 3.8), M(ST))
    for z in (0.35, 3.7): b.box((-1.9, -1.9, z), (1.9, 1.9, z + 0.1), M(DM))
    for lo, hi in (((-1.9, -1.95, 0.35), (-0.5, -1.85, 0.9)), ((0.5, -1.95, 0.35), (1.9, -1.85, 0.9)), ((-0.5, -1.95, 2.3), (0.5, -1.85, 3.7))): b.box(lo, hi, M(ST))
    part(P, "chamber_frame", b)
    g = B()
    for lo, hi in (((-1.8, 1.86, 0.4), (1.8, 1.94, 3.7)), ((-1.94, -1.8, 0.4), (-1.86, 1.8, 3.7)), ((1.86, -1.8, 0.4), (1.94, 1.8, 3.7))): g.box(lo, hi, M(GL))
    part(P, "chamber_glass", g, role="glass")
    hatch = B().box((0, 0, 0), (1.0, 0.07, 1.4), M(DM)).box((0.8, -0.03, 0.6), (0.9, 0.1, 0.7), M(HZ))
    ho = part(P, "chamber_hatch", hatch, role="door", parent="chamber_frame"); ho.location = (-0.5, -1.96, 0.9)
    i = B().box((-0.06, -0.02, -0.06), (0.06, 0.02, 0.06), M(IN)); io = part(P, "chamber_status_light", i, role="indicator", parent="chamber_frame"); io.location = (1.3, -1.96, 2.9)
    P["sockets"].append(("SOCKET_interact", (0, -2.05, 1.0))); P["colliders"] += [((-2, -2, 0), (2, 2, 4.0))]; return P


@piece("debris_pile", "decor", (1.2, 1.2), 0.5, gap="damaged")
def debris():
    P = new_piece(); b = B().box((-0.5, -0.4, 0), (0.3, 0.3, 0.25), M(CO)).box((0.0, -0.2, 0.1), (0.55, 0.5, 0.45), M(ST)).box((-0.6, 0.1, 0.0), (-0.1, 0.55, 0.18), M(CO))
    part(P, "debris_pile", b); P["colliders"].append(((-0.6, -0.4, 0), (0.55, 0.55, 0.45))); return P


# ------------------------------------------------------------------ door pieces (root at threshold centre, child hinge pivot)
def make_door(name, leaf_w, color, handle=True):
    P = new_piece(); root = empty(name + "_root", (0, 0, 0)); P["parts"].append(dict(obj=root, role="root", parent=None))
    hinge = empty("hinge_pivot", (-leaf_w / 2, 0, 0), root); P["parts"].append(dict(obj=hinge, role="hinge", parent=name + "_root"))
    leaf = B().box((0, -0.05, 0.0), (leaf_w, 0.05, 2.15), M(color)).box((0.1, -0.06, 0.1), (leaf_w - 0.1, 0.06, 2.05), M(DM))
    if handle: leaf.box((leaf_w - 0.25, -0.1, 1.0), (leaf_w - 0.15, 0.1, 1.1), M(DM))
    lo = part(P, name + "_leaf", leaf, role="door"); lo.parent = hinge; lo.location = (0, 0, 0)
    frame = B().box((-1.0 - 0.05, -0.12, 0), (-1.0, 0.12, 2.2), M(DM)).box((1.0, -0.12, 0), (1.05, 0.12, 2.2), M(DM)).box((-1.05, -0.12, 2.2), (1.05, 0.12, 2.3), M(DM))
    part(P, name + "_frame", frame, parent=name + "_root")
    P["sockets"].append(("SOCKET_door_threshold", (0, 0, 0))); P["colliders"].append(((-1.0, -0.06, 0), (1.0, 0.06, 2.15)))
    P["authored"] = {"closed_rotation_z_deg": 0, "open_rotation_z_deg": 100}; return P


@piece("door_security", "door", (2, 0.3), 2.3, gap="portal", portal=dict(width=OPEN_W, hinge="left", swing_deg=100))
def door_security(): return make_door("door_security", OPEN_W, "CS_PaintedSteel")


@piece("door_maintenance", "door", (2, 0.3), 2.3, gap="portal", portal=dict(width=OPEN_W, hinge="left", swing_deg=100))
def door_maint(): return make_door("door_maintenance", OPEN_W, "CS_DarkMetal", handle=False)


# ------------------------------------------------------------------ exports
def apply_lod(o, ratio):
    c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c)
    md = c.modifiers.new("d", "DECIMATE"); md.ratio = ratio; md.use_collapse_triangulate = False
    bpy.context.view_layer.objects.active = c; bpy.ops.object.modifier_apply(modifier=md.name)
    return c


def tri_count(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)


def build_piece(name):
    info = PIECES[name]; P = info["fn"](); P["name"] = name; P["info"] = info
    objs = {}
    for p in P["parts"]: objs[p["obj"].name] = p["obj"]
    for p in P["parts"]:
        if p["parent"] and p["obj"].parent is None: p["obj"].parent = objs[p["parent"]]
    return P


def export_files(P, lod, out, objs):
    name = P["name"] if lod == 0 else "%s_LOD%d" % (P["name"], lod)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    base = str(out / name)
    bpy.ops.export_scene.gltf(filepath=base + ".glb", use_selection=True, export_format="GLB", export_yup=True)
    bpy.ops.export_scene.fbx(filepath=base + ".fbx", use_selection=True, add_leaf_bones=False, apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y",
                             bake_space_transform=True, object_types={"MESH", "EMPTY"}, path_mode="COPY", embed_textures=False)
    return name


def collider_objs(P):
    out = []
    for i, (lo, hi) in enumerate(P["colliders"]):
        o = B().box(lo, hi, MATS["CS_DarkMetal"]).build("%s_COL_%d" % (P["name"], i)); o.display_type = "WIRE"; out.append(o)
    return out


def socket_objs(P):
    return [empty(n, loc) for n, loc in P["sockets"]]


def meta_for(P, lods, files):
    vis = [p for p in P["parts"] if p["obj"].type == "MESH"]
    allv = [v.co for p in vis for v in p["obj"].data.vertices]
    mats = sorted({m.name for p in vis for m in p["obj"].data.materials})
    pts = [tuple(round(c, 5) for c in (p["obj"].matrix_world @ v.co)) for p in vis for v in p["obj"].data.vertices]
    bb = [[min(q[i] for q in pts) for i in range(3)], [max(q[i] for q in pts) for i in range(3)]] if pts else None
    stat = [p for p in vis if p["role"] == "static"]
    smats = sorted({m.name for p in stat for m in p["obj"].data.materials})
    seam = None
    if P["info"]["kind"] in ("floor", "wall", "ceiling") and bb:
        sp = [tuple(round(c, 5) for c in (p["obj"].matrix_world @ v.co)) for p in stat for v in p["obj"].data.vertices]; fx, fy = P["info"]["footprint"]
        def prof(ax, val): return sorted({tuple(round(q[i], 4) for i in range(3) if i != ax) for q in sp if abs(q[ax] - val) < 1e-4})
        seam = {"x": prof(0, 0.0) == prof(0, fx), "y": (prof(1, 0.0) == prof(1, fy)) if P["info"]["kind"] != "wall" else None, "x_plane_vertices": len(prof(0, 0.0))}
    return dict(name=P["name"], kind=P["info"]["kind"], footprint_m=P["info"]["footprint"], height_m=P["info"]["height"], gap=P["info"].get("gap"), materials=mats, material_count=len(mats), static_materials=smats, static_material_count=len(smats), bbox_m=bb, seam_profile_match=seam,
                parts=[dict(name=p["obj"].name, role=p["role"], parent=p["parent"], triangles=tri_count(p["obj"]) if p["obj"].type == "MESH" else 0) for p in P["parts"]],
                sockets=[dict(name=n, local_m=list(l)) for n, l in P["sockets"]], colliders=[dict(min=list(lo), max=list(hi)) for lo, hi in P["colliders"]],
                portal=P["info"].get("portal"), authored=P.get("authored"), lods=lods, files=files, mount_z=P["info"].get("mount_z"))


# ------------------------------------------------------------------ assembly layout (room 12 x 9 m, 4 x 3 grid of 3 m tiles)
def layout():
    L = []  # (piece, x, y, rot_deg, extra)
    def add(p, x, y, r=0, **k): L.append(dict(piece=p, x=x, y=y, rot=r, **k))
    for ix in range(4):
        for iy in range(3):
            add("floor_drain_3x3" if (ix, iy) in ((1, 1), (2, 1)) else "floor_3x3", ix * 3, iy * 3)
            add("ceiling_3x3", ix * 3, iy * 3)
    # south wall y=0: door segment at x=3..6 (security), plain elsewhere. wall pieces are authored along +X at y 0..0.3 (inside face at +Y)
    for ix in range(4): add("wall_door_3m" if ix == 1 else "wall_3m", ix * 3, 0, 0, tag="south")
    # north wall y=9 (rot 180): windows at ix 1,2
    for ix in range(4): add("wall_window_3m" if ix in (1, 2) else "wall_3m", ix * 3 + 3, 9, 180, tag="north")
    # west wall x=0 (rot 90 about origin: runs along +Y), east wall x=12 (rot -90)
    for iy in range(3): add("wall_window_3m" if iy == 1 else "wall_3m", 0.3 * 0, iy * 3 + 3 - 0, -90 + 180 * 0 + 0, tag="west", fix="w")
    for iy in range(3): add("wall_door_3m" if iy == 2 else "wall_3m", 12, iy * 3, 90, tag="east", fix="e")
    for x, y in ((0, 0), (11.7, 0), (0, 8.7), (11.7, 8.7)): add("corner_post", x, y)
    add("door_security", 5.0, 0.15, 0, tag="door_security"); add("door_maintenance", 12 - 0.15, 7.5 + 0.0 + 3 - 3 + 0, 90, tag="door_maintenance")
    # central chamber 4x4 at x 4..8, y 3..7 (root at centre)
    add("containment_chamber", 6, 5, 0)
    # research stations along north-west, cabinets along east, racks south-west, pipes/ducts overhead
    add("research_station", 1.2, 8.2, 180); add("research_station", 3.2, 8.2, 180); add("research_station", 0.6, 4.2, 90)
    add("electrical_cabinet", 11.4, 3.0, 90); add("electrical_cabinet", 11.4, 4.2, 90); add("electrical_cabinet", 11.4, 5.4, 90)
    add("storage_rack", 1.2, 2.2, 0); add("storage_rack", 3.0, 2.2 + 0.0, 90 * 0)
    add("storage_rack", 9.0, 8.4, 180, tag="rack_ne")
    for x in (0.0, 3.0, 6.0, 9.0): add("pipe_straight_3m", x, 8.55, 0, z=0.0)
    add("vent_duct_3m", 0.0, 6.2, 90 * 0); add("vent_duct_3m", 3.0, 6.2); add("vent_duct_3m", 6.0, 6.2); add("vent_duct_3m", 9.0, 6.2)
    add("valve_wheel", 8.8, 8.3, 0); add("valve_wheel", 2.0, 8.4, 0)
    for x, y, r in ((2, 0.45, 0), (6, 0.45, 0), (10, 0.45, 0), (6, 8.5, 180), (11.5, 4.5, 90)): add("emergency_light", x - 0.2, y, r)
    add("warning_sign", 3.2, 0.34, 0); add("warning_sign", 7.2, 0.34, 0); add("warning_sign", 11.62, 6.0, 90)
    return L


def main():
    global OUT
    a = sys.argv[sys.argv.index("--") + 1:]; OUT = pathlib.Path(a[0]); (OUT / "pieces").mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True); make_materials(); t0 = time.time()
    manifest = {"schema": 1, "grid_m": 1.0, "conventions": __doc__.strip().splitlines()[3:11], "pieces": {}, "blender": bpy.app.version_string}
    for name in PIECES:
        P = build_piece(name); lods = [0]; files = {}
        meshes = [p["obj"] for p in P["parts"]]; cols = collider_objs(P); socks = socket_objs(P)
        files["LOD0"] = export_files(P, 0, OUT / "pieces", meshes + cols + socks)
        body = next((p["obj"] for p in P["parts"] if p["role"] == "static" and p["obj"].type == "MESH" and tri_count(p["obj"]) > 120), None)
        if body is not None:
            for lod, ratio in ((1, 0.5), (2, 0.25)):
                c = apply_lod(body, ratio); c.name = body.name + "_LOD%d" % lod
                others = [p["obj"] for p in P["parts"] if p["obj"] is not body];
                for o in others:
                    if o.parent is body: o.parent = c
                files["LOD%d" % lod] = export_files(P, lod, OUT / "pieces", [c] + others + cols + socks); lods.append(lod)
                for o in others:
                    if o.parent is c: o.parent = body
        manifest["pieces"][name] = meta_for(P, lods, files)
        for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
        for me in list(bpy.data.meshes): bpy.data.meshes.remove(me)
    manifest["generation_seconds"] = round(time.time() - t0, 1)
    json.dump(manifest, open(OUT / "kit_manifest.json", "w"), indent=1)
    json.dump(layout(), open(OUT / "layout_base.json", "w"), indent=1)
    print("kit pieces:", len(manifest["pieces"]))


if __name__ == "__main__": main()
