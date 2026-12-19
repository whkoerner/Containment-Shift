"""Anatomy-aware rig planning: reusable anatomical modules assembled from the approved requirements.

This module PLANS a skeleton (pure data, no Blender). A bone has a ROLE:
  control   - animator-facing handle, never exported
  deform    - weighted to the mesh, exported
  ik_target - IK goal / pole, never exported
  runtime   - the subset exported to the game engine (all deform bones + root motion bone)
Modules are chosen from the requirements; a creature is NOT forced into a humanoid skeleton.
Status of each module is reported honestly: planned (this file) is not generated, validated or Unity-validated.
"""

ROLES = ("control", "deform", "ik_target", "runtime")
REGIONS = ("root", "pelvis", "spine", "chest", "shoulders", "neck", "head", "arms", "elbows", "wrists", "hands", "fingers", "hips", "knees", "ankles",
           "feet", "eyes", "eyelids", "jaw_upper", "jaw_lower", "tongue", "tail", "ears", "extra")


def B(name, parent, role="deform", region="extra", side=None, ik=None, note=""):
    return dict(name=name, parent=parent, role=role, region=region, side=side, ik=ik, note=note)


def _lr(fn):
    out = []
    for s in ("L", "R"): out += fn(s)
    return out


def m_core(spine=3, **_):
    bones = [B("root", None, "deform", "root", note="exported root-motion bone"), B("pelvis", "root", "deform", "pelvis")]
    prev = "pelvis"
    for i in range(1, spine + 1): bones.append(B("spine_%02d" % i, prev, "deform", "chest" if i == spine else "spine")); prev = "spine_%02d" % i
    return bones, prev


def m_neck_head(chest, neck=2, **_):
    bones = []; prev = chest
    for i in range(1, neck + 1): bones.append(B("neck_%02d" % i, prev, "deform", "neck")); prev = "neck_%02d" % i
    bones.append(B("head", prev, "deform", "head")); bones.append(B("head_ctrl", "head", "control", "head"))
    return bones, "head"


def m_arm(chest, fingers=False, **_):
    def one(s):
        b = [B("clavicle_" + s, chest, "deform", "shoulders", s), B("upperarm_" + s, "clavicle_" + s, "deform", "arms", s),
             B("forearm_" + s, "upperarm_" + s, "deform", "elbows", s), B("hand_" + s, "forearm_" + s, "deform", "wrists", s),
             B("ik_hand_" + s, "root", "ik_target", "hands", s, ik="forearm_" + s), B("pole_elbow_" + s, "root", "ik_target", "elbows", s)]
        if fingers:
            for f in ("thumb", "index", "middle", "ring", "pinky"):
                prev = "hand_" + s
                for i in range(1, 4 if f != "thumb" else 3):
                    n = "%s_%02d_%s" % (f, i, s); b.append(B(n, prev, "deform", "fingers", s)); prev = n
        return b
    return _lr(one)


def m_leg(pelvis, digitigrade=False, **_):
    def one(s):
        b = [B("thigh_" + s, pelvis, "deform", "hips", s), B("calf_" + s, "thigh_" + s, "deform", "knees", s)]
        if digitigrade: b.append(B("metatarsus_" + s, "calf_" + s, "deform", "ankles", s, note="raised heel: digitigrade"))
        b += [B("foot_" + s, b[-1]["name"], "deform", "ankles", s), B("ball_" + s, "foot_" + s, "deform", "feet", s),
              B("ik_foot_" + s, "root", "ik_target", "feet", s, ik="foot_" + s, note="foot locking target"), B("pole_knee_" + s, "root", "ik_target", "knees", s)]
        return b
    return _lr(one)


def m_quad_legs(pelvis, chest, **_):
    b = []
    for s in ("L", "R"):
        b += [B("scapula_" + s, chest, "deform", "shoulders", s), B("foreleg_up_" + s, "scapula_" + s, "deform", "arms", s), B("foreleg_low_" + s, "foreleg_up_" + s, "deform", "elbows", s),
              B("forepaw_" + s, "foreleg_low_" + s, "deform", "feet", s), B("ik_forepaw_" + s, "root", "ik_target", "feet", s, ik="forepaw_" + s),
              B("thigh_" + s, pelvis, "deform", "hips", s), B("calf_" + s, "thigh_" + s, "deform", "knees", s), B("hock_" + s, "calf_" + s, "deform", "ankles", s),
              B("hindpaw_" + s, "hock_" + s, "deform", "feet", s), B("ik_hindpaw_" + s, "root", "ik_target", "feet", s, ik="hindpaw_" + s)]
    return b


def m_eyes(head, eyelids=True, **_):
    b = [B("eye_target", "head", "control", "eyes", note="eye tracking aim target")]
    for s in ("L", "R"):
        b.append(B("eye_" + s, head, "deform", "eyes", s, note="independent eyeball rotation, aims at eye_target"))
        if eyelids:
            for lid in ("upper", "lower"): b.append(B("eyelid_%s_%s" % (lid, s), head, "deform", "eyelids", s, note="independent blink (normal/slow/asynchronous)"))
    return b


def m_jaw(head, expandable=False, tongue=True, segments=4, **_):
    b = [B("jaw_upper", head, "deform", "jaw_upper"), B("jaw_lower", head, "deform", "jaw_lower", note="primary hinge")]
    if expandable:
        prev = "jaw_lower"
        for i in range(1, segments + 1):
            b.append(B("jaw_lower_seg_%02d" % i, prev, "deform", "jaw_lower", note="flexible/independently articulated lower-jaw section (snake-like gape)")); prev = "jaw_lower_seg_%02d" % i
        for s in ("L", "R"): b.append(B("jaw_quadrate_" + s, head, "deform", "jaw_lower", s, note="free quadrate/hinge allowing the gape"))
        b.append(B("throat", "neck_02", "deform", "neck", note="throat expansion"))
    if tongue:
        prev = "jaw_lower"
        for i in range(1, 5): b.append(B("tongue_%02d" % i, prev, "deform", "tongue")); prev = "tongue_%02d" % i
    b.append(B("jaw_ctrl", "head", "control", "jaw_lower"))
    return b


def m_tail(base, n=6, **_):
    b = []; prev = base
    for i in range(1, n + 1): b.append(B("tail_%02d" % i, prev, "deform", "tail")); prev = "tail_%02d" % i
    return b


def m_ears(head, **_): return [B("ear_%s" % s, head, "deform", "ears", s) for s in ("L", "R")]


FACIAL_SHAPES = {"eyes_blink": ("eyelid_*", "corrective: lid closure without eyeball poke-through"), "jaw_open": ("jaw_*", "corrective: cheek/lip stretch while the jaw opens"),
                 "smile": ("cheek", "cheek deformation"), "throat_swell": ("throat", "throat deformation"), "mouth_close_seal": ("jaw_*", "lips/teeth meet without intersection")}


def plan(req):
    """req: dict with class ('humanoid','quadruped','organic_creature',...), rigging_enabled, skeleton_type, articulation{}, specialized_structures[], body_regions[],
    facial_blend_shapes[], text (description). Returns {'modules': [...], 'bones': [...], 'counts', 'warnings', 'status'}."""
    warn = []; art = req.get("articulation") or {}; cls = req.get("class") or "static_prop"
    text = ((req.get("text") or "") + " " + " ".join(req.get("specialized_structures") or [])).lower()
    if req.get("rigging_enabled") is False or cls in ("static_prop", "modular_architecture", "complete_room"):
        return {"modules": [], "bones": [], "counts": {}, "warnings": ["no skeleton planned for this asset type or rigging is off"], "status": "planned (nothing to rig)"}
    if cls == "linked_transforming": return {"modules": [], "bones": [], "counts": {}, "warnings": ["linked/transforming assets are not supported yet"], "status": "unsupported"}
    st = (req.get("skeleton_type") or "auto").lower()
    kind = "quadruped" if st == "quadruped" or (st == "auto" and cls == "quadruped") else "humanoid" if st == "humanoid" or (st == "auto" and cls == "humanoid") else "creature"
    expandable = any(k in text for k in ("gape", "snake-like jaw", "unhinge", "expandable jaw", "enormous mouth", "snake like jaw"))
    face = bool(art.get("jaw") or art.get("eyes") or art.get("eyelids") or art.get("tongue") or kind == "humanoid" or req.get("facial_blend_shapes") or expandable)
    mods = ["core"]; bones, chest = m_core(3 if kind != "creature" else 4); mods_used = {"core"}
    def add(name, bs):
        mods.append(name); bones.extend(bs)
    add("neck_head", m_neck_head(chest, neck=2)[0])
    if kind == "humanoid": add("arms", m_arm(chest, fingers=bool(art.get("fingers")) or True)); add("legs", m_leg("pelvis"))
    elif kind == "quadruped": add("quadruped_limbs", m_quad_legs("pelvis", chest))
    else:
        if "arm" in text or "hands" in text or art.get("fingers"): add("arms", m_arm(chest, fingers=bool(art.get("fingers"))))
        if "leg" in text or "walk" in text or "limb" in text or True: add("legs", m_leg("pelvis", digitigrade="digitigrade" in text or "hound" in text))
        warn.append("creature skeleton assembled from requirements; limb counts are not verified against the generated geometry (needs landmark detection)")
    if art.get("eyes") or art.get("eyelids") or face: add("eyes", m_eyes("head", eyelids=bool(art.get("eyelids")) or kind == "humanoid" or "blink" in text))
    if art.get("jaw") or art.get("tongue") or face: add("jaw", m_jaw("head", expandable=expandable, tongue=bool(art.get("tongue")) or expandable))
    if art.get("tail") or "tail" in text: add("tail", m_tail("pelvis"))
    if "ear" in text: add("ears", m_ears("head"))
    shapes = sorted(set((req.get("facial_blend_shapes") or []) + (["eyes_blink", "jaw_open"] if face else []) + (["throat_swell", "mouth_close_seal"] if expandable else [])))
    names = [b["name"] for b in bones]; assert len(names) == len(set(names)), "duplicate bone names"
    for b in bones:
        if b["parent"] and b["parent"] not in names: raise ValueError("bone %s has missing parent %s" % (b["name"], b["parent"]))
    runtime = [b["name"] for b in bones if b["role"] == "deform"]
    counts = {r: sum(1 for b in bones if b["role"] == r) for r in ("control", "deform", "ik_target")}; counts["runtime_exported"] = len(runtime)
    return {"kind": kind, "modules": mods, "bones": bones, "runtime_bones": runtime, "blend_shapes": [dict(name=n, **dict(zip(("bones", "purpose"), FACIAL_SHAPES.get(n, ("", ""))))) for n in shapes],
            "counts": counts, "expandable_jaw": expandable, "warnings": warn,
            "status": "PLANNED only: not yet generated in Blender, not weight-painted, not deformation- or Unity-validated"}
