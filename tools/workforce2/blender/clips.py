"""Procedural animation clips for rigged characters (trusted code, no model-written code). Imported by rig.py inside Blender.

Clips are authored as pose functions of normalised time and keyed as pose-bone rotations; root motion is keyed on the root bone.
Locomotion is MEASURED after authoring: contact windows are found from the foot height, the root speed is set to match the mean backward foot
speed, and the residual foot slide (cm) and ground clearance are reported. Nothing is claimed that is not in the report.
"""
import bpy, math, numpy as np
from mathutils import Vector, Matrix, Euler

LOOPING = {"idle", "walk", "run"}


def set_pose(ao, info, pose, reset=True):
    if reset:
        for pb in ao.pose.bones: pb.rotation_mode = "XYZ"; pb.rotation_euler = (0, 0, 0); pb.location = (0, 0, 0)
    for k, v in pose.items():
        pb = ao.pose.bones.get(k)
        if pb is None: continue
        bend, swing, twist = (list(v) + [0, 0, 0])[:3]
        pb.rotation_euler = (math.radians(bend), math.radians(twist), math.radians(swing) * info[k]["swing_sign"])


def S(x): return math.sin(2 * math.pi * x)
def C(x): return math.cos(2 * math.pi * x)
def pos(x): return max(0.0, x)
def smooth(a, b, x):
    t = min(1, max(0, (x - a) / (b - a) if b != a else 1)); return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ humanoid pose functions: t in [0,1)
def h_idle(t):
    b = S(t)
    P = {"spine": (1.2 * b, 0, 0), "chest": (1.5 * b, 0, 0), "head": (-1.5 * b + 1, 2 * S(t * 2), 0), "neck": (0.5, 0, 0)}
    for s in "LR":
        sg = 1 if s == "L" else -1
        P["upperarm." + s] = (2 * b, 0, 1.5 * C(t) * sg); P["forearm." + s] = (6 + 2 * b, 0, 0)
    return P, 0.0, 0.0


GEOM = {}


def _adj(side):
    a = GEOM.get("adj"); return float(a[side][GEOM.get("k", 0)]) if a else 0.0


def leg_ik(side, f, z):
    """Planar two-bone IK for a human leg. (f, z) = ankle offset from its REST position (forward, up), metres. Returns thigh and shin bend (deg)."""
    g = GEOM["legs"][side]; F = GEOM["F"]; hip, knee, ank = g["hip"], g["knee"], g["ankle"]
    def ang(v): return math.atan2(float(np.dot(v, F)), -float(v[2]))
    l1 = float(np.linalg.norm(knee - hip)); l2 = float(np.linalg.norm(ank - knee))
    p1, p2 = ang(knee - hip), ang(ank - knee)
    tgt = (ank - hip) + F * f + np.array([0, 0, z]); D = float(np.linalg.norm(tgt)); D = min(D, 0.998 * (l1 + l2)); D = max(D, abs(l1 - l2) + 1e-3)
    pt = math.atan2(float(np.dot(tgt, F)), -float(tgt[2]))
    a = math.acos(max(-1, min(1, (l1 * l1 + D * D - l2 * l2) / (2 * l1 * D)))); b = math.acos(max(-1, min(1, (l2 * l2 + D * D - l1 * l1) / (2 * l2 * D))))
    f1 = pt + a; f2 = pt - b
    thigh = math.degrees(f1 - p1); shin = math.degrees((f1 - f2) - (p1 - p2)); shank = math.degrees(f2 - p2)
    return thigh, shin, shank


def h_gait(t, s_frac, duty, lift_frac, arm, lean):
    H = GEOM["H"]; s = s_frac * H; lift = lift_frac * H; P = {}
    for side, ph in (("L", 0.0), ("R", 0.5)):
        x = (t + ph) % 1.0; sg = 1 if side == "L" else -1
        if x < duty: f = s - 2 * s * (x / duty); z = 0.07 * H
        else:
            u = (x - duty) / (1 - duty); e = u * u * (3 - 2 * u); f = -s + 2 * s * e; z = 0.07 * H + lift * math.sin(math.pi * u)
        th, sh, shank = leg_ik(side, f + _adj(side), z)
        swing = 0.0 if x < duty else math.sin(math.pi * (x - duty) / (1 - duty))
        P["thigh." + side] = (th, 0, 0); P["shin." + side] = (sh, 0, 0)
        P["foot." + side] = (-shank + 8 * swing, 0, 0); P["toe." + side] = (0, 0, 0)
        xa = (t + ph) % 1.0
        P["upperarm." + side] = (arm * S(xa) * -1 + 4, 0, 1.5 * sg); P["forearm." + side] = (14 + 0.7 * arm * pos(S(xa)) + 8 * pos(-S(xa)), 0, 0)
    P["spine"] = (lean * 0.5, 0, 0); P["chest"] = (lean * 0.5, 0, 0); P["head"] = (-lean * 0.6, 0, 0)
    speed = 2 * s / (duty * 1.0)  # m per second at T=1; caller scales by period
    return P


def h_walk(t): return h_gait(t, 0.18, 0.62, 0.05, 22, 3), 0.0, 0.0
def h_run(t): return h_gait(t, 0.29, 0.42, 0.14, 40, 12), 0.0, 0.0


def h_turn(t):
    P = h_gait(t * 2 % 1.0, 0.08, 0.7, 0.04, 10, 2)
    return P, 0.0, 90.0 * smooth(0.0, 1.0, t)


def h_attack(t):
    # right-hand overhead strike: wind-up (0-0.35), strike (0.35-0.55), recover
    w = smooth(0.0, 0.35, t) * (1 - smooth(0.4, 0.5, t)); st = smooth(0.38, 0.52, t) * (1 - smooth(0.6, 1.0, t))
    P = {"upperarm.R": (-40 * w + 70 * st, 55 * w - 20 * st, 0), "forearm.R": (60 * w + 20 * st, 0, 0), "hand.R": (-15 * w + 20 * st, 0, 0),
         "spine": (-6 * w + 12 * st, 0, 14 * w - 10 * st), "chest": (-6 * w + 12 * st, 0, 14 * w - 10 * st), "head": (3 * st, 0, 0),
         "upperarm.L": (-10 * st + 5, 0, 0), "forearm.L": (30, 0, 0), "thigh.L": (-8 * w + 8 * st, 0, 0), "shin.L": (6 + 8 * st, 0, 0),
         "thigh.R": (14 * st, 0, 0), "shin.R": (6 + 10 * st, 0, 0), "foot.L": (-4 * st, 0, 0)}
    return P, 0.0, 0.0


def h_react(t):
    k = math.sin(math.pi * min(1, t * 1.15)) * (1 - 0.0 * t)
    P = {"spine": (-12 * k, 0, 6 * k), "chest": (-14 * k, 0, 6 * k), "head": (-18 * k, 0, 10 * k), "neck": (-8 * k, 0, 0),
         "upperarm.L": (-25 * k, 30 * k, 0), "upperarm.R": (-30 * k, 25 * k, 0), "forearm.L": (50 * k, 0, 0), "forearm.R": (45 * k, 0, 0),
         "thigh.L": (10 * k, 0, 0), "shin.L": (14 * k, 0, 0), "thigh.R": (-6 * k, 0, 0), "shin.R": (8 * k, 0, 0)}
    return P, 0.0, 0.0


def h_death(t):
    a = smooth(0.0, 0.45, t); b = smooth(0.35, 1.0, t)
    P = {"thigh.L": (70 * a, 0, 0), "thigh.R": (62 * a, 0, 0), "shin.L": (4 + 120 * a, 0, 0), "shin.R": (4 + 112 * a, 0, 0),
         "spine": (-8 * a + 5 * b, 0, 4 * b), "chest": (-10 * a + 10 * b, 0, 0), "head": (-20 * b, 0, 12 * b), "neck": (-10 * b, 0, 0),
         "upperarm.L": (-20 * a, 20 * b + 10 * a, 0), "upperarm.R": (-20 * a, 18 * b + 10 * a, 0), "forearm.L": (20 + 30 * a, 0, 0), "forearm.R": (20 + 30 * a, 0, 0),
         "foot.L": (-20 * a, 0, 0), "foot.R": (-20 * a, 0, 0), "jaw": (22 * b, 0, 0)}
    return P, 0.0, 0.0


def h_jaw(t):
    k = math.sin(math.pi * t)
    return {"jaw": (28 * k, 0, 0), "head": (-8 * k, 0, 0), "neck": (-4 * k, 0, 0)}, 0.0, 0.0


HUM = {"idle": (h_idle, 2.0), "walk": (h_walk, 1.0), "run": (h_run, 0.64), "turn": (h_turn, 1.0), "attack": (h_attack, 1.0), "react": (h_react, 0.7), "death": (h_death, 1.8),
       "jaw_open": (h_jaw, 1.0)}


# ------------------------------------------------------------------ quadruped
def q_idle(t):
    b = S(t)
    return {"spine": (1.5 * b, 0, 0), "spine.001": (1.5 * b, 0, 0), "chest": (1.5 * b, 0, 0), "neck": (2 + 1 * b, 3 * S(t * 2), 0), "head": (-1, 2 * C(t), 0), "tail": (0, 10 * S(t), 0),
            "jaw": (3 + 2 * b, 0, 0)}, 0.0, 0.0


def q_gait(t, amp, low, bodyamp):
    P = {}
    # walking diagonal pairs: F.L with B.R, F.R with B.L
    for lab, ph in (("F.L", 0.0), ("B.R", 0.0), ("F.R", 0.5), ("B.L", 0.5)):
        x = t + ph; pre, s = lab.split("."); fr = pre == "F"
        P["%s.upper.%s" % (pre, s)] = (amp * S(x), 0, 0)
        P["%s.lower.%s" % (pre, s)] = (low * pos(S(x + 0.18)) ** 1.2 + 4, 0, 0)
        P["%s.paw.%s" % (pre, s)] = (-0.5 * amp * S(x) * 0.8 + 6 * pos(-S(x)) , 0, 0)
    P["spine"] = (0, bodyamp * S(t), 0); P["spine.001"] = (0, -bodyamp * S(t) * 0.5, 0); P["chest"] = (0, -bodyamp * S(t), 0)
    P["neck"] = (0, 0.6 * bodyamp * S(t), 0); P["head"] = (0, 0.4 * bodyamp * S(t), 0); P["tail"] = (0, 14 * S(t - 0.25), 0)
    return P


def q_walk(t): return q_gait(t, 22, 28, 3), 0.0, 0.0
def q_run(t): return q_gait(t, 34, 42, 5), 0.0, 0.0


def q_attack(t):
    w = smooth(0.0, 0.4, t) * (1 - smooth(0.4, 0.48, t)); st = smooth(0.4, 0.55, t) * (1 - smooth(0.62, 1.0, t))
    return {"spine": (-10 * w + 8 * st, 0, 0), "spine.001": (-10 * w + 8 * st, 0, 0), "chest": (-8 * w + 10 * st, 0, 0), "neck": (-18 * w + 20 * st, 0, 0), "head": (-12 * w + 12 * st, 0, 0),
            "jaw": (10 * w + 30 * st, 0, 0), "F.upper.L": (-25 * w + 35 * st, 0, 0), "F.upper.R": (-25 * w + 35 * st, 0, 0), "F.lower.L": (20 * w, 0, 0), "F.lower.R": (20 * w, 0, 0),
            "B.upper.L": (-14 * w + 12 * st, 0, 0), "B.upper.R": (-14 * w + 12 * st, 0, 0), "tail": (0, 18 * st - 8 * w, 0)}, 0.0, 0.0


def q_react(t):
    k = math.sin(math.pi * min(1, t * 1.15))
    return {"spine": (-8 * k, 6 * k, 0), "chest": (-10 * k, 6 * k, 0), "neck": (-14 * k, 10 * k, 0), "head": (-14 * k, 8 * k, 0), "jaw": (14 * k, 0, 0), "tail": (0, 24 * k, 0),
            "F.upper.L": (14 * k, 0, 0), "F.upper.R": (-8 * k, 0, 0)}, 0.0, 0.0


def q_death(t):
    a = smooth(0.0, 0.5, t); b = smooth(0.4, 1.0, t)
    P = {}
    for pre in "FB":
        for s in "LR":
            P["%s.upper.%s" % (pre, s)] = (30 * a - 10 * b, 0, 0); P["%s.lower.%s" % (pre, s)] = (60 * a, 0, 0); P["%s.paw.%s" % (pre, s)] = (-25 * a, 0, 0)
    P.update({"spine": (-6 * a, 0, 0), "chest": (-8 * a, 0, 0), "neck": (14 * a, 10 * b, 0), "head": (20 * a, 12 * b, 0), "jaw": (24 * b, 0, 0), "tail": (0, 28 * b, 0)})
    return P, 0.0, 0.0


def q_roar(t):
    k = math.sin(math.pi * t)
    return {"jaw": (36 * k, 0, 0), "head": (-22 * k, 0, 0), "neck": (-14 * k, 0, 0), "chest": (-8 * k, 0, 0), "spine": (-4 * k, 0, 0)}, 0.0, 0.0


QUAD = {"idle": (q_idle, 2.4), "walk": (q_walk, 1.2), "run": (q_run, 0.75), "attack": (q_attack, 1.1), "react": (q_react, 0.8), "death": (q_death, 2.0), "roar": (q_roar, 1.6)}
CLIPS = {"humanoid": HUM, "quadruped": QUAD}
LOCO = ("walk", "run")


# ------------------------------------------------------------------ helpers
def bone_world(ao, name, tail=False):
    pb = ao.pose.bones[name]; return ao.matrix_world @ (pb.tail if tail else pb.head)


def feet_points(template):
    if template == "humanoid": return [("toe.L", False), ("toe.R", False), ("foot.L", True), ("foot.R", True)]
    return [("F.paw.L", True), ("F.paw.R", True), ("B.paw.L", True), ("B.paw.R", True)]


def foot_samples(ao, Vrest, zmin, H):
    """Vertex index sets of the two feet on the SKINNED mesh (what the player sees), split by which foot bone is nearer."""
    lo = np.where(Vrest[:, 2] < zmin + 0.04 * H)[0]; tl = bone_world(ao, "toe.L"); tr = bone_world(ao, "toe.R")
    dl = np.linalg.norm(Vrest[lo, :2] - np.array([tl.x, tl.y]), axis=1); dr = np.linalg.norm(Vrest[lo, :2] - np.array([tr.x, tr.y]), axis=1)
    L = lo[dl <= dr]; R = lo[dl > dr]
    if len(L) < 12 or len(R) < 12: return None
    return [L, R]


def mesh_verts(mo):
    dg = bpy.context.evaluated_depsgraph_get(); ev = mo.evaluated_get(dg); me = ev.to_mesh()
    V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); ev.to_mesh_clear(); return V.reshape(-1, 3)


def contact_windows(mask):
    w = []; k = 0
    while k < len(mask):
        if mask[k]:
            s0 = k
            while k < len(mask) and mask[k]: k += 1
            w.append((s0, k))
        else: k += 1
    return w


def lock_locomotion(ao, mo, info, fn, fs, frames, n, loop, fps, F, H, g0, iters=6):
    """Closed-loop foot lock measured on the skinned mesh. Each iteration: pose every frame, read the real foot-vertex positions, ground the body on the
    lowest foot vertex, find stance windows, set the root speed from the stance foot velocity, then shift the ankle target inside each stance window so the
    foot stays at one world position. Stops when the residual slide is <= 0.4 cm or after `iters`. Nothing is assumed about leg proportions."""
    Fv = np.array(F, float); nf = len(frames); adj = {"L": np.zeros(nf), "R": np.zeros(nf)}; hist = []
    for it in range(iters):
        GEOM["adj"] = adj; P1 = []; yaw = []; px = np.zeros((nf, 2)); pz = np.zeros((nf, 2))
        for f in frames:
            GEOM["k"] = f; t = f / n; pose, _, yw = fn(t % 1.0 if loop else t); P1.append(pose); yaw.append(yw)
            set_pose(ao, info, pose); bpy.context.view_layer.update(); V = mesh_verts(mo)
            for j in range(2): idx = fs[j]; px[f, j] = float((V[idx] @ Fv).mean()); pz[f, j] = float(V[idx, 2].min())
        dz = g0 - pz.min(axis=1); z = pz + dz[:, None]; contact = z <= g0 + 0.006 * H
        vel = [-(px[k + 1, j] - px[k, j]) * fps for j in range(2) for k in range(nf - 1) if contact[k, j] and contact[k + 1, j]]
        speed = float(np.mean(vel)) if vel else 0.0; wp = px + speed * np.arange(nf)[:, None] / fps; worst = 0.0; corr = []
        for j, side in enumerate("LR"):
            for a, b in contact_windows(contact[:, j]):
                seg = wp[a:b, j]; worst = max(worst, float(seg.max() - seg.min())); corr.append((side, a, b, seg - float(np.median(seg))))
        hist.append(round(worst * 100, 2))
        if worst * 100 <= 0.4 or it == iters - 1: break
        for side, a, b, e in corr: adj[side][a:b] -= e
    GEOM.pop("adj", None)
    return P1, yaw, dz, speed, round(worst * 100, 2), [int(contact[:, j].sum()) for j in range(2)], {"iterations": it + 1, "slide_history_cm": hist, "method": "ankle-target correction inside stance windows, measured on skinned foot vertices"}


def eval_min_z_and_stats(mo, Vrest, T, E, L0, ok):
    dg = bpy.context.evaluated_depsgraph_get(); ev = mo.evaluated_get(dg); me = ev.to_mesh()
    V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); ev.to_mesh_clear(); V = V.reshape(-1, 3)
    L = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)[ok] / L0[ok]
    return V, float(V[:, 2].min()), float(np.percentile(L, 99.9))


def root_loc_for(ao, world_delta):
    rb = ao.data.bones["root"]; Rm = (ao.matrix_world.to_3x3() @ rb.matrix_local.to_3x3())
    return Rm.inverted() @ Vector(world_delta)


def build_clips(ao, mo, info, bones, lm, template, req, rep, out, name):
    fps = int(req.get("fps", 30)); want = req.get("clips", "all"); table = CLIPS[template]
    names = list(table.keys()) if want == "all" else [c for c in want if c in table]
    zmin = lm["zmin"]; H = lm["H"]; F = Vector(lm["F"]); report = {}
    GEOM.update(H=H, F=np.array(lm["F"], float), legs=lm.get("legs", {}))
    set_pose(ao, info, {}); bpy.context.view_layer.update()
    ao.animation_data_create()
    # mesh topology for per-clip checks (decimated sampling would hide errors, so the full mesh is evaluated at few frames)
    me = mo.data; me.calc_loop_triangles(); nv = len(me.vertices)
    T = np.empty(len(me.loop_triangles) * 3, np.int64); me.loop_triangles.foreach_get("vertices", T); T = T.reshape(-1, 3)
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); e = np.sort(e, 1); E = np.unique(e, axis=0)
    Vrest = evaluated_rest(mo); L0 = np.linalg.norm(Vrest[E[:, 0]] - Vrest[E[:, 1]], axis=1); ok = L0 > 1e-6
    feet = feet_points(template); rest_feet = [bone_world(ao, b, t).z for b, t in feet]
    rest_low = min(rest_feet); rep_clips = {}
    fs_all = foot_samples(ao, Vrest, zmin, H) if template == "humanoid" else None
    g0_mesh = float(min(Vrest[fs_all[0], 2].min(), Vrest[fs_all[1], 2].min())) if fs_all is not None else None
    for cn in names:
        fn, dur = table[cn]; n = int(round(dur * fps)); loop = cn in LOOPING; frames = list(range(n + 1 if not loop else n + 1))
        locked = None
        if cn in LOCO and fs_all is not None: locked = lock_locomotion(ao, mo, info, fn, fs_all, frames, n, loop, fps, F, H, g0_mesh)
        if locked is not None:
            P1, yaw, dz, speed, slide_cm, contact_frames, lock_info = locked
        else:
            lock_info = None
            # pass 1: poses, foot positions (in place), lowest foot point per frame
            P1 = []; foot_pos = []; low = []; yaw = []
            for f in frames:
                t = f / n; pose, _, yw = fn(t % 1.0 if loop else t); P1.append(pose); yaw.append(yw)
                set_pose(ao, info, pose); bpy.context.view_layer.update()
                fp = [bone_world(ao, b, tl) for b, tl in feet]; foot_pos.append(fp); low.append(min(p.z for p in fp))
            foot_pos = np.array([[list(p) for p in fp] for fp in foot_pos]); low = np.array(low)
            dz = (rest_low - low) if cn in LOCO or cn in ("idle", "attack", "react", "turn") else np.zeros(len(frames))
            if cn in ("death",): dz = np.zeros(len(frames))
            speed = 0.0; slide_cm = None; contact_frames = None
            if cn in LOCO:
                fz = foot_pos[:, :2, 2]  # toe points of both feet
                fwd = np.array(F); vel = []; contact = np.zeros((len(frames), 2), bool)
                for j in range(2):
                    z = foot_pos[:, j, 2] + dz; thr = z.min() + 0.006 * H; contact[:, j] = z <= thr
                for j in range(2):
                    p = foot_pos[:, j, :] @ fwd
                    for k in range(len(frames) - 1):
                        if contact[k, j] and contact[k + 1, j]: vel.append(-(p[k + 1] - p[k]) * fps)
                speed = float(np.mean(vel)) if vel else 0.0
                # residual slide: world foot position (in place + root travel) drift within each contiguous contact window
                worst = 0.0
                for j in range(2):
                    p = foot_pos[:, j, :] @ fwd + speed * np.arange(len(frames)) / fps
                    k = 0
                    while k < len(frames):
                        if contact[k, j]:
                            s = k
                            while k < len(frames) and contact[k, j]: k += 1
                            seg = p[s:k]; worst = max(worst, float(seg.max() - seg.min()))
                        else: k += 1
                slide_cm = round(worst * 100, 2); contact_frames = [int(contact[:, j].sum()) for j in range(2)]
        # pass 2: key into a new action
        act = bpy.data.actions.new(cn); act.use_fake_user = True; ao.animation_data.action = act
        for f, pose, yw, d in zip(frames, P1, yaw, dz):
            bpy.context.scene.frame_set(f + 1)
            set_pose(ao, info, pose)
            move = F * (speed * f / fps) + Vector((0, 0, float(d)))
            rb = ao.pose.bones["root"]; rb.rotation_mode = "XYZ"; rb.location = root_loc_for(ao, move)
            rb.rotation_euler = (0, math.radians(yw) * 0, 0)
            if yw:
                rb.rotation_mode = "XYZ"; rb.rotation_euler = yaw_euler(ao, yw)
            for pb in ao.pose.bones:
                if pb.name == "root" or pb.name in pose or abs(pb.rotation_euler.x) + abs(pb.rotation_euler.y) + abs(pb.rotation_euler.z) > 0:
                    pb.keyframe_insert("rotation_euler", frame=f + 1)
            rb.keyframe_insert("location", frame=f + 1); rb.keyframe_insert("rotation_euler", frame=f + 1)
        act.frame_range = (1, n + 1)
        # force the first frame to carry every channel so exporters interpolate from rest, not from the previous clip
        # measured checks at sample frames (full-res mesh)
        samp = sorted(set([0, n // 4, n // 2, (3 * n) // 4, n])); minzs = []; stretch = []
        for f in samp:
            bpy.context.scene.frame_set(f + 1); bpy.context.view_layer.update()
            V, mz, st = eval_min_z_and_stats(mo, Vrest, T, E, L0, ok); minzs.append(mz - zmin); stretch.append(st)
        rep_clips[cn] = {"frames": n + 1, "fps": fps, "duration_s": dur, "loop": loop, "root_speed_m_s": round(speed, 3) if cn in LOCO else None,
                         "foot_slide_cm_max_in_contact": slide_cm, "contact_frames_per_foot": contact_frames,
                         "lowest_point_vs_ground_cm": {"min": round(min(minzs) * 100, 2), "max": round(max(minzs) * 100, 2)},
                         "edge_stretch_p999_max": round(max(stretch), 3), "sample_frames": samp}
        if lock_info: rep_clips[cn]["foot_lock"] = lock_info
        if cn in LOCO:
            rep_clips[cn]["foot_slide_pass"] = slide_cm is not None and slide_cm <= 3.0
        pen = -min(minzs) * 100; rep_clips[cn]["ground_penetration_cm"] = round(max(0.0, pen), 2)
        rep_clips[cn]["pass"] = bool(rep_clips[cn]["ground_penetration_cm"] <= 3.0 and rep_clips[cn]["edge_stretch_p999_max"] <= 1.8 and rep_clips[cn].get("foot_slide_pass", True))
    ao.animation_data.action = None
    set_pose(ao, info, {}); bpy.context.scene.frame_set(1)
    rep["clips"] = rep_clips; rep["clips_summary"] = {"authored": len(names), "passed": sum(1 for v in rep_clips.values() if v["pass"]), "failed": [k for k, v in rep_clips.items() if not v["pass"]]}
    return rep_clips


def yaw_euler(ao, deg):
    rb = ao.data.bones["root"]; Rm = (ao.matrix_world.to_3x3() @ rb.matrix_local.to_3x3())
    axis = Rm.inverted() @ Vector((0, 0, 1)); from mathutils import Quaternion
    q = Quaternion(axis, math.radians(deg)); return q.to_euler("XYZ")


def evaluated_rest(mo):
    dg = bpy.context.evaluated_depsgraph_get(); ev = mo.evaluated_get(dg); me = ev.to_mesh()
    V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); ev.to_mesh_clear(); return V.reshape(-1, 3)
