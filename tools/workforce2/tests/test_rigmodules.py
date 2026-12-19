import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import rigmodules as rm

def names(p): return {b["name"] for b in p["bones"]}

def test_humanoid_has_fingers_face_and_ik():
    p = rm.plan({"class": "humanoid", "articulation": {"fingers": True, "eyes": True, "eyelids": True, "jaw": True, "tongue": True}})
    n = names(p); assert {"hand_L", "index_01_R", "thumb_02_L", "eye_L", "eyelid_upper_R", "jaw_lower", "tongue_03", "ik_foot_L", "pole_knee_R"} <= n
    assert p["counts"]["control"] and p["counts"]["ik_target"] and p["counts"]["runtime_exported"] == p["counts"]["deform"]
    assert all(b["role"] == "deform" for b in p["bones"] if b["name"] in p["runtime_bones"]) and "PLANNED only" in p["status"]

def test_quadruped_is_not_humanoid():
    n = names(rm.plan({"class": "quadruped", "articulation": {"tail": True}}))
    assert "forepaw_L" in n and "hock_R" in n and "tail_03" in n and "upperarm_L" not in n and "clavicle_L" not in n

def test_grinning_widow_gets_expandable_jaw_and_throat():
    p = rm.plan({"class": "organic_creature", "text": "A snake-like jaw that opens into an enormous gape.", "articulation": {"eyes": True, "eyelids": True, "jaw": True}})
    n = names(p); assert p["expandable_jaw"] and {"jaw_lower_seg_04", "jaw_quadrate_L", "throat", "tongue_01", "eyelid_lower_L"} <= n
    assert {"throat_swell", "mouth_close_seal"} <= {s["name"] for s in p["blend_shapes"]}

def test_ordinary_jaw_has_no_expandable_segments_and_nonrigged_assets_skip():
    p = rm.plan({"class": "humanoid", "articulation": {"jaw": True}}); assert not p["expandable_jaw"] and "jaw_lower_seg_01" not in names(p)
    assert rm.plan({"class": "static_prop"})["bones"] == [] and rm.plan({"class": "humanoid", "rigging_enabled": False})["bones"] == []
    assert rm.plan({"class": "linked_transforming"})["status"] == "unsupported"
