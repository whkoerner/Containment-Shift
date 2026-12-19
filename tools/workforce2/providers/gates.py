"""Progressive acceptance gates for a local production provider. Runs INSIDE the provider's own venv, one fresh process per call.

  python gates.py --provider skintokens --repo <upstream checkout> --gate N --out <dir> [--mesh path] [--cpu-shim]

Prints one line 'GATE_JSON {...}' and exits 0 on pass, 1 on fail, 2 on skipped. The orchestrator (validate.py) runs gates in order,
stops at the first failure, classifies it (diagnose.py) and applies at most one bounded recovery per failure signature.

Gates: 1 environment+dependencies+patch+checkpoints+proxy, 2 model init+checkpoint load (CPU, sequential) + attention paths + helper,
3 GPU allocation + attention execution + model on GPU, 4 one inference on the upstream example, 5 one inference on our Marionette,
6 output validation (skeleton, weights, geometry). 7 deformation comparison and 8 repeatability benchmark are run by Studio tools.
--cpu-shim maps CUDA to CPU (SANDBOX ONLY, for surfacing pipeline errors without a GPU; never a hardware result)."""
import argparse, json, os, sys, time, pathlib, hashlib, subprocess, importlib, importlib.util, py_compile, struct, socket, urllib.request

HERE = pathlib.Path(__file__).resolve().parent


def out(status, **kw):
    kw["status"] = status; print("GATE_JSON " + json.dumps(kw, default=str), flush=True); sys.exit({"pass": 0, "fail": 1, "skipped": 2}[status])


def sha256(p, bufsize=1 << 22):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(bufsize), b""): h.update(b)
    return h.hexdigest()


def dist_version(name):
    try:
        from importlib.metadata import version
        return version(name)
    except Exception: return None


# ------------------------------------------------------------------ gate 1
def gate1(spec, repo, args):
    d = {"python": sys.version.split()[0], "checks": {}}
    if not d["python"].startswith(spec["python"]): out("fail", error="python %s, provider needs %s" % (d["python"], spec["python"]), **d)
    import torch
    d["torch"] = torch.__version__; d["torch_cuda"] = torch.version.cuda
    for pkg, want in spec.get("pins", {}).items():
        have = dist_version(pkg); d["checks"]["pin:" + pkg] = have
        if not have or not have.split("+")[0] == want: out("fail", error="cannot import name 'pinned' from '%s' (have %s, need %s)" % (pkg, have, want) if have else "No module named '%s'" % pkg, **d)
    if not args.cpu_shim:
        if not torch.cuda.is_available(): out("fail", error="torch_cuda_unavailable: %s cuda %s" % (torch.__version__, torch.version.cuda), **d)
        cap = torch.cuda.get_device_capability(0); arch = "sm_%d%d" % cap; d["device"] = torch.cuda.get_device_name(0); d["arch"] = arch; d["arch_list"] = torch.cuda.get_arch_list()
        d["vram_total_mb"] = int(torch.cuda.get_device_properties(0).total_memory / 2**20)
        if arch not in d["arch_list"]: out("fail", error="arch_not_supported: %s not in %s" % (arch, d["arch_list"]), **d)
    missing = []
    for m in spec["imports"]:
        try: importlib.import_module(m); d["checks"]["import:" + m] = "ok"
        except Exception as e: missing.append("%s: %s: %s" % (m, type(e).__name__, str(e)[:160]))
    if missing: out("fail", error=missing[0], all_import_errors=missing, **d)
    p = spec.get("patch")
    if p:
        pf = HERE / spec["name"] / p["file"]; d["patch_sha256"] = sha256(pf)
        if d["patch_sha256"] != p["sha256"]: out("fail", error="patch file changed: sha256 %s != manifest %s" % (d["patch_sha256"], p["sha256"]), **d)
        for f in p["files"]:
            try: py_compile.compile(str(repo / f), doraise=True)
            except py_compile.PyCompileError as e: out("fail", error="SyntaxError: %s" % str(e)[:400], **d)
        rev = subprocess.run(["git", "-C", str(repo), "apply", "--check", "-R", str(pf)], capture_output=True, text=True)
        fwd = subprocess.run(["git", "-C", str(repo), "apply", "--check", str(pf)], capture_output=True, text=True)
        d["checks"]["patch_applied"] = rev.returncode == 0; d["checks"]["patch_not_double_applicable"] = fwd.returncode != 0
        if rev.returncode != 0: out("fail", error="patch not applied or upstream files differ: " + (rev.stderr or rev.stdout)[:300], **d)
    for c in spec.get("checkpoints", []):
        f = repo / c["path"]
        if not f.exists(): out("fail", error="checkpoint_missing:%s" % c["path"], **d)
        if f.stat().st_size != c["bytes"]: out("fail", error="checkpoint_sha_mismatch:%s (size %d != %d)" % (c["path"], f.stat().st_size, c["bytes"]), **d)
        h = sha256(f); d["checks"]["sha256:" + c["path"]] = h == c["sha256"]
        if h != c["sha256"]: out("fail", error="checkpoint_sha_mismatch:%s" % c["path"], **d)
    for rf in spec.get("required_files", []):
        if not (repo / rf).exists(): out("fail", error="checkpoint_missing:%s" % rf, **d)
    hp = spec.get("helper")
    if hp:
        prox = urllib.request.getproxies(); d["proxies"] = {k: "set" for k in prox}
        bypass = all(urllib.request.proxy_bypass(h) or not prox for h in ("127.0.0.1", "localhost"))
        d["checks"]["local_proxy_bypass"] = bool(bypass)
        if prox and not bypass: out("fail", error="proxy_not_bypassed: set NO_PROXY=127.0.0.1,localhost", **d)
    out("pass", **d)


# ------------------------------------------------------------------ gate 6 (generic GLB rig validation)
def read_glb(path):
    import numpy as np
    b = open(path, "rb").read()
    if b[:4] != b"glTF": raise ValueError("invalid_output: not a GLB file")
    n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n]); off = 20 + n; binc = b""
    if off + 8 <= len(b): bl = struct.unpack("<I", b[off:off + 4])[0]; binc = b[off + 8: off + 8 + bl]
    comp = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}; ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
    def acc(i):
        a = j["accessors"][i]; bv = j["bufferViews"][a["bufferView"]]; dt = np.dtype(comp[a["componentType"]]); k = ncomp[a["type"]]
        stride = bv.get("byteStride") or dt.itemsize * k; start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        arr = np.ndarray(shape=(a["count"], k), dtype=dt, buffer=binc, offset=start, strides=(stride, dt.itemsize))
        arr = np.array(arr, dtype=np.float64)
        if a.get("normalized") and dt != np.float32: arr /= np.iinfo(dt).max
        return arr
    return j, acc


def gate6(spec, repo, args):
    import numpy as np
    outp = pathlib.Path(args.mesh); d = {"file": str(outp)}
    if not outp.exists() or outp.stat().st_size < 1000: out("fail", error="invalid_output: missing or empty %s" % outp, **d)
    try: j, acc = read_glb(outp)
    except Exception as e: out("fail", error="invalid_output: %s" % e, **d)
    skins = j.get("skins", []); d["skins"] = len(skins); d["joints"] = len(skins[0]["joints"]) if skins else 0
    if not skins or d["joints"] < 3: out("fail", error="invalid_output: no usable skeleton (skins=%d joints=%d)" % (d["skins"], d["joints"]), **d)
    nv = 0; wsum_bad = 0; maxinf = 0; unused = set(range(d["joints"])); lo = np.full(3, 1e9); hi = np.full(3, -1e9)
    for m in j.get("meshes", []):
        for pr in m["primitives"]:
            at = pr["attributes"]; P = acc(at["POSITION"]); nv += len(P); lo = np.minimum(lo, P.min(0)); hi = np.maximum(hi, P.max(0))
            if "WEIGHTS_0" not in at or "JOINTS_0" not in at: out("fail", error="invalid_output: primitive without JOINTS_0/WEIGHTS_0", **d)
            W = acc(at["WEIGHTS_0"]); J = acc(at["JOINTS_0"]).astype(int); s = W.sum(1)
            wsum_bad += int((np.abs(s - 1) > 0.02).sum()); maxinf = max(maxinf, int((W > 1e-3).sum(1).max()))
            for k in np.unique(J[W > 1e-3]): unused.discard(int(k))
    d.update({"vertices": nv, "weights_not_normalised": wsum_bad, "max_influences": maxinf, "joints_without_weights": len(unused), "bbox_m": (hi - lo).round(3).tolist()})
    if nv == 0: out("fail", error="invalid_output: no vertices", **d)
    if wsum_bad > 0.001 * nv: out("fail", error="invalid_output: %d vertices with weights not summing to 1" % wsum_bad, **d)
    if args.ref:
        try:
            jr, accr = read_glb(args.ref); P = np.concatenate([accr(p["attributes"]["POSITION"]) for mm in jr["meshes"] for p in mm["primitives"]])
            ref = (P.max(0) - P.min(0)); d["ref_bbox_m"] = ref.round(3).tolist(); d["ref_vertices"] = len(P)
            d["bbox_ratio"] = (np.sort(hi - lo) / np.maximum(np.sort(ref), 1e-9)).round(3).tolist()  # sorted: axis convention may differ (Y-up glTF)
            r_ = d["bbox_ratio"]
            d["uniform_scale"] = bool(max(r_) / max(min(r_), 1e-9) < 1.05)  # providers may normalise size; shape is preserved when all axes scale equally
            d["scale_vs_input"] = round(float(np.mean(r_)), 3)
            if not d["uniform_scale"]: out("fail", error="invalid_output: output proportions differ from input (sorted bbox ratio %s)" % r_, **d)
        except SystemExit: raise
        except Exception as e: d["ref_error"] = str(e)[:200]
    out("pass", **d)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", required=True); ap.add_argument("--repo", required=True); ap.add_argument("--gate", type=int, required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--mesh"); ap.add_argument("--ref"); ap.add_argument("--cpu-shim", action="store_true")
    args = ap.parse_args(); repo = pathlib.Path(args.repo).resolve(); spec = json.loads((HERE / args.provider / "provider.json").read_text(encoding="utf-8"))
    pathlib.Path(args.out).mkdir(parents=True, exist_ok=True)
    if args.gate == 1: return gate1(spec, repo, args)
    if args.gate == 6: return gate6(spec, repo, args)
    sys.path.insert(0, str(HERE / args.provider)); hooks = importlib.import_module("hooks")
    return {2: hooks.gate2, 3: hooks.gate3, 4: hooks.gate_inference, 5: hooks.gate_inference}[args.gate](spec, repo, args, out)


if __name__ == "__main__":
    main()
