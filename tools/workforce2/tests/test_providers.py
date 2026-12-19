"""Provider framework: failure classification on the real errors met while installing SkinTokens (2026-12-18), ledger, states, manifest."""
import sys, json, pathlib, hashlib, tempfile, unittest
WF = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WF / "providers"))
import diagnose, registry  # noqa: E402
import selector  # noqa: E402

REAL = {  # error text actually seen on the laptop or in the sandbox -> expected class
    "ModuleNotFoundError: No module named 'src'": "missing_package",
    "ModuleNotFoundError: No module named 'scipy'": "missing_package",
    "ImportError: cannot import name 'LayerNorm' from 'diffusers.models.normalization' (C:\\Users\\x\\venv\\Lib\\site-packages\\diffusers\\models\\normalization.py)": "incompatible_version",
    "ImportError: FlashAttention2 has been toggled on, but it cannot be used due to the following error: the package for FlashAttention2 doesn't seem to be installed": "missing_attention_impl",
    "  File \"tokenrig.py\", line 117\n    self.transformer = ...\nSyntaxError: '(' was never closed": "patch_syntax",
    "torch_cuda_unavailable: 2.16.0+cpu cuda None": "cpu_only_torch",
    "AssertionError: Torch not compiled with CUDA enabled": "cpu_only_torch",
    "torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 2.00 GiB": "gpu_oom",
    "checkpoint_missing:models/Qwen3-0.6B/config.json": "missing_checkpoint",
    "checkpoint_sha_mismatch:experiments/x/last.ckpt": "corrupt_checkpoint",
    "RuntimeError: bpy_server failed to start": "helper_failure",
    "helper_port_busy:59876 (a previous helper is still running)": "port_in_use",
    "helper_exposed: the provider helper answers on the network address": "helper_exposed",
    "requests.exceptions.ProxyError: Tunnel connection failed: 407": "proxy_interference",
    "arch_not_supported: sm_120 not in ['sm_80', 'sm_90']": "unsupported_cuda_arch",
    "invalid_output: no usable skeleton (skins=0 joints=0)": "invalid_output",
    "gate_timeout after 1500s": "timeout",
}


class T(unittest.TestCase):
    def test_real_errors_classified(self):
        for text, cls in REAL.items():
            self.assertEqual(diagnose.classify(text)["class"], cls, text)

    def test_recovery_bounded(self):
        d = diagnose.classify("ModuleNotFoundError: No module named 'scipy'")
        self.assertEqual(d["recovery"], {"strategy": "pip_install", "args": {"package": "scipy"}})
        for text in ("SyntaxError: '(' was never closed", "CUDA out of memory", "arch_not_supported: sm_120"):
            self.assertFalse(diagnose.classify(text)["auto"], text)  # never auto-'fix' our own broken patch, OOM, or unsupported hardware

    def test_unexpected_termination(self):
        d = diagnose.classify("loading model...", exit_code=3221225477)
        self.assertEqual(d["class"], "unexpected_termination")

    def test_signature_ignores_paths_and_numbers(self):
        a = diagnose.classify("cannot import name 'LayerNorm' from 'diffusers.models.normalization' (C:\\a\\b.py)")["signature"]
        b = diagnose.classify("cannot import name 'LayerNorm' from 'diffusers.models.normalization' (/tmp/z/b.py)")["signature"]
        self.assertEqual(a, b)

    def test_ledger_does_not_repeat_failed_recovery(self):
        with tempfile.TemporaryDirectory() as t:
            L = diagnose.Ledger(pathlib.Path(t) / "r.json")
            self.assertFalse(L.failed_before("s1", "pip_install"))
            L.record("s1", "missing_package", "pip_install", {"package": "x"}, "did_not_resolve")
            self.assertTrue(diagnose.Ledger(pathlib.Path(t) / "r.json").failed_before("s1", "pip_install"))  # persisted
            L.record("s2", "missing_package", "pip_install", {"package": "y"}, "resolved")
            self.assertFalse(L.failed_before("s2", "pip_install"))

    def test_states_need_gates_not_installs(self):
        P = {"status": "pass"}
        self.assertEqual(registry.derive_state(None, {})["state"], "not_installed")
        self.assertEqual(registry.derive_state(False, {})["state"], "partially_installed")
        self.assertEqual(registry.derive_state(True, {})["state"], "installed")  # an install alone is not operational
        self.assertEqual(registry.derive_state(True, {"1": P})["state"], "environment_validated")
        self.assertEqual(registry.derive_state(True, {"1": P, "2": P, "3": P})["state"], "model_initialized")
        self.assertEqual(registry.derive_state(True, {"1": P, "2": P, "3": {"status": "skipped"}}, sandbox=True)["state"], "environment_validated")  # sandbox cannot certify GPU
        g = {k: P for k in ("1", "2", "3", "4", "6a", "5", "6b")}
        self.assertEqual(registry.derive_state(True, g)["state"], "inference_validated")
        self.assertEqual(registry.derive_state(True, g, integrated=True)["state"], "integrated")
        self.assertEqual(registry.derive_state(True, {**g, "7": P, "8": P}, integrated=True)["state"], "production_ready")
        f = registry.derive_state(True, {"1": P, "2": {"status": "fail", "diagnosis": {"class": "gpu_oom", "detail": "x", "next_step": "y"}}})
        self.assertEqual((f["state"], f["level"], f["blocker"]["gate"]), ("failed", "environment_validated", "2"))
        u = registry.derive_state(True, {"1": {"status": "fail", "diagnosis": {"class": "unsupported_cuda_arch"}}})
        self.assertEqual(u["state"], "unsupported")

    def test_manifest_patch_hash_matches_file(self):
        for man in (WF / "providers").glob("*/provider.json"):
            j = json.loads(man.read_text(encoding="utf-8"))
            if j.get("patch"):
                h = hashlib.sha256((man.parent / j["patch"]["file"]).read_bytes()).hexdigest()
                self.assertEqual(h, j["patch"]["sha256"], man)
                txt = (man.parent / j["patch"]["file"]).read_text(encoding="utf-8")
                for f in j["patch"]["files"]: self.assertIn("a/" + f, txt)
            self.assertTrue(j["license"]["commercial_use"], man)




class TSel(unittest.TestCase):
    S = selector
    caps = {"skintokens": {"anatomies": ["humanoid", "quadruped"], "supports": ["tail"], "vram_mb": 4700}}
    ok = {"skintokens": {"level": "inference_validated"}}; hw = {"gpu_free_mb": 9000, "gpu_busy": False}
    def sel(self, req, states=None, hist=None, hw=None):
        return self.S.select({"anatomy": "humanoid", "needs": [], "profile": "balanced", **req}, self.ok if states is None else states, hist or {}, hw or self.hw, self.caps)
    def test_provider_first_studio_last(self): r = self.sel({}); self.assertEqual(r["order"], ["skintokens", "studio"])
    def test_unvalidated_provider_excluded_and_explained(self):
        r = self.sel({}, states={"skintokens": {"level": "installed"}}); self.assertEqual(r["order"], ["studio"]); self.assertIn("installed", r["excluded"][0]["why"])
    def test_fingers_excluded(self): r = self.sel({"needs": ["fingers"]}); self.assertEqual(r["order"], ["studio"]); self.assertIn("fingers", r["excluded"][0]["why"])
    def test_gpu_busy_or_low(self):
        self.assertEqual(self.sel({}, hw={"gpu_free_mb": 3000, "gpu_busy": False})["order"], ["studio"]); self.assertEqual(self.sel({}, hw={"gpu_free_mb": 9000, "gpu_busy": True})["order"], ["studio"])
    def test_anatomy_unsupported(self): self.assertEqual(self.sel({"anatomy": "other"})["order"], ["studio"])
    def test_history_changes_score(self):
        a = self.sel({}, hist={"skintokens": {"humanoid": {"runs": 5, "fail_rate": 0.9}}})["candidates"][0]["score"]; b = self.sel({})["candidates"][0]["score"]; self.assertLess(a, b)


if __name__ == "__main__":
    unittest.main()
