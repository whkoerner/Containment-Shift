using System;
using System.Collections.Generic;
using ContainmentShift.ProcGen.Unity;
using Unity.Netcode;
using UnityEngine;

namespace ContainmentShift.ProcGen.Net
{
    /// <summary>Replicated <see cref="FacilityTicket"/>. Host-written.</summary>
    public struct TicketNet : INetworkSerializable, IEquatable<TicketNet>
    {
        public string GeneratorVersion, CatalogVersion, Archetype;
        public ulong CatalogHash, FacilitySeed, ManifestHash;
        public int ManifestBytes;

        public void NetworkSerialize<T>(BufferSerializer<T> s) where T : IReaderWriter
        {
            if (s.IsWriter) { GeneratorVersion ??= ""; CatalogVersion ??= ""; Archetype ??= ""; }
            s.SerializeValue(ref GeneratorVersion);
            s.SerializeValue(ref CatalogVersion);
            s.SerializeValue(ref Archetype);
            s.SerializeValue(ref CatalogHash);
            s.SerializeValue(ref FacilitySeed);
            s.SerializeValue(ref ManifestHash);
            s.SerializeValue(ref ManifestBytes);
        }

        public FacilityTicket ToTicket() => new FacilityTicket
        {
            GeneratorVersion = GeneratorVersion, CatalogVersion = CatalogVersion, CatalogHash = CatalogHash, Archetype = Archetype,
            FacilitySeed = FacilitySeed, ManifestHash = ManifestHash, ManifestBytes = ManifestBytes,
        };

        public static TicketNet From(in FacilityTicket t) => new TicketNet
        {
            GeneratorVersion = t.GeneratorVersion, CatalogVersion = t.CatalogVersion, CatalogHash = t.CatalogHash, Archetype = t.Archetype,
            FacilitySeed = t.FacilitySeed, ManifestHash = t.ManifestHash, ManifestBytes = t.ManifestBytes,
        };

        public bool Equals(TicketNet o) => GeneratorVersion == o.GeneratorVersion && CatalogVersion == o.CatalogVersion && Archetype == o.Archetype &&
                                           CatalogHash == o.CatalogHash && FacilitySeed == o.FacilitySeed && ManifestHash == o.ManifestHash && ManifestBytes == o.ManifestBytes;
        public override bool Equals(object obj) => obj is TicketNet o && Equals(o);
        public override int GetHashCode() => ManifestHash.GetHashCode();
    }

    public enum ClientSyncState { Waiting, Regenerating, Fetching, Ready, Failed }

    /// <summary>
    /// Host-authoritative procedural facility join (D-011). The host generates and validates the facility, publishes
    /// a <see cref="FacilityTicket"/> (versions, catalog hash, seed, manifest hash and size) and builds the static
    /// geometry. Each client checks compatibility, regenerates from the seed when its generator version matches,
    /// and compares the manifest hash; on any difference it requests the host's manifest, which arrives in bounded
    /// chunks and must pass size, hash, header and validator checks before anything is built. Clients report their
    /// verdict and a digest of the geometry they built, so the host can confirm every peer stands in the same facility.
    /// Dynamic objects (doors, props, hazards, equipment) are NOT derived from the seed: they stay host-owned
    /// NetworkObjects synchronised by their own components.
    /// Development builds accept test switches (-pgsDiverge, -pgsGenerator v, -pgsCatalog v, -pgsCorrupt, -pgsOversize).
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class ProcGenSessionSync : NetworkBehaviour
    {
        [SerializeField] private ProcGenDemo facility;
        [SerializeField] private string masterSeed = "1";
        [SerializeField] private string archetype = "pump_annex";
        [SerializeField] private int facilityIndex;
        [SerializeField, Min(1)] private int maxManifestRequestsPerClient = 3;

        private readonly NetworkVariable<TicketNet> ticket = new NetworkVariable<TicketNet>(
            default, NetworkVariableReadPermission.Everyone, NetworkVariableWritePermission.Server);

        private ContentCatalog catalog;
        private string localGeneratorVersion = FacilityGenerator.Version;
        private string hostManifest;
        private readonly Dictionary<ulong, int> requestsBy = new Dictionary<ulong, int>();
        private ManifestAssembler assembler;
        private int fetchAttempts;
        private bool testDiverge, testCorrupt, testOversize;

        public ClientSyncState State { get; private set; } = ClientSyncState.Waiting;
        public SyncVerdict LastVerdict { get; private set; }
        public string Via { get; private set; } = "";
        public ulong GeometryDigest { get; private set; }
        public ulong HostGeometryDigest { get; private set; }
        public readonly Dictionary<ulong, string> ClientReports = new Dictionary<ulong, string>(); // host only

        private static string Arg(string key, string fallback = null)
        {
            string[] a = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(a, key);
            return i >= 0 && i + 1 < a.Length ? a[i + 1] : fallback;
        }

        private static bool Flag(string key) => Array.IndexOf(Environment.GetCommandLineArgs(), key) >= 0;

        private void Awake()
        {
            catalog = DefaultCatalog.Create();
            masterSeed = Arg("-pgMaster", masterSeed);
            archetype = Arg("-pgArchetype", archetype);
            if (int.TryParse(Arg("-pgFacility", ""), out int fi)) facilityIndex = fi;
            if (Debug.isDebugBuild || Application.isEditor)
            {
                testDiverge = Flag("-pgsDiverge");
                testCorrupt = Flag("-pgsCorrupt");
                testOversize = Flag("-pgsOversize");
                localGeneratorVersion = Arg("-pgsGenerator", localGeneratorVersion);
                string cat = Arg("-pgsCatalog");
                if (cat != null) catalog.Version = cat;
            }
            if (facility != null) facility.BuildOnStart = false;
        }

        public override void OnNetworkSpawn()
        {
            ticket.OnValueChanged += (_, __) => OnTicket();
            if (IsServer) HostGenerate();
            else OnTicket();
        }

        // ------------------------------------------------------------------ host

        private void HostGenerate()
        {
            ulong seed = SeedTree.Facility(SeedTree.Region(Seeds.ParseMasterSeed(masterSeed), 0, 0), (ulong)facilityIndex);
            GenerationResult r = FacilityGenerator.Generate(catalog, archetype, seed);
            List<string> errors = r.Success ? LayoutValidator.Validate(r.Layout, catalog) : r.RejectedReasons;
            if (!r.Success || errors.Count > 0)
            {
                Debug.LogError($"[PGSync] host generation failed archetype={archetype} seed={Seeds.Hex(seed)}: {string.Join(" | ", errors)}");
                return;
            }
            hostManifest = Manifest.Serialize(r.Layout);
            FacilityTicket t = FacilityTicket.From(r.Layout, hostManifest);
            if (facility != null) GeometryDigest = facility.BuildFromLayout(r.Layout, "host");
            HostGeometryDigest = GeometryDigest;
            ticket.Value = TicketNet.From(t);
            State = ClientSyncState.Ready;
            Via = "host";
            Debug.Log($"[PGSync] host ticket {t} geometry={Seeds.Hex(GeometryDigest)} objects={(facility != null ? facility.BuiltObjectCount : 0)}");
        }

        [Rpc(SendTo.Server, InvokePermission = RpcInvokePermission.Everyone)]
        private void RequestManifestRpc(RpcParams p = default)
        {
            ulong from = p.Receive.SenderClientId;
            requestsBy.TryGetValue(from, out int n);
            requestsBy[from] = ++n;
            if (hostManifest == null || n > maxManifestRequestsPerClient)
            {
                Debug.Log($"[PGSync] host refuse manifest client={from} requests={n}");
                return;
            }
            string payload = hostManifest;
            var chunks = ManifestSync.Chunk(payload);
            int declared = testOversize ? ManifestSync.MaxManifestBytes + 1 : ticket.Value.ManifestBytes;
            Debug.Log($"[PGSync] host send manifest client={from} bytes={declared} chunks={chunks.Count} corrupt={testCorrupt} oversize={testOversize}");
            var target = RpcTarget.Single(from, RpcTargetUse.Temp);
            BeginManifestRpc(declared, chunks.Count, target);
            for (int i = 0; i < chunks.Count; i++)
            {
                byte[] c = chunks[i];
                if (testCorrupt && i == chunks.Count / 2) { c = (byte[])c.Clone(); c[c.Length / 2] ^= 0x20; } // flip one bit in transit
                ManifestChunkRpc(i, c, RpcTarget.Single(from, RpcTargetUse.Temp));
            }
        }

        [Rpc(SendTo.Server, InvokePermission = RpcInvokePermission.Everyone)]
        private void ReportRpc(int verdict, ulong digest, string via, RpcParams p = default)
        {
            ulong from = p.Receive.SenderClientId;
            bool same = digest == HostGeometryDigest;
            string report = $"verdict={(SyncVerdict)verdict} via={via} geometry={Seeds.Hex(digest)} matchesHost={same}";
            ClientReports[from] = report;
            Debug.Log($"[PGSync] host report client={from} {report}");
        }

        // ------------------------------------------------------------------ client

        private void OnTicket()
        {
            if (IsServer || State == ClientSyncState.Ready || State == ClientSyncState.Failed) return;
            FacilityTicket t = ticket.Value.ToTicket();
            if (!t.IsSet) return;
            State = ClientSyncState.Regenerating;
            SyncVerdict v = ManifestSync.TryRegenerate(t, catalog, localGeneratorVersion, out FacilityLayout layout, out _);
            if (v == SyncVerdict.Match && testDiverge) v = SyncVerdict.NeedManifest; // pretend this client's generator disagreed
            Debug.Log($"[PGSync] client={NetworkManager.LocalClientId} ticket {t} regenerate={v} localGenerator={localGeneratorVersion} localCatalog={catalog.Version}");
            switch (v)
            {
                case SyncVerdict.Match:
                    Finish(SyncVerdict.Match, layout, "regenerated");
                    break;
                case SyncVerdict.NeedManifest:
                    State = ClientSyncState.Fetching;
                    fetchAttempts++;
                    RequestManifestRpc();
                    break;
                default:
                    Fail(v, "not compatible with this session");
                    break;
            }
        }

        [Rpc(SendTo.SpecifiedInParams)]
        private void BeginManifestRpc(int bytes, int chunks, RpcParams p)
        {
            try { assembler = new ManifestAssembler(bytes, chunks); }
            catch (ArgumentOutOfRangeException e)
            {
                assembler = null;
                Fail(SyncVerdict.TooLarge, $"declared bytes={bytes} chunks={chunks} ({e.ParamName})");
            }
        }

        [Rpc(SendTo.SpecifiedInParams)]
        private void ManifestChunkRpc(int index, byte[] data, RpcParams p)
        {
            if (assembler == null || State != ClientSyncState.Fetching) return;
            if (!assembler.Add(index, data)) { Fail(SyncVerdict.Malformed, assembler.Error); return; }
            if (!assembler.Complete) return;
            string text = assembler.Result();
            assembler = null;
            if (text == null) { Fail(SyncVerdict.Malformed, "reassembly"); return; }
            SyncVerdict v = ManifestSync.ValidateReceived(ticket.Value.ToTicket(), text, catalog, out FacilityLayout layout, out string detail);
            Debug.Log($"[PGSync] client={NetworkManager.LocalClientId} received manifest verdict={v} {detail} attempt={fetchAttempts}");
            if (v == SyncVerdict.Accepted) { Finish(v, layout, "manifest"); return; }
            if (v == SyncVerdict.BadHash && fetchAttempts < 2) { fetchAttempts++; RequestManifestRpc(); return; } // one retry for transit damage
            Fail(v, detail);
        }

        private void Finish(SyncVerdict v, FacilityLayout layout, string via)
        {
            LastVerdict = v;
            Via = via;
            GeometryDigest = facility != null ? facility.BuildFromLayout(layout, via) : 0UL;
            State = ClientSyncState.Ready;
            Debug.Log($"[PGSync] client={NetworkManager.LocalClientId} READY via={via} verdict={v} geometry={Seeds.Hex(GeometryDigest)} objects={(facility != null ? facility.BuiltObjectCount : 0)}");
            ReportRpc((int)v, GeometryDigest, via);
        }

        private void Fail(SyncVerdict v, string detail)
        {
            if (State == ClientSyncState.Failed) return;
            LastVerdict = v;
            State = ClientSyncState.Failed;
            Debug.Log($"[PGSync] client={NetworkManager.LocalClientId} FAILED verdict={v} {detail} builtObjects={(facility != null ? facility.BuiltObjectCount : 0)}");
            ReportRpc((int)v, 0UL, "failed");
        }
    }
}
