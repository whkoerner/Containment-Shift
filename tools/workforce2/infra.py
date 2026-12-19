"""Pure-python connected-infrastructure assembly + validation (no Blender). Mates flange sockets of equipment manifests (cs.equipment/1, Unity space) into a run.
Mating rule: same DN/PN/bolt pattern; positions coincide <=1 mm; directions opposite <=0.5 deg. place() auto-aligns a child onto a parent socket (rotation about Y chosen so
the child's socket faces the parent's; only yaw+90deg-multiples about axes are used, so results are exact). validate() checks every declared connection and flags open sockets."""
import json, math
def _n(v): l = math.sqrt(sum(x * x for x in v)); return [x / l for x in v]
def _dot(a, b): return sum(x * y for x, y in zip(a, b))
def _cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
def rot_from_to(a, b):
    """rotation matrix (3x3 rows) taking unit a to unit b (Rodrigues; handles antiparallel about Y)."""
    a, b = _n(a), _n(b); c = _dot(a, b)
    if c > 1 - 1e-12: return [[1,0,0],[0,1,0],[0,0,1]]
    if c < -1 + 1e-12: return [[-1,0,0],[0,1,0],[0,0,-1]] if abs(a[1]) < .9 else [[1,0,0],[0,-1,0],[0,0,-1]]
    v = _cross(a, b); s2 = _dot(v, v); k = 1 / (1 + c)
    K = [[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]
    K2 = [[sum(K[i][m]*K[m][j] for m in range(3)) for j in range(3)] for i in range(3)]
    return [[(1 if i == j else 0) + K[i][j] + K2[i][j] * k for j in range(3)] for i in range(3)]
def mv(R, v): return [sum(R[i][j] * v[j] for j in range(3)) for i in range(3)]
def mm(A, B): return [[sum(A[i][k]*B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
class Node:
    def __init__(s, nid, man): s.id, s.man = nid, man; s.R = [[1,0,0],[0,1,0],[0,0,1]]; s.t = [0.0, 0.0, 0.0]
    def sock(s, name):
        k = next(x for x in s.man["sockets"] if x["name"] == name); p = mv(s.R, k["position_m"]); return [p[i] + s.t[i] for i in range(3)], _n(mv(s.R, k["direction"])), k
class Assembly:
    def __init__(s): s.nodes = {}; s.links = []
    def add_root(s, nid, man, t=(0, 0, 0)): n = Node(nid, man); n.t = list(t); s.nodes[nid] = n; return n
    def connect(s, parent, psock, nid, man, csock):
        P = s.nodes[parent]; pp, pd, pk = P.sock(psock); c = Node(nid, man); ck = next(x for x in man["sockets"] if x["name"] == csock)
        if any(ck.get(f) != pk.get(f) for f in ("dn", "pn", "bolts", "bolt_circle_m")): raise ValueError("incompatible flange %s vs %s" % (pk.get("dn"), ck.get("dn")))
        c.R = rot_from_to(ck["direction"], [-x for x in pd]); cp = mv(c.R, ck["position_m"]); c.t = [pp[i] - cp[i] for i in range(3)]
        s.nodes[nid] = c; s.links.append((parent, psock, nid, csock)); return c
    def validate(s):
        res = []; used = set()
        for p, ps, c, cs in s.links:
            a, ad, _ = s.nodes[p].sock(ps); b, bd, _ = s.nodes[c].sock(cs); d = math.dist(a, b); ang = math.degrees(math.acos(max(-1, min(1, -_dot(ad, bd)))))
            res.append({"link": "%s.%s<->%s.%s" % (p, ps, c, cs), "gap_m": round(d, 6), "angle_err_deg": round(ang, 4), "pass": d <= 0.001 and ang <= 0.5}); used |= {(p, ps), (c, cs)}
        open_ = [{"node": n.id, "socket": k["name"]} for n in s.nodes.values() for k in n.man["sockets"] if (n.id, k["name"]) not in used]
        return {"links": res, "open_sockets": open_, "pass": all(r["pass"] for r in res)}
    def export(s):
        return [{"id": n.id, "family": n.man["family"], "tag": n.man["tag"], "position": [round(x, 5) for x in n.t], "rotation_matrix": [[round(x, 7) for x in r] for r in n.R]} for n in s.nodes.values()]
