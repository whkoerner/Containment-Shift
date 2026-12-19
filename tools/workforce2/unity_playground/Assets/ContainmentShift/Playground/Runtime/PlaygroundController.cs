using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;
using UnityEngine.Profiling;
using Unity.Profiling;

namespace ContainmentShift.Playground
{
    /// <summary>
    /// First-person asset inspection controller for the Asset Testing Playground (standalone; it does not touch the Annex gameplay code).
    /// WASD / mouse / Shift / Space, F flashlight, G spawn, X remove, [ ] pick asset, , . animation clip, P pause, - = speed, O LOD, N x10, C clear,
    /// L lighting, 1-6 areas, R reset, E push, Tab help. Run with -cs-autoshot <dir> for unattended screenshot evidence.
    /// </summary>
    public class PlaygroundController : MonoBehaviour
    {
        class Spawned { public GameObject go; public PlaygroundAsset asset; public int lod; public int clip = -1; public PlayableGraph graph; public AnimationClipPlayable playable; public bool hasGraph; public bool pinned, culled; public int shadowLod = -2; public float height; public float animAcc; public int animFrame, tris; }

        PlaygroundCatalog catalog;
        CharacterController cc;
        Camera cam;
        Light flashlight;
        float yaw, pitch, vy;
        int area, sel, lighting;
        bool showHelp = true, paused;
        float speed = 1f;
        readonly List<Spawned> spawned = new List<Spawned>();
        readonly float[] frameMs = new float[60]; int fi;
        string toast = ""; float toastUntil;
        bool autoshot; string shotDir;

        public const string Version = "pg-2026-12-18.6";
        enum LodMode { Auto, Manual }
        LodMode lodMode = LodMode.Auto; int manualLod;
        // Distance thresholds (metres from the camera) for LOD1/LOD2/LOD3, with 10% hysteresis; configurable in the panel later.
        readonly float[] lodDist = { 6f, 14f, 30f }; float cullDist = 90f;
        bool panelOpen; int preset = 3; float spawnQty = 10f; Vector2 panelScroll; bool showFps = true;
        static readonly string[] PresetNames = { "Low", "Medium", "High", "Ultra", "Custom" };
        bool animOn = true, shadowsOn = true, offscreenAnim = true, collisionOn = true;
        float statsAt; string statsLine = "", lodLine = "", timingLine = "";
        readonly float[] ring = new float[600]; int ringN, ringI;
        ProfilerRecorder drawCalls;
        void OnEnable() { drawCalls = ProfilerRecorder.StartNew(ProfilerCategory.Render, "Draw Calls Count"); }
        void OnDisable() { drawCalls.Dispose(); }

        static readonly string[] LightNames = { "Neutral", "Industrial", "Dark" };

        void Start()
        {
            catalog = FindFirstObjectByType<PlaygroundCatalog>();
            cc = GetComponent<CharacterController>();
            cam = GetComponentInChildren<Camera>();
            flashlight = cam.GetComponentInChildren<Light>(true);
            string[] args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, "-cs-autoshot");
            int bi = Array.IndexOf(args, "-cs-bench");
            if (bi >= 0 && bi + 1 < args.Length) { bench = true; autoshot = false; shotDir = args[bi + 1].Trim('"'); showHelp = false; StartCoroutine(Bench()); }
            else if (i >= 0 && i + 1 < args.Length) { autoshot = true; shotDir = args[i + 1].Trim('"'); showHelp = false; StartCoroutine(AutoShots()); }
            else { Cursor.lockState = CursorLockMode.Locked; Cursor.visible = false; }
            Teleport(0); ApplyLighting();
        }

        void Say(string m) { toast = m; toastUntil = Time.time + 4f; }

        void Teleport(int a)
        {
            area = Mathf.Clamp(a, 0, catalog.areaSpawns.Length - 1);
            var t = catalog.areaSpawns[area];
            cc.enabled = false; transform.position = t.position; cc.enabled = true;
            yaw = t.eulerAngles.y; pitch = 0; transform.rotation = Quaternion.Euler(0, yaw, 0); cam.transform.localRotation = Quaternion.identity;
            if (area == 2) lighting = 2; // dark chamber starts dark
            ApplyLighting();
            Say("Area: " + catalog.areaNames[area]);
        }

        void ApplyLighting()
        {
            var sun = GameObject.Find("Sun") ? GameObject.Find("Sun").GetComponent<Light>() : null;
            switch (lighting)
            {
                case 0: RenderSettings.ambientLight = new Color(0.55f, 0.55f, 0.58f); if (sun) sun.intensity = 1.0f; break;
                case 1: RenderSettings.ambientLight = new Color(0.12f, 0.12f, 0.14f); if (sun) sun.intensity = 0.15f; break;
                default: RenderSettings.ambientLight = new Color(0.01f, 0.01f, 0.012f); if (sun) sun.intensity = 0f; break;
            }
        }

        void Update()
        {
            frameMs[fi++ % frameMs.Length] = Time.unscaledDeltaTime * 1000f;
            ring[ringI++ % ring.Length] = Time.unscaledDeltaTime * 1000f; if (ringN < ring.Length) ringN++;
            UpdateLodAndAnim();
            if (Time.unscaledTime > statsAt) { statsAt = Time.unscaledTime + 0.5f; RefreshStats(); }
            if (benchSampling) SampleFrame();
            if (autoshot || bench) return;
            if (Input.GetKeyDown(KeyCode.Tab)) { showHelp = !showHelp; }
            if (Input.GetKeyDown(KeyCode.Q)) { panelOpen = !panelOpen; Cursor.lockState = panelOpen ? CursorLockMode.None : CursorLockMode.Locked; Cursor.visible = panelOpen; }
            if (panelOpen) return;
            float mx = Input.GetAxis("Mouse X"), my = Input.GetAxis("Mouse Y");
            yaw += mx * 2f; pitch = Mathf.Clamp(pitch - my * 2f, -85f, 85f);
            transform.rotation = Quaternion.Euler(0, yaw, 0); cam.transform.localRotation = Quaternion.Euler(pitch, 0, 0);
            float v = Input.GetAxisRaw("Vertical"), h = Input.GetAxisRaw("Horizontal");
            float sp = Input.GetKey(KeyCode.LeftShift) ? 7.5f : 3.5f;
            Vector3 move = (transform.forward * v + transform.right * h).normalized * sp;
            if (cc.isGrounded) { vy = -1f; if (Input.GetKeyDown(KeyCode.Space)) vy = 5f; } else vy += Physics.gravity.y * Time.deltaTime;
            move.y = vy; cc.Move(move * Time.deltaTime);
            if (Input.GetKeyDown(KeyCode.F) && flashlight) { flashlight.enabled = !flashlight.enabled; }
            for (int k = 0; k < 6; k++) if (Input.GetKeyDown(KeyCode.Alpha1 + k) && k < catalog.areaSpawns.Length) Teleport(k);
            if (Input.GetKeyDown(KeyCode.R)) Teleport(area);
            if (Input.GetKeyDown(KeyCode.L)) { lighting = (lighting + 1) % 3; ApplyLighting(); Say("Lighting: " + LightNames[lighting]); }
            if (catalog.assets.Length > 0)
            {
                if (Input.GetKeyDown(KeyCode.RightBracket)) { sel = (sel + 1) % catalog.assets.Length; Say("Selected: " + catalog.assets[sel].displayName); }
                if (Input.GetKeyDown(KeyCode.LeftBracket)) { sel = (sel + catalog.assets.Length - 1) % catalog.assets.Length; Say("Selected: " + catalog.assets[sel].displayName); }
                if (Input.GetKeyDown(KeyCode.G)) SpawnSelected(1);
                if (Input.GetKeyDown(KeyCode.N)) SpawnSelected(10);
            }
            if (Input.GetKeyDown(KeyCode.X) && spawned.Count > 0) { Remove(spawned[spawned.Count - 1]); spawned.RemoveAt(spawned.Count - 1); }
            if (Input.GetKeyDown(KeyCode.C)) { foreach (var s in spawned) Remove(s); spawned.Clear(); Say("Cleared"); }
            if (spawned.Count > 0)
            {
                var s = spawned[spawned.Count - 1];
                if (Input.GetKeyDown(KeyCode.Period)) StepClip(s, 1);
                if (Input.GetKeyDown(KeyCode.Comma)) StepClip(s, -1);
                if (Input.GetKeyDown(KeyCode.P)) { paused = !paused; ApplySpeed(); }
                if (Input.GetKeyDown(KeyCode.Equals)) { speed = Mathf.Min(4f, speed + 0.25f); ApplySpeed(); }
                if (Input.GetKeyDown(KeyCode.Minus)) { speed = Mathf.Max(0.1f, speed - 0.25f); ApplySpeed(); }
                if (Input.GetKeyDown(KeyCode.O)) { if (Input.GetKey(KeyCode.LeftShift)) CycleLod(s); else CycleLodAll(s); }
                if (Input.GetKeyDown(KeyCode.M)) { lodMode = lodMode == LodMode.Auto ? LodMode.Manual : LodMode.Auto; foreach (var q in spawned) q.pinned = false; Say("LOD mode: " + lodMode + (lodMode == LodMode.Auto ? " (distance based)" : " (forced LOD" + manualLod + ")")); }
                if (Input.GetKeyDown(KeyCode.H)) { shadowsOn = !shadowsOn; QualitySettings.shadows = shadowsOn ? ShadowQuality.All : ShadowQuality.Disable; Say("Shadows " + (shadowsOn ? "ON" : "OFF")); }
                if (Input.GetKeyDown(KeyCode.K)) { animOn = !animOn; Say("Animation " + (animOn ? "ON" : "OFF (visual only)")); }
                if (Input.GetKeyDown(KeyCode.B)) { offscreenAnim = !offscreenAnim; foreach (var q in spawned) if (q.go) foreach (var sm in q.go.GetComponentsInChildren<SkinnedMeshRenderer>()) sm.updateWhenOffscreen = offscreenAnim; Say("Offscreen animation update " + (offscreenAnim ? "ON" : "OFF")); }
                if (Input.GetKeyDown(KeyCode.J)) { collisionOn = !collisionOn; foreach (var q in spawned) if (q.go) foreach (var cl in q.go.GetComponentsInChildren<Collider>()) cl.enabled = collisionOn; Say("Creature collision " + (collisionOn ? "ON" : "OFF")); }
                foreach (var q in spawned) if (q.hasGraph && q.clip >= 0) { var c = q.asset.clips[q.clip]; if (q.playable.GetTime() > c.length) q.playable.SetTime(0); }
            }
            if (Input.GetKeyDown(KeyCode.E) && Physics.Raycast(cam.transform.position, cam.transform.forward, out var hit, 4f) && hit.rigidbody)
                hit.rigidbody.AddForceAtPosition(cam.transform.forward * 6f, hit.point, ForceMode.Impulse);
        }

        void ApplySpeed() { foreach (var q in spawned) if (q.hasGraph) q.playable.SetSpeed(paused ? 0 : speed); }

        Vector3 SpawnPoint(int index)
        {
            var floor = catalog.areaSpawns[area].position;
            Vector3 p = transform.position + transform.forward * 3f; p.y = floor.y;
            if (index > 0) p += transform.right * (((index % 5) - 2) * 1.6f) + transform.forward * (index / 5 * 2f);
            return p;
        }

        GameObject Make(PlaygroundAsset a, int lod, Vector3 pos, Quaternion rot)
        {
            int li = Mathf.Clamp(lod, 0, a.lods.Length - 1);
            var go = Instantiate(a.lods[li], pos, rot);
            var mat = (a.lodMaterials != null && li < a.lodMaterials.Length) ? a.lodMaterials[li] : (li == 0 ? a.material : null);
            if (mat) foreach (var r in go.GetComponentsInChildren<Renderer>()) r.sharedMaterial = mat;
            foreach (var sm in go.GetComponentsInChildren<SkinnedMeshRenderer>()) sm.updateWhenOffscreen = offscreenAnim;
            AddBodyCollider(go); if (!collisionOn) foreach (var cl in go.GetComponentsInChildren<Collider>()) cl.enabled = false;
            return go;
        }

        // Studio-generated test collider: a capsule fitted to the mesh bounds (the generated FBX has none), so the player and pushable props stop at the body.
        static void AddBodyCollider(GameObject go)
        {
            var rs = go.GetComponentsInChildren<Renderer>(); if (rs.Length == 0) return;
            var b = rs[0].bounds; foreach (var r in rs) b.Encapsulate(r.bounds);
            var cap = go.AddComponent<CapsuleCollider>();
            Vector3 c = go.transform.InverseTransformPoint(b.center);
            cap.center = c; cap.direction = 1;
            cap.height = Mathf.Max(b.size.y, 0.5f);
            cap.radius = Mathf.Clamp(Mathf.Min(b.size.x, b.size.z) * 0.5f, 0.15f, 0.45f);
            var rb = go.AddComponent<Rigidbody>(); rb.isKinematic = true;
        }

        public void SpawnSelected(int count)
        {
            var a = catalog.assets[sel];
            if (a.lods == null || a.lods.Length == 0) { Say("No mesh staged for " + a.displayName); return; }
            Quaternion face = Quaternion.LookRotation(-transform.forward, Vector3.up);
            for (int i = 0; i < count; i++)
            {
                var s = new Spawned { asset = a, lod = 0 };
                var sp0 = SpawnPoint(count == 1 ? 0 : i);
                s.lod = lodMode == LodMode.Manual ? Mathf.Min(manualLod, a.lods.Length - 1) : LodAt(a, Vector3.Distance(cam.transform.position, sp0), 0);
                s.go = Make(a, s.lod, sp0, face); s.tris = Tris(s.go);
                spawned.Add(s);
                if (a.clips != null && a.clips.Length > 0) PlayClip(s, 0);
            }
            Say((count == 1 ? "Spawned " : "Spawned x" + count + " ") + a.displayName + (string.IsNullOrEmpty(a.warnings) ? "" : "  [HAS VALIDATION FAILURES]"));
        }

        void Remove(Spawned s) { if (s.hasGraph) s.graph.Destroy(); if (s.go) Destroy(s.go); }

        void SetLod(Spawned s, int lod)
        {
            var pos = s.go.transform.position; var rot = s.go.transform.rotation; int clip = s.clip; double t = s.hasGraph ? s.playable.GetTime() : 0;
            if (s.hasGraph) { s.graph.Destroy(); s.hasGraph = false; }
            Destroy(s.go); s.lod = lod; s.shadowLod = -2; s.height = 0f; s.go = Make(s.asset, s.lod, pos, rot); s.tris = Tris(s.go);
            if (s.culled) foreach (var r in s.go.GetComponentsInChildren<Renderer>()) r.enabled = false;
            if (clip >= 0) { PlayClip(s, clip, false); if (s.hasGraph) s.playable.SetTime(t); }
        }

        // Screen-size LOD: projected height as a fraction of screen height (independent of resolution/FOV/creature size).
        // Switch to LOD1/2/3 below these fractions (10% hysteresis). Configurable.
        readonly float[] lodScreen = { 0.30f, 0.12f, 0.05f };
        float HeightOf(Spawned s)
        {
            if (s.height <= 0f) { var b = new Bounds(s.go.transform.position, Vector3.zero); bool any = false; foreach (var r in s.go.GetComponentsInChildren<Renderer>()) { if (!any) { b = r.bounds; any = true; } else b.Encapsulate(r.bounds); } s.height = any ? Mathf.Max(0.3f, b.size.y) : 2f; }
            return s.height;
        }
        int LodAt(Spawned s, float d, int current) { return LodFor(s.asset.lods.Length, HeightOf(s), d, current); }
        int LodAt(PlaygroundAsset a, float d, int current) { return LodFor(a.lods.Length, 2f, d, current); }
        int LodFor(int n, float h, float d, int current)
        {
            int l = 0;
            float frac = h / (2f * Mathf.Max(0.1f, d) * Mathf.Tan(cam.fieldOfView * 0.5f * Mathf.Deg2Rad));
            for (int i = 0; i < lodScreen.Length && i < n - 1; i++) { float th = lodScreen[i] * (current > i ? 1.1f : 0.9f); if (frac < th) l = i + 1; }
            return l;
        }

        // Shadow casting is the largest measured GPU cost: LOD2+ instances do not cast shadows.
        void ApplyShadow(Spawned s)
        {
            int want = s.lod >= 2 ? 1 : 0; if (s.shadowLod == want) return; s.shadowLod = want;
            var mode = want == 1 ? UnityEngine.Rendering.ShadowCastingMode.Off : UnityEngine.Rendering.ShadowCastingMode.On;
            foreach (var r in s.go.GetComponentsInChildren<Renderer>()) r.shadowCastingMode = mode;
        }

        void UpdateLodAndAnim()
        {
            if (cam == null) return;
            Vector3 cp = cam.transform.position; float dt = Time.deltaTime; int swaps = 0;
            foreach (var s in spawned)
            {
                if (!s.go) continue;
                float d = Vector3.Distance(cp, s.go.transform.position);
                bool cull = d > cullDist;
                if (cull != s.culled) { s.culled = cull; foreach (var r in s.go.GetComponentsInChildren<Renderer>()) r.enabled = !cull; }
                if (!s.culled && !s.pinned && swaps < 6)
                {
                    int want = lodMode == LodMode.Manual ? Mathf.Min(manualLod, s.asset.lods.Length - 1) : LodAt(s, d, s.lod);
                    if (want != s.lod) { SetLod(s, want); swaps++; }
                }
                if (!s.culled) ApplyShadow(s);
                if (s.hasGraph)
                {
                    // visual animation only: distant instances evaluate their pose less often (simulation and colliders are untouched)
                    int every = d < 10f ? 1 : d < 25f ? 3 : 8;
                    s.animAcc += dt; s.animFrame++;
                    if (animOn && !s.culled && s.animFrame % every == 0) { s.graph.Evaluate(s.animAcc); s.animAcc = 0; }
                    else if (!animOn || s.culled) s.animAcc = 0;
                }
            }
        }

        void RefreshStats()
        {
            int tris = 0, anim = 0, culled = 0; var lods = new int[4];
            foreach (var s in spawned) { if (!s.go) continue; if (s.culled) { culled++; continue; } tris += s.tris; lods[Mathf.Min(s.lod, 3)]++; if (s.hasGraph && animOn) anim++; }
            lastTris = tris; lastAnim = anim; lastCulled = culled; for (int li = 0; li < 4; li++) lastLods[li] = lods[li];
            lodLine = "LOD0 " + lods[0] + "  LOD1 " + lods[1] + "  LOD2 " + lods[2] + "  LOD3 " + lods[3] + "  culled " + culled + "  mode " + lodMode + (lodMode == LodMode.Manual ? " (LOD" + manualLod + ")" : "");
            var tmp = new float[ringN]; Array.Copy(ring, tmp, ringN); Array.Sort(tmp);
            float p50 = ringN > 0 ? tmp[ringN / 2] : 0, p95 = ringN > 0 ? tmp[Mathf.Min(ringN - 1, (int)(ringN * 0.95f))] : 0, p99 = ringN > 0 ? tmp[Mathf.Min(ringN - 1, (int)(ringN * 0.99f))] : 0;
            string cpuGpu = "CPU/GPU ms n/a";
            try { FrameTimingManager.CaptureFrameTimings(); var ft = new FrameTiming[1]; if (FrameTimingManager.GetLatestTimings(1, ft) > 0 && (ft[0].cpuFrameTime > 0 || ft[0].gpuFrameTime > 0)) cpuGpu = "CPU " + ft[0].cpuFrameTime.ToString("0.0") + " ms  GPU " + ft[0].gpuFrameTime.ToString("0.0") + " ms"; } catch (Exception) { }
            timingLine = "frame p50 " + p50.ToString("0.0") + "  p95 " + p95.ToString("0.0") + "  p99 " + p99.ToString("0.0") + " ms   " + cpuGpu + "   draw calls " + (drawCalls.Valid ? drawCalls.LastValue.ToString() : "n/a");
            statsLine = "rendered tris " + tris + "  animated " + anim + "/" + spawned.Count + "  shadows " + (shadowsOn ? "on" : "off") + "  anim " + (animOn ? "on" : "off") + "  offscreen-anim " + (offscreenAnim ? "on" : "off") + "  collision " + (collisionOn ? "on" : "off");
        }

        void CycleLod(Spawned s)
        {
            if (s.asset.lods.Length < 2) { Say("Only one LOD staged"); return; }
            s.pinned = true; SetLod(s, (s.lod + 1) % s.asset.lods.Length);
            Say("LOD " + s.lod + " of " + (s.asset.lods.Length - 1) + "  (" + s.tris + " tris) - this instance only, pinned (M returns to auto)");
        }

        // O: forces every instance of the selected asset to the next LOD (manual global override, so the frame-time effect is measurable); Shift+O: only the newest instance. M = back to automatic.
        void CycleLodAll(Spawned last)
        {
            if (last.asset.lods.Length < 2) { Say("Only one LOD staged"); return; }
            manualLod = (last.lod + 1) % last.asset.lods.Length; lodMode = LodMode.Manual; int n = 0;
            foreach (var s in spawned) { s.pinned = false; if (s.asset == last.asset) { SetLod(s, manualLod); n++; } }
            Say("Manual LOD " + manualLod + " of " + (last.asset.lods.Length - 1) + " on " + n + " instances (M: automatic, Shift+O: newest only)");
        }

        void StepClip(Spawned s, int d)
        {
            if (s.asset.clips == null || s.asset.clips.Length == 0) { Say("No animation clips staged for this asset"); return; }
            PlayClip(s, ((s.clip < 0 ? 0 : s.clip) + d + s.asset.clips.Length) % s.asset.clips.Length);
        }

        void PlayClip(Spawned s, int idx, bool say = true)
        {
            var anim = s.go.GetComponentInChildren<Animator>();
            if (!anim) anim = s.go.AddComponent<Animator>(); // the FBX importer gave no Animator; clips bind by bone path relative to the model root
            anim.applyRootMotion = false; anim.runtimeAnimatorController = null;
            if (s.hasGraph) s.graph.Destroy();
            s.graph = PlayableGraph.Create("pg-" + s.asset.id);
            s.graph.SetTimeUpdateMode(DirectorUpdateMode.Manual); // evaluated from UpdateLodAndAnim so distant instances can be throttled
            var output = AnimationPlayableOutput.Create(s.graph, "anim", anim);
            s.playable = AnimationClipPlayable.Create(s.graph, s.asset.clips[idx]);
            s.playable.SetSpeed(paused ? 0 : speed);
            output.SetSourcePlayable(s.playable); s.graph.Play(); s.hasGraph = true; s.clip = idx;
            if (say) Say("Clip: " + s.asset.clips[idx].name + "  (" + s.asset.clips[idx].length.ToString("0.0") + " s)");
        }

        static int Tris(GameObject go)
        {
            int t = 0;
            foreach (var mf in go.GetComponentsInChildren<MeshFilter>()) if (mf.sharedMesh) t += (int)(mf.sharedMesh.GetIndexCount(0) / 3);
            foreach (var sm in go.GetComponentsInChildren<SkinnedMeshRenderer>()) if (sm.sharedMesh) { for (int i = 0; i < sm.sharedMesh.subMeshCount; i++) t += (int)(sm.sharedMesh.GetIndexCount(i) / 3); }
            return t;
        }

        System.Collections.IEnumerator AutoShots()
        {
            Directory.CreateDirectory(shotDir);
            var log = new List<string>();
            yield return new WaitForSeconds(1f);
            for (int ai = 0; ai < catalog.assets.Length; ai++)
            {
                sel = ai; var a = catalog.assets[ai];
                if (a.lods == null || a.lods.Length == 0) { log.Add(a.id + ": no mesh"); continue; }
                int areaIdx = (ai % 2 == 0) ? 0 : 1; Teleport(areaIdx); lighting = areaIdx == 0 ? 0 : 1; ApplyLighting(); flashlight.enabled = areaIdx == 1;
                foreach (var s in spawned) Remove(s); spawned.Clear();
                SpawnSelected(1);
                var sp = spawned[0];
                float h = Mathf.Max(a.heightM, 1f);
                cam.transform.position = sp.go.transform.position + Vector3.up * (h * 0.5f) + (sp.go.transform.forward) * (h * 1.7f);
                cam.transform.LookAt(sp.go.transform.position + Vector3.up * (h * 0.5f));
                int nclips = a.clips == null ? 0 : a.clips.Length;
                int shots = Mathf.Max(1, Mathf.Min(nclips, 4));
                for (int c = 0; c < shots; c++)
                {
                    if (nclips > 0) PlayClip(sp, c);
                    yield return new WaitForSeconds(0.6f);
                    // animation may move the model (root translation): frame whatever the renderers currently cover
                    var rs = sp.go.GetComponentsInChildren<Renderer>(); var bb = rs[0].bounds; foreach (var r in rs) bb.Encapsulate(r.bounds);
                    cam.transform.position = bb.center + sp.go.transform.forward * Mathf.Max(h * 1.7f, bb.extents.magnitude * 2.4f); cam.transform.LookAt(bb.center);
                    log.Add(a.id + ": bounds center " + bb.center + " size " + bb.size);
                    yield return new WaitForEndOfFrame();
                    var tex = ScreenToTexture();
                    string f = Path.Combine(shotDir, Safe(a.id + "_" + (nclips > 0 ? a.clips[c].name : "static")) + ".png");
                    File.WriteAllBytes(f, tex.EncodeToPNG()); Destroy(tex);
                    log.Add(a.id + ": shot " + Path.GetFileName(f) + " tris=" + Tris(sp.go) + " clips=" + nclips);
                }
                // LOD comparison shots
                for (int l = 1; l < a.lods.Length; l++)
                {
                    CycleLod(sp); yield return new WaitForSeconds(0.4f); yield return new WaitForEndOfFrame();
                    var tex = ScreenToTexture(); File.WriteAllBytes(Path.Combine(shotDir, Safe(a.id + "_LOD" + l) + ".png"), tex.EncodeToPNG()); Destroy(tex);
                    log.Add(a.id + ": LOD" + l + " tris=" + Tris(sp.go));
                }
            }
            log.Add("avg_frame_ms=" + Avg().ToString("0.0"));
            File.WriteAllLines(Path.Combine(shotDir, "autoshot.log"), log.ToArray());
            Application.Quit();
        }

        // ---------------- repeatable benchmark (-cs-bench <dir>): fixed camera, grid of instances, warm-up then a timed window, every number MEASURED in this player ----------------
        class BenchCfg { public string name; public int lod; public bool anim, shadows, collision, offscreen; public int light; public BenchCfg(string n, int l, bool a, bool s, bool c, bool o, int li = 0) { name = n; lod = l; anim = a; shadows = s; collision = c; offscreen = o; light = li; } }
        [Serializable] class BenchRow
        {
            public string config, quality, clip; public int count, lodForced, frames, rendered_tris, animated, culled, lod0, lod1, lod2, lod3, light; public bool anim, shadows, collision, offscreen;
            public float avg_fps, avg_ms, p50_ms, p95_ms, p99_ms, max_ms, cpu_ms, gpu_ms, draw_calls, mem_mb, gfx_driver_mb; public string note;
        }
        [Serializable] class BenchOut { public string version, build_info, unity, gpu, cpu, os; public int ram_mb, vram_mb, width, height; public float measure_seconds, warmup_seconds; public string asset; public List<BenchRow> rows = new List<BenchRow>(); }
        bool bench, benchSampling;
        readonly List<float> bFrame = new List<float>(), bCpu = new List<float>(), bGpu = new List<float>(); double bDraw; int bDrawN;
        int lastTris, lastAnim, lastCulled; readonly int[] lastLods = new int[4];

        void SampleFrame()
        {
            bFrame.Add(Time.unscaledDeltaTime * 1000f);
            try { FrameTimingManager.CaptureFrameTimings(); var ft = new FrameTiming[1]; if (FrameTimingManager.GetLatestTimings(1, ft) > 0) { bCpu.Add((float)ft[0].cpuFrameTime); bGpu.Add((float)ft[0].gpuFrameTime); } } catch (Exception) { }
            if (drawCalls.Valid) { bDraw += drawCalls.LastValue; bDrawN++; }
        }
        static float Pct(List<float> l, float p) { if (l.Count == 0) return 0; var a = l.ToArray(); Array.Sort(a); return a[Mathf.Min(a.Length - 1, (int)(a.Length * p))]; }
        static float Mean(List<float> l) { if (l.Count == 0) return 0; float s = 0; foreach (var x in l) s += x; return s / l.Count; }
        static float Max(List<float> l) { float m = 0; foreach (var x in l) if (x > m) m = x; return m; }

        void ClearAll() { foreach (var s in spawned) Remove(s); spawned.Clear(); }

        void SpawnGrid(PlaygroundAsset a, int count, Vector3 origin, int clipIdx)
        {
            int cols = Mathf.Min(count, 40); Quaternion face = Quaternion.LookRotation(Vector3.back, Vector3.up);
            for (int k = 0; k < count; k++)
            {
                int col = k % cols, row = k / cols;
                var p = origin + new Vector3((col - (cols - 1) * 0.5f) * 1.1f, 0f, 8f + row * 1.1f);
                var s = new Spawned { asset = a };
                s.lod = lodMode == LodMode.Manual ? Mathf.Min(manualLod, a.lods.Length - 1) : LodAt(a, Vector3.Distance(cam.transform.position, p), 0);
                s.go = Make(a, s.lod, p, face); s.tris = Tris(s.go); spawned.Add(s);
                if (a.clips != null && a.clips.Length > 0) { PlayClip(s, clipIdx, false); if (s.hasGraph) s.playable.SetTime((k * 0.137) % Mathf.Max(0.1f, a.clips[clipIdx].length)); }
            }
        }

        System.Collections.IEnumerator Bench()
        {
            yield return new WaitForSeconds(1f);
            int ai = 0;
            for (int i = 0; i < catalog.assets.Length; i++) { var q = catalog.assets[i]; if (q.lods != null && q.lods.Length >= 3 && q.clips != null && q.clips.Length > 0) { ai = i; break; } }
            sel = ai; var a = catalog.assets[ai]; int walk = 0;
            for (int i = 0; i < a.clips.Length; i++) if (a.clips[i].name.ToLower().Contains("walk")) { walk = i; break; }
            Teleport(3); var origin = catalog.areaSpawns[3].position;
            cc.enabled = false; transform.position = origin + new Vector3(0, 1.2f, 0); cc.enabled = true;
            cam.transform.rotation = Quaternion.LookRotation((origin + new Vector3(0, 0.8f, 22f)) - cam.transform.position);
            var counts = new[] { 1, 10, 25, 50, 100, 200, 400, 800 };
            var cfgs = new List<BenchCfg> {
                new BenchCfg("auto-LOD", -1, true, true, true, true), new BenchCfg("forced-LOD0", 0, true, true, true, true), new BenchCfg("forced-LOD1", 1, true, true, true, true),
                new BenchCfg("forced-LOD2", 2, true, true, true, true), new BenchCfg("forced-LOD3", 3, true, true, true, true),
                new BenchCfg("LOD0-no-animation", 0, false, true, true, true), new BenchCfg("LOD3-no-animation", 3, false, true, true, true),
                new BenchCfg("auto-no-shadows", -1, true, false, true, true), new BenchCfg("auto-no-collision", -1, true, true, false, true),
                new BenchCfg("auto-offscreen-anim-off", -1, true, true, true, false), new BenchCfg("auto-dark-lighting", -1, true, true, true, true, 2) };
            var outp = new BenchOut { version = Version, build_info = catalog.buildInfo, unity = Application.unityVersion, gpu = SystemInfo.graphicsDeviceName, cpu = SystemInfo.processorType, os = SystemInfo.operatingSystem, ram_mb = SystemInfo.systemMemorySize, vram_mb = SystemInfo.graphicsMemorySize, width = Screen.width, height = Screen.height, measure_seconds = 3f, warmup_seconds = 1.5f, asset = a.id };
            int q0 = QualitySettings.GetQualityLevel(); var skip = new Dictionary<string, int>();
            var jobs = new List<KeyValuePair<BenchCfg, int>>(); var qualJobs = new List<int>();
            foreach (var c in cfgs) foreach (var n in counts) jobs.Add(new KeyValuePair<BenchCfg, int>(c, n));
            int total = jobs.Count + Mathf.Min(QualitySettings.names.Length, 4) * 2, done = 0;
            for (int j = 0; j < jobs.Count + Mathf.Min(QualitySettings.names.Length, 4) * 2; j++)
            {
                BenchCfg c; int n; string qname = QualitySettings.names[q0];
                if (j < jobs.Count) { c = jobs[j].Key; n = jobs[j].Value; if (skip.ContainsKey(c.name) && n > skip[c.name]) { var r0 = new BenchRow { config = c.name, quality = qname, count = n, note = "skipped: smaller count already below 4 fps" }; outp.rows.Add(r0); continue; } }
                else { int qi = (j - jobs.Count) / 2; c = cfgs[0]; n = ((j - jobs.Count) % 2 == 0) ? 100 : 400; QualitySettings.SetQualityLevel(qi, true); qname = QualitySettings.names[qi]; }
                ClearAll(); yield return null;
                lodMode = c.lod < 0 ? LodMode.Auto : LodMode.Manual; manualLod = Mathf.Max(0, c.lod); animOn = c.anim; shadowsOn = c.shadows; QualitySettings.shadows = c.shadows ? ShadowQuality.All : ShadowQuality.Disable;
                collisionOn = c.collision; offscreenAnim = c.offscreen; lighting = c.light; ApplyLighting();
                SpawnGrid(a, n, origin, walk);
                yield return new WaitForSeconds(1.5f);
                bFrame.Clear(); bCpu.Clear(); bGpu.Clear(); bDraw = 0; bDrawN = 0; benchSampling = true;
                float t0 = Time.realtimeSinceStartup; while (Time.realtimeSinceStartup - t0 < 3f) yield return null;
                benchSampling = false; RefreshStats();
                float mean = Mean(bFrame);
                var row = new BenchRow
                {
                    config = c.name, quality = qname, clip = a.clips[walk].name, count = n, lodForced = c.lod, frames = bFrame.Count, anim = c.anim, shadows = c.shadows, collision = c.collision, offscreen = c.offscreen, light = c.light,
                    avg_ms = mean, avg_fps = mean > 0 ? 1000f / mean : 0, p50_ms = Pct(bFrame, 0.5f), p95_ms = Pct(bFrame, 0.95f), p99_ms = Pct(bFrame, 0.99f), max_ms = Max(bFrame), cpu_ms = Mean(bCpu), gpu_ms = Mean(bGpu),
                    draw_calls = bDrawN > 0 ? (float)(bDraw / bDrawN) : -1f, rendered_tris = lastTris, animated = lastAnim, culled = lastCulled, lod0 = lastLods[0], lod1 = lastLods[1], lod2 = lastLods[2], lod3 = lastLods[3],
                    mem_mb = Profiler.GetTotalAllocatedMemoryLong() / 1048576f, gfx_driver_mb = Profiler.GetAllocatedMemoryForGraphicsDriver() / 1048576f,
                    note = (bCpu.Count == 0 ? "CPU/GPU frame timing unavailable" : "")
                };
                outp.rows.Add(row); done++;
                if (mean > 250f && j < jobs.Count) skip[c.name] = n; // resource limit: do not go to larger counts for a config that is already below 4 fps
            }
            QualitySettings.SetQualityLevel(q0, true); ClearAll();
            Directory.CreateDirectory(shotDir);
            File.WriteAllText(Path.Combine(shotDir, "bench.json"), JsonUtility.ToJson(outp, true));
            var sb = new System.Text.StringBuilder("config,quality,count,forced_lod,anim,shadows,collision,offscreen_anim,light,frames,avg_fps,avg_ms,p50_ms,p95_ms,p99_ms,max_ms,cpu_ms,gpu_ms,draw_calls,rendered_tris,animated,culled,lod0,lod1,lod2,lod3,mem_mb,gfx_driver_mb,note\n");
            foreach (var r in outp.rows) sb.Append(r.config + "," + r.quality + "," + r.count + "," + r.lodForced + "," + r.anim + "," + r.shadows + "," + r.collision + "," + r.offscreen + "," + r.light + "," + r.frames + "," + r.avg_fps.ToString("0.0") + "," + r.avg_ms.ToString("0.00") + "," + r.p50_ms.ToString("0.00") + "," + r.p95_ms.ToString("0.00") + "," + r.p99_ms.ToString("0.00") + "," + r.max_ms.ToString("0.0") + "," + r.cpu_ms.ToString("0.00") + "," + r.gpu_ms.ToString("0.00") + "," + r.draw_calls.ToString("0") + "," + r.rendered_tris + "," + r.animated + "," + r.culled + "," + r.lod0 + "," + r.lod1 + "," + r.lod2 + "," + r.lod3 + "," + r.mem_mb.ToString("0") + "," + r.gfx_driver_mb.ToString("0") + "," + r.note + "\n");
            File.WriteAllText(Path.Combine(shotDir, "bench.csv"), sb.ToString());
            Application.Quit();
        }

        static string Safe(string n) { foreach (char ch in Path.GetInvalidFileNameChars()) n = n.Replace(ch, '_'); return n; }

        static Texture2D ScreenToTexture()
        {
            var t = new Texture2D(Screen.width, Screen.height, TextureFormat.RGB24, false);
            t.ReadPixels(new Rect(0, 0, Screen.width, Screen.height), 0, 0); t.Apply(); return t;
        }

        float Avg() { float s = 0; for (int i = 0; i < frameMs.Length; i++) s += frameMs[i]; return s / frameMs.Length; }

        // ---- graphics presets (built-in render pipeline: no render-scale setting exists, so none is offered) ----
        void ApplyPreset(int i)
        {
            preset = i; if (i > 3) return;
            float[] sd = { 20f, 35f, 60f, 100f }; ShadowResolution[] sr = { ShadowResolution.Low, ShadowResolution.Medium, ShadowResolution.High, ShadowResolution.VeryHigh };
            float[] lb = { 0.7f, 1f, 1.5f, 2f }; int[] aa = { 0, 0, 2, 4 }; int[] pl = { 1, 2, 4, 8 }; int[] tex = { 2, 1, 0, 0 }; int[] casc = { 0, 2, 2, 4 };
            QualitySettings.shadowDistance = sd[i]; QualitySettings.shadowResolution = sr[i]; QualitySettings.lodBias = lb[i]; QualitySettings.antiAliasing = aa[i];
            QualitySettings.pixelLightCount = pl[i]; QualitySettings.globalTextureMipmapLimit = tex[i]; QualitySettings.shadowCascades = casc[i] == 0 ? 1 : casc[i];
            QualitySettings.anisotropicFiltering = i == 0 ? AnisotropicFiltering.Disable : AnisotropicFiltering.Enable;
            Say("Graphics preset: " + PresetNames[i] + "  (shadow distance " + sd[i] + " m, LOD bias " + lb[i] + ", AA " + aa[i] + "x)");
        }

        bool Btn(string t, float w = 0f) { return w > 0 ? GUILayout.Button(t, GUILayout.Width(w), GUILayout.Height(24)) : GUILayout.Button(t, GUILayout.Height(24)); }

        void DrawPanel()
        {
            var r = new Rect(10, 190, 360, Mathf.Min(Screen.height - 200, 640));
            GUI.skin.label.richText = true; GUI.skin.label.wordWrap = true;
            GUI.Box(r, "CONTROL PANEL (Q closes - keyboard shortcuts still work)");
            GUILayout.BeginArea(new Rect(r.x + 8, r.y + 24, r.width - 16, r.height - 30));
            panelScroll = GUILayout.BeginScrollView(panelScroll);
            if (catalog.assets.Length > 0)
            {
                GUILayout.Label("<b>Asset</b>  " + catalog.assets[sel].displayName + " [" + catalog.assets[sel].status + "]  LODs " + (catalog.assets[sel].lods != null ? catalog.assets[sel].lods.Length : 0) + "  clips " + (catalog.assets[sel].clips != null ? catalog.assets[sel].clips.Length : 0));
                GUILayout.BeginHorizontal(); if (Btn("< prev", 80)) sel = (sel + catalog.assets.Length - 1) % catalog.assets.Length; if (Btn("next >", 80)) sel = (sel + 1) % catalog.assets.Length; GUILayout.EndHorizontal();
                int q = Mathf.RoundToInt(spawnQty);
                GUILayout.Label("Spawn quantity: " + q + (q > 200 ? "  <color=#ffb84d>(heavy: expect low fps)</color>" : "") + "   instances now: " + spawned.Count);
                spawnQty = GUILayout.HorizontalSlider(spawnQty, 1, 800); q = Mathf.RoundToInt(spawnQty);
                GUILayout.BeginHorizontal();
                if (Btn("Spawn")) { if (spawned.Count + q > 1000) Say("Spawn limit: max 1000 instances"); else SpawnSelected(q); }
                if (Btn("Remove last") && spawned.Count > 0) { Remove(spawned[spawned.Count - 1]); spawned.RemoveAt(spawned.Count - 1); }
                if (Btn("Clear all")) { ClearAll(); Say("Cleared"); }
                GUILayout.EndHorizontal();
            }
            if (spawned.Count > 0)
            {
                var last = spawned[spawned.Count - 1];
                GUILayout.Label("<b>Animation</b>  " + (last.clip >= 0 ? last.asset.clips[last.clip].name : "-") + (paused ? " (paused)" : "") + "  x" + speed.ToString("0.00"));
                GUILayout.BeginHorizontal(); if (Btn("<")) StepClip(last, -1); if (Btn(">")) StepClip(last, 1); if (Btn(paused ? "Play" : "Pause")) { paused = !paused; ApplySpeed(); }
                if (Btn("slower")) { speed = Mathf.Max(0.1f, speed - 0.25f); ApplySpeed(); } if (Btn("faster")) { speed = Mathf.Min(4f, speed + 0.25f); ApplySpeed(); } GUILayout.EndHorizontal();
                GUILayout.Label("<b>LOD</b>  mode " + lodMode + (lodMode == LodMode.Manual ? " (LOD" + manualLod + ")" : " (screen-size based)"));
                GUILayout.BeginHorizontal(); if (Btn("Auto")) { lodMode = LodMode.Auto; foreach (var z in spawned) z.pinned = false; }
                for (int l = 0; l < last.asset.lods.Length; l++) if (Btn("LOD" + l)) { lodMode = LodMode.Manual; manualLod = l; foreach (var z in spawned) z.pinned = false; }
                GUILayout.EndHorizontal();
            }
            GUILayout.Label("<b>Graphics preset</b>  " + PresetNames[preset]);
            GUILayout.BeginHorizontal(); for (int i = 0; i < 4; i++) if (Btn(PresetNames[i])) ApplyPreset(i); GUILayout.EndHorizontal();
            GUILayout.Label("Shadow distance " + QualitySettings.shadowDistance.ToString("0") + " m (drag = Custom)"); float nsd = GUILayout.HorizontalSlider(QualitySettings.shadowDistance, 5, 150); if (Mathf.Abs(nsd - QualitySettings.shadowDistance) > 0.5f) { QualitySettings.shadowDistance = nsd; preset = 4; }
            GUILayout.Label("LOD bias " + QualitySettings.lodBias.ToString("0.0")); float nlb = GUILayout.HorizontalSlider(QualitySettings.lodBias, 0.3f, 3f); if (Mathf.Abs(nlb - QualitySettings.lodBias) > 0.05f) { QualitySettings.lodBias = nlb; preset = 4; }
            GUILayout.Label("<b>Toggles</b>");
            GUILayout.BeginHorizontal();
            if (Btn("Shadows " + (shadowsOn ? "ON" : "OFF"))) { shadowsOn = !shadowsOn; QualitySettings.shadows = shadowsOn ? ShadowQuality.All : ShadowQuality.Disable; }
            if (Btn("Animation " + (animOn ? "ON" : "OFF"))) animOn = !animOn;
            GUILayout.EndHorizontal(); GUILayout.BeginHorizontal();
            if (Btn("Collision " + (collisionOn ? "ON" : "OFF"))) { collisionOn = !collisionOn; foreach (var qd in spawned) if (qd.go) foreach (var cl in qd.go.GetComponentsInChildren<Collider>()) cl.enabled = collisionOn; }
            if (Btn("Offscreen anim " + (offscreenAnim ? "ON" : "OFF"))) { offscreenAnim = !offscreenAnim; foreach (var qd in spawned) if (qd.go) foreach (var sm in qd.go.GetComponentsInChildren<SkinnedMeshRenderer>()) sm.updateWhenOffscreen = offscreenAnim; }
            GUILayout.EndHorizontal();
            GUILayout.Label("<b>Lighting / room</b>  " + LightNames[lighting]);
            GUILayout.BeginHorizontal(); if (Btn("Lighting")) { lighting = (lighting + 1) % 3; ApplyLighting(); } if (Btn("Reset position")) Teleport(area); GUILayout.EndHorizontal();
            for (int k = 0; k < catalog.areaNames.Length && k < catalog.areaSpawns.Length; k += 2)
            { GUILayout.BeginHorizontal(); if (Btn((k + 1) + " " + catalog.areaNames[k])) Teleport(k); if (k + 1 < catalog.areaNames.Length && k + 1 < catalog.areaSpawns.Length && Btn((k + 2) + " " + catalog.areaNames[k + 1])) Teleport(k + 1); GUILayout.EndHorizontal(); }
            GUILayout.Label("Benchmark: run from Studio (Game & Unity tab) so results are saved.");
            GUILayout.EndScrollView(); GUILayout.EndArea();
        }

        void OnGUI()
        {
            if (catalog == null) return;
            var st = new GUIStyle(GUI.skin.label) { fontSize = 14, richText = true };
            st.normal.textColor = Color.white;
            float ms = Avg();
            string a = catalog.assets.Length > 0 ? catalog.assets[sel].displayName + " [" + catalog.assets[sel].status + "]" : "(no assets staged)";
            string warn = catalog.assets.Length > 0 && !string.IsNullOrEmpty(catalog.assets[sel].warnings) ? "\n<color=#ff6b5b>VALIDATION FAILURES: " + catalog.assets[sel].warnings + "</color>" : "";
            string clip = spawned.Count > 0 && spawned[spawned.Count - 1].clip >= 0 ? spawned[spawned.Count - 1].asset.clips[spawned[spawned.Count - 1].clip].name : "-";
            GUI.Label(new Rect(10, 26, 900, 160), "<b>" + catalog.areaNames[area] + "</b> | lighting " + LightNames[lighting] + " | selected: " + a + warn +
                "\n" + (1000f / Mathf.Max(ms, 0.01f)).ToString("0") + " fps (" + ms.ToString("0.0") + " ms avg, MEASURED)  mem " + (Profiler.GetTotalAllocatedMemoryLong() / 1048576) + " MB  instances " + spawned.Count + "  clip " + clip + (paused ? " (paused)" : "") + " x" + speed.ToString("0.00") + "\n" + statsLine + "\n" + lodLine + "\n" + timingLine, st);
            var vs = new GUIStyle(GUI.skin.label) { fontSize = 16, alignment = TextAnchor.UpperCenter, fontStyle = FontStyle.Bold }; vs.normal.textColor = new Color(1f, 0.9f, 0.2f);
            GUI.Label(new Rect(Screen.width / 2 - 450, 4, 900, 24), "BUILD " + Version + "  |  " + (catalog.buildInfo ?? "").Split('\n')[0], vs);
            if (panelOpen && !autoshot && !bench) DrawPanel();
            if (Time.time < toastUntil) GUI.Label(new Rect(10, Screen.height - 36, 900, 30), "<b>" + toast + "</b>", st);
            if (showHelp && !autoshot && !bench)
                GUI.Box(new Rect(Screen.width - 380, 30, 370, 380), "CONTROLS (Tab hides)  Q = on-screen control panel\nWASD move  Mouse look  Shift sprint  Space jump\nF flashlight   E push objects\n[ ]  choose asset    G spawn    N spawn x10    X remove    C clear\n, .  previous/next animation    P pause    - =  speed\nO force LOD (all)  Shift+O one  M auto LOD\nH shadows  K animation  B offscreen anim  J collision\nL lighting    1-6 areas    R reset position\n1 Inspection studio  2 Industrial corridor  3 Dark chamber\n4 Animation stage    5 Physics area    6 Lab (CS-R0001)\n\n" + catalog.buildInfo + "\nBrowser/Blender views are not Unity validation.");
        }
    }
}
