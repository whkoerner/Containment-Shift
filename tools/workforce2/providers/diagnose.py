"""Provider failure classification and bounded recovery ledger (stdlib only: runs inside any provider venv and inside Studio).

classify(text, exit_code=None) -> {"class", "signature", "detail", "recovery": {...} | None, "auto": bool}
A recovery is only ever a bounded, pre-declared action (install one named package, pin a version known to work, re-download one
checkpoint, set NO_PROXY ...). Classes with no safe automatic action (syntax errors in our own patch, unsupported GPU architecture,
out-of-memory) are reported with a human-readable next step and auto=False.

Ledger: one JSON file per provider. attempted(sig, strategy) lets the orchestrator refuse to repeat an action that already failed for
the same failure signature, so the workforce does not loop on an ineffective fix."""
import json, re, time, pathlib, hashlib

# (class, regex, recovery builder or None, human next step). First match wins; order matters (specific before generic).
RULES = [
    ("patch_syntax", r"SyntaxError: (.+)", None,
     "A compatibility patch produced invalid Python. Regenerate the patch from a validated clean checkout; never retry blindly."),
    ("missing_attention_impl", r"FlashAttention2 has been toggled on|No module named 'flash_attn", lambda m: {"strategy": "apply_patch", "args": {}},
     "Attention implementation requires flash-attn (no Windows wheel). Apply the SDPA compatibility patch."),
    ("missing_package", r"No module named '([A-Za-z0-9_\.]+)'", lambda m: {"strategy": "pip_install", "args": {"package": m.group(1).split(".")[0]}},
     "A Python package is missing from the provider environment."),
    ("incompatible_version", r"cannot import name '([^']+)' from '([^']+)'", lambda m: {"strategy": "pin_known_version", "args": {"symbol": m.group(1), "module": m.group(2)}},
     "An installed package version removed or renamed an API the provider uses. Pin a version known to provide it."),
    ("cpu_only_torch", r"Torch not compiled with CUDA enabled|\+cpu\b.*cuda.? ?(None|False)|torch_cuda_unavailable", lambda m: {"strategy": "reinstall_torch_cuda", "args": {}},
     "PyTorch in the provider environment is a CPU-only build."),
    ("unsupported_cuda_arch", r"no kernel image is available|not compatible with the current PyTorch installation|sm_\d+ is not compatible|arch_not_supported", None,
     "The installed PyTorch has no kernels for this GPU architecture. A newer CUDA build is required; mark unsupported until one exists."),
    ("gpu_oom", r"CUDA out of memory|OutOfMemoryError|CUBLAS_STATUS_ALLOC_FAILED", None,
     "GPU memory exhausted. Options, in order: close other GPU apps, reduce input complexity, sequential loading / CPU offload, smaller generation budget."),
    ("missing_checkpoint", r"checkpoint_missing:(\S+)|No such file or directory: '([^']+\.(?:ckpt|safetensors|bin|pt))'", lambda m: {"strategy": "redownload_checkpoint", "args": {"path": m.group(1) or m.group(2)}},
     "A model checkpoint is missing."),
    ("corrupt_checkpoint", r"checkpoint_sha_mismatch:(\S+)|PytorchStreamReader failed|invalid load key|unexpected EOF", lambda m: {"strategy": "redownload_checkpoint", "args": {"path": m.group(1) if m.lastindex else ""}},
     "A checkpoint failed integrity verification."),
    ("port_in_use", r"Address already in use|WinError 10048|helper_port_busy:(\d+)", None,
     "The provider's local helper port is occupied (often a helper left behind by a closed window). Stop the stale helper process it started."),
    ("helper_exposed", r"helper_exposed", None, "The provider's local helper is reachable from the network. It must bind to 127.0.0.1 only (compatibility patch)."),
    ("helper_failure", r"bpy_server failed to start|helper_unreachable", None,
     "The provider's local Blender helper did not respond."),
    ("proxy_interference", r"ProxyError|Tunnel connection failed|407 Proxy|proxy_not_bypassed", lambda m: {"strategy": "set_no_proxy", "args": {}},
     "Local helper traffic is being routed through a proxy. Exclude 127.0.0.1/localhost."),
    ("invalid_model_config", r"(KeyError|ValueError|TypeError).{0,80}(config|Config|state_dict|size mismatch)|Error\(s\) in loading state_dict", None,
     "The model configuration does not match the checkpoint or the installed library version."),
    ("invalid_output", r"invalid_output:(.+)", None, "The provider finished but its output failed validation."),
    ("timeout", r"TimeoutExpired|gate_timeout", None, "The step exceeded its time budget."),
]


def classify(text, exit_code=None):
    text = text or ""
    for cls, rx, rec, human in RULES:
        m = re.search(rx, text)
        if m:
            detail = m.group(0)[:300]
            return {"class": cls, "signature": signature(cls, detail), "detail": detail, "recovery": rec(m) if rec else None, "auto": rec is not None, "next_step": human}
    if exit_code not in (None, 0):
        cls = "unexpected_termination"
        detail = "exit code %s; last output: %s" % (exit_code, text.strip().splitlines()[-1][:200] if text.strip() else "(none)")
        return {"class": cls, "signature": signature(cls, "exit %s" % exit_code), "detail": detail, "recovery": None, "auto": False,
                "next_step": "The process ended without a recognisable error (crash, kill, or closed window). Check the per-gate log."}
    tail = text.strip().splitlines()[-1][:300] if text.strip() else ""
    return {"class": "unclassified", "signature": signature("unclassified", tail), "detail": tail, "recovery": None, "auto": False, "next_step": "Unrecognised failure; see the gate log."}


def signature(cls, detail):
    norm = re.sub(r"[A-Za-z]:\\[^\s'\"]+|/[^\s'\"]+|0x[0-9a-fA-F]+|\d+", "#", detail)  # paths, addresses and numbers do not change the signature
    return cls + ":" + hashlib.sha1(norm.encode("utf-8", "replace")).hexdigest()[:12]


class Ledger:
    def __init__(self, path):
        self.path = pathlib.Path(path); self.path.parent.mkdir(parents=True, exist_ok=True)
        try: self.items = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception: self.items = []

    def attempted(self, sig, strategy):
        return any(x["signature"] == sig and x["strategy"] == strategy for x in self.items)

    def failed_before(self, sig, strategy):
        return any(x["signature"] == sig and x["strategy"] == strategy and x.get("result") != "resolved" for x in self.items)

    def record(self, sig, cls, strategy, args, result, note=""):
        self.items.append({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "signature": sig, "class": cls, "strategy": strategy, "args": args, "result": result, "note": note[:300]})
        self.path.write_text(json.dumps(self.items, indent=1), encoding="utf-8")
