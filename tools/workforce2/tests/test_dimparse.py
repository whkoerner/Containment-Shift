import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import dimparse as d

def test_value_first_and_label_first():
    f, _ = d.parse_text("Coolant pump, 1.2 m wide, 0.8 m deep, 1.5 m high, steel.")
    assert f == {"x": 1.2, "y": 0.8, "z": 1.5}
    f, _ = d.parse_text("Height: 180 cm. Length 2.4 m. Width of 90 cm.")
    assert f == {"x": 0.9, "y": 2.4, "z": 1.8}

def test_units_and_feet():
    f, _ = d.parse_text("Stands 6 ft tall and 3 feet wide")
    assert abs(f["z"] - 1.8288) < 1e-3 and abs(f["x"] - 0.9144) < 1e-3

def test_labelled_triple_and_unlabelled_triple():
    f, _ = d.parse_text("Size 1.2 x 0.8 x 2.0 m (width x depth x height)")
    assert f == {"x": 1.2, "y": 0.8, "z": 2.0}
    f, n = d.parse_text("Size 1.2 x 0.8 x 2.0 m")
    assert f == {} and any("unlabelled" in x for x in n)

def test_swapped_axes_corrected_like_the_live_hound():
    txt = "The Gaunt Hound is 1.1 m tall at the shoulder and 1.8 m long."
    dims, notes, conf = d.validate({"x": 0.6, "y": 1.1, "z": 1.8}, txt)
    assert dims["z"] == 1.1 and dims["y"] == 1.8 and dims["x"] == 0.6 and conf
    assert any("unverified" in n for n in notes)

def test_no_text_keeps_model_and_out_of_range_dropped():
    dims, _, conf = d.validate({"x": 1, "y": 2, "z": 3}, "no sizes here"); assert dims == {"x": 1, "y": 2, "z": 3} and not conf
    dims, _, _ = d.validate({"x": 1000, "y": 2, "z": 3}, ""); assert "x" not in dims
