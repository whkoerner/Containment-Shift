using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;
using UnityEngine.Profiling;

namespace ContainmentShift.Playground
{
    /// <summary>
    /// First-person asset inspection controller for the Asset Testing Playground (standalone; it does not touch the Annex gameplay code).
    /// WASD / mouse / Shift / Space, F flashlight, G spawn, X remove, [ ] pick asset, , . animation clip, P pause, - = speed, O LOD, N x10, C clear,
    /// L lighting, 1-6 areas, R reset, E push, Tab help. Run with -cs-autoshot <dir> for unattended screenshot evidence.
    /// </summary>
    public class PlaygroundController : MonoBehaviour
    {
        class Spawned { public GameObject go; public PlaygroundAsset asset; public int lod; public int clip = -1; public PlayableGraph graph; public AnimationClipPlayable playable; public bool hasGraph; }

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

        static readonly string[] LightNames = { "Neutral", "Industrial", "Dark" };

        void Start()
        {
            catalog = FindFirstObjectByType<PlaygroundCatalog>();
            cc = GetComponent<CharacterController>();
            cam = GetComponentInChildren<Camera>();
            flashlight = cam.GetComponentInChildren<Light>(true);
            string[] args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, "-cs-autoshot");
            if (i >= 0 && i + 1 < args.Length) { autoshot = true; shotDir = args[i + 1].Trim('"'); showHelp = false; StartCoroutine(AutoShots()); }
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
            if (autoshot) return;
            if (Input.GetKeyDown(KeyCode.Tab)) { showHelp = !showHelp; }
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
            var go = Instantiate(a.lods[Mathf.Clamp(lod, 0, a.lods.Length - 1)], pos, rot);
            if (a.material) foreach (var r in go.GetComponentsInChildren<Renderer>()) r.sharedMaterial = a.material;
            foreach (var sm in go.GetComponentsInChildren<SkinnedMeshRenderer>()) sm.updateWhenOffscreen = true;
            AddBodyCollider(go);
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
                s.go = Make(a, 0, SpawnPoint(count == 1 ? 0 : i), face);
                spawned.Add(s);
                if (a.clips != null && a.clips.Length > 0) PlayClip(s, 0);
            }
            Say((count == 1 ? "Spawned " : "Spawned x" + count + " ") + a.displayName + (string.IsNullOrEmpty(a.warnings) ? "" : "  [HAS VALIDATION FAILURES]"));
        }

        void Remove(Spawned s) { if (s.hasGraph) s.graph.Destroy(); if (s.go) Destroy(s.go); }

        void SetLod(Spawned s, int lod)
        {
            var pos = s.go.transform.position; var rot = s.go.transform.rotation; int clip = s.clip;
            if (s.hasGraph) { s.graph.Destroy(); s.hasGraph = false; }
            Destroy(s.go); s.lod = lod; s.go = Make(s.asset, s.lod, pos, rot);
            if (clip >= 0) PlayClip(s, clip);
        }

        void CycleLod(Spawned s)
        {
            if (s.asset.lods.Length < 2) { Say("Only one LOD staged"); return; }
            SetLod(s, (s.lod + 1) % s.asset.lods.Length);
            Say("LOD " + s.lod + " of " + (s.asset.lods.Length - 1) + "  (" + Tris(s.go) + " tris) - this one instance only");
        }

        // O: every spawned instance of the selected asset switches to the next LOD (so the frame-time effect of LODs is measurable); Shift+O: only the newest instance.
        void CycleLodAll(Spawned last)
        {
            if (last.asset.lods.Length < 2) { Say("Only one LOD staged"); return; }
            int next = (last.lod + 1) % last.asset.lods.Length; int n = 0;
            foreach (var s in spawned) if (s.asset == last.asset) { SetLod(s, next); n++; }
            Say("LOD " + next + " of " + (last.asset.lods.Length - 1) + " applied to " + n + " instances  (Shift+O: newest instance only)");
        }

        void StepClip(Spawned s, int d)
        {
            if (s.asset.clips == null || s.asset.clips.Length == 0) { Say("No animation clips staged for this asset"); return; }
            PlayClip(s, ((s.clip < 0 ? 0 : s.clip) + d + s.asset.clips.Length) % s.asset.clips.Length);
        }

        void PlayClip(Spawned s, int idx)
        {
            var anim = s.go.GetComponentInChildren<Animator>();
            if (!anim) anim = s.go.AddComponent<Animator>(); // the FBX importer gave no Animator; clips bind by bone path relative to the model root
            anim.applyRootMotion = false; anim.runtimeAnimatorController = null;
            if (s.hasGraph) s.graph.Destroy();
            s.graph = PlayableGraph.Create("pg-" + s.asset.id);
            s.graph.SetTimeUpdateMode(DirectorUpdateMode.GameTime);
            var output = AnimationPlayableOutput.Create(s.graph, "anim", anim);
            s.playable = AnimationClipPlayable.Create(s.graph, s.asset.clips[idx]);
            s.playable.SetSpeed(paused ? 0 : speed);
            output.SetSourcePlayable(s.playable); s.graph.Play(); s.hasGraph = true; s.clip = idx;
            Say("Clip: " + s.asset.clips[idx].name + "  (" + s.asset.clips[idx].length.ToString("0.0") + " s)");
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

        static string Safe(string n) { foreach (char ch in Path.GetInvalidFileNameChars()) n = n.Replace(ch, '_'); return n; }

        static Texture2D ScreenToTexture()
        {
            var t = new Texture2D(Screen.width, Screen.height, TextureFormat.RGB24, false);
            t.ReadPixels(new Rect(0, 0, Screen.width, Screen.height), 0, 0); t.Apply(); return t;
        }

        float Avg() { float s = 0; for (int i = 0; i < frameMs.Length; i++) s += frameMs[i]; return s / frameMs.Length; }

        void OnGUI()
        {
            if (catalog == null) return;
            var st = new GUIStyle(GUI.skin.label) { fontSize = 14, richText = true };
            st.normal.textColor = Color.white;
            float ms = Avg(); int tris = 0; foreach (var s in spawned) if (s.go) tris += Tris(s.go);
            string a = catalog.assets.Length > 0 ? catalog.assets[sel].displayName + " [" + catalog.assets[sel].status + "]" : "(no assets staged)";
            string warn = catalog.assets.Length > 0 && !string.IsNullOrEmpty(catalog.assets[sel].warnings) ? "\n<color=#ff6b5b>VALIDATION FAILURES: " + catalog.assets[sel].warnings + "</color>" : "";
            string clip = spawned.Count > 0 && spawned[spawned.Count - 1].clip >= 0 ? spawned[spawned.Count - 1].asset.clips[spawned[spawned.Count - 1].clip].name : "-";
            GUI.Label(new Rect(10, 6, 900, 120), "<b>" + catalog.areaNames[area] + "</b> | lighting " + LightNames[lighting] + " | selected: " + a + warn +
                "\n" + (1000f / Mathf.Max(ms, 0.01f)).ToString("0") + " fps (" + ms.ToString("0.0") + " ms avg, MEASURED)  mem " + (Profiler.GetTotalAllocatedMemoryLong() / 1048576) + " MB  instances " + spawned.Count + "  tris " + tris + "  clip " + clip + (paused ? " (paused)" : "") + " x" + speed.ToString("0.00"), st);
            if (Time.time < toastUntil) GUI.Label(new Rect(10, Screen.height - 36, 900, 30), "<b>" + toast + "</b>", st);
            if (showHelp && !autoshot)
                GUI.Box(new Rect(Screen.width - 380, 10, 370, 330), "CONTROLS (Tab hides)\nWASD move  Mouse look  Shift sprint  Space jump\nF flashlight   E push objects\n[ ]  choose asset    G spawn    N spawn x10    X remove    C clear\n, .  previous/next animation    P pause    - =  speed\nO next LOD (all)  Shift+O one    L lighting    1-6 areas    R reset position\n1 Inspection studio  2 Industrial corridor  3 Dark chamber\n4 Animation stage    5 Physics area    6 Lab (CS-R0001)\n\n" + catalog.buildInfo + "\nBrowser/Blender views are not Unity validation.");
        }
    }
}
