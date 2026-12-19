"""Structured dimension parsing and validation (no language model involved).

Axis convention used everywhere in the workforce: x = width (left-right), y = depth/length (front-back), z = height (up).
Written dimensions in a description are parsed deterministically; they override the model's reading when they disagree.
"""
import re

UNITS = {"m": 1.0, "meter": 1.0, "meters": 1.0, "metre": 1.0, "metres": 1.0, "cm": 0.01, "mm": 0.001,
         "ft": 0.3048, "foot": 0.3048, "feet": 0.3048, "'": 0.3048, "in": 0.0254, "inch": 0.0254, "inches": 0.0254, '"': 0.0254}
AXIS_WORDS = {"x": ("wide", "width", "across", "broad", "breadth"),
              "y": ("long", "length", "deep", "depth"),
              "z": ("tall", "high", "height", "stands", "tall at the shoulder")}
_WORD2AXIS = {w: a for a, ws in AXIS_WORDS.items() for w in ws}
_NUM = r"(\d+(?:[.,]\d+)?)"
_UNIT = r"(millimet(?:er|re)s?|centimet(?:er|re)s?|met(?:er|re)s?|mm|cm|m|feet|foot|ft|inches|inch|in)"
_WORDS = "|".join(sorted(_WORD2AXIS, key=len, reverse=True))
_VALUE_FIRST = re.compile(_NUM + r"\s*" + _UNIT + r"\b(?:\s+(?:at the \w+\s+)?)?\s*(?:in\s+|of\s+)?(" + _WORDS + r")\b", re.I)
_LABEL_FIRST = re.compile(r"\b(" + _WORDS + r")\b\s*(?:of|is|=|:|about|approx\.?|approximately)?\s*" + _NUM + r"\s*" + _UNIT + r"\b", re.I)
_TRIPLE = re.compile(_NUM + r"\s*[x×]\s*" + _NUM + r"\s*[x×]\s*" + _NUM + r"\s*" + _UNIT + r"\b\s*(?:\(([^)]*)\))?", re.I)
LONGUNIT = {"millimeter": "mm", "millimeters": "mm", "millimetre": "mm", "millimetres": "mm", "centimeter": "cm", "centimeters": "cm", "centimetre": "cm", "centimetres": "cm"}


def _to_m(num, unit):
    u = unit.lower(); u = LONGUNIT.get(u, u)
    return round(float(num.replace(",", ".")) * UNITS[u], 4)


def parse_text(text):
    """Return ({'x','y','z'} metres found in the text, notes). Later conflicting statements are reported, the first wins."""
    found, notes = {}, []
    def put(axis, val, src):
        if axis in found and abs(found[axis] - val) > 1e-6:
            notes.append("text states %s twice with different values (%.3f m kept, %.3f m also seen)" % (axis, found[axis], val))
        else: found.setdefault(axis, val)
        notes.append("%s=%.3f m from '%s'" % (axis, val, src.strip()))
    for m in _TRIPLE.finditer(text):
        lab = (m.group(5) or "").lower()
        order = [w for w in re.findall(r"[a-z]+", lab) if w in _WORD2AXIS]
        axes = [_WORD2AXIS[w] for w in order]
        if len(axes) == 3 and len(set(axes)) == 3:
            for a, n in zip(axes, m.groups()[:3]): put(a, _to_m(n, m.group(4)), m.group(0))
        else: notes.append("'%s' is an unlabelled A x B x C size: not assigned to axes (say which is width/depth/height)" % m.group(0).strip())
    for m in _VALUE_FIRST.finditer(text): put(_WORD2AXIS[m.group(3).lower()], _to_m(m.group(1), m.group(2)), m.group(0))
    for m in _LABEL_FIRST.finditer(text): put(_WORD2AXIS[m.group(1).lower()], _to_m(m.group(2), m.group(3)), m.group(0))
    return found, notes


def validate(model_dims, text, lo=0.01, hi=200.0):
    """Combine the model's dimensions with what the text literally says. Returns (dims or None, notes list, conflicts list).
    Rules: a dimension written in the text wins over the model; a model value with no written support is kept but flagged unverified;
    a swapped height/length reading is detected and corrected; values outside lo..hi metres are dropped."""
    parsed, notes = parse_text(text or ""); conflicts = []
    md = {k: v for k, v in (model_dims or {}).items() if isinstance(v, (int, float)) and lo <= v <= hi}
    out = dict(md)
    if parsed and md:  # swapped axes (seen live: model put 1.1 m height in y and 1.8 m length in z)
        for a, b in (("y", "z"), ("x", "y"), ("x", "z")):
            if a in parsed and b in parsed and a in md and b in md and abs(md[a] - parsed[b]) < 0.011 and abs(md[b] - parsed[a]) < 0.011 and abs(parsed[a] - parsed[b]) > 0.02:
                conflicts.append("model swapped %s and %s; corrected from the written text" % (a, b))
    for a, v in parsed.items():
        if not lo <= v <= hi: notes.append("%s=%.3f m is outside %.2f-%.0f m: ignored" % (a, v, lo, hi)); continue
        if a in md and abs(md[a] - v) > max(0.011, 0.02 * v) and not any(a in c for c in conflicts):
            conflicts.append("model said %s=%.3f m but the text says %.3f m (text used)" % (a, md[a], v))
        out[a] = v
    for a in md:
        if a not in parsed and parsed: notes.append("%s=%.3f m comes from the model only (not written in the text): unverified" % (a, md[a]))
    out = {k: out[k] for k in ("x", "y", "z") if k in out}
    return (out or None), notes, conflicts
