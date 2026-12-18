using System.Collections.Generic;
using UnityEngine;

namespace ContainmentShift.ProcGen.Unity
{
    /// <summary>
    /// Offline procedural generation demonstration (not networked). Generates a facility from a 64-bit master seed
    /// through the seed hierarchy and builds placeholder geometry: floors, walls with door and window openings,
    /// stairs, columns, partitions, equipment, objectives, loot, hazards and enemy spawn markers.
    /// Use the on-screen panel to step seeds, change archetype and show one floor at a time.
    /// </summary>
    public sealed class ProcGenDemo : MonoBehaviour
    {
        [SerializeField] private string masterSeed = "1";
        [SerializeField] private string facilityArchetype = "pump_annex";
        [SerializeField] private int regionX, regionZ;
        [SerializeField] private int facilityIndex;
        [SerializeField] private bool buildOnStart = true;
        [SerializeField] private bool showPanel = true;
        [SerializeField, Min(0f)] private float extraFloorSpacing = 2f;
        [Tooltip("Lay floors out side by side instead of stacked, so a top-down view shows every floor.")]
        [SerializeField] private bool floorsSideBySide = true;
        [SerializeField] private bool frameCamera = true;

        private ContentCatalog catalog;
        private FacilityLayout layout;
        private GenerationResult lastResult;
        private string lastHash = "", status = "";
        private readonly List<GameObject> floorRoots = new List<GameObject>();
        private int visibleFloor = -1;   // -1 = all
        private readonly Dictionary<Color, Material> materials = new Dictionary<Color, Material>();

        public FacilityLayout Layout => layout;

        private void Start()
        {
            // Command line (players and batch runs): -pgMaster 1 -pgArchetype pump_annex -pgFacility 0
            //   -pgShots 6 -pgShotDir out   captures one screenshot per facility index, then quits.
            string[] args = System.Environment.GetCommandLineArgs();
            masterSeed = Arg(args, "-pgMaster", masterSeed);
            facilityArchetype = Arg(args, "-pgArchetype", facilityArchetype);
            if (int.TryParse(Arg(args, "-pgFacility", ""), out int fi)) facilityIndex = fi;
            if (int.TryParse(Arg(args, "-pgShots", ""), out int shots) && shots > 0)
            {
                StartCoroutine(Shots(shots, Arg(args, "-pgShotDir", "procgen-shots")));
                return;
            }
            if (buildOnStart) Build();
        }

        private static string Arg(string[] args, string key, string fallback)
        {
            int i = System.Array.IndexOf(args, key);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : fallback;
        }

        private System.Collections.IEnumerator Shots(int count, string dir)
        {
            int exitCode = 0;
            try { System.IO.Directory.CreateDirectory(dir); }
            catch (System.Exception e) { Debug.LogError("[ProcGen] shot dir: " + e); exitCode = 2; }
            showPanel = true;
            int first = facilityIndex;
            for (int k = 0; k < count && exitCode == 0; k++)
            {
                facilityIndex = first + k;
                if (!TryBuild()) { exitCode = 3; break; }
                for (int f = 0; f < 3; f++) yield return null;
                string file = System.IO.Path.Combine(dir, $"{facilityArchetype}_{facilityIndex:D3}.png");
                yield return new WaitForEndOfFrame();
                if (!TrySave(file)) { exitCode = 4; break; }
                Debug.Log("[ProcGen] screenshot " + file);
            }
            Debug.Log("[ProcGen] demo finished exit=" + exitCode);
            Application.Quit(exitCode);   // always quit, even after an error, so CI never hangs
        }

        private bool TryBuild()
        {
            try { Build(); return true; }
            catch (System.Exception e) { Debug.LogError("[ProcGen] build failed: " + e); return false; }
        }

        private bool TrySave(string file)
        {
            try { SaveCameraImage(file, 1600, 900); return System.IO.File.Exists(file); }   // ScreenCapture module is not in this project; render the camera instead (no panel text)
            catch (System.Exception e) { Debug.LogError("[ProcGen] screenshot failed: " + e); return false; }
        }

        private static void SaveCameraImage(string file, int width, int height)
        {
            Camera cam = Camera.main;
            if (cam == null) { Debug.LogWarning("[ProcGen] no main camera for screenshot"); return; }
            var rt = new RenderTexture(width, height, 24);
            RenderTexture previousTarget = cam.targetTexture, previousActive = RenderTexture.active;
            cam.targetTexture = rt;
            cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(width, height, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, width, height), 0, 0);
            tex.Apply();
            System.IO.File.WriteAllBytes(file, tex.EncodeToPNG());
            cam.targetTexture = previousTarget;
            RenderTexture.active = previousActive;
            Destroy(tex);
            rt.Release();
            Destroy(rt);
        }

        private void FrameAll()
        {
            Camera cam = Camera.main;
            if (!frameCamera || cam == null || layout == null) return;
            float minX = float.MaxValue, minZ = float.MaxValue, maxX = float.MinValue, maxZ = float.MinValue;
            foreach (Room r in layout.Rooms)
            {
                Vector3 o = FloorOffset(r.Floor);
                minX = Mathf.Min(minX, o.x + r.Rect.X); maxX = Mathf.Max(maxX, o.x + r.Rect.MaxX);
                minZ = Mathf.Min(minZ, o.z + r.Rect.Z); maxZ = Mathf.Max(maxZ, o.z + r.Rect.MaxZ);
            }
            float span = Mathf.Max(maxX - minX, (maxZ - minZ) * cam.aspect);
            var center = new Vector3((minX + maxX) / 2f, 0f, (minZ + maxZ) / 2f);
            cam.transform.position = transform.TransformPoint(center + new Vector3(0f, span * 0.95f + 8f, -span * 0.25f));
            cam.transform.rotation = Quaternion.Euler(75f, 0f, 0f);
        }

        private Vector3 FloorOffset(int floor)
        {
            if (!floorsSideBySide || layout == null) return new Vector3(0f, floor * layout.FloorDirection * (layout.FloorHeightM + extraFloorSpacing), 0f);
            int minX = int.MaxValue, maxX = int.MinValue;
            foreach (Room r in layout.Rooms) { minX = Mathf.Min(minX, r.Rect.X); maxX = Mathf.Max(maxX, r.Rect.MaxX); }
            return new Vector3(floor * (maxX - minX + 10), 0f, 0f);
        }

        public ulong FacilitySeed() =>
            SeedTree.Facility(SeedTree.Region(Seeds.ParseMasterSeed(masterSeed), regionX, regionZ), (ulong)facilityIndex);

        [ContextMenu("Build")]
        public void Build()
        {
            catalog = catalog ?? DefaultCatalog.Create();
            ulong seed = FacilitySeed();
            float t0 = Time.realtimeSinceStartup;
            lastResult = FacilityGenerator.Generate(catalog, facilityArchetype, seed);
            float ms = (Time.realtimeSinceStartup - t0) * 1000f;
            Clear();
            if (!lastResult.Success)
            {
                layout = null;
                status = "FAILED " + Seeds.Hex(seed) + ": " + string.Join(" | ", lastResult.RejectedReasons);
                Debug.LogWarning("[ProcGen] " + status);
                return;
            }
            layout = lastResult.Layout;
            lastHash = Seeds.Hex(Manifest.Hash(layout));
            BuildGeometry();
            status = $"{layout.Archetype} seed {Seeds.Hex(seed)}  rooms {layout.Rooms.Count}  floors {layout.FloorCount}  attempts {lastResult.AttemptsUsed}  {ms:F1} ms  hash {lastHash}";
            Debug.Log("[ProcGen] " + status);
        }

        /// <summary>
        /// Builds geometry from an already validated layout (for example a manifest received from a host) without
        /// running the generator. Returns a digest of the built geometry so peers can compare what they constructed.
        /// </summary>
        public ulong BuildFromLayout(FacilityLayout validated, string source)
        {
            Clear();
            layout = validated;
            lastHash = Seeds.Hex(Manifest.Hash(layout));
            BuildGeometry();
            status = $"{layout.Archetype} seed {Seeds.Hex(layout.FacilitySeed)}  rooms {layout.Rooms.Count}  floors {layout.FloorCount}  from {source}  hash {lastHash}";
            return GeometryDigest();
        }

        public bool BuildOnStart { get => buildOnStart; set => buildOnStart = value; }

        /// <summary>FNV-1a over every built object's name, local position and scale (centimetres), in hierarchy order.</summary>
        public ulong GeometryDigest()
        {
            var sb = new System.Text.StringBuilder();
            foreach (Transform t in GetComponentsInChildren<Transform>(true))
            {
                if (t == transform) continue;
                Vector3 p = t.localPosition, k = t.localScale;
                sb.Append(t.name).Append('|')
                  .Append(Mathf.RoundToInt(p.x * 100f)).Append(',').Append(Mathf.RoundToInt(p.y * 100f)).Append(',').Append(Mathf.RoundToInt(p.z * 100f)).Append('|')
                  .Append(Mathf.RoundToInt(k.x * 100f)).Append(',').Append(Mathf.RoundToInt(k.y * 100f)).Append(',').Append(Mathf.RoundToInt(k.z * 100f)).Append('\n');
            }
            return Seeds.Fnv1a64(sb.ToString());
        }

        public int BuiltObjectCount => GetComponentsInChildren<Transform>(true).Length - 1;

        private void Clear()
        {
            floorRoots.Clear();
            for (int i = transform.childCount - 1; i >= 0; i--)
            {
                GameObject child = transform.GetChild(i).gameObject;
                if (Application.isPlaying) { child.transform.SetParent(null, false); Destroy(child); } else DestroyImmediate(child); // detach first so a digest taken this frame ignores it
            }
        }

        // ------------------------------------------------------------ geometry

        private static readonly Color FloorColor = new Color(0.55f, 0.55f, 0.52f), WallColor = new Color(0.78f, 0.78f, 0.74f),
            EntryColor = new Color(0.3f, 0.75f, 0.35f), ExitColor = new Color(0.25f, 0.45f, 0.9f), StairColor = new Color(0.6f, 0.45f, 0.3f),
            EquipColor = new Color(0.35f, 0.38f, 0.42f), ObjectiveColor = new Color(1f, 0.85f, 0.1f), LootColor = new Color(0.1f, 0.9f, 0.9f),
            HazardColor = new Color(0.9f, 0.2f, 0.15f), EnemyColor = new Color(0.6f, 0.05f, 0.05f), ColumnColor = new Color(0.45f, 0.45f, 0.45f),
            WindowColor = new Color(0.6f, 0.8f, 0.95f), LandmarkColor = new Color(0.62f, 0.55f, 0.42f);

        // Heights inside a floor root; the floor root itself carries the floor's offset (stacked or side by side).
        private float Elevation(int floor) => 0f;

        private void BuildGeometry()
        {
            for (int f = 0; f < layout.FloorCount; f++)
            {
                var go = new GameObject("Floor " + f);
                go.transform.SetParent(transform, false);
                go.transform.localPosition = FloorOffset(f);
                floorRoots.Add(go);
            }
            foreach (Room r in layout.Rooms) BuildRoom(r);
            foreach (PlacedItem it in layout.Items) BuildItem(it);
            ApplyFloorVisibility();
            FrameAll();
        }

        private void BuildRoom(Room r)
        {
            Transform parent = floorRoots[r.Floor].transform;
            var root = new GameObject($"Room {r.Id} {r.Archetype}").transform;
            root.SetParent(parent, false);
            float y = Elevation(r.Floor), h = r.CeilingDm / 10f;
            GridRect g = r.Rect;
            Color floorColor = r.Role == RoomRole.Entry ? EntryColor : r.Role == RoomRole.Extraction ? ExitColor : r.Role == RoomRole.Stair ? StairColor
                : r.Role == RoomRole.Landmark ? LandmarkColor : FloorColor;
            Box(root, "floor", new Vector3(g.X + g.W / 2f, y - 0.1f, g.Z + g.D / 2f), new Vector3(g.W, 0.2f, g.D), floorColor);

            // Walls: each edge minus its openings. Thin walls are inset so shared walls do not z-fight.
            const float t = 0.15f;
            Edge(root, r, true, g.X, g.Z, g.MaxZ, y, h, new Vector3(g.X + t / 2, 0, 0), t);
            Edge(root, r, true, g.MaxX, g.Z, g.MaxZ, y, h, new Vector3(g.MaxX - t / 2, 0, 0), t);
            Edge(root, r, false, g.Z, g.X, g.MaxX, y, h, new Vector3(0, 0, g.Z + t / 2), t);
            Edge(root, r, false, g.MaxZ, g.X, g.MaxX, y, h, new Vector3(0, 0, g.MaxZ - t / 2), t);

            if (r.Role == RoomRole.Stair && r.StairPartner >= 0 && layout.Rooms[r.StairPartner].Floor > r.Floor)
            {
                // One ramp per shaft, from this floor to the partner's floor (downward for underground facilities).
                float rise = floorsSideBySide ? 0f : FloorOffset(layout.Rooms[r.StairPartner].Floor).y - FloorOffset(r.Floor).y;
                bool longX = g.W > g.D;
                float run = (longX ? g.W : g.D) - 1f;
                GameObject ramp = Box(root, "stairs", new Vector3(g.X + g.W / 2f, y + rise / 2f, g.Z + g.D / 2f),
                    new Vector3((longX ? g.D : g.W) - 1f, 0.2f, Mathf.Sqrt(run * run + rise * rise)), StairColor);
                Quaternion pitch = Quaternion.Euler(-Mathf.Atan2(rise, run) * Mathf.Rad2Deg, 0f, 0f);
                ramp.transform.rotation = longX ? Quaternion.Euler(0f, 90f, 0f) * pitch : pitch;
            }

            for (int z = 0; z < g.D; z++)
                for (int x = 0; x < g.W; x++)
                {
                    byte c = r.CellAt(x, z);
                    if (c == Cell.Column) Box(root, "column", new Vector3(g.X + x + 0.5f, y + h / 2f, g.Z + z + 0.5f), new Vector3(0.6f, h, 0.6f), ColumnColor);
                    else if (c == Cell.Partition) Box(root, "partition", new Vector3(g.X + x + 0.5f, y + 1.25f, g.Z + z + 0.5f), new Vector3(1f, 2.5f, 1f), WallColor);
                }
            if (r.PlatformSide >= 0)
            {
                Vector3 c = new Vector3(g.X + g.W / 2f, y + 2.6f, g.Z + g.D / 2f), s = new Vector3(g.W, 0.15f, g.D);
                if (r.PlatformSide < 2) { s.x = 2f; c.x = r.PlatformSide == 0 ? g.MaxX - 1f : g.X + 1f; }
                else { s.z = 2f; c.z = r.PlatformSide == 2 ? g.MaxZ - 1f : g.Z + 1f; }
                Box(root, "platform", c, s, ColumnColor);
            }
        }

        private void Edge(Transform root, Room r, bool alongZ, int line, int from, int to, float y, float h, Vector3 fixedAxis, float t)
        {
            var openings = new List<Connection>();
            foreach (Connection c in layout.Connections)
                if (c.Kind != ConnectionKind.Stair && (c.A == r.Id || c.B == r.Id) && c.AlongZ == alongZ && c.Line == line) openings.Add(c);
            openings.Sort((a, b) => a.Start.CompareTo(b.Start));
            int cursor = from;
            foreach (Connection o in openings)
            {
                Segment(root, alongZ, cursor, o.Start, y, 0, h, fixedAxis, t, WallColor);
                if (o.Kind == ConnectionKind.Window)
                {
                    Segment(root, alongZ, o.Start, o.Start + o.Width, y, 0, 1f, fixedAxis, t, WallColor);
                    Segment(root, alongZ, o.Start, o.Start + o.Width, y, 1f, 2.2f, fixedAxis, t * 0.3f, WindowColor);
                    Segment(root, alongZ, o.Start, o.Start + o.Width, y, 2.2f, h, fixedAxis, t, WallColor);
                }
                else Segment(root, alongZ, o.Start, o.Start + o.Width, y, 2.2f, h, fixedAxis, t, WallColor);   // lintel above the door
                cursor = o.Start + o.Width;
            }
            Segment(root, alongZ, cursor, to, y, 0, h, fixedAxis, t, WallColor);
        }

        private void Segment(Transform root, bool alongZ, float a, float b, float y, float bottom, float top, Vector3 fixedAxis, float t, Color color)
        {
            if (b - a < 0.01f || top - bottom < 0.01f) return;
            Vector3 center = alongZ ? new Vector3(fixedAxis.x, y + (bottom + top) / 2f, (a + b) / 2f) : new Vector3((a + b) / 2f, y + (bottom + top) / 2f, fixedAxis.z);
            Vector3 size = alongZ ? new Vector3(t, top - bottom, b - a) : new Vector3(b - a, top - bottom, t);
            Box(root, "wall", center, size, color);
        }

        private void BuildItem(PlacedItem it)
        {
            Room r = layout.Rooms[it.Room];
            Transform root = floorRoots[r.Floor].transform.Find($"Room {r.Id} {r.Archetype}");
            float y = Elevation(r.Floor);
            float cx = r.Rect.X + it.X + it.W / 2f, cz = r.Rect.Z + it.Z + it.D / 2f;
            switch (it.Kind)
            {
                case ItemKind.Equipment:
                    Box(root, it.DefId, new Vector3(cx, y + 0.6f, cz), new Vector3(it.W * 0.9f, 1.2f, it.D * 0.9f), EquipColor);
                    break;
                case ItemKind.Objective:
                    Box(root, it.DefId, new Vector3(cx, y + (it.Parent >= 0 ? 1.6f : 0.75f), cz), new Vector3(0.6f, it.Parent >= 0 ? 0.6f : 1.5f, 0.6f), ObjectiveColor);
                    break;
                case ItemKind.Loot:
                    Box(root, it.DefId, new Vector3(cx, y + 0.2f, cz), new Vector3(0.35f, 0.35f, 0.35f), LootColor);
                    break;
                case ItemKind.Hazard:
                    var haz = Box(root, "hazard " + it.DefId, new Vector3(cx, y + 0.02f, cz), new Vector3(it.W - 0.4f, 0.02f, it.D - 0.4f), HazardColor);
                    Kill(haz.GetComponent<Collider>());
                    break;
                case ItemKind.EnemySpawn:
                    var e = GameObject.CreatePrimitive(PrimitiveType.Capsule);
                    e.name = "enemy " + it.DefId;
                    e.transform.SetParent(root, false);
                    e.transform.localPosition = new Vector3(cx, y + 1f, cz);
                    e.GetComponent<Renderer>().sharedMaterial = Mat(EnemyColor);
                    Kill(e.GetComponent<Collider>());
                    break;
            }
        }

        private static void Kill(Object o)
        {
            if (Application.isPlaying) Destroy(o); else DestroyImmediate(o);
        }

        private GameObject Box(Transform parent, string name, Vector3 center, Vector3 size, Color color)
        {
            GameObject go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = center;   // parent chain (floor root, room root) carries the offsets
            go.transform.localScale = size;
            go.GetComponent<Renderer>().sharedMaterial = Mat(color);
            return go;
        }

        private Shader flatShader;

        private Material Mat(Color c)
        {
            if (materials.TryGetValue(c, out Material m) && m != null) return m;
            // Shader.Find("Standard") is unreliable in players (stripped; rendered magenta in the Linux CI player), so the demo
            // ships its own shader in a Resources folder, which is always included in builds.
            if (flatShader == null) flatShader = Resources.Load<Shader>("ProcGenFlat");
            if (flatShader == null) flatShader = Shader.Find("Unlit/Color");
            m = new Material(flatShader) { name = "ProcGen " + ColorUtility.ToHtmlStringRGB(c) };
            if (m.HasProperty("_Color")) m.SetColor("_Color", c);
            materials[c] = m;
            return m;
        }

        private void ApplyFloorVisibility()
        {
            for (int f = 0; f < floorRoots.Count; f++) floorRoots[f].SetActive(visibleFloor < 0 || visibleFloor == f);
        }

        // ------------------------------------------------------------ panel

        private void OnGUI()
        {
            if (!showPanel) return;
            GUILayout.BeginArea(new Rect(10, 10, 560, 230), GUI.skin.box);
            GUILayout.Label("Containment Shift procedural generation demo (offline, " + FacilityGenerator.Version + ")");
            GUILayout.BeginHorizontal();
            GUILayout.Label("Master seed", GUILayout.Width(80));
            masterSeed = GUILayout.TextField(masterSeed, GUILayout.Width(200));
            GUILayout.Label("Facility #", GUILayout.Width(65));
            if (GUILayout.Button("<", GUILayout.Width(25))) { facilityIndex--; Build(); }
            GUILayout.Label(facilityIndex.ToString(), GUILayout.Width(40));
            if (GUILayout.Button(">", GUILayout.Width(25))) { facilityIndex++; Build(); }
            GUILayout.EndHorizontal();
            GUILayout.BeginHorizontal();
            catalog = catalog ?? DefaultCatalog.Create();
            foreach (FacilityArchetype a in catalog.Facilities)
                if (GUILayout.Toggle(a.Id == facilityArchetype, a.Id, GUI.skin.button) && a.Id != facilityArchetype) { facilityArchetype = a.Id; Build(); }
            if (GUILayout.Button("Regenerate")) Build();
            GUILayout.EndHorizontal();
            if (layout != null)
            {
                GUILayout.BeginHorizontal();
                GUILayout.Label("Show floor", GUILayout.Width(70));
                if (GUILayout.Toggle(visibleFloor < 0, "all", GUI.skin.button) && visibleFloor >= 0) { visibleFloor = -1; ApplyFloorVisibility(); }
                for (int f = 0; f < layout.FloorCount; f++)
                    if (GUILayout.Toggle(visibleFloor == f, f.ToString(), GUI.skin.button) && visibleFloor != f) { visibleFloor = f; ApplyFloorVisibility(); }
                GUILayout.EndHorizontal();
            }
            GUILayout.Label(status);
            GUILayout.Label("green entry · blue extraction · yellow objective · cyan loot · red floor hazard · dark red enemy spawn · pale blue window");
            GUILayout.EndArea();
        }
    }
}
