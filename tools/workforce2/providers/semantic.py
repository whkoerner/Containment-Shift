"""Semantic bone identification from skeleton topology + geometry (no names are trusted: providers emit bone_0..bone_N).
Pure python (no bpy). Input: bones = {name: {"parent": name|None, "head": (x,y,z), "tail": (x,y,z)}}, world space, Z up (Blender).
Output: {"names": {old: new}, "roles": {...}, "unity_humanoid": {...}|None, "confidence": float, "notes": [...]}.
Heuristics: root = bone with the longest descent chain; a spine is the chain from the root through the first branch point;
head chain = topmost branch; two lateral chains branching at the upper spine = arms; two chains branching at the root = legs.
Side: +X = character left (Blender import convention, character faces -Y). That is an ASSUMPTION; side_confidence records it and
a 'verify_left_right' note is emitted so it is checked visually / in Unity before animation retargeting is trusted."""
from collections import defaultdict

LIMB_NAMES = {"arm": ["clavicle", "upperarm", "forearm", "hand"], "leg": ["thigh", "shin", "foot", "toe"]}
UNITY = {  # semantic name -> Unity HumanBodyBones
    "pelvis": "Hips", "spine": "Spine", "chest": "Chest", "neck": "Neck", "head": "Head",
    "thigh.L": "LeftUpperLeg", "shin.L": "LeftLowerLeg", "foot.L": "LeftFoot", "toe.L": "LeftToes",
    "thigh.R": "RightUpperLeg", "shin.R": "RightLowerLeg", "foot.R": "RightFoot", "toe.R": "RightToes",
    "clavicle.L": "LeftShoulder", "upperarm.L": "LeftUpperArm", "forearm.L": "LeftLowerArm", "hand.L": "LeftHand",
    "clavicle.R": "RightShoulder", "upperarm.R": "RightUpperArm", "forearm.R": "RightLowerArm", "hand.R": "RightHand"}
UNITY_REQUIRED = ["Hips", "Spine", "Head", "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "RightUpperLeg", "RightLowerLeg", "RightFoot",
                  "LeftUpperArm", "LeftLowerArm", "LeftHand", "RightUpperArm", "RightLowerArm", "RightHand"]


def _tree(bones):
    ch = defaultdict(list)
    for n, b in bones.items():
        if b.get("parent") in bones: ch[b["parent"]].append(n)
    return ch


def _depth(n, ch, memo):
    if n not in memo: memo[n] = 1 + max([_depth(c, ch, memo) for c in ch[n]] or [0])
    return memo[n]


def _chain(start, ch, memo):
    """follow the deepest child from start; returns the list of bones"""
    out = [start]
    while ch[out[-1]]: out.append(max(ch[out[-1]], key=lambda c: _depth(c, ch, memo)))
    return out


def identify(bones, up=2, left_sign=+1, lateral=0):
    ch = _tree(bones); memo = {}; notes = []; roots = [n for n, b in bones.items() if b.get("parent") not in bones]
    if not roots: return {"names": {}, "roles": {}, "unity_humanoid": None, "confidence": 0.0, "notes": ["no root bone"]}
    root = max(roots, key=lambda r: _depth(r, ch, memo)); roles = {}; names = {root: "pelvis"}
    # spine = from the root follow the child whose subtree reaches highest; stop at the first bone that has >=3 children (shoulder/neck branch point)
    def reach(n): return max([bones[n]["head"][up]] + [reach(c) for c in ch[n]])
    spine = [root]; cur = root
    while ch[cur]:
        cur = max(ch[cur], key=reach); spine.append(cur)
        if len(ch[cur]) >= 3: break
    branch = spine[-1]; limbs = {"arm": [], "leg": []}
    for k in ch[root]:
        if k not in spine and _depth(k, ch, memo) >= 3: limbs["leg"].append(_chain(k, ch, memo))
    top = []
    for k in ch[branch]:
        c = _chain(k, ch, memo); top.append(c)
    # head chain = highest tip among chains from the branch bone; arms = chains whose first bone is lateral
    def lat(c): return bones[c[-1]]["head"][lateral] - bones[branch]["head"][lateral]
    head_c = max(top, key=lambda c: (bones[c[-1]]["head"][up] if abs(lat(c)) < 0.35 * max(abs(lat(x)) for x in top + [[branch]]) + 1e-9 else -9)) if top else []
    arms = [c for c in top if c is not head_c and len(c) >= 3]
    conf = 1.0
    if len(arms) != 2: conf -= 0.4; notes.append("expected 2 arm chains, found %d" % len(arms))
    if len(limbs["leg"]) != 2: conf -= 0.4; notes.append("expected 2 leg chains, found %d" % len(limbs["leg"]))
    if not head_c: conf -= 0.4; notes.append("no head chain")
    # spine naming
    mids = spine[1:]
    for i, b in enumerate(mids): names[b] = "chest" if i == len(mids) - 1 and len(mids) > 1 else ("spine" if i == 0 else "spine.%03d" % i)
    if len(mids) == 1: names[mids[0]] = "spine"
    if head_c:
        if len(head_c) >= 2: names[head_c[0]] = "neck"; [names.__setitem__(b, "head" if j == 0 else "head.%03d" % j) for j, b in enumerate(head_c[1:])]
        else: names[head_c[0]] = "head"
    def side(c): return "L" if (bones[c[1] if len(c) > 1 else c[0]]["head"][lateral] - bones[root]["head"][lateral]) * left_sign > 0 else "R"
    for kind, chains in (("arm", arms), ("leg", limbs["leg"])):
        used = set()
        for c in chains:
            s = side(c)
            if s in used: s = "R" if s == "L" else "L"; notes.append("%s chains on same side; side assignment ambiguous" % kind); conf -= 0.2
            used.add(s); base = LIMB_NAMES[kind]
            off = 0 if kind == "leg" or len(c) >= 4 else 1   # arm without a clavicle: skip that name
            for j, b in enumerate(c):
                nm = base[j + off] if j + off < len(base) else base[-1] + ".%03d" % (j + off - len(base) + 1)
                names[b] = "%s.%s" % (nm, s)
    for n in bones:
        if n not in names: names[n] = "extra." + n; notes.append("unclassified bone %s" % n)
    uh = {UNITY[nm]: nm for nm in names.values() if nm in UNITY}
    missing = [u for u in UNITY_REQUIRED if u not in uh]
    sp = [bones[b]["head"] for b in spine]; sv = [sp[-1][i] - sp[0][i] for i in range(3)]; vert = abs(sv[up]) / max(sum(x * x for x in sv) ** 0.5, 1e-9)
    if vert < 0.6: missing = missing + ["upright_spine (vertical fraction %.2f)" % vert]; notes.append("spine is not upright: treat as non-humanoid (Generic rig)")
    humanoid = None if missing else {"mapping": {u: uh[u] for u in uh}, "confidence": round(max(conf, 0) * 0.9, 2), "needs_unity_avatar_check": True}
    if missing: notes.append("Unity Humanoid NOT valid (missing %s); use Generic" % missing)
    notes.append("verify_left_right: side from assumed convention (+lateral = character left); side_confidence 0.6")
    return {"names": names, "roles": {"root": root, "spine": spine, "arms": arms, "legs": limbs["leg"], "head": head_c}, "unity_humanoid": humanoid,
            "unity_humanoid_missing": missing, "confidence": round(max(conf, 0), 2), "side_confidence": 0.6, "notes": notes}
