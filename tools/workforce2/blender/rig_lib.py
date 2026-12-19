"""Rigging library (numpy + mathutils; imported by blender/rig.py inside Blender). No models, no generated code: deterministic geometry.

Pipeline: mesh -> landmarks (anatomy-aware, per template) -> skeleton spec -> topology-aware skin weights (surface diffusion, NOT through-space
distance) -> deformation measurements. Templates are plain data + a landmark function; add a template by adding `landmarks_<name>` and an entry
in TEMPLATES. Everything reports what it could not resolve (e.g. fingers fused) instead of inventing it.

Conventions: Z up, feet on z=0. `F` = forward unit vector, `Lt` = up x F (character's left). Bone spec fields:
  name, head, tail, parent, bend (world direction the tip moves for +X rotation), swing (world direction the tip moves for +swing), group
"""
import math, numpy as np
from mathutils import Vector

UP = np.array([0.0, 0.0, 1.0])


def unit(v):
    v = np.asarray(v, float); n = np.linalg.norm(v); return v / n if n > 1e-12 else v


# ------------------------------------------------------------------ mesh helpers
def weld(V, F, tol):
    """Position-weld (glTF/FBX split vertices at UV seams). Returns (Vw, Fw, map_original_to_welded)."""
    key = np.round(V / tol).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    return V[first], inv[F], inv


def adjacency(nv, F):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); e = np.sort(e, axis=1); e = np.unique(e, axis=0)
    return e


def seg_dist(P, a, b):
    """distance from points P (N,3) to segment a-b"""
    ab = b - a; L2 = float(ab @ ab) or 1e-12
    t = np.clip(((P - a) @ ab) / L2, 0.0, 1.0)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def clusters_1d(x, gap):
    x = np.sort(np.asarray(x))
    if len(x) == 0: return []
    cuts = np.where(np.diff(x) > gap)[0]
    out, s = [], 0
    for c in list(cuts) + [len(x) - 1]:
        out.append((x[s], x[c], c - s + 1)); s = c + 1
    return out


def kmeans1d(x, k, iters=30):
    x = np.asarray(x, float); c = np.percentile(x, np.linspace(8, 92, k))
    for _ in range(iters):
        lab = np.argmin(np.abs(x[:, None] - c[None, :]), axis=1)
        nc = np.array([x[lab == i].mean() if (lab == i).any() else c[i] for i in range(k)])
        if np.allclose(nc, c, atol=1e-6): break
        c = nc
    return lab, c


# ------------------------------------------------------------------ humanoid landmarks
def landmarks_humanoid(V, opts, warn):
    zmin, zmax = V[:, 2].min(), V[:, 2].max(); H = zmax - zmin
    foot = V[V[:, 2] < zmin + 0.05 * H]; ank = V[(V[:, 2] > zmin + 0.07 * H) & (V[:, 2] < zmin + 0.12 * H)]
    # facing: toes extend ahead of the ankle
    fwd = opts.get("forward")
    if fwd is None:
        dy = foot[:, 1].mean() - ank[:, 1].mean(); dx = foot[:, 0].mean() - ank[:, 0].mean()
        fwd = np.array([0, np.sign(dy) or -1.0, 0]) if abs(dy) >= abs(dx) else np.array([np.sign(dx), 0, 0]); warn.append("forward axis detected from foot geometry: %s" % fwd.tolist())
    F = unit(fwd); Lt = unit(np.cross(UP, F))
    l = (V - V.mean(0)) @ Lt; d = V @ F; z = V[:, 2]
    # torso centre and half width
    mid = V[(z > zmin + 0.62 * H) & (z < zmin + 0.70 * H) & (np.abs(l) < 0.22 * H)]
    l0 = float(np.median(((mid - V.mean(0)) @ Lt))) if len(mid) else 0.0
    lc = l - l0
    slab_l = lc[(z > zmin + 0.62 * H) & (z < zmin + 0.70 * H) & (np.abs(lc) < 0.30 * H)]
    half = 0.15 * H
    if len(slab_l):
        cs = [c for c in clusters_1d(slab_l, 0.012 * H) if c[2] > 12]
        # torso = the cluster that contains (or is nearest to) the centre line; arms hanging beside the body are separate clusters when there is air between
        if cs:
            # torso = centre-line cluster plus neighbouring shells while the air gap stays small relative to the extent so far (hollow, surface-only meshes);
            # an arm hanging beside the body is separated by a larger gap and stays out
            cs.sort(key=lambda c: c[0]); k0 = min(range(len(cs)), key=lambda i: 0.0 if cs[i][0] <= 0 <= cs[i][1] else min(abs(cs[i][0]), abs(cs[i][1])))
            lo, hi = cs[k0][0], cs[k0][1]; i, j = k0 - 1, k0 + 1; grew = True
            while grew:
                grew = False; ext = max(abs(lo), abs(hi))
                if j < len(cs) and cs[j][0] - hi < max(0.025 * H, 0.6 * ext): hi = cs[j][1]; j += 1; grew = True
                if i >= 0 and lo - cs[i][1] < max(0.025 * H, 0.6 * ext): lo = cs[i][0]; i -= 1; grew = True
            half = float(max(abs(lo), abs(hi)))
    P = lambda lat, dep, zz: (V.mean(0) + (l0 + lat) * Lt) * np.array([1, 1, 0]) + F * (dep - (V.mean(0) @ F)) * 0 + np.array([0, 0, zz]) if False else None
    base = V.mean(0)
    def world(lat, dep, zz):
        """(lateral offset from torso centre, depth along F, height) -> world"""
        p = base - (base @ Lt) * Lt - (base @ F) * F
        return p + (l0 + lat) * Lt + dep * F + np.array([0, 0, zz - p[2]])
    # --- legs: crotch = highest z (scanning down) where two leg clusters exist near the midline
    crotch = opts.get("crotch_z")
    if crotch is not None: warn.append("crotch height supplied by the request (%.3f m), not detected" % crotch)
    for zz in (np.arange(zmin + 0.62 * H, zmin + 0.2 * H, -0.005 * H) if crotch is None else []):
        sl = lc[(np.abs(z - zz) < 0.006 * H) & (np.abs(lc) < 0.2 * H)]
        cl = [c for c in clusters_1d(sl, 0.012 * H) if c[2] > 12]
        if len(cl) >= 2: crotch = zz; break
    if crotch is None: warn.append("no leg separation found; assumed crotch at 0.47H"); crotch = zmin + 0.47 * H
    hip_z = crotch + 0.045 * H
    legs = {}
    for s, nm in ((1, "L"), (-1, "R")):
        m = (s * lc > 0.01 * H) & (z < crotch - 0.02 * H) & (np.abs(lc) < 0.2 * H)
        pts = V[m]; lcs = s * lc[m]
        def ctr(zz, w=0.012 * H):
            sel = np.abs(pts[:, 2] - zz) < w
            if not sel.any(): return None
            q = pts[sel]; ql = lcs[sel]; cl = [c for c in clusters_1d(ql, 0.012 * H) if c[2] >= 12]
            if not cl: return q.mean(0)
            c0 = cl[0]; return q[(ql >= c0[0]) & (ql <= c0[1])].mean(0)  # the cluster nearest the centre line is the leg; arms hanging further out are other clusters
        top = ctr(crotch - 0.03 * H) if ctr(crotch - 0.03 * H) is not None else pts.mean(0)
        ank_z = zmin + 0.052 * H; a = ctr(ank_z)
        a = top * 0 + (a if a is not None else pts.mean(0))
        footm = pts[pts[:, 2] < zmin + 0.045 * H]
        toe_d = (footm @ F).max() if len(footm) else (a @ F)
        hip = np.array([top[0], top[1], hip_z]); hip = hip + (-(hip @ F) + (top @ F)) * F * 0
        ankle = np.array([a[0], a[1], ank_z]); kz = (hip_z + ank_z) / 2 + 0.01 * H
        kc = ctr(kz); knee = np.array([kc[0], kc[1], kz]) if kc is not None else (hip + ankle) / 2
        toe = ankle + F * (toe_d - ankle @ F) + np.array([0, 0, zmin + 0.012 * H - ank_z])
        legs[nm] = dict(hip=hip, knee=knee, ankle=ankle, toe=toe)
    # --- arms
    arms = {}
    base = V.mean(0)
    for s, nm in ((1, "L"), (-1, "R")):
        m = (s * lc > half + 0.035 * H) & (z > zmin + 0.08 * H)
        pts = V[m]
        if len(pts) < 200: warn.append("arm %s not found" % nm); continue
        c = pts.mean(0); u = unit(np.linalg.svd(pts - c, full_matrices=False)[2][0]); u = u if (u @ Lt) * s > 0 else -u
        t = (pts - c) @ u; tip = pts[np.argmax(t)]; tmax = t.max()
        degenerate = tmax < 0.15 * H
        if degenerate:
            # arms hugging the torso: only the hands stick out past the torso width, so the axis fit collapses. Rebuild the arm from the
            # shoulder (lateral extent of the upper chest, shoulder height) down to the lowest outermost point of the arm cluster.
            zsh = zmin + 0.79 * H; band = (np.abs(z - zsh) < 0.012 * H)
            lat = np.abs(lc[band]); sh_lat = float(np.percentile(lat, 90)) if len(lat) > 20 else 0.55 * half
            sh0 = base_pt = (V.mean(0) + (l0 + s * sh_lat) * Lt); sh0 = np.array([sh0[0], sh0[1], zsh])
            low = pts[pts[:, 2] <= np.percentile(pts[:, 2], 12)]; tip = low[np.argmax(np.linalg.norm(low - sh0, axis=1))]
            u = unit(tip - sh0); c = sh0; tmax = float(np.linalg.norm(tip - sh0))
            d = pts - c; along = d @ u; dist = np.linalg.norm(d - np.outer(along, u), axis=1)
            near = V[(s * lc > 0.25 * half) & (z < zsh + 0.04 * H)]; dn = near - c; an = dn @ u
            pts = near[(an > -0.05 * H) & (an < tmax + 0.02 * H) & (np.linalg.norm(dn - np.outer(an, u), axis=1) < 0.075 * H)]
            if len(pts) < 100: warn.append("arm %s: degenerate fit and too few points near the rebuilt axis" % nm); continue
            warn.append("arm %s hugs the torso: axis rebuilt from shoulder height to the lowest outer point (%d pts)" % (nm, len(pts)))
            t = (pts - c) @ u
        # shoulder joint: where the arm axis enters the torso (lateral offset = 0.85 * torso half width)
        t_sh = ((s * (l0 + s * half * 0.85) - (c @ Lt) * s) / ((u @ Lt) * s)) if abs(u @ Lt) > 1e-6 else -0.3 * H
        t_sh = max(t_sh, float(t.min()) - 0.03 * H)  # arms hanging beside the body: the shoulder cannot lie far above the highest arm point
        if degenerate: t_sh = 0.0
        sh = c + u * t_sh
        span = tmax - t_sh; hand = max(0.10 * H, 0.0); wr = c + u * (tmax - hand)
        # refine the arm line through elbow/wrist slab centroids
        def slab(tt, w=0.015 * H):
            q = pts[np.abs((pts - c) @ u - tt) < w]; return q.mean(0) if len(q) else c + u * tt
        el = slab(t_sh + (tmax - hand - t_sh) * 0.5); wr = slab(tmax - hand)
        sh_c = slab(t_sh + 0.02 * H); sh = sh if np.linalg.norm(sh - sh_c) < 0.08 * H else sh_c
        arms[nm] = dict(shoulder=sh, elbow=el, wrist=wr, tip=tip, u=u, c=c, pts=pts, tmax=tmax, hand=hand, side=s)
    head_v = V[z > zmin + 0.87 * H]
    return dict(H=H, zmin=zmin, zmax=zmax, F=F, Lt=Lt, l0=l0, lc=lc, half=half, legs=legs, arms=arms, hip_z=hip_z, crotch=crotch, base=base, world=world, head_v=head_v)


def fingers_for_arm(V, a, H, warn, nm):
    """Fingertips = farthest-point samples of the distance from the wrist inside the hand region (each finger is a local maximum of that field);
    knuckles are placed on the wrist-to-tip line. Fewer than five well-separated tips, or tips closer than ~1 cm, means the fingers are fused: that
    is reported and the hand gets one palm bone (nothing is invented)."""
    u = a["u"]; c = a["c"]; pts = a["pts"]; t = (pts - c) @ u; tmax = a["tmax"]; hand = a["hand"]; wr = a["wrist"]
    reg = pts[t > tmax - hand * 1.05]
    if len(reg) < 100: warn.append("hand %s: too few points to find fingers" % nm); return [], None
    dist = np.linalg.norm(reg - wr, axis=1); excl = 0.016 * H
    avail = np.ones(len(reg), bool); tips = []
    for _ in range(5):
        dd = np.where(avail, dist, -1); i = int(dd.argmax())
        if dd[i] < 0.35 * hand: break
        tips.append(reg[i]); avail &= np.linalg.norm(reg - reg[i], axis=1) > excl
    if len(tips) < 5:
        warn.append("hand %s: found %d fingertips; fingers treated as fused (one palm bone)" % (nm, len(tips))); return [], {"tips": len(tips)}
    tipsep = min(np.linalg.norm(x - y) for i, x in enumerate(tips) for y in tips[i + 1:])
    if tipsep < 0.007 * H: warn.append("hand %s: fingertips %.1f mm apart; treated as fused" % (nm, tipsep * 1000)); return [], {"tips": 5, "tipsep_mm": round(tipsep * 1000, 1)}
    # spread order: project tips onto the axis perpendicular to u with the largest variance
    T = np.array(tips); perp = T - T.mean(0); perp = perp - np.outer(perp @ u, u)
    ax = unit(np.linalg.svd(perp, full_matrices=False)[2][0]); pa = (T - T.mean(0)) @ ax
    order = list(np.argsort(pa)); len_ = [float(np.linalg.norm(T[i] - wr)) for i in range(5)]
    thumb_first = len_[order[0]] < len_[order[-1]]
    order = order if thumb_first else order[::-1]
    out = []
    for nme, i in zip(["thumb", "index", "middle", "ring", "pinky"], order):
        frac = 0.22 if nme == "thumb" else 0.45
        out.append(dict(name=nme, knuckle=wr + (T[i] - wr) * frac, tip=T[i]))
    return out, dict(tipsep_mm=round(tipsep * 1000, 1), thumb_side="low" if thumb_first else "high")


# ------------------------------------------------------------------ humanoid skeleton
def skeleton_humanoid(V, opts, warn):
    lm = landmarks_humanoid(V, opts, warn); H = lm["H"]; F = lm["F"]; Lt = lm["Lt"]; legs = lm["legs"]; arms = lm["arms"]
    B = []
    def bone(name, head, tail, parent, bend, swing=None, group="body", deform=True): B.append(dict(name=name, head=np.asarray(head, float), tail=np.asarray(tail, float), parent=parent, bend=np.asarray(bend, float), swing=None if swing is None else np.asarray(swing, float), group=group, deform=deform))
    hips = (legs["L"]["hip"] + legs["R"]["hip"]) / 2
    root0 = np.array([hips[0], hips[1], 0.0])
    bone("root", root0, root0 + F * 0.08 * H * 0 + np.array([0, 0, 0.06 * H]), None, F, group="root", deform=False)
    sh_z = np.mean([a["shoulder"][2] for a in arms.values()]) if arms else lm["zmin"] + 0.8 * H
    neck_z = sh_z + 0.02 * H; hp = hips
    ctr = lambda z: np.array([hips[0], hips[1], z])
    bone("pelvis", hp, ctr(hp[2] + 0.10 * H), "root", F, Lt)
    z1, z2, z3 = hp[2] + 0.10 * H, hp[2] + 0.20 * H, neck_z - 0.01 * H
    bone("spine", ctr(z1), ctr(z2), "pelvis", F, Lt); bone("chest", ctr(z2), ctr(z3), "spine", F, Lt)
    bone("neck", ctr(z3), ctr(neck_z + 0.045 * H), "chest", F, Lt)
    head_top = lm["zmax"]; hb = ctr(neck_z + 0.045 * H); ht = np.array([hips[0], hips[1], head_top])
    bone("head", hb, ht, "neck", F, Lt)
    # jaw: pivot below/behind the face, tip toward the chin
    hv = lm["head_v"]; hz0 = hv[:, 2].min(); hh = head_top - hz0
    hd = hv @ F; fmax = hd.max(); fmin = hd.min()
    pj = np.array([hips[0], hips[1], hz0 + 0.38 * hh]); pj = pj + F * (fmin + 0.45 * (fmax - fmin) - pj @ F)
    chin = pj + F * 0.40 * (fmax - fmin) + np.array([0, 0, -0.20 * hh])
    bone("jaw", pj, chin, "head", -np.array([0, 0, 1.0]), None, group="face")
    lm["jaw_pivot"] = pj; lm["head_zmin"] = hz0; lm["head_h"] = hh; lm["head_fd"] = (fmin, fmax)
    for nm, a in arms.items():
        s = a["side"]
        base = ctr(z3)
        bone("clavicle." + nm, base + Lt * s * 0.015 * H, a["shoulder"], "chest", F, UP, group="arm")
        bone("upperarm." + nm, a["shoulder"], a["elbow"], "clavicle." + nm, F, UP, group="arm")
        bone("forearm." + nm, a["elbow"], a["wrist"], "upperarm." + nm, F, UP, group="arm")
        fin, info = fingers_for_arm(V, a, H, warn, nm)
        hand_end = (fin[2]["knuckle"] if fin else a["wrist"] + a["u"] * 0.045 * H)
        bone("hand." + nm, a["wrist"], hand_end, "forearm." + nm, -UP, F, group="hand")
        a["fingers"] = fin; a["finger_info"] = info
        for f in fin:
            p = f["knuckle"]; q = f["tip"]
            # curl toward the palm: for a palm-down A-pose the palm faces -Z
            for i in range(3):
                h = p + (q - p) * (i / 3.0); tl = p + (q - p) * ((i + 1) / 3.0)
                par = "hand." + nm if i == 0 else "%s.%d.%s" % (f["name"], i, nm)
                bone("%s.%d.%s" % (f["name"], i + 1, nm), h, tl, par, -UP, F, group="finger")
    for nm, g in legs.items():
        s = 1 if nm == "L" else -1
        bone("thigh." + nm, g["hip"], g["knee"], "pelvis", F, Lt * s * 0 + Lt * s, group="leg")
        bone("shin." + nm, g["knee"], g["ankle"], "thigh." + nm, -F, None, group="leg")
        bone("foot." + nm, g["ankle"], g["ankle"] * 0 + g["ankle"] + F * ((g["toe"] - g["ankle"]) @ F) * 0.7 + np.array([0, 0, g["toe"][2] - g["ankle"][2]]) * 0.7, "shin." + nm, -UP, None, group="foot")
        bone("toe." + nm, B[-1]["tail"], g["toe"], "foot." + nm, -UP, None, group="foot")
    return B, lm


def face_bones(bones, lm, spec, warn):
    """Optional facial/mouth bones appended to a built skeleton. spec: {eyes, eyelids, tongue, expandable_jaw, jaw_segments}. POSITIONS ARE ESTIMATED from head proportions
    (no eye/teeth landmark detection yet), so each is recorded as estimated; geometry deformation is measured by the deformation tests, never assumed.
    Returns the names added."""
    names = {b["name"] for b in bones}; added = []; F = lm["F"]; Lt = lm["Lt"]; UP = np.array([0, 0, 1.0]); pj = lm["jaw_pivot"]; hz0 = lm["head_zmin"]; hh = lm["head_h"]; fmin, fmax = lm["head_fd"]; fr = fmax - fmin
    if "head" not in names or "jaw" not in names: warn.append("facial bones skipped: no head/jaw in this skeleton"); return added
    c0 = pj - F * (pj @ F) - Lt * (pj @ Lt)
    def at(f, lat, z): q = c0 + F * f + Lt * lat; q[2] = z; return q
    def bone(name, head, tail, parent, bend, group="face"):
        if name in names: return
        bones.append(dict(name=name, head=np.asarray(head, float), tail=np.asarray(tail, float), parent=parent, bend=np.asarray(bend, float), swing=None, group=group, deform=True, estimated=True)); names.add(name); added.append(name)
    if spec.get("eyes") or spec.get("eyelids"):
        for s, nm in ((1, "L"), (-1, "R")):
            ez = hz0 + 0.62 * hh; ep = at(fmin + 0.80 * fr, s * 0.17 * fr, ez)
            if spec.get("eyes"): bone("eye." + nm, ep, ep + F * 0.03 * hh, "head", UP)
            if spec.get("eyelids"):
                bone("eyelid_upper." + nm, ep + UP * 0.012 * hh, ep + UP * 0.05 * hh + F * 0.01 * hh, "head", F); bone("eyelid_lower." + nm, ep - UP * 0.012 * hh, ep - UP * 0.04 * hh + F * 0.01 * hh, "head", F)
    if spec.get("tongue"):
        tz = pj[2] + 0.025 * hh; prev = "jaw"; n = 4; L = 0.30 * fr
        for i in range(n):
            bone("tongue.%02d" % (i + 1), at(pj @ F + 0.05 * fr + L * i / n, 0, tz), at(pj @ F + 0.05 * fr + L * (i + 1) / n, 0, tz), prev, UP); prev = "tongue.%02d" % (i + 1) if ("tongue.%02d" % (i + 1)) in names else prev
    if spec.get("expandable_jaw"):
        seg = int(spec.get("jaw_segments") or 3); jb = next(b for b in bones if b["name"] == "jaw"); d = jb["tail"] - jb["head"]; prev = "jaw"; p0 = jb["tail"]
        for i in range(seg):
            q = p0 + (d / (np.linalg.norm(d) + 1e-9)) * 0.12 * fr; bone("jaw_seg.%02d" % (i + 1), p0, q, prev, -UP); prev = "jaw_seg.%02d" % (i + 1); p0 = q
    if spec.get("throat") and "neck" in names: bone("throat", pj - UP * 0.08 * hh, pj - UP * 0.30 * hh, "neck", F)
    return added


# ------------------------------------------------------------------ quadruped (creature) landmarks
def skeleton_quadruped(V, opts, warn):
    """Quadruped/creature template (spine along the longest horizontal axis; four limbs; optional tail; jaw). `forward` must be supplied
    (head direction cannot be detected reliably from an arbitrary creature mesh): opts['forward'] = unit vector along the body axis toward the head."""
    fwd = opts.get("forward")
    if fwd is None: raise ValueError("quadruped template needs forward (axis pointing from tail to head)")
    F = unit(fwd); Lt = unit(np.cross(UP, F)); zmin, zmax = V[:, 2].min(), V[:, 2].max(); H = zmax - zmin
    d = V @ F; l = V @ Lt; z = V[:, 2]
    dmin, dmax = d.min(), d.max(); Ld = dmax - dmin; c0 = V.mean(0); l0 = float(np.median(l))
    P = lambda dep, lat, zz: (np.array([0, 0, 0.0]) + F * dep + Lt * (l0 + lat) + np.array([0, 0, zz]))
    # body axis height: median z of the mid-body slab between 35%..65% of the length; spine arc follows slab centroids
    def slab_c(a, b):
        m = (d > dmin + a * Ld) & (d < dmin + b * Ld)
        q = V[m]; zz = np.percentile(q[:, 2], 62) if len(q) else c0[2]; return zz
    stations = [0.10, 0.22, 0.36, 0.50, 0.64, 0.78, 0.90]
    sp = [P(dmin + s * Ld, 0, slab_c(s - 0.06, s + 0.06)) for s in stations]
    B = []
    def bone(name, head, tail, parent, bend, swing=None, group="body", deform=True): B.append(dict(name=name, head=np.asarray(head, float), tail=np.asarray(tail, float), parent=parent, bend=np.asarray(bend, float), swing=None if swing is None else np.asarray(swing, float), group=group, deform=deform))
    root0 = np.array([sp[3] @ np.array([1, 0, 0]), sp[3] @ np.array([0, 1, 0]), 0.0]); root0 = P(dmin + 0.5 * Ld, 0, 0)
    bone("root", root0, root0 + np.array([0, 0, 0.1 * H]), None, F, group="root", deform=False)
    bone("pelvis", sp[1], sp[2], "root", F, Lt)
    bone("spine", sp[2], sp[3], "pelvis", F, Lt); bone("spine.001", sp[3], sp[4], "spine", F, Lt); bone("chest", sp[4], sp[5], "spine.001", F, Lt)
    bone("neck", sp[5], sp[6], "chest", F, Lt)
    head_tip = P(dmax, 0, slab_c(0.90, 1.0) * 0 + np.percentile(V[d > dmax - 0.08 * Ld][:, 2], 50))
    bone("head", sp[6], head_tip, "neck", F, Lt)
    hv = V[d > dmax - 0.2 * Ld]; hz0 = hv[:, 2].min(); hh = hv[:, 2].max() - hz0
    pj = P(dmax - 0.16 * Ld, 0, hz0 + 0.30 * hh); chin = P(dmax - 0.01 * Ld, 0, hz0 + 0.02 * hh)
    bone("jaw", pj, chin, "head", -UP, group="face")
    # tail (only if the rear 12% is a thin extension): a short two-bone chain when present
    rear = V[d < dmin + 0.12 * Ld]; width = np.percentile(l, 95) - np.percentile(l, 5)
    if rear.size and (rear[:, 2].max() - rear[:, 2].min()) < 0.45 * H and (np.percentile(rear @ Lt, 95) - np.percentile(rear @ Lt, 5)) < 0.45 * width:
        t1 = P(dmin + 0.04 * Ld, 0, rear[:, 2].mean()); t0 = sp[0]
        bone("tail", t0, t1, "pelvis", -F, Lt, group="tail"); lm_tail = True
    else: lm_tail = False; warn.append("no distinct tail detected (rear section is as thick as the body); no tail bones")
    limbs = {}
    for fr, rr, side in ((("front", 0.72, 0.99), "front", 1), (("front", 0.72, 0.99), "front", -1), (("rear", 0.01, 0.30), "rear", 1), (("rear", 0.01, 0.30), "rear", -1)):
        pass
    for end, (a, b), pre in (("front", (0.62, 0.98), "F"), ("rear", (0.02, 0.38), "B")):
        for s, nm in ((1, "L"), (-1, "R")):
            m = (d > dmin + a * Ld) & (d < dmin + b * Ld) & (s * (l - l0) > 0.12 * (np.percentile(l, 95) - np.percentile(l, 5))) & (z < zmin + 0.62 * H)
            q = V[m]
            if len(q) < 300: warn.append("%s %s limb not found" % (end, nm)); continue
            foot = q[q[:, 2] < zmin + 0.06 * H]
            if len(foot) < 20: foot = q[np.argsort(q[:, 2])[:50]]
            fp = foot.mean(0); fp = np.array([fp[0], fp[1], zmin + 0.02 * H])
            top_l = float((q @ Lt).mean()); sp_z = slab_c(0.5, 0.5) * 0 + np.percentile(V[(d > dmin + a * Ld) & (d < dmin + b * Ld)][:, 2], 70)
            shoulder = P(float(fp @ F), top_l - l0, sp_z * 0 + (sp_z if sp_z > zmin + 0.5 * H else zmin + 0.62 * H)) + F * 0
            # limb chain in the leg's own plane: upper, lower, paw
            hip = shoulder; ank = fp + np.array([0, 0, 0.12 * H]); mid = (hip + ank) / 2
            kc = q[np.abs(q[:, 2] - mid[2]) < 0.04 * H]; kn = kc.mean(0) if len(kc) else mid
            kn = np.array([kn[0], kn[1], mid[2]]); kn = kn + (F * 0.0)
            bone("%s.upper.%s" % (pre, nm), hip, kn, "chest" if pre == "F" else "pelvis", F, Lt * s, group="leg")
            bone("%s.lower.%s" % (pre, nm), kn, ank, "%s.upper.%s" % (pre, nm), -F if pre == "B" else F, None, group="leg")
            bone("%s.paw.%s" % (pre, nm), ank, fp + F * 0.08 * H, "%s.lower.%s" % (pre, nm), -UP, None, group="foot")
            limbs[pre + nm] = dict(hip=hip, knee=kn, ankle=ank, foot=fp)
    lm = dict(H=H, zmin=zmin, zmax=zmax, F=F, Lt=Lt, l0=l0, limbs=limbs, Ld=Ld, jaw_pivot=pj, head_zmin=hz0, head_h=hh, head_fd=(dmax - 0.2 * Ld, dmax), tail=lm_tail)
    return B, lm


TEMPLATES = {"humanoid": skeleton_humanoid, "quadruped": skeleton_quadruped}


# ------------------------------------------------------------------ skin weights
GROUP_BLEND_M = {"finger": 0.012, "hand": 0.03, "face": 0.02, "arm": 0.11, "leg": 0.10, "foot": 0.035, "body": 0.12, "tail": 0.07, "root": 0.09}


def _diffuse(W, E, deg, K, alpha=0.55, cap=400):
    for it in range(min(int(K.max()), cap)):
        nbr = np.zeros_like(W); np.add.at(nbr, E[:, 0], W[E[:, 1]]); np.add.at(nbr, E[:, 1], W[E[:, 0]]); nbr /= deg[:, None]
        act = (it < K)[:, None]; W = np.where(act, (1 - alpha) * W + alpha * nbr, W)
    return W


def restrict_cross_region(W, home, deform, radius=1):
    """Zero every influence that is more than `radius` skeleton-tree steps from the vertex's home bone, then renormalize (one-hot on the home bone if nothing is left).
    Stops one thigh capturing the other thigh's vertices, one finger dragging its neighbour, arm weights leaking over the sternum or torso side."""
    names = [b["name"] for b in deform]; ix = {n: i for i, n in enumerate(names)}; nb = len(names); adj = [[] for _ in range(nb)]
    for i, b in enumerate(deform):
        p = b["parent"]
        if p in ix: adj[i].append(ix[p]); adj[ix[p]].append(i)
    A = np.zeros((nb, nb), bool)
    for i in range(nb):
        seen = {i}; fr = [i]
        for _ in range(radius):
            fr = [k for j in fr for k in adj[j] if k not in seen]; seen.update(fr)
        A[i, list(seen)] = True
    M = A[home]; W2 = np.where(M, W, 0.0); sm = W2.sum(1, keepdims=True); bad = sm[:, 0] <= 1e-6
    sm[bad] = 1; W2 = W2 / sm; W2[bad] = 0; W2[np.where(bad)[0], home[bad]] = 1.0
    return W2.astype(np.float32)


def skin_weights(Vw, Fw, bones, lm, opts):
    """Topology-aware weights on the welded surface. (1) nearest-bone labels with a connectivity (majority) filter so every bone owns a connected
    patch; (2) diffusion over mesh EDGES on a coarse proxy of the surface so limbs touching the torso in space do not bleed into it, blend width in
    metres per bone group; (3) prolongation to full resolution with a short smoothing pass; max 4 influences per vertex."""
    deform = [b for b in bones if b["deform"]]; nb = len(deform); nv = len(Vw); H = lm["H"]
    D = np.stack([seg_dist(Vw, b["head"], b["tail"]) for b in deform], axis=1)
    rad = np.array([{"finger": 0.55, "face": 0.9}.get(b["group"], 1.0) for b in deform])
    fing = np.array([b["group"] == "finger" for b in deform])
    D = np.where(fing[None, :] & (D > 0.02 * H), 1e9, D)
    est = np.array([bool(b.get("estimated")) for b in deform])
    D = np.where(est[None, :] & (D > 0.03 * H), 1e9, D)   # estimated (not landmark-detected) facial bones may only claim vertices right next to them, so they cannot steal head/jaw regions   # a finger bone may only claim vertices close to it (hands hang beside thighs/hips)
    lab = np.argmin(D * rad[None, :], axis=1)
    names = [b["name"] for b in deform]
    if "jaw" in names:
        ji = names.index("jaw"); hi = names.index("head"); pj = lm["jaw_pivot"]; F = lm["F"]
        m = (Vw[:, 2] < pj[2] + 0.012 * H) & ((Vw @ F) > (pj @ F) - 0.005 * H) & (Vw[:, 2] > lm["head_zmin"] - 0.01 * H) & ((Vw @ F) > lm["head_fd"][0])
        m &= (lab == hi) | (lab == ji); lab[m] = ji
    if opts.get("crotch_split") and {"pelvis", "thigh.L", "thigh.R"} <= set(names):
        # pelvis-owned vertices below the hip joints sit between/over the thighs; give each to the thigh on its own side so the crotch is not a single rigid pelvis patch spanning both legs
        pi = names.index("pelvis"); tl = names.index("thigh.L"); tr = names.index("thigh.R"); bL = deform[tl]; bR = deform[tr]
        zhip = 0.5 * (bL["head"][2] + bR["head"][2]); R_ = np.array(bL["head"]) - np.array(bR["head"]); R_ = R_ / (np.linalg.norm(R_) + 1e-9)
        mid = 0.5 * (np.array(bL["head"]) + np.array(bR["head"])); side = (Vw - mid) @ R_
        m = (lab == pi) & (Vw[:, 2] < zhip + float(opts.get("crotch_margin", 0.0)) * H)
        lab[m & (side >= 0)] = tl; lab[m & (side < 0)] = tr
    # ---- coarse proxy by vertex clustering
    vox = float(opts.get("proxy_voxel", 0.0075)) * H
    key = np.floor((Vw - Vw.min(0)) / vox).astype(np.int64); _, cl = np.unique(key, axis=0, return_inverse=True); cl = cl.reshape(-1); nc = int(cl.max()) + 1
    Fp = cl[Fw]; keep = (Fp[:, 0] != Fp[:, 1]) & (Fp[:, 1] != Fp[:, 2]) & (Fp[:, 0] != Fp[:, 2]); Fp = Fp[keep]
    Ep = adjacency(nc, Fp); degp = np.bincount(Ep.ravel(), minlength=nc).astype(float); degp[degp == 0] = 1
    votes = np.zeros((nc, nb)); np.add.at(votes, (cl, lab), 1); labp = votes.argmax(1)
    for _ in range(3):  # connectivity filter on the proxy
        v2 = np.zeros((nc, nb)); np.add.at(v2, (Ep[:, 0], labp[Ep[:, 1]]), 1); np.add.at(v2, (Ep[:, 1], labp[Ep[:, 0]]), 1)
        maj = v2.argmax(1); frac = v2[np.arange(nc), maj] / degp
        flip = (maj != labp) & (frac > 0.66) & (v2[np.arange(nc), labp] / degp < 0.34); labp[flip] = maj[flip]
    Wp = np.zeros((nc, nb), np.float32); Wp[np.arange(nc), labp] = 1.0
    elen_p = float(np.linalg.norm(np.zeros(1)) or 1.0)
    cen = np.zeros((nc, 3)); np.add.at(cen, cl, Vw); cen /= np.bincount(cl, minlength=nc)[:, None]
    elen_p = float(np.linalg.norm(cen[Ep[:, 0]] - cen[Ep[:, 1]], axis=1).mean())
    blend = np.array([GROUP_BLEND_M.get(deform[i]["group"], 0.06) * (H / 1.75) * float(opts.get("blend_scale", 1.0)) for i in labp])
    Kp = np.maximum(1, np.round(0.9 * (blend / max(elen_p, 1e-6)) ** 2)).astype(int)
    Wp = _diffuse(Wp, Ep, degp, Kp)
    W = Wp[cl].astype(np.float32)
    # a short full-resolution pass removes the proxy's staircase
    E = adjacency(nv, Fw); deg = np.bincount(E.ravel(), minlength=nv).astype(float); deg[deg == 0] = 1
    W = _diffuse(W, E, deg, np.full(nv, max(2, int(round((vox / max(np.linalg.norm(Vw[E[:, 0]] - Vw[E[:, 1]], axis=1).mean(), 1e-6)) ** 2 * 0.3)))), cap=40)
    if opts.get("region_restrict"):  # anatomical cross-region restriction: a vertex owned by bone L may only take weight from L and bones within `radius` steps of L in the skeleton tree
        W = restrict_cross_region(W, labp[cl], deform, int(opts["region_restrict"]))
    idx = np.argsort(-W, axis=1)[:, 4:]; W2 = W.copy(); np.put_along_axis(W2, idx, 0, axis=1)
    sm = W2.sum(1, keepdims=True); sm[sm == 0] = 1; W2 /= sm
    return W2, names, lab


def influences_stats(W, names, lab):
    nz = (W > 0.01).sum(1)
    return {"max_influences": int(nz.max()), "mean_influences": round(float(nz.mean()), 2), "bones_without_vertices": [n for i, n in enumerate(names) if not (lab == i).any()]}
