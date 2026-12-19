"""Acceptance T002: compound imperial dimensions. '6 ft 2 in tall' is 1.8796 m, not 2 inches (bug: the inch part overwrote the feet part,
so a 5 ft 10 in technician would be generated 25 cm tall). Existing behaviour must be unchanged."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "workforce2" / "app"))
import dimparse as d
def near(a, b): return abs(a - b) < 1e-3
def test_feet_and_inches_words():
    f, _ = d.parse_text("Stands 6 ft 2 in tall"); assert near(f["z"], 1.8796), f
    f, _ = d.parse_text("The technician is 5 ft 10 in tall and 2 ft wide"); assert near(f["z"], 1.778) and near(f["x"], 0.6096), f
    f, _ = d.parse_text("A crate 3 feet 6 inches long, 2 ft wide, 2 ft high"); assert near(f["y"], 1.0668) and near(f["x"], 0.6096) and near(f["z"], 0.6096), f
def test_feet_and_inches_symbols():
    f, _ = d.parse_text("He is 6'2\" tall"); assert near(f["z"], 1.8796), f
def test_existing_behaviour_unchanged():
    f, _ = d.parse_text("Coolant pump, 1.2 m wide, 0.8 m deep, 1.5 m high, steel."); assert f == {"x": 1.2, "y": 0.8, "z": 1.5}
    f, _ = d.parse_text("Stands 6 ft tall and 3 feet wide"); assert near(f["z"], 1.8288) and near(f["x"], 0.9144)
    f, _ = d.parse_text("A 9 in wrench, 2 in wide"); assert near(f["x"], 0.0508)
