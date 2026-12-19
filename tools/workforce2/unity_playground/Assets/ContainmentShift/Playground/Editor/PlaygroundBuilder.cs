using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using ContainmentShift.Playground;

namespace ContainmentShift.PlaygroundEditor
{
    [Serializable]
    class ImportSpec { public string id, name, status, warnings, source, basecolor, normal, ao; public float height_m; public string[] models; public LodMaps[] lod_maps; }

    [Serializable]
    class LodMaps { public string basecolor, normal, ao, metallic_smoothness; }

    [Serializable]
    class BuildReport2 { public string unity, result, scene, exe, built; public string[] assets, warnings; public int clips; }

    /// <summary>
    /// Batch entry: imports the assets the Studio staged under Assets/ContainmentShift/Playground/Assets/&lt;id&gt;/ (with import.json),
    /// configures importers and materials, builds the playground scene and a Windows development player.
    /// -executeMethod ContainmentShift.PlaygroundEditor.PlaygroundBuilder.BuildPlayer
    /// </summary>
    public static class PlaygroundBuilder
    {
        const string Root = "Assets/ContainmentShift/Playground";
        static readonly Dictionary<string, Material> matCache = new Dictionary<string, Material>();
        static readonly List<string> warnings = new List<string>();

        static Material Mat(string key, Color c, float smooth = 0.15f, bool emissive = false)
        {
            if (matCache.TryGetValue(key, out var m)) return m;
            Directory.CreateDirectory(Root + "/Generated");
            m = new Material(Shader.Find("Standard")) { color = c };
            m.SetFloat("_Glossiness", smooth);
            if (emissive) { m.EnableKeyword("_EMISSION"); m.SetColor("_EmissionColor", c * 2f); }
            AssetDatabase.CreateAsset(m, Root + "/Generated/" + key + ".mat");
            matCache[key] = m; return m;
        }

        static GameObject Box(string n, Vector3 p, Vector3 s, Material m, Transform parent, bool phys = false, PrimitiveType t = PrimitiveType.Cube)
        {
            var g = GameObject.CreatePrimitive(t); g.name = n; g.transform.SetParent(parent, false); g.transform.localPosition = p; g.transform.localScale = s;
            g.GetComponent<Renderer>().sharedMaterial = m;
            if (phys) { var rb = g.AddComponent<Rigidbody>(); rb.mass = 8f; }
            g.isStatic = !phys; return g;
        }

        static Light Lamp(string n, LightType lt, Vector3 p, Color c, float intensity, float range, Transform parent)
        {
            var g = new GameObject(n); g.transform.SetParent(parent, false); g.transform.localPosition = p;
            var l = g.AddComponent<Light>(); l.type = lt; l.color = c; l.intensity = intensity; l.range = range; l.shadows = LightShadows.Soft; return l;
        }

        static Transform Spawn(string name, Vector3 p, float yaw, Transform parent)
        {
            var g = new GameObject(name + " spawn"); g.transform.SetParent(parent, false); g.transform.localPosition = p; g.transform.localRotation = Quaternion.Euler(0, yaw, 0); return g.transform;
        }

        static string Arg(string key, string fb)
        {
            var a = Environment.GetCommandLineArgs(); int i = Array.IndexOf(a, key); return i >= 0 && i + 1 < a.Length ? a[i + 1] : fb;
        }

        static string GitShort()
        {
            try
            {
                var psi = new System.Diagnostics.ProcessStartInfo("git", "rev-parse --short HEAD") { RedirectStandardOutput = true, UseShellExecute = false, CreateNoWindow = true };
                using (var p = System.Diagnostics.Process.Start(psi)) { string o = p.StandardOutput.ReadToEnd().Trim(); p.WaitForExit(5000); return string.IsNullOrEmpty(o) ? "unknown" : o; }
            }
            catch (Exception) { return "unknown"; }
        }

        public static void BuildPlayer()
        {
            AssetDatabase.Refresh();
            var assets = StageAssets();
            string scenePath = BuildScene(assets);
            string exe = Path.GetFullPath(Arg("-csOut", "Builds/Playground/AssetPlayground.exe"));
            Directory.CreateDirectory(Path.GetDirectoryName(exe));
            PlayerSettings.productName = "Containment Shift - Asset Playground";
            PlayerSettings.companyName = "Containment Shift"; PlayerSettings.enableFrameTimingStats = true;
            PlayerSettings.SetScriptingBackend(NamedBuildTarget.Standalone, ScriptingImplementation.Mono2x);
            PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
            PlayerSettings.defaultScreenWidth = 1600; PlayerSettings.defaultScreenHeight = 900;
            var rep = BuildPipeline.BuildPlayer(new BuildPlayerOptions { scenes = new[] { scenePath }, locationPathName = exe, target = BuildTarget.StandaloneWindows64, options = BuildOptions.Development });
            int clipCount = 0; foreach (var a in assets) clipCount += a.clips == null ? 0 : a.clips.Length;
            var names = new List<string>(); foreach (var a in assets) names.Add(a.id + " (" + a.status + ", lods " + (a.lods == null ? 0 : a.lods.Length) + ", clips " + (a.clips == null ? 0 : a.clips.Length) + ")");
            File.WriteAllText(Path.Combine(Path.GetDirectoryName(exe), "playground_report.json"), JsonUtility.ToJson(new BuildReport2 { unity = Application.unityVersion, result = rep.summary.result.ToString(), scene = scenePath, exe = exe, built = DateTime.Now.ToString("s"), assets = names.ToArray(), warnings = warnings.ToArray(), clips = clipCount }, true));
            Debug.Log("PLAYGROUND_BUILD unity=" + Application.unityVersion + " result=" + rep.summary.result + " errors=" + rep.summary.totalErrors + " assets=" + assets.Count + " exe=" + exe);
            if (rep.summary.result != BuildResult.Succeeded || !File.Exists(exe)) throw new Exception("Playground build failed: " + rep.summary.result);
        }

        static List<PlaygroundAsset> StageAssets()
        {
            var list = new List<PlaygroundAsset>();
            string dirRoot = Root + "/Assets";
            if (!Directory.Exists(dirRoot)) return list;
            foreach (var d in Directory.GetDirectories(dirRoot))
            {
                string dir = d.Replace('\\', '/'); string specFile = dir + "/import.json";
                if (!File.Exists(specFile)) { warnings.Add(dir + ": no import.json, skipped"); continue; }
                var spec = JsonUtility.FromJson<ImportSpec>(File.ReadAllText(specFile));
                var pa = new PlaygroundAsset { id = spec.id, displayName = spec.name, status = spec.status, warnings = spec.warnings, source = spec.source, heightM = spec.height_m };
                var lods = new List<GameObject>(); AnimationClip[] clips = new AnimationClip[0];
                foreach (var m in spec.models ?? new string[0])
                {
                    string p = dir + "/" + m;
                    if (!File.Exists(p)) { warnings.Add(spec.id + ": model missing " + m); continue; }
                    var mi = AssetImporter.GetAtPath(p) as ModelImporter;
                    if (mi != null)
                    {
                        mi.animationType = ModelImporterAnimationType.Generic; mi.importAnimation = true;
                        mi.materialImportMode = ModelImporterMaterialImportMode.None; mi.globalScale = 1f; mi.useFileScale = true;
                        mi.SaveAndReimport();
                    }
                    var go = AssetDatabase.LoadAssetAtPath<GameObject>(p);
                    if (go == null) { warnings.Add(spec.id + ": Unity could not import " + m); continue; }
                    if (lods.Count == 0)
                    {
                        var found = new List<AnimationClip>();
                        foreach (var o in AssetDatabase.LoadAllAssetsAtPath(p)) { var c = o as AnimationClip; if (c != null && !c.name.StartsWith("__preview__")) found.Add(c); }
                        clips = found.ToArray();
                    }
                    lods.Add(go);
                }
                pa.lods = lods.ToArray(); pa.clips = clips;
                // Each LOD has its OWN UV layout (v2 refine unwraps every LOD), so each LOD gets its own material and maps.
                var mats = new List<Material>();
                for (int li = 0; li < pa.lods.Length; li++)
                {
                    LodMaps lm = (spec.lod_maps != null && li < spec.lod_maps.Length) ? spec.lod_maps[li] : null;
                    if (lm == null && li == 0) lm = new LodMaps { basecolor = spec.basecolor, normal = spec.normal, ao = spec.ao };   // legacy import.json
                    mats.Add(MakeMaterial(spec.id, li, lm, dir));
                }
                pa.lodMaterials = mats.ToArray(); pa.material = mats.Count > 0 ? mats[0] : null;
                if (pa.lods.Length == 0) warnings.Add(spec.id + ": no importable model, asset listed without mesh");
                list.Add(pa);
            }
            return list;
        }

        static Texture2D Tex(string path, bool srgb, bool normal)
        {
            var ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti != null)
            {
                bool change = false;
                if (normal && ti.textureType != TextureImporterType.NormalMap) { ti.textureType = TextureImporterType.NormalMap; change = true; }
                if (!normal && ti.sRGBTexture != srgb) { ti.sRGBTexture = srgb; change = true; }
                if (change) ti.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        static Material MakeMaterial(string id, int lod, LodMaps lm, string dir)
        {
            var m = new Material(Shader.Find("Standard")); m.SetFloat("_Glossiness", 0.25f); m.SetFloat("_Metallic", 0f);
            if (lm == null || string.IsNullOrEmpty(lm.basecolor) || !File.Exists(dir + "/" + lm.basecolor)) warnings.Add(id + ": LOD" + lod + " has no own base colour texture (untextured, never borrowed from another LOD)");
            else m.mainTexture = Tex(dir + "/" + lm.basecolor, true, false);
            if (lm != null && !string.IsNullOrEmpty(lm.normal) && File.Exists(dir + "/" + lm.normal)) { m.SetTexture("_BumpMap", Tex(dir + "/" + lm.normal, false, true)); m.EnableKeyword("_NORMALMAP"); }
            if (lm != null && !string.IsNullOrEmpty(lm.ao) && File.Exists(dir + "/" + lm.ao)) m.SetTexture("_OcclusionMap", Tex(dir + "/" + lm.ao, false, false));
            if (lm != null && !string.IsNullOrEmpty(lm.metallic_smoothness) && File.Exists(dir + "/" + lm.metallic_smoothness))
            {   // packed from the baked ORM: R = metallic, A = smoothness (1 - roughness). Roughness itself is still a HEURISTIC from refine.py.
                m.SetTexture("_MetallicGlossMap", Tex(dir + "/" + lm.metallic_smoothness, false, false)); m.EnableKeyword("_METALLICGLOSSMAP"); m.SetFloat("_GlossMapScale", 1f);
            }
            Directory.CreateDirectory(Root + "/Generated");
            AssetDatabase.CreateAsset(m, Root + "/Generated/mat_" + id + "_LOD" + lod + ".mat");
            return m;
        }

        static string BuildScene(List<PlaygroundAsset> assets)
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var grey = Mat("floor", new Color(0.55f, 0.56f, 0.58f)); var dark = Mat("wall", new Color(0.22f, 0.23f, 0.25f)); var metal = Mat("metal", new Color(0.35f, 0.38f, 0.4f), 0.5f);
            var orange = Mat("ref", new Color(1f, 0.5f, 0.1f)); var warn = Mat("warn", new Color(0.9f, 0.8f, 0.1f));
            var sunG = new GameObject("Sun"); sunG.transform.rotation = Quaternion.Euler(50, -30, 0);
            var sun = sunG.AddComponent<Light>(); sun.type = LightType.Directional; sun.intensity = 1f; sun.shadows = LightShadows.Soft;
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
            var names = new[] { "Inspection studio", "Industrial corridor", "Dark containment chamber", "Animation stage", "Physics area", "Modular laboratory (CS-R0001)" };
            var spawns = new List<Transform>();
            // 1 studio
            var a0 = new GameObject("Area 1 " + names[0]).transform; a0.position = Vector3.zero;
            Box("floor", new Vector3(0, -0.25f, 0), new Vector3(40, 0.5f, 40), grey, a0); Box("backdrop", new Vector3(0, 4, 16), new Vector3(40, 8, 0.5f), Mat("backdrop", new Color(0.7f, 0.7f, 0.72f)), a0);
            Box("scale reference 1.8 m", new Vector3(4, 0.9f, 2), new Vector3(0.4f, 1.8f, 0.4f), orange, a0);
            for (int i = 0; i < 3; i++) Box("1 m block " + (i + 1), new Vector3(-4, 0.5f + i, 2), new Vector3(0.5f, 1f, 0.5f), i % 2 == 0 ? warn : grey, a0);
            spawns.Add(Spawn(names[0], new Vector3(0, 0, -8), 0, a0));
            // 2 corridor
            var a1 = new GameObject("Area 2 " + names[1]).transform; a1.position = new Vector3(100, 0, 0);
            Box("floor", new Vector3(0, -0.25f, 20), new Vector3(3.2f, 0.5f, 44), metal, a1); Box("ceiling", new Vector3(0, 3.25f, 20), new Vector3(3.2f, 0.5f, 44), dark, a1);
            Box("wall L", new Vector3(-1.85f, 1.5f, 20), new Vector3(0.5f, 3f, 44), dark, a1); Box("wall R", new Vector3(1.85f, 1.5f, 20), new Vector3(0.5f, 3f, 44), dark, a1); Box("end wall", new Vector3(0, 1.5f, 42.5f), new Vector3(3.2f, 3f, 0.5f), dark, a1);
            for (int i = 0; i < 4; i++) { Box("door frame L " + i, new Vector3(-1.5f, 1.2f, 6 + i * 10), new Vector3(0.3f, 2.4f, 0.3f), warn, a1); Box("door frame R " + i, new Vector3(1.5f, 1.2f, 6 + i * 10), new Vector3(0.3f, 2.4f, 0.3f), warn, a1); Lamp("corridor light " + i, LightType.Point, new Vector3(0, 2.8f, 4 + i * 10), new Color(1f, 0.85f, 0.6f), 1.1f, 9f, a1); }
            spawns.Add(Spawn(names[1], new Vector3(0, 0, 0), 0, a1));
            // 3 dark chamber
            var a2 = new GameObject("Area 3 " + names[2]).transform; a2.position = new Vector3(200, 0, 0);
            Box("floor", new Vector3(0, -0.25f, 7), new Vector3(16, 0.5f, 16), dark, a2); Box("ceiling", new Vector3(0, 5.25f, 7), new Vector3(16, 0.5f, 16), dark, a2);
            Box("wall N", new Vector3(0, 2.5f, 15.25f), new Vector3(16, 5, 0.5f), dark, a2); Box("wall S", new Vector3(0, 2.5f, -1.25f), new Vector3(16, 5, 0.5f), dark, a2);
            Box("wall E", new Vector3(8.25f, 2.5f, 7), new Vector3(0.5f, 5, 16), dark, a2); Box("wall W", new Vector3(-8.25f, 2.5f, 7), new Vector3(0.5f, 5, 16), dark, a2);
            Lamp("emergency light", LightType.Point, new Vector3(0, 4.6f, 12), new Color(1f, 0.1f, 0.05f), 1.6f, 14f, a2);
            spawns.Add(Spawn(names[2], new Vector3(0, 0, 0), 0, a2));
            // 4 animation stage
            var a3 = new GameObject("Area 4 " + names[3]).transform; a3.position = new Vector3(300, 0, 0);
            Box("floor", new Vector3(0, -0.25f, 0), new Vector3(40, 0.5f, 40), dark, a3); Box("podium", new Vector3(0, 0.05f, 4), new Vector3(8, 0.1f, 8), grey, a3, false, PrimitiveType.Cylinder);
            Lamp("stage spot", LightType.Spot, new Vector3(0, 7, 2), Color.white, 3f, 16f, a3).spotAngle = 70; a3.GetComponentInChildren<Light>().transform.localRotation = Quaternion.Euler(90, 0, 0);
            spawns.Add(Spawn(names[3], new Vector3(0, 0, -6), 0, a3));
            // 5 physics
            var a4 = new GameObject("Area 5 " + names[4]).transform; a4.position = new Vector3(400, 0, 0);
            Box("floor", new Vector3(0, -0.25f, 0), new Vector3(30, 0.5f, 30), grey, a4);
            for (int i = 0; i < 12; i++) Box("crate " + i, new Vector3(-3 + (i % 4) * 1.2f, 0.5f + (i / 4) * 1.05f, 6), Vector3.one, warn, a4, true);
            for (int i = 0; i < 6; i++) Box("barrel " + i, new Vector3(4 + (i % 3) * 1.1f, 0.6f, 5 + (i / 3) * 1.1f), new Vector3(0.8f, 0.6f, 0.8f), metal, a4, true, PrimitiveType.Cylinder);
            var ramp = Box("ramp", new Vector3(-6, 0.6f, 2), new Vector3(3, 0.2f, 6), metal, a4); ramp.transform.localRotation = Quaternion.Euler(-15, 0, 0);
            spawns.Add(Spawn(names[4], new Vector3(0, 0, -4), 0, a4));
            // 6 modular laboratory: assembled kit variants from the Studio (FBX in Playground/Rooms), mesh colliders generated here
            var a5 = new GameObject("Area 6 " + names[5]).transform; a5.position = new Vector3(500, 0, 0);
            var labs = new List<string>();
            if (Directory.Exists(Root + "/Rooms")) foreach (var fbx in Directory.GetFiles(Root + "/Rooms", "*.fbx")) labs.Add(fbx.Replace('\\', '/'));
            labs.Sort(); Vector3 labSpawn = new Vector3(0, 0.1f, 0); int li = 0;
            foreach (var lp in labs)
            {
                var mi = AssetImporter.GetAtPath(lp) as ModelImporter;
                if (mi != null) { mi.materialImportMode = ModelImporterMaterialImportMode.ImportStandard; mi.globalScale = 1f; mi.useFileScale = true; mi.SaveAndReimport(); }
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(lp); if (prefab == null) { warnings.Add("room not importable: " + lp); continue; }
                var inst = (GameObject)PrefabUtility.InstantiatePrefab(prefab); inst.name = Path.GetFileNameWithoutExtension(lp); inst.transform.SetParent(a5, false);
                inst.transform.localPosition = new Vector3(0, 0, li * 30f); // variants side by side
                int cols = 0; foreach (var mf in inst.GetComponentsInChildren<MeshFilter>()) { if (mf.sharedMesh && mf.GetComponent<Collider>() == null) { mf.gameObject.AddComponent<MeshCollider>(); cols++; } }
                var rs = inst.GetComponentsInChildren<Renderer>(); var bb = rs[0].bounds; foreach (var r in rs) bb.Encapsulate(r.bounds);
                if (li == 0) labSpawn = new Vector3(bb.center.x - a5.position.x, bb.min.y + 0.15f, bb.center.z - a5.position.z);
                for (int k = 0; k < 4; k++) Lamp(inst.name + " light " + k, LightType.Point, new Vector3(bb.center.x - a5.position.x + (k % 2 == 0 ? -3f : 3f), bb.max.y - 0.6f, bb.center.z - a5.position.z + (k < 2 ? -2.5f : 2.5f) + li * 30f), new Color(0.85f, 0.95f, 1f), 1.0f, 8f, a5);
                warnings.Add("info: " + inst.name + " imported, " + cols + " mesh colliders, bounds " + bb.size.ToString("0.0"));
                li++;
            }
            if (labs.Count == 0) warnings.Add("no lab FBX in Playground/Rooms: area 6 is empty");
            spawns.Add(Spawn(names[5], labSpawn, 0, a5));
            // player
            var pl = new GameObject("Player"); var cc = pl.AddComponent<CharacterController>(); cc.height = 1.8f; cc.radius = 0.3f; cc.center = new Vector3(0, 0.9f, 0);
            var camG = new GameObject("Camera"); camG.tag = "MainCamera"; camG.transform.SetParent(pl.transform, false); camG.transform.localPosition = new Vector3(0, 1.6f, 0);
            var cam = camG.AddComponent<Camera>(); cam.nearClipPlane = 0.05f; cam.farClipPlane = 300f; camG.AddComponent<AudioListener>();
            var fl = new GameObject("Flashlight"); fl.transform.SetParent(camG.transform, false); var f = fl.AddComponent<Light>(); f.type = LightType.Spot; f.range = 28f; f.spotAngle = 55; f.intensity = 2.5f; f.enabled = false; f.shadows = LightShadows.Soft;
            pl.AddComponent<PlaygroundController>();
            var catG = new GameObject("Catalog"); var cat = catG.AddComponent<PlaygroundCatalog>();
            cat.assets = assets.ToArray(); cat.areaNames = names; cat.areaSpawns = spawns.ToArray();
            cat.buildInfo = "built " + DateTime.Now.ToString("yyyy-MM-dd HH:mm") + "  base " + GitShort() + "  Unity " + Application.unityVersion + "\nAssets staged: " + assets.Count;
            string path = Root + "/AssetPlayground.unity";
            EditorSceneManager.SaveScene(scene, path); AssetDatabase.SaveAssets();
            return path;
        }
    }
}
