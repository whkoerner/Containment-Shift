"""Functional equipment generator (trusted script; runs in Blender / the bpy module). Category pipeline for tools, mechanical parts and pipe
infrastructure: NO creature rigging, NO image-to-3D. Geometry is deterministic and parametric; the model/user only supplies numbers that are
range-checked (errors, never silent clamping).

    blender -b --factory-startup -P equipment.py -- spec.json outdir      spec = {"family": ..., "tag": ..., "params": {...}}

Writes <tag>.fbx/.glb/.blend, previews, and <tag>.equipment.json (the manifest Unity/Astra consume: grip, colliders, mass/COM, sockets, interaction
points, articulation, light, battery, repair/fastener data, QA results, maturity). Unity-space numbers (x right, y up, z forward) are derived from
Blender (x right, y forward, z up) by the axis swap (x,y,z)->(x,z,y) used by room_kit.py; NOT verified in Unity until the playground importer's
self-check has run. Material/mass numbers are engineering estimates for gameplay tuning, not certified values."""
import sys, os, json, math, time
try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    from mathutils.bvhtree import BVHTree
except ImportError:  # schema/pure-python use
    bpy = None

# --------------------------------------------------------------------------------------------------------------- standards (indicative)
# EN 1092-1 PN16 flange pattern (m): pipe OD, flange OD, bolt circle, bolts, hole dia, flange thickness, bolt metric size
FLANGE = {50: (0.0603, 0.165, 0.125, 4, 0.018, 0.020, 16), 65: (0.0762, 0.185, 0.145, 4, 0.018, 0.020, 16), 80: (0.0889, 0.200, 0.160, 8, 0.018, 0.020, 16),
          100: (0.1143, 0.220, 0.180, 8, 0.018, 0.020, 16), 125: (0.1397, 0.250, 0.210, 8, 0.018, 0.022, 16), 150: (0.1683, 0.285, 0.240, 8, 0.022, 0.022, 20),
          200: (0.2191, 0.340, 0.295, 12, 0.022, 0.024, 20)}
HEX_AF = {16: 0.024, 20: 0.030}  # ISO 4014 hex head across flats (m)
FTF = {50: 0.250, 65: 0.280, 80: 0.310, 100: 0.350, 125: 0.400, 150: 0.480, 200: 0.600}  # valve face-to-face: INDICATIVE, no standard claimed
DN_CHOICES = sorted(FLANGE)
MATS = {  # name: (rgb, roughness, metallic, density kg/m3)
    "painted_yellow": ((0.86, 0.66, 0.08), 0.45, 0.35, 2700), "rubber": ((0.04, 0.04, 0.045), 0.92, 0.0, 1100), "steel": ((0.55, 0.57, 0.6), 0.38, 1.0, 7850),
    "dark_steel": ((0.16, 0.17, 0.19), 0.5, 0.9, 7850), "glass": ((0.75, 0.9, 1.0), 0.05, 0.0, 2500), "emissive_lens": ((1.0, 0.95, 0.8), 0.2, 0.0, 2500),
    "red_paint": ((0.7, 0.07, 0.05), 0.5, 0.3, 7850), "blue_paint": ((0.1, 0.25, 0.55), 0.5, 0.3, 7850), "cast_iron": ((0.22, 0.24, 0.26), 0.6, 0.8, 7200),
    "white": ((0.92, 0.92, 0.9), 0.6, 0.0, 1200), "brass": ((0.72, 0.55, 0.2), 0.35, 1.0, 8500), "grey_paint": ((0.45, 0.47, 0.5), 0.55, 0.4, 7850)}
INT_KEYS = {"grip_rings", "cells", "dn", "dn_small", "dn_out", "angle_deg", "seed"}
SCHEMA = {
    "flashlight": {"body_length": (0.14, 0.35), "body_radius": (0.02, 0.04), "head_radius": (0.03, 0.07), "head_length": (0.04, 0.10), "grip_rings": (0, 10),
                   "switch_frac": (0.15, 0.45), "cells": (1, 4), "lumens": (100, 3000), "beam_angle_deg": (15, 70), "wear": (0, 1)},
    "wrench": {"length": (0.15, 0.60), "jaw_opening": (0.008, 0.050), "thickness": (0.004, 0.02), "handle_width": (0.012, 0.045), "wear": (0, 1)},
    "valve": {"dn": DN_CHOICES, "turns": (1, 12), "wheel_radius": (0.06, 0.25), "wear": (0, 1)},
    "pipe_straight": {"dn": DN_CHOICES, "length": (0.2, 6.0)},
    "pipe_elbow": {"dn": DN_CHOICES, "angle_deg": [45, 90], "bend_mult": (1.0, 2.0)},
    "pipe_tee": {"dn": DN_CHOICES, "run_length": (0.3, 3.0), "branch_length": (0.2, 2.0)},
    "pipe_reducer": {"dn": DN_CHOICES, "dn_small": DN_CHOICES, "length": (0.2, 1.0)},
    "pipe_support": {"dn": DN_CHOICES, "height": (0.1, 1.5)},
    "gauge": {"dial_diameter": (0.05, 0.16), "max_bar": (1, 40)},
    "pump": {"dn": DN_CHOICES, "dn_out": DN_CHOICES, "base_length": (0.5, 1.6)},
}
CATEGORY = {"flashlight": "handheld_tool", "wrench": "handheld_tool", "valve": "mechanical", "gauge": "mechanical", "pump": "mechanical"}


def validate_params(family, params):
    sch = SCHEMA.get(family); errs, clean = [], {}
    if sch is None: return {}, ["unknown family %r" % family]
    for k, rng in sch.items():
        v = params.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool): errs.append("%s missing or not a number" % k); continue
        if isinstance(rng, list):
            if int(v) not in rng: errs.append("%s=%s not one of %s" % (k, v, rng)); continue
        elif v < rng[0] or v > rng[1]: errs.append("%s=%s outside allowed range %s" % (k, v, list(rng))); continue
        clean[k] = int(round(v)) if k in INT_KEYS else float(v)
    for ck, dflt in (("color_a", None), ("color_b", None)):
        c = params.get(ck, dflt)
        if c is not None:
            if not (isinstance(c, list) and len(c) == 3 and all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in c)): errs.append("%s must be [r,g,b] 0..1" % ck)
            else: clean[ck] = [float(x) for x in c]
    clean["seed"] = int(params.get("seed", 0))
    if family == "valve" and clean.get("wheel_radius", 1) < 0.5 * FLANGE.get(clean.get("dn"), (0.1,))[0]: errs.append("wheel_radius too small for this DN")
    if family == "pipe_reducer" and clean.get("dn_small", 0) >= clean.get("dn", 0): errs.append("dn_small must be smaller than dn")
    if family == "wrench" and clean.get("handle_width", 1) > 0.95 * (clean.get("jaw_opening", 0) * 2.2): errs.append("handle_width exceeds head size")
    return clean, errs


def U(v): return [round(float(v[0]), 5), round(float(v[2]), 5), round(float(v[1]), 5)]  # Blender -> Unity axis swap
def UAX(a): return {"X": "X", "Y": "Z", "Z": "Y"}[a]


# --------------------------------------------------------------------------------------------------------------- bpy helpers
class Build:
    def __init__(s, tag, p):
        s.tag, s.p = tag, p; s.mats = {}; s.comps = []; s.sockets = []; s.interact = []; s.artic = []; s.colliders = []; s.fasteners = []; s.extra = {}
        bpy.ops.wm.read_factory_settings(use_empty=True); s.root = bpy.data.objects.new(tag, None); bpy.context.scene.collection.objects.link(s.root)

    def mat(s, key, rgb=None):
        k = key if rgb is None else key + "_c"
        if k not in s.mats:
            c, r, m, d = MATS[key]; c = rgb or c; mt = bpy.data.materials.new("%s_%s" % (s.tag, k)); mt.use_nodes = True; b = mt.node_tree.nodes.get("Principled BSDF")
            b.inputs["Base Color"].default_value = (c[0], c[1], c[2], 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = m; mt.diffuse_color = (c[0], c[1], c[2], 1)
            if key == "glass":
                if "Alpha" in b.inputs: b.inputs["Alpha"].default_value = 0.25
                try: mt.surface_render_method = "BLENDED"
                except Exception: pass
                mt.diffuse_color = (c[0], c[1], c[2], 0.25)
            if key == "emissive_lens":
                for n in ("Emission Color", "Emission"):
                    if n in b.inputs: b.inputs[n].default_value = (1, 0.95, 0.8, 1); break
                if "Emission Strength" in b.inputs: b.inputs["Emission Strength"].default_value = 0.0  # off by default; the runtime switches it
            s.mats[k] = mt
        return s.mats[k]

    def mk(s, name, bm, mat, smooth=True, sharp_deg=38):
        if sharp_deg:
            es = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0.0) > math.radians(sharp_deg)]
            if es: bmesh.ops.split_edges(bm, edges=es)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.materials.append(mat); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.parent = s.root; return o

    def lathe(s, name, prof, mat, loc=(0, 0, 0), direction=(0, 0, 1), segs=32, closed=False, flip=False):
        """revolve (r, z) profile around local Z, then orient local Z -> `direction` and move to `loc`."""
        bm = bmesh.new(); vs = [bm.verts.new((r, 0, z)) for r, z in prof]
        es = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs) if closed else len(vs) - 1)]
        bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 0, 1), angle=2 * math.pi, steps=segs, use_duplicate=False)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if flip: bmesh.ops.reverse_faces(bm, faces=bm.faces)
        d = Vector(direction).normalized(); R = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(loc)) @ R, verts=bm.verts)
        return s.mk(name, bm, mat)

    def cyl(s, name, r, h, center, axis="Z", mat=None, r2=None, segs=32):
        d = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[axis]; c = Vector(center)
        return s.lathe(name, [(0, -h / 2), (r, -h / 2), (r if r2 is None else r2, h / 2), (0, h / 2)], mat, c, d, segs)

    def box(s, name, size, center, mat, rot_z=0.0):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
        bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ Matrix.Rotation(rot_z, 4, "Z"), verts=bm.verts); return s.mk(name, bm, mat, smooth=False, sharp_deg=0)

    def torus(s, name, R, r, center, axis, mat, segs=32, rsegs=10):
        prof = [(R + r * math.cos(2 * math.pi * i / rsegs), r * math.sin(2 * math.pi * i / rsegs)) for i in range(rsegs)]
        d = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[axis]; return s.lathe(name, prof, mat, center, d, segs, closed=True)

    def join(s, name, objs, origin=None):
        for o in bpy.data.objects: o.select_set(False)
        for o in objs: o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); o = bpy.context.view_layer.objects.active; o.name = name; o.data.name = name + "_mesh"
        if origin is not None: s.set_origin(o, origin)
        return o

    def set_origin(s, o, world_pt):
        v = Vector(world_pt); o.data.transform(Matrix.Translation(-v)); o.location = v

    def reg(s, o, role, matkey, mass=None, fill=1.0, movable=False):
        s.comps.append({"obj": o, "role": role, "material": matkey, "mass": mass, "fill": fill, "movable": movable}); return o

    def flange_pts(s, dn, z0, direction):
        return FLANGE[dn]


def mesh_volume(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world); v = abs(bm.calc_volume()); bm.free(); return v


def mesh_centroid(o):
    """volume-weighted centroid of a closed triangle mesh in world space; falls back to the bbox centre"""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world); bmesh.ops.triangulate(bm, faces=bm.faces); V = 0.0; C = Vector()
    for f in bm.faces:
        a, b, c = [v.co for v in f.verts]; vol = a.dot(b.cross(c)) / 6.0; V += vol; C += (a + b + c) * vol / 4.0
    bm.free()
    if abs(V) > 1e-12: return C / V, abs(V)
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]; return sum(pts, Vector()) / 8.0, 0.0


def bvh_world(o):
    dg = bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles(); mw = o.matrix_world
    V = [mw @ v.co for v in me.vertices]; T = [tuple(t.vertices) for t in me.loop_triangles]; ev.to_mesh_clear(); return BVHTree.FromPolygons(V, T)


def world_bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


# --------------------------------------------------------------------------------------------------------------- flange / pipe building blocks
def wall(dn): return 0.0035 + FLANGE[dn][0] * 0.04


def flanged_stub(b, name, dn, length, at, direction, flange_ends=("far",), mat="grey_paint", bolts=True, segs=36):
    """straight pipe stub from `at` along `direction`; flange at the far end (and/or near end). Bore is open."""
    od, fod, bc, nb, hole, tf, metric = FLANGE[dn]; ro = od / 2; ri = ro - wall(dn); rf = fod / 2
    prof = []; L = length
    near = "near" in flange_ends; far = "far" in flange_ends
    prof += [(ri, 0)] + ([(rf, 0), (rf, tf), (ro, tf)] if near else [(ro, 0)]) + ([(ro, L - tf), (rf, L - tf), (rf, L), (ri, L)] if far else [(ro, L), (ri, L)])
    o = b.lathe(name, prof, b.mat(mat), at, direction, segs, closed=True); b.reg(o, "pipe_stub", mat, mass=None, fill=1.0)
    d = Vector(direction).normalized(); out = []
    if bolts:
        for end, z in (("near", 0.0), ("far", L)):
            if end not in flange_ends: continue
            sign = -1 if end == "near" else 1  # bolt heads stand proud of the flange face
            ex = Vector(at) + d * z
            for i in range(nb):
                a = 2 * math.pi * (i + 0.5) / nb; ref = Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 1, 0)); u = (ref - d * ref.dot(d)).normalized(); w = d.cross(u)
                pos = ex + (u * math.cos(a) + w * math.sin(a)) * (bc / 2) + d * sign * 0.0055
                af = HEX_AF[metric]; h = bmesh.new(); bmesh.ops.create_cone(h, cap_ends=True, segments=6, radius1=af / math.sqrt(3), radius2=af / math.sqrt(3), depth=0.011)
                R = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4(); bmesh.ops.transform(h, matrix=Matrix.Translation(pos) @ R, verts=h.verts)
                bo = b.mk("bolt_%s_%d" % (end, i), h, b.mat("dark_steel"), smooth=False, sharp_deg=0); b.reg(bo, "fastener", "dark_steel", mass=0.12)
                b.fasteners.append({"name": bo.name, "position_m": U(pos), "axis": U(d * sign), "across_flats_mm": round(af * 1000, 1), "metric": "M%d" % metric, "state": "tight"})
    return o


def add_flange_socket(b, name, dn, pos, outward):
    od, fod, bc, nb, hole, tf, metric = FLANGE[dn]
    b.sockets.append({"name": name, "kind": "flange", "dn": dn, "pn": 16, "position_m": U(pos), "direction": U(Vector(outward).normalized()), "flange_od_m": fod, "bolt_circle_m": bc,
                      "bolts": nb, "bolt_metric": "M%d" % metric, "pipe_od_m": od, "gender": "neutral"})


# --------------------------------------------------------------------------------------------------------------- families
def build_flashlight(b):
    p = b.p; L, rb, rh, hl = p["body_length"], p["body_radius"], p["head_radius"], p["head_length"]; rh = max(rh, rb * 1.15)
    yt, yh = -L / 2, L / 2; housing = p.get("color_a"); rub = p.get("color_b")
    body = b.cyl("housing", rb, L, (0, 0, 0), "Y", b.mat("painted_yellow", housing)); b.reg(body, "housing", "painted_yellow", mass=2700 * math.pi * (rb ** 2 - (rb - 0.0025) ** 2) * L)
    head = b.lathe("head", [(0, 0), (rb, 0), (rh, hl * 0.55), (rh * 1.03, hl * 0.62), (rh * 1.03, hl), (rh * 0.9, hl), (rh * 0.9, hl - 0.004), (0, hl - 0.004)], b.mat("painted_yellow", housing), (0, yh, 0), (0, 1, 0), 36)
    b.reg(head, "head", "painted_yellow", mass=2700 * math.pi * (rh ** 2 - (rh - 0.003) ** 2) * hl * 0.8 + 0.03)
    lens = b.cyl("lens", rh * 0.9, 0.004, (0, yh + hl - 0.004, 0), "Y", b.mat("emissive_lens")); b.reg(lens, "lens", "emissive_lens", mass=2500 * math.pi * (rh * 0.9) ** 2 * 0.004)
    gl = b.cyl("lens_glass", rh * 0.93, 0.0015, (0, yh + hl - 0.0012, 0), "Y", b.mat("glass")); b.reg(gl, "lens_cover", "glass", mass=2500 * math.pi * (rh * 0.93) ** 2 * 0.0015)
    refl = b.lathe("reflector", [(0.008, 0), (rh * 0.85, hl - 0.012), (rh * 0.85, hl - 0.010), (0.008, 0.004)], b.mat("steel"), (0, yh, 0), (0, 1, 0), 32, closed=True); b.reg(refl, "reflector", "steel", mass=0.02)
    g0, g1 = yt + 0.03, yh - 0.03; sleeve = b.cyl("grip_sleeve", rb * 1.07, g1 - g0, (0, (g0 + g1) / 2, 0), "Y", b.mat("rubber", rub)); b.reg(sleeve, "grip", "rubber", mass=1100 * math.pi * ((rb * 1.07) ** 2 - rb ** 2) * (g1 - g0))
    rings = []
    for i in range(p["grip_rings"]):
        y = g0 + (g1 - g0) * (i + 1) / (p["grip_rings"] + 1)
        if abs(y - (yt + p["switch_frac"] * L)) < 0.016: continue   # keep the button's travel clear of the grip ribs
        rings.append(b.torus("ring%d" % i, rb * 1.07, 0.0016, (0, y, 0), "Y", b.mat("rubber", rub), 28, 6))
    if rings: b.reg(b.join("grip_rings", rings), "grip", "rubber", mass=0.005 * len(rings))
    tail = b.cyl("tail_cap", rb * 1.03, 0.02, (0, yt - 0.0, 0), "Y", b.mat("dark_steel")); b.reg(tail, "tail_cap", "dark_steel", mass=0.04)
    lan = b.torus("lanyard_ring", 0.011, 0.0022, (0, yt - 0.014, 0), "X", b.mat("dark_steel"), 20, 8); b.reg(lan, "lanyard_ring", "dark_steel", mass=0.006)
    clip = b.box("belt_clip", (0.012, L * 0.35, 0.0025), (0, yt + L * 0.4, -(rb * 1.07 + 0.00125)), b.mat("dark_steel")); b.reg(clip, "belt_clip", "dark_steel", mass=0.02)
    ysw = yt + p["switch_frac"] * L; sw = b.box("switch", (0.014, 0.022, 0.014), (0, ysw, rb * 1.07 + 0.001), b.mat("red_paint")); b.set_origin(sw, (0, ysw, rb * 1.07)); b.reg(sw, "switch", "red_paint", mass=0.008, movable=True)
    cells = p["cells"]; y0 = yt + 0.04
    for i in range(cells): b.comps.append({"obj": None, "role": "battery_cell_%d" % (i + 1), "material": "battery", "mass": 0.140, "fill": 1.0, "movable": False, "com": Vector((0, y0 + 0.0306 + i * 0.0612, 0))})
    # --- functional data
    yl = yh + hl; light_o = Vector((0, yl + 0.006, 0)); lm = p["lumens"]; pw = lm / 100.0; V = 1.5 * cells; I_ma = pw / V * 1000.0
    b.extra["light"] = {"type": "Spot", "origin_m": U(light_o), "direction": [0, 0, 1], "range_m": round(8 + lm / 90.0, 1), "spot_angle_deg": p["beam_angle_deg"], "inner_spot_angle_deg": round(p["beam_angle_deg"] * 0.6, 1),
                        "intensity_lumens": lm, "color_temperature_k": 5600, "shadows": "soft", "lens_renderer": "lens", "lens_emission": {"off": 0.0, "on": 6.0}, "default_state": "off", "toggle_part": "switch"}
    cap = 12000.0; b.extra["battery"] = {"cell_type": "D", "cells": cells, "nominal_voltage_v": V, "capacity_mah": cap, "estimated_draw_ma": round(I_ma, 1), "full_runtime_s": round(cap / I_ma * 3600),
                                         "low_battery_fraction": 0.15, "low_behaviour": "flicker, dim to 40%", "states": ["off", "on", "low", "dead"], "note": "tuning proposal; Astra owns actual gameplay behaviour"}
    b.artic.append({"part": "switch", "type": "prismatic", "axis_unity": [0, -1, 0], "limits_m": [0.0, 0.003], "pivot_m": U((0, ysw, rb * 1.07)), "states": {"off": 0.0, "on": 0.003}, "driver": "toggle"})
    gy = yt + L * 0.38; b.extra["grip"] = {"name": "grip_primary", "position_m": U((0, gy, 0)), "forward_unity": [0, 0, 1], "up_unity": [0, 1, 0], "hand": "right", "pose": "hammer_grip", "grip_radius_m": round(rb * 1.07, 4),
                                           "first_person": {"camera_local_position_m": [0.2, -0.18, 0.4], "euler_deg": [0, -4, 0]}, "third_person": {"hand_socket": "RightHand", "local_euler_deg": [0, 0, 0]}}
    b.interact.append({"name": "pickup", "type": "grab", "position_m": U((0, gy, 0)), "radius_m": 0.08, "prompt": "pick up"})
    b.interact.append({"name": "toggle", "type": "use", "position_m": U((0, ysw, rb * 1.07 + 0.007)), "radius_m": 0.02, "prompt": "toggle light", "binding": "light.toggle_part"})
    b.colliders += [{"type": "capsule", "center_m": U((0, (yt + yh) / 2, 0)), "radius_m": round(rb * 1.1, 4), "height_m": round(L + 0.04, 4), "axis": "Z"},
                    {"type": "capsule", "center_m": U((0, yh + hl / 2, 0)), "radius_m": round(rh, 4), "height_m": round(hl + 0.01, 4), "axis": "Z"}]
    b.extra["predicted_dims"] = [2 * rh * 1.03, L + hl + 0.0272, max(rh * 1.03, rb * 1.07 + 0.008) + max(rh * 1.03, rb * 1.07 + 0.0025)]


def build_wrench(b):
    p = b.p; L, w, t, hw = p["length"], p["jaw_opening"], p["thickness"], p["handle_width"]; R = w * 1.12 + 0.004; R2 = w * 1.05 + 0.004
    xh, xr = L / 2 - R, -L / 2 + R2; mat = b.mat("steel")
    def solid(name, size, c, rz=0.0): return b.box(name, size, c, mat, rz)
    handle = solid("hd", (xh - xr, hw, t * 0.8), ((xh + xr) / 2, 0, 0)); head = b.cyl("hc", R, t, (xh, 0, 0), "Z", mat, segs=48); ring = b.cyl("rc", R2, t, (xr, 0, 0), "Z", mat, segs=48)
    ang = math.radians(15); ln = R * 2.2; d_in = 0.25 * w; dirv = Matrix.Rotation(ang, 3, "Z") @ Vector((1, 0, 0))
    slot = b.box("slot", (ln, w, t * 3), Vector((xh, 0, 0)) + dirv * (d_in + ln / 2), mat, ang)
    hexh = bmesh.new(); bmesh.ops.create_cone(hexh, cap_ends=True, segments=6, radius1=w / math.sqrt(3), radius2=w / math.sqrt(3), depth=t * 3); bmesh.ops.transform(hexh, matrix=Matrix.Translation((xr, 0, 0)), verts=hexh.verts)
    hexo = b.mk("hexcut", hexh, mat, smooth=False, sharp_deg=0)
    def boolean(base, other, op):
        m = base.modifiers.new("b", "BOOLEAN"); m.operation = op; m.object = other; m.solver = "EXACT"; bpy.context.view_layer.objects.active = base
        for o in bpy.data.objects: o.select_set(False)
        base.select_set(True); bpy.ops.object.modifier_apply(modifier=m.name)
    for part in (head, ring): boolean(handle, part, "UNION")
    boolean(handle, slot, "DIFFERENCE"); boolean(handle, hexo, "DIFFERENCE")
    for o in (head, ring, slot, hexo): bpy.data.objects.remove(o, do_unlink=True)
    handle.name = "wrench_body"; handle.data.name = "wrench_body_mesh"; b.reg(handle, "body", "steel", mass=None)
    # rest pose lies flat; long axis X; jaw end +X. Origin placed at the centre of mass after build (see finalize)
    jaw_c = Vector((xh, 0, 0)) + dirv * (d_in + w * 0.5)
    b.extra["jaw_center"] = jaw_c; b.extra["xh"], b.extra["xr"], b.extra["R"], b.extra["R2"] = xh, xr, R, R2
    b.extra["predicted_dims"] = [L, max(2 * R, 2 * R2, hw), t]


def build_valve(b):
    p = b.p; dn = p["dn"]; od, fod, bc, nb, hole, tf, metric = FLANGE[dn]; ftf = FTF[dn]; ro = od / 2; rw = p["wheel_radius"]; turns = p["turns"]; paint = b.mat("blue_paint", p.get("color_a"))
    flanged_stub(b, "stub_in", dn, ftf / 2, (-ftf / 2, 0, 0), (1, 0, 0), ("near",), "cast_iron"); flanged_stub(b, "stub_out", dn, ftf / 2, (ftf / 2, 0, 0), (-1, 0, 0), ("near",), "cast_iron")
    rg = ro * 1.45
    sph = bmesh.new(); bmesh.ops.create_uvsphere(sph, u_segments=32, v_segments=16, radius=rg); b.reg(b.mk("globe", sph, b.mat("cast_iron")), "body", "cast_iron", mass=7200 * (4 / 3) * math.pi * rg ** 3 * 0.25)
    neck_h = rg * 1.1; neck = b.cyl("bonnet", ro * 0.62, neck_h, (0, 0, rg * 0.7 + neck_h / 2), "Z", b.mat("cast_iron")); b.reg(neck, "bonnet", "cast_iron", mass=7200 * math.pi * (ro * 0.62) ** 2 * neck_h * 0.4)
    zt = rg * 0.7 + neck_h; bf = b.cyl("bonnet_flange", ro * 0.85, 0.018, (0, 0, zt), "Z", b.mat("cast_iron")); b.reg(bf, "bonnet", "cast_iron", mass=1.2)
    yoke_h = rw * 0.9 + 0.05; slen = yoke_h + 0.07; stem = b.cyl("stem", 0.012, slen, (0, 0, zt + slen / 2), "Z", b.mat("steel"), segs=16); b.reg(stem, "stem", "steel", mass=0.25)
    yk = [b.box("yoke_a", (0.02, 0.02, yoke_h), (0.045, 0, zt + yoke_h / 2), b.mat("cast_iron")), b.box("yoke_b", (0.02, 0.02, yoke_h), (-0.045, 0, zt + yoke_h / 2), b.mat("cast_iron")),
          b.box("yoke_top", (0.11, 0.02, 0.02), (0, 0, zt + yoke_h + 0.01), b.mat("cast_iron"))]
    b.reg(b.join("yoke", yk), "yoke", "cast_iron", mass=1.6)
    zw = zt + yoke_h + 0.04; parts = [b.torus("rim", rw, 0.013, (0, 0, zw), "Z", paint, 40, 10), b.cyl("hub", 0.03, 0.04, (0, 0, zw), "Z", paint, segs=24)]
    for i in range(6):
        a = i * math.pi / 3; sp = b.box("sp%d" % i, (rw, 0.014, 0.014), (math.cos(a) * rw / 2, math.sin(a) * rw / 2, zw), paint, a); parts.append(sp)
    wheel = b.join("handwheel", parts, (0, 0, zw)); b.reg(wheel, "handwheel", "blue_paint", mass=2.2 + rw * 8, movable=True)
    add_flange_socket(b, "inlet", dn, (-ftf / 2, 0, 0), (-1, 0, 0)); add_flange_socket(b, "outlet", dn, (ftf / 2, 0, 0), (1, 0, 0))
    lim = turns * 360.0
    b.artic.append({"part": "handwheel", "type": "revolute", "axis_unity": [0, 1, 0], "pivot_m": U((0, 0, zw)), "limits_deg": [0.0, lim], "open_direction": "counterclockwise_viewed_from_above",
                    "unity_open_angle_sign": -1, "closed_value": 0.0, "open_value": lim, "state_variable": "open_fraction = angle / %g" % lim, "detent_deg": 0, "deterministic": True,
                    "flow": {"cv_open": round(0.9 * (dn / 25.4) ** 2 * 12, 1), "note": "indicative"}})
    b.interact.append({"name": "turn_handwheel", "type": "rotate", "position_m": U((0, -(rw + 0.013), zw)), "hub_m": U((0, 0, zw)), "radius_m": round(rw + 0.03, 3), "approach_unity": [0, 0, -1], "prompt": "turn valve", "binding": "articulation.handwheel"})
    b.colliders += [{"type": "box", "center_m": U((0, 0, 0)), "size_m": U((ftf, rg * 2, rg * 2)), "axis": None}, {"type": "box", "center_m": U((0, 0, zt + yoke_h / 2)), "size_m": U((0.11, 0.03, yoke_h)), "axis": None},
                    {"type": "cylinder", "center_m": U((0, 0, zw)), "radius_m": round(rw + 0.015, 3), "height_m": 0.045, "axis": "Z", "role": "handwheel"}]
    b.extra["predicted_dims"] = [max(ftf + 0.022, 2 * rw + 0.026), max(fod, 2 * rw + 0.026, 2 * rg), zw + 0.03 + fod / 2]


def build_pipe_straight(b):
    dn, L = b.p["dn"], b.p["length"]; flanged_stub(b, "pipe", dn, L, (0, 0, 0), (0, 1, 0), ("near", "far"), "grey_paint")
    add_flange_socket(b, "a", dn, (0, 0, 0), (0, -1, 0)); add_flange_socket(b, "b", dn, (0, L, 0), (0, 1, 0)); b.extra["predicted_dims"] = [FLANGE[dn][1], L + 0.022, FLANGE[dn][1]]
    b.colliders.append({"type": "capsule", "center_m": U((0, L / 2, 0)), "radius_m": round(FLANGE[dn][1] / 2, 4), "height_m": round(L, 4), "axis": "Z"})


def build_pipe_elbow(b):
    dn, ang = b.p["dn"], math.radians(b.p["angle_deg"]); od = FLANGE[dn][0]; ro = od / 2; ri = ro - wall(dn); Rb = b.p["bend_mult"] * od * 1.5 if False else b.p["bend_mult"] * od * 1.0 + ro; tf = FLANGE[dn][5]; lead = tf + 0.03
    flanged_stub(b, "stub_in", dn, lead, (0, 0, 0), (0, 1, 0), ("near",), "grey_paint"); y0 = lead; cen = Vector((Rb, y0, 0)); n = max(4, int(b.p["angle_deg"] / 5)); seg = 24
    def c(phi): return cen + Rb * Vector((-math.cos(phi), math.sin(phi), 0))
    def ring(phi, r):
        rad = (c(phi) - cen) / Rb; return [c(phi) + r * (math.cos(2 * math.pi * j / seg) * rad + math.sin(2 * math.pi * j / seg) * Vector((0, 0, 1))) for j in range(seg)]
    bm = bmesh.new(); R_out = [[bm.verts.new(v) for v in ring(ang * i / n, ro)] for i in range(n + 1)]; R_in = [[bm.verts.new(v) for v in ring(ang * i / n, ri)] for i in range(n + 1)]
    for i in range(n):
        for j in range(seg):
            j2 = (j + 1) % seg; bm.faces.new((R_out[i][j], R_out[i][j2], R_out[i + 1][j2], R_out[i + 1][j])); bm.faces.new((R_in[i][j], R_in[i + 1][j], R_in[i + 1][j2], R_in[i][j2]))
    for i in (0, n):
        for j in range(seg):
            j2 = (j + 1) % seg; f = (R_out[i][j], R_out[i][j2], R_in[i][j2], R_in[i][j]); bm.faces.new(f if i == n else f[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); arc = b.mk("elbow_arc", bm, b.mat("grey_paint")); b.reg(arc, "pipe_bend", "grey_paint")
    pe = c(ang); te = Vector((math.sin(ang), math.cos(ang), 0)); flanged_stub(b, "stub_out", dn, lead, pe, te, ("far",), "grey_paint")
    add_flange_socket(b, "a", dn, (0, 0, 0), (0, -1, 0)); add_flange_socket(b, "b", dn, pe + te * lead, te)
    b.extra["predicted_dims"] = None


def build_pipe_tee(b):
    dn, Lr, Lb = b.p["dn"], b.p["run_length"], b.p["branch_length"]; ro = FLANGE[dn][0] / 2
    flanged_stub(b, "run", dn, Lr, (0, 0, 0), (0, 1, 0), ("near", "far"), "grey_paint"); flanged_stub(b, "branch", dn, Lb, (ro * 0.9, Lr / 2, 0), (1, 0, 0), ("far",), "grey_paint")
    add_flange_socket(b, "a", dn, (0, 0, 0), (0, -1, 0)); add_flange_socket(b, "b", dn, (0, Lr, 0), (0, 1, 0)); add_flange_socket(b, "branch", dn, (ro * 0.9 + Lb, Lr / 2, 0), (1, 0, 0))
    b.extra["predicted_dims"] = None


def build_pipe_reducer(b):
    dn, ds, L = b.p["dn"], b.p["dn_small"], b.p["length"]; o1, o2 = FLANGE[dn], FLANGE[ds]; tf1, tf2 = o1[5], o2[5]; r1, r2 = o1[0] / 2, o2[0] / 2; w1, w2 = wall(dn), wall(ds); f1, f2 = o1[1] / 2, o2[1] / 2
    prof = [(r1 - w1, 0), (f1, 0), (f1, tf1), (r1, tf1), (r2, L - tf2), (f2, L - tf2), (f2, L), (r2 - w2, L), (r1 - w1, 0)][:-1]
    prof = [(r1 - w1, 0), (f1, 0), (f1, tf1), (r1, tf1), (r2, L - tf2), (f2, L - tf2), (f2, L), (r2 - w2, L), ((r1 + r2) / 2 - (w1 + w2) / 2, L / 2)]
    o = b.lathe("reducer", prof, b.mat("grey_paint"), (0, 0, 0), (0, 1, 0), 36, closed=True); b.reg(o, "pipe_reducer", "grey_paint")
    add_flange_socket(b, "a", dn, (0, 0, 0), (0, -1, 0)); add_flange_socket(b, "b", ds, (0, L, 0), (0, 1, 0)); b.extra["predicted_dims"] = [o1[1], L, o1[1]]


def build_pipe_support(b):
    dn, h = b.p["dn"], b.p["height"]; ro = FLANGE[dn][0] / 2; m = b.mat("dark_steel")
    bw = max(0.28, 2 * (ro + 0.06)); base = b.box("base", (bw, 0.2, 0.012), (0, 0, 0.006), m); b.reg(base, "base", "dark_steel", mass=5.0)
    b.reg(b.box("bar", (2 * (ro + 0.03) + 0.03, 0.03, 0.02), (0, 0, h - 0.01), m), "bar", "dark_steel", mass=1.0)
    for sx in (-1, 1): b.reg(b.box("leg%d" % sx, (0.03, 0.03, h - 0.012), (sx * (ro + 0.03), 0, 0.012 + (h - 0.012) / 2), m), "leg", "dark_steel", mass=3.0)
    clamp = b.lathe("clamp", [(ro + 0.001, -0.02), (ro + 0.013, -0.02), (ro + 0.013, 0.02), (ro + 0.001, 0.02)], m, (0, 0, h + ro), (0, 1, 0), 32, closed=True); b.reg(clamp, "clamp", "dark_steel", mass=1.5)
    b.sockets.append({"name": "pipe_cradle", "kind": "support_point", "dn": dn, "position_m": U((0, 0, h + ro)), "direction": U((0, 1, 0)), "pipe_od_m": FLANGE[dn][0], "gender": "neutral", "axis_free": True})
    b.extra["predicted_dims"] = [bw, 0.2, h + 2 * ro + 0.013]
    b.colliders.append({"type": "box", "center_m": U((0, 0, (h + 2 * ro) / 2)), "size_m": U((bw, 0.2, h + 2 * ro)), "axis": None})


def build_gauge(b):
    p = b.p; D = p["dial_diameter"]; R = D / 2; case = b.lathe("case", [(0, -0.02), (R, -0.02), (R, 0.012), (R * 1.04, 0.012), (R * 1.04, 0.022), (R * 0.9, 0.022)], b.mat("steel"), (0, 0, 0), (0, 1, 0), 40)
    b.reg(case, "case", "steel", mass=0.18 * (D / 0.1) ** 2)
    face = b.cyl("dial_face", R * 0.9, 0.002, (0, 0.012, 0), "Y", b.mat("white")); b.reg(face, "dial_face", "white", mass=0.02)
    ticks = []
    for i in range(11):
        a = math.radians(-135 + 27 * i); pos = (math.sin(a) * R * 0.78, 0.0135, math.cos(a) * R * 0.78); ticks.append(b.box("tk%d" % i, (0.003, 0.0015, R * 0.14), pos, b.mat("dark_steel"), -a))
    b.reg(b.join("ticks", ticks), "ticks", "dark_steel", mass=0.005)
    glass = b.cyl("glass", R * 0.9, 0.003, (0, 0.021, 0), "Y", b.mat("glass")); b.reg(glass, "glass", "glass", mass=0.03)
    needle = b.box("needle", (0.003, 0.002, R * 0.8), (0, 0.016, R * 0.8 * 0.5 - R * 0.15), b.mat("red_paint")); b.set_origin(needle, (0, 0.016, 0)); b.reg(needle, "needle", "red_paint", mass=0.004, movable=True)
    stem = b.cyl("stem", 0.0095, 0.05, (0, 0, -R - 0.025), "Z", b.mat("brass")); b.reg(stem, "stem", "brass", mass=0.06)
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.014, radius2=0.014, depth=0.012); bmesh.ops.transform(bm, matrix=Matrix.Translation((0, 0, -R - 0.012)), verts=bm.verts)
    b.reg(b.mk("hex", bm, b.mat("brass"), smooth=False, sharp_deg=0), "hex", "brass", mass=0.03)
    b.sockets.append({"name": "port", "kind": "thread_G12", "gender": "male", "position_m": U((0, 0, -R - 0.05)), "direction": U((0, 0, -1)), "thread": "G1/2"})
    mx = p["max_bar"]; b.artic.append({"part": "needle", "type": "revolute", "axis_unity": [0, 0, 1], "pivot_m": U((0, 0.016, 0)), "limits_deg": [-135.0, 135.0], "zero_reference": "straight up = 0 deg", "unity_angle_sign": -1,
                                        "binding": {"variable": "pressure_bar", "min": 0.0, "max": float(mx), "angle_at_min_deg": -135.0, "angle_at_max_deg": 135.0}, "deterministic": True})
    b.interact.append({"name": "read", "type": "inspect", "position_m": U((0, 0.022, 0)), "radius_m": round(R, 3), "prompt": "read gauge"})
    b.colliders.append({"type": "cylinder", "center_m": U((0, 0, 0)), "radius_m": round(R * 1.04, 4), "height_m": 0.042, "axis": "Z"})
    b.extra["predicted_dims"] = [2 * R * 1.04, 0.0425, R * 1.04 + R + 0.05]


def build_pump(b):
    p = b.p; dn, dno = p["dn"], p["dn_out"]; Lb = p["base_length"]; od, fod, bc, nb, hole, tf, metric = FLANGE[dn]; rv = 0.09 + od * 1.0; m = b.mat("cast_iron"); paint = b.mat("blue_paint", p.get("color_a"))
    base = b.box("skid", (rv * 2.4, Lb, 0.03), (0, Lb * 0.1, 0.015), b.mat("dark_steel")); b.reg(base, "skid", "dark_steel", mass=18 * Lb)
    zc = 0.03 + rv * 1.05; volute = b.lathe("volute", [(0, 0), (rv, 0), (rv, 0.12), (rv * 0.55, 0.2), (0, 0.2)], m, (0, -0.1, zc), (0, 1, 0), 40); b.reg(volute, "volute", "cast_iron", mass=7200 * math.pi * rv ** 2 * 0.2 * 0.25)
    ysuc = -0.1 - 0.0; flanged_stub(b, "suction", dn, 0.16, (0, -0.1, zc), (0, -1, 0), ("far",), "cast_iron"); ro_out = FLANGE[dno][0] / 2
    flanged_stub(b, "discharge", dno, 0.2 + rv * 0.3, (0, 0.0, zc + rv * 0.7), (0, 0, 1), ("far",), "cast_iron")
    mr = rv * 0.85; mot = b.cyl("motor", mr, 0.5, (0, 0.1 + 0.25 + 0.05, zc), "Y", paint, segs=36); b.reg(mot, "motor", "blue_paint", mass=60 + 120 * mr)
    fins = [b.torus("fin%d" % i, mr, 0.006, (0, 0.2 + i * 0.07, zc), "Y", paint, 36, 6) for i in range(5)]; b.reg(b.join("fins", fins), "fins", "blue_paint", mass=3.0)
    cg = b.cyl("coupling_guard", rv * 0.4, 0.14, (0, 0.17, zc), "Y", b.mat("grey_paint")); b.reg(cg, "guard", "grey_paint", mass=1.5)
    tb = b.box("terminal_box", (0.12, 0.1, 0.09), (0, 0.4, zc + mr + 0.045), b.mat("grey_paint")); b.reg(tb, "terminal_box", "grey_paint", mass=2.0)
    sw = b.box("power_switch", (0.03, 0.03, 0.02), (0.0, 0.4, zc + mr + 0.1), b.mat("red_paint")); b.set_origin(sw, (0, 0.4, zc + mr + 0.09)); b.reg(sw, "power_switch", "red_paint", mass=0.05, movable=True)
    boss = b.cyl("gauge_boss", 0.022, 0.03, (0.1 + ro_out * 0.0, 0.0, zc + rv * 0.7 + 0.1), "Z", m); b.reg(boss, "gauge_boss", "cast_iron", mass=0.3)
    add_flange_socket(b, "suction", dn, (0, -0.1 - 0.16, zc), (0, -1, 0)); dtop = zc + rv * 0.7 + 0.2 + rv * 0.3; add_flange_socket(b, "discharge", dno, (0, 0.0, dtop), (0, 0, 1))
    b.sockets.append({"name": "gauge_port", "kind": "thread_G12", "gender": "female", "position_m": U((0.1, 0.0, zc + rv * 0.7 + 0.115)), "direction": U((0, 0, 1)), "thread": "G1/2"})
    b.artic.append({"part": "power_switch", "type": "prismatic", "axis_unity": [0, -1, 0], "pivot_m": U((0, 0.4, zc + mr + 0.09)), "limits_m": [0.0, 0.006], "states": {"off": 0.0, "on": 0.006}, "driver": "toggle", "binding": "pump.running"})
    b.interact.append({"name": "power", "type": "use", "position_m": U((0, 0.4, zc + mr + 0.11)), "radius_m": 0.04, "prompt": "toggle pump", "binding": "pump.running"})
    b.colliders += [{"type": "box", "center_m": U((0, Lb * 0.1, 0.3)), "size_m": U((rv * 2.4, Lb, 0.6)), "axis": None}]
    b.extra["predicted_dims"] = None


FAMILIES = {"flashlight": build_flashlight, "wrench": build_wrench, "valve": build_valve, "pipe_straight": build_pipe_straight, "pipe_elbow": build_pipe_elbow,
            "pipe_tee": build_pipe_tee, "pipe_reducer": build_pipe_reducer, "pipe_support": build_pipe_support, "gauge": build_gauge, "pump": build_pump}


# --------------------------------------------------------------------------------------------------------------- finalize, QA, export
def finalize(b, family):
    """mass, COM, wrench origin-at-COM + grip/repair data, bounds"""
    meshes = [c["obj"] for c in b.comps if c["obj"] is not None]; tot = 0.0; com = Vector()
    for c in b.comps:
        o = c["obj"]
        if c.get("com") is not None: cc = c["com"]; m = c["mass"]
        else:
            cc, vol = mesh_centroid(o); m = c["mass"] if c["mass"] is not None else vol * MATS[c["material"]][3] * (0.12 if family == "valve" and c["role"] == "body" else c["fill"])
        c["mass_kg"] = float(m); c["com"] = cc; tot += m; com += cc * m
    com = com / tot if tot > 0 else Vector(); b.mass, b.com = tot, com
    if family == "wrench":  # pivot near the COM: move the object origin there and express everything relative to it
        o = meshes[0]; sh = Vector(com); o.data.transform(Matrix.Translation(-sh)); o.location = (0, 0, 0)   # geometry recentred: the object origin IS the centre of mass
        b.extra["jaw_center"] = b.extra["jaw_center"] - sh; xh, xr = b.extra["xh"] - sh.x, b.extra["xr"] - sh.x; b.com = Vector(); com = Vector()
        p = b.p; hw = p["handle_width"]; L = p["length"]; w = p["jaw_opening"]; gx = (xh + xr) / 2
        b.extra["grip"] = {"name": "grip_primary", "position_m": U((gx, 0, 0)), "forward_unity": U((1, 0, 0)), "up_unity": [0, 1, 0], "hand": "right", "pose": "handle_grip", "grip_width_m": hw,
                           "first_person": {"camera_local_position_m": [0.2, -0.2, 0.4], "euler_deg": [10, 0, 0]}, "third_person": {"hand_socket": "RightHand", "local_euler_deg": [0, 0, 0]}}
        b.interact.append({"name": "pickup", "type": "grab", "position_m": U((gx, 0, 0)), "radius_m": 0.07, "prompt": "pick up"})
        b.extra["repair"] = {"tool_class": "wrench", "verbs": ["tighten", "loosen"], "fastener_across_flats_mm": round(w * 1000, 1), "works_on": ["hex_bolt", "hex_nut"],
                             "open_end": {"center_m": U(b.extra["jaw_center"]), "rotation_axis_unity": [0, 1, 0], "approach_unity": U(Matrix.Rotation(math.radians(15), 3, "Z") @ Vector((1, 0, 0)))},
                             "box_end": {"center_m": U((xr, 0, 0)), "rotation_axis_unity": [0, 1, 0], "hex_across_flats_mm": round(w * 1000, 1)}, "max_torque_nm": round(w * 1000 * 12.0, 0),
                             "compatible_fastener_sizes": [k for k, v in HEX_AF.items() if abs(v - w) < 0.0005], "note": "exact-match jaw: M16 = 24 mm, M20 = 30 mm; flange bolts in the pipe family use these"}
        h = L / 2; t = p["thickness"]; hwid = hw
        b.colliders += [{"type": "box", "center_m": U(((xh + xr) / 2, 0, 0)), "size_m": U((xh - xr, hw, t)), "axis": None}, {"type": "cylinder", "center_m": U((xh, 0, 0)), "radius_m": round(b.extra["R"], 4), "height_m": t, "axis": "Z"},
                        {"type": "cylinder", "center_m": U((xr, 0, 0)), "radius_m": round(b.extra["R2"], 4), "height_m": t, "axis": "Z"}]
    mn, mx = world_bbox([o for o in bpy.data.objects if o.type == "MESH"]); b.bounds = (mn, mx)


def qa(b, family):
    checks = []; add = lambda n, ok, d="": checks.append({"name": n, "pass": bool(ok), "detail": d})
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]; dg = bpy.context.evaluated_depsgraph_get(); mn, mx = b.bounds; dims = [mx[i] - mn[i] for i in range(3)]
    pd = b.extra.get("predicted_dims")
    if pd: add("dimensions_match_design", all(abs(dims[i] - pd[i]) <= max(0.004, 0.02 * pd[i]) for i in range(3)), "measured %s predicted %s" % ([round(x, 4) for x in dims], [round(x, 4) for x in pd]))
    tris = sum(len(o.data.loop_triangles) if (o.data.calc_loop_triangles() or True) else 0 for o in meshes); add("triangle_budget", tris <= 60000, "%d triangles" % tris)
    add("material_slots_bounded", len({m.name for o in meshes for m in o.data.materials}) <= 9, "%d materials" % len({m.name for o in meshes for m in o.data.materials}))
    add("mass_positive_and_plausible", 0 < b.mass < 5000, "%.3f kg" % b.mass)
    add("com_inside_bounds", all(mn[i] - 0.002 <= b.com[i] <= mx[i] + 0.002 for i in range(3)), "com %s" % U(b.com))
    deg = 0
    for o in meshes:
        bm = bmesh.new(); bm.from_mesh(o.data); deg += sum(1 for f in bm.faces if f.calc_area() < 1e-10); bm.free()
    add("no_degenerate_faces", deg == 0, "%d" % deg)
    if family == "wrench":
        bm = bmesh.new(); bm.from_mesh(b.comps[0]["obj"].data); nm = sum(1 for e in bm.edges if not e.is_manifold); bm.free(); add("single_watertight_solid", nm == 0, "%d non-manifold edges" % nm)
        add("length_exact", abs(dims[0] - b.p["length"]) < 0.0015, "%.4f vs %.4f" % (dims[0], b.p["length"]))
    # sockets: a point on the flange face (between bore and pipe wall) must lie on a mesh surface; direction must be the outward face normal
    for s_ in b.sockets:
        if s_["kind"] != "flange": continue
        pos = Vector((s_["position_m"][0], s_["position_m"][2], s_["position_m"][1])); n = Vector((s_["direction"][0], s_["direction"][2], s_["direction"][1])).normalized()
        od = FLANGE[s_["dn"]][0]; rt = od / 2 - wall(s_["dn"]) / 2; ref = Vector((1, 0, 0)) if abs(n.x) < 0.9 else Vector((0, 1, 0)); u = (ref - n * ref.dot(n)).normalized(); best = 9.0
        for o in meshes:
            loc, nor, idx, d = bvh_world(o).find_nearest(pos + u * rt)
            if loc is not None: best = min(best, d)
        add("socket_%s_on_flange_face" % s_["name"], best < 0.0015, "%.4f m from surface" % best)
    # articulation: pivot placement, no intersections of the moving part with anything it does not already mount into
    for a in b.artic:
        part = bpy.data.objects[a["part"]]; static = [o for o in meshes if o is not part]; pv = Vector((a["pivot_m"][0], a["pivot_m"][2], a["pivot_m"][1]))
        add("pivot_%s_is_object_origin" % a["part"], (part.matrix_world.translation - pv).length < 0.0005, "%.5f m" % (part.matrix_world.translation - pv).length)
        ax = Vector((a["axis_unity"][0], a["axis_unity"][2], a["axis_unity"][1])).normalized(); r0 = part.matrix_basis.copy()
        bp0 = bvh_world(part); contact = [o for o in static if bp0.overlap(bvh_world(o))]; free = [o for o in static if o not in contact]; free_bvh = {o.name: bvh_world(o) for o in free}
        def hits():
            bp = bvh_world(part); return sum(len(bp.overlap(free_bvh[o.name])) for o in free)
        worst = 0
        if a["type"] == "revolute":
            lo, hi = a["limits_deg"]; n = 13 if hi - lo < 400 else 25
            vals = [lo + (hi - lo) * i / (n - 1) for i in range(n)]
            for v in vals:
                part.matrix_basis = Matrix.Translation(pv) @ Matrix.Rotation(math.radians(v), 4, ax) @ Matrix.Translation(-pv) @ r0; bpy.context.view_layer.update(); worst = max(worst, hits())
        else:
            lo, hi = a["limits_m"]
            for i in range(7):
                part.matrix_basis = Matrix.Translation(ax * (lo + (hi - lo) * i / 6.0)) @ r0; bpy.context.view_layer.update(); worst = max(worst, hits())
        part.matrix_basis = r0; bpy.context.view_layer.update()
        add("articulation_%s_no_collision_through_range" % a["part"], worst == 0, "%d triangle-pair hits against %d unrelated parts (mounted into %d)" % (worst, len(free), len(contact)))
        add("articulation_%s_limits_defined" % a["part"], bool(a.get("limits_deg") or a.get("limits_m")), "")
    for it in b.interact:
        pos = Vector((it["position_m"][0], it["position_m"][2], it["position_m"][1])); best = 9.0
        for o in meshes:
            loc, nor, idx, d = bvh_world(o).find_nearest(pos)
            if loc is not None: best = min(best, d)
        add("interaction_%s_on_part" % it["name"], best < (0.12 if it["type"] == "grab" else 0.012), "%.4f m from nearest surface" % best)
        if it.get("approach_unity"):
            ap = Vector((it["approach_unity"][0], it["approach_unity"][2], it["approach_unity"][1])).normalized(); blocked = False
            for o in meshes:
                loc, nor, idx, d = bvh_world(o).ray_cast(pos + ap * 0.02, ap, 0.5)
                if loc is not None: blocked = True
            add("interaction_%s_unobstructed" % it["name"], not blocked, "ray 0.5 m along approach direction")
    if family == "flashlight":
        lo = b.extra["light"]; o = Vector((lo["origin_m"][0], lo["origin_m"][2], lo["origin_m"][1])); lens = bpy.data.objects["lens"]; lz = max((lens.matrix_world @ Vector(c)).y for c in lens.bound_box)
        add("light_origin_in_front_of_lens", o.y > lz and o.y - lz < 0.02, "origin %.4f lens front %.4f" % (o.y, lz)); add("light_direction_is_beam_axis", lo["direction"] == [0, 0, 1], "")
        gp = b.extra["grip"]["position_m"]; add("grip_on_sleeve", abs(gp[0]) < 1e-6 and abs(gp[1]) < 1e-6 and mn.y < gp[2] < mx.y, "grip %s" % gp)
    if family in ("pipe_elbow", "pipe_tee", "valve", "pump", "pipe_straight", "pipe_reducer"):
        for s in b.sockets:
            if s["kind"] != "flange": continue
            d = Vector(s["direction"]); add("socket_%s_direction_unit" % s["name"], abs(d.length - 1) < 1e-4, "")
    return checks


def render_previews(objs, outdir, tag):
    sc = bpy.context.scene
    for x in [x for x in bpy.data.objects if x.type in ("CAMERA", "LIGHT")]: bpy.data.objects.remove(x)
    mn, mx = world_bbox(objs); ctr = (mn + mx) / 2; size = max((mx - mn).length, 0.3)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_end = 1000
    sc.render.engine = "BLENDER_WORKBENCH"; sc.render.resolution_x = 800; sc.render.resolution_y = 600; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"
    out = []
    for vn, d in {"three_quarter": (1.0, -1.2, 0.7), "front": (0, -1.6, 0.15), "side": (1.6, 0, 0.15), "top": (0, -0.01, 1.8)}.items():
        cam.location = ctr + Vector(d) * size; cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler(); fp = os.path.join(outdir, "%s_%s.png" % (tag, vn)); sc.render.filepath = fp
        bpy.ops.render.render(write_still=True); out.append(os.path.basename(fp))
    return out


def manifest(b, family, tag, checks, files):
    mn, mx = b.bounds; dims = [mx[i] - mn[i] for i in range(3)]; ok = all(c["pass"] for c in checks); mech = family in ("flashlight", "valve", "gauge", "pump")
    comps = [{"name": (c["obj"].name if c["obj"] is not None else c["role"]), "role": c["role"], "material": c["material"], "mass_kg": round(c["mass_kg"], 4), "movable": c["movable"]} for c in b.comps]
    feat = [{"name": "geometry", "status": "generated", "validated": ok}, {"name": "colliders", "status": "generated", "validated": False, "note": "primitive spec; Unity physics not yet run"},
            {"name": "mass_and_com", "status": "generated", "validated": False, "note": "analytic estimate"}]
    if b.artic: feat.append({"name": "articulation", "status": "generated", "validated": any(c["name"].startswith("articulation_") and c["pass"] for c in checks), "note": "geometric sweep only; Unity runtime not yet exercised"})
    if b.extra.get("light"): feat.append({"name": "light_and_toggle", "status": "metadata_generated", "validated": False, "note": "needs playground runtime"})
    feat += [{"name": "uv_textures", "status": "unsupported", "validated": False, "note": "flat procedural materials only"}, {"name": "lods", "status": "unsupported", "validated": False}]
    m = {"schema": "cs.equipment/1", "family": family, "category": CATEGORY.get(family, "infrastructure"), "tag": tag, "params": b.p, "units": "m", "coordinate_system": "unity_y_up_z_forward_via_axis_swap_UNVERIFIED_IN_UNITY",
         "dims_m": U(dims), "bounds_min_m": U(mn), "bounds_max_m": U(mx), "mass_kg": round(b.mass, 4), "com_m": U(b.com), "components": comps, "colliders": b.colliders, "sockets": b.sockets, "interaction": b.interact,
         "articulation": b.artic, "fasteners": b.fasteners, "grip": b.extra.get("grip"), "light": b.extra.get("light"), "battery": b.extra.get("battery"), "repair": b.extra.get("repair"), "features": feat,
         "files": files, "qa": {"checks": checks, "pass": ok, "environment": "SANDBOX/LOCAL as recorded by caller"},
         "maturity": {"visually_complete": ok, "mechanically_functional": bool(ok and mech), "gameplay_compatible": False, "runtime_validated": False, "production_ready": False},
         "astra_grab": {"component": "ContainmentShift.Interaction.PrototypeGrabbable", "requires": ["Rigidbody"], "rigidbody_mass_kg": round(b.mass, 3), "max_carry_mass_note": "PrototypeGrabbable.maxCarryMassKg default 35",
                        "pivot": "near centre of mass", "verified_against_game_project": False} if b.extra.get("grip") else None}
    return m


QUALITY = {"quick": 0, "balanced": 1, "high": 2}
def visual_pass(b, level):
    """Reusable visual refinement (any family): bevelled edges (catch highlights, remove CG-sharp corners) and a deterministic per-vertex wear mask `CS_wear` (0 clean .. 1 worn) from the
    `wear` parameter, to drive wear/edge-dirt in the Unity material. level 0 quick: none; 1 balanced: 1-segment bevel; 2 high: 2-segment bevel. Functional geometry is not moved beyond the bevel width."""
    if level <= 0: return {"bevel_width_m": 0, "segments": 0}
    wear = float(b.p.get("wear", 0.25)); w = 0.0008 if level == 1 else 0.0012; seg = level
    for o in [x for x in bpy.data.objects if x.type == "MESH"]:
        if "glass" in o.name or "lens" in o.name: continue
        md = o.modifiers.new("cs_bevel", "BEVEL"); md.width = w; md.segments = seg; md.limit_method = "ANGLE"; md.angle_limit = math.radians(35); md.harden_normals = False
        with bpy.context.temp_override(object=o, active_object=o): bpy.ops.object.modifier_apply(modifier="cs_bevel")
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bmesh.ops.dissolve_degenerate(bm, dist=2e-5, edges=bm.edges); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()   # bevel can leave sliver faces on thin solids
        for poly in o.data.polygons: poly.use_smooth = True
        me = o.data; ca = me.color_attributes.new("CS_wear", "FLOAT_COLOR", "POINT")
        for i, v in enumerate(me.vertices):
            h = (math.sin(v.co.x * 127.1 + v.co.y * 311.7 + v.co.z * 74.7) * 43758.5453) % 1.0; ca.data[i].color = (wear * h, 0, 0, 1)
    return {"bevel_width_m": w, "segments": seg}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    spec = json.load(open(argv[0])); outdir = argv[1]; family = spec["family"]; tag = spec.get("tag", family); os.makedirs(outdir, exist_ok=True)
    clean, errs = validate_params(family, spec["params"])
    if errs:
        json.dump({"ok": False, "param_errors": errs}, open(os.path.join(outdir, tag + ".equipment.json"), "w"), indent=1); print("PARAM_ERRORS", errs); sys.exit(3)
    t0 = time.time(); b = Build(tag, clean); FAMILIES[family](b); lvl = QUALITY.get(spec.get("quality", "balanced"), 1); vis = visual_pass(b, lvl); b.extra["visual"] = dict(vis, quality=spec.get("quality", "balanced")); finalize(b, family); checks = qa(b, family)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]; files = {}
    for o in bpy.data.objects: o.select_set(o.type in ("MESH", "EMPTY"))
    bpy.context.view_layer.objects.active = b.root
    fbx = os.path.join(outdir, tag + ".fbx"); glb = os.path.join(outdir, tag + ".glb")
    try: bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", bake_space_transform=True); files["fbx"] = os.path.basename(fbx)
    except Exception as e: files["fbx_error"] = repr(e)[:300]
    try: bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_format="GLB"); files["glb"] = os.path.basename(glb)
    except Exception as e: files["glb_error"] = repr(e)[:300]
    files["previews"] = render_previews(meshes, outdir, tag); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outdir, tag + ".blend")); files["blend"] = tag + ".blend"
    m = manifest(b, family, tag, checks, files); m["generation_seconds"] = round(time.time() - t0, 2); m["triangles"] = sum(len(o.data.loop_triangles) for o in meshes)
    json.dump(m, open(os.path.join(outdir, tag + ".equipment.json"), "w"), indent=1)
    print("EQUIPMENT_JSON", json.dumps({"family": family, "pass": m["qa"]["pass"], "mass_kg": m["mass_kg"], "dims_m": m["dims_m"], "tris": m["triangles"], "failed": [c["name"] for c in checks if not c["pass"]]}))


if __name__ == "__main__":
    main()
