using System;
using System.Collections.Generic;
using System.Linq;
using ContainmentShift.Door;
using ContainmentShift.Grab;
using ContainmentShift.ProcGen;
using ContainmentShift.ProcGen.Unity;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;

public struct ShiftReading : INetworkSerializable, IEquatable<ShiftReading>
{
    public ulong Hash;
    public long Rev, Tick;
    public int Heat, Flow, Spill, Alarms, Route;
    public bool Kit, Damage, Power, Stable;
    public ShiftPhase Phase;
    public ShiftMode Mode;
    public QuotaResult Quota;
    public int Number, RemainingTicks, ShiftFlux, QuotaProgress, ShiftsRemaining;
    public long BankedFlux;
    public bool Complete => Phase == ShiftPhase.Extracted;
    public void NetworkSerialize<T>(BufferSerializer<T> s) where T : IReaderWriter
    {
        s.SerializeValue(ref Hash); s.SerializeValue(ref Rev); s.SerializeValue(ref Tick);
        s.SerializeValue(ref Heat); s.SerializeValue(ref Flow); s.SerializeValue(ref Spill);
        s.SerializeValue(ref Alarms); s.SerializeValue(ref Route); s.SerializeValue(ref Kit);
        s.SerializeValue(ref Damage); s.SerializeValue(ref Power); s.SerializeValue(ref Stable);
        s.SerializeValue(ref Phase); s.SerializeValue(ref Mode); s.SerializeValue(ref Quota);
        s.SerializeValue(ref Number); s.SerializeValue(ref RemainingTicks); s.SerializeValue(ref ShiftFlux);
        s.SerializeValue(ref QuotaProgress); s.SerializeValue(ref ShiftsRemaining); s.SerializeValue(ref BankedFlux);
    }
    public bool Equals(ShiftReading other) =>
        Hash == other.Hash && Rev == other.Rev && Tick == other.Tick &&
        Heat == other.Heat && Flow == other.Flow && Spill == other.Spill &&
        Alarms == other.Alarms && Route == other.Route && Kit == other.Kit &&
        Damage == other.Damage && Power == other.Power && Stable == other.Stable &&
        Phase == other.Phase && Mode == other.Mode && Quota == other.Quota &&
        Number == other.Number && RemainingTicks == other.RemainingTicks &&
        ShiftFlux == other.ShiftFlux && QuotaProgress == other.QuotaProgress &&
        ShiftsRemaining == other.ShiftsRemaining && BankedFlux == other.BankedFlux;
}

// Fixed site so that all peers use the same in-scene network IDs. No client supplies a target position.
public sealed partial class FieldShift : NetworkBehaviour
{
    public const int Site = 31;
    const int Exit = 100;
    readonly NetworkVariable<ShiftReading> reading = new NetworkVariable<ShiftReading>();
    readonly Dictionary<CoolingNodeKind, Collider> stations = new Dictionary<CoolingNodeKind, Collider>();
    ShiftRun siteRun;
    ShiftLifecycle lifecycle;
    ShiftRun run => lifecycle?.Run ?? siteRun;
    NetworkedDoor shutter;
    NetworkedGrabbable[] salvage;
    int localShift;
    public bool IsActiveShift => lifecycle?.Phase == ShiftPhase.Active;
    ProcGenDemo demo;
    Collider exit;
    ulong hash;
    float elapsed;
    Vector3 eye;
    string prompt = "";
    Camera view;
    int room;
    bool tracked;
    bool guideKit;
    void ConfigureSession()
    {
        var manager = FindFirstObjectByType<Unity.Netcode.NetworkManager>();
        var menu = manager.GetComponent<CoopNetworkDebugUI>();
        manager.NetworkConfig.ConnectionApproval=true;
        manager.ConnectionApprovalCallback=(request,response) =>
        {
            bool solo = menu && menu.SoloRequested;
            response.Approved = request.ClientNetworkId == Unity.Netcode.NetworkManager.ServerClientId ||
                (!solo && manager.ConnectedClients.Count < 4);
            response.CreatePlayerObject=response.Approved;
            response.Pending=false;
            if(!response.Approved) response.Reason = solo ? "Solo session" : "Crew is full";
        };
    }
    bool Ready => IsSpawned && reading.Value.Hash == hash && hash != 0;

    public static FacilityLayout Generate() => FacilityGenerator.Generate(DefaultCatalog.Create(),
        "pump_annex", SeedTree.Facility(SeedTree.Region(1,0,0), Site)).Layout;

    void Awake()
    {
        ConfigureSession();
        demo = new GameObject("Pump Annex 31").AddComponent<ProcGenDemo>();
        demo.ConfigureWalkable(ProcGenDemo.StairStyle.Switchback);
        demo.SetFacility("1","pump_annex",Site);
        demo.Build();
        hash = Manifest.Hash(demo.Layout);
        siteRun = CreateRun();
        BindStations();
        var r = run.Layout.Rooms[run.Layout.Extraction].Rect;
        var beacon = GameObject.CreatePrimitive(PrimitiveType.Cube);
        beacon.name = "Extraction";
        beacon.transform.position = new Vector3(r.X + r.W / 2f, .8f, r.Z + r.D / 2f);
        beacon.transform.localScale = new Vector3(.65f,1.6f,.65f);
        exit = beacon.GetComponent<Collider>();
        Paint(exit, Color.green);
        salvage = FindObjectsByType<NetworkedGrabbable>(FindObjectsSortMode.None);
        foreach (var prop in salvage)
        {
            Paint(prop.GetComponent<Collider>(), new Color(1, .55f, .12f));
            prop.CanGrab = () => IsActiveShift;
        }
        shutter = FindFirstObjectByType<NetworkedDoor>();
        if (shutter)
        {
            Paint(shutter.GetComponentInChildren<Collider>(), new Color(.12f, .5f, .65f));
            shutter.CanToggle = () => IsActiveShift;
        }
    }

    static void Paint(Collider c, Color color)
    {
        var m = new Material(Resources.Load<Shader>("ProcGenFlat"));
        m.color = color;
        c.GetComponent<Renderer>().sharedMaterial = m;
    }

    ShiftRun CreateRun()
    {
        if (ShiftRun.TryStart(demo.Layout, ProcGenProfileAsset.LoadDefault(),
                item => Clear(stations.First(pair => run.Stations[pair.Key] == item).Value),
                out var next) != CoolingPlanIssue.None)
            throw new InvalidOperationException("Unsupported cooling site");
        return next;
    }

    void BindStations()
    {
        var boxes = demo.GetComponentsInChildren<BoxCollider>();
        foreach (var pair in run.Stations)
        {
            var it = pair.Value;
            var r = run.Layout.Rooms[it.Room].Rect;
            var center = new Vector3(r.X + it.X + it.W / 2f,.6f,r.Z + it.Z + it.D / 2f);
            stations[pair.Key] = boxes.Single(b => b.name == it.DefId && (b.transform.position-center).sqrMagnitude < .001f);
        }
        Paint(stations[CoolingNodeKind.Valve],new Color(1,.28f,.08f));
        Paint(stations[CoolingNodeKind.Gauge],Color.cyan);
        Paint(stations[CoolingNodeKind.RepairKit],Color.yellow);
        Paint(stations[CoolingNodeKind.Breaker],new Color(.75f,.3f,1));
    }

    public override void OnNetworkSpawn()
    {
        tracked = false;
        guideKit=false;
        elapsed = 0;
        localShift = 0;
        if (!IsServer) return;
        var menu = NetworkManager.GetComponent<CoopNetworkDebugUI>();
        var mode = menu && menu.SoloRequested ? ShiftMode.Solo : ShiftMode.Cooperative;
        lifecycle = new ShiftLifecycle(mode, CreateRun(), FieldShiftTicks());
        Publish();
    }

    int FieldShiftTicks()
    {
#if DEVELOPMENT_BUILD || UNITY_EDITOR
        if (Environment.GetCommandLineArgs().Contains("-fieldTimeout"))
            return 20;
#endif
        return ShiftLifecycle.DefaultShiftTicks;
    }

    public override void OnNetworkDespawn()
    {
        lifecycle = null;
        tracked = false;
        localShift = 0;
        view = null;
        base.OnNetworkDespawn();
    }

    bool BeginShift()
    {
        if (!IsServer || (shutter && (shutter.IsOpen || shutter.PoseErrorDegrees() > 1f))) return false;
        if (!NetworkManager.ConnectedClientsList.All(client => client.PlayerObject &&
            RoomAt(client.PlayerObject.transform.position) == run.Layout.Entry)) return false;
        if (!lifecycle.TryBegin(lifecycle.Number)) return false;
        elapsed = 0;
        Publish();
        return true;
    }

    bool PrepareNextShift()
    {
        if (!IsServer || !lifecycle.TryPrepareNext(lifecycle.Number, CreateRun)) return false;
        if (shutter) shutter.ResetForShift();
        foreach (var prop in salvage) prop.ResetForShift();
        Publish();
        return true;
    }

    void Publish()
    {
        var s = run.State;
        reading.Value = new ShiftReading { Hash=hash, Tick=s.Tick, Rev=s.Revision, Heat=s.StoredHeatJ,
            Flow=s.FlowMlPerTick*10, Spill=s.SpilledMl, Alarms=(int)s.Alarms, Route=(int)s.Routing,
            Kit=s.HasRepairKit, Damage=s.MainDamaged, Power=s.PumpPowered, Stable=s.HasStableCooling,
            Phase=lifecycle.Phase, Mode=lifecycle.Mode, Number=lifecycle.Number,
            RemainingTicks=lifecycle.TicksRemaining, ShiftFlux=lifecycle.ShiftFlux, BankedFlux=lifecycle.BankedFlux,
            QuotaProgress=lifecycle.QuotaProgress, ShiftsRemaining=lifecycle.ShiftsRemaining, Quota=lifecycle.Quota };
    }

    bool Clear(Collider target)
    {
        var d = target.ClosestPoint(eye) - eye;
        if (d.sqrMagnitude > 2.6f*2.6f || d.sqrMagnitude < .0001f) return false;
        foreach(var h in Physics.RaycastAll(eye,d.normalized,d.magnitude-.01f,~0,QueryTriggerInteraction.Ignore))
            if (h.collider != target && !h.collider.GetComponentInParent<CoopPlayerMotor>()) return false;
        return true;
    }

    [Rpc(SendTo.Server, InvokePermission = RpcInvokePermission.Everyone)]
    void UseRpc(int action, long rev, ulong siteHash, int shift, RpcParams info=default)
    {
        var sender = info.Receive.SenderClientId;
        if (!IsServer || hash!=siteHash || !lifecycle.IsActive(shift) || rev!=run.State.Revision ||
            !NetworkManager.ConnectedClients.TryGetValue(sender,out var client) || !client.PlayerObject) return;
        var pos = client.PlayerObject.transform.position;
        eye = pos + Vector3.up*1.6f;
        int here = RoomAt(pos);
        if (here < 0) return;
        bool applied;
        if (action == Exit) applied = here == run.Layout.Extraction && Clear(exit) && lifecycle.TryExtract(shift, here);
        else
        {
            var intent = (CoolingIntent)action;
            if (!CoolingSimulation.TryGetTargetKind(intent,out var kind) ||
                !run.Stations.TryGetValue(kind,out var item) || here!=item.Room) return;
            applied = lifecycle.Operate(shift, intent, rev)==CoolingCommandResult.Applied;
        }
        Debug.Log($"FIELD actor={sender} action={action} rev={rev} applied={applied}");
        if (applied && action==Exit) Publish();
    }

    int RoomAt(Vector3 p)
    {
        if (!(p.y >= -.25f && p.y < 2f)) return -1;
        foreach(var r in run.Layout.Rooms)
            if (p.x>=r.Rect.X && p.x<r.Rect.MaxX && p.z>=r.Rect.Z && p.z<r.Rect.MaxZ) return r.Id;
        return -1;
    }

    void Update()
    {
        if (!IsSpawned) return;
        if (IsServer && IsActiveShift)
        {
            const float tickSeconds = 1f / ShiftLifecycle.TicksPerSecond;
            elapsed += Time.unscaledDeltaTime;
            while (elapsed >= tickSeconds && IsActiveShift)
            {
                elapsed -= tickSeconds;
                lifecycle.Tick();
                Publish();
            }
        }
        var player = NetworkManager.LocalClient?.PlayerObject;
        if (!Ready || !player) return;
        var motor = player.GetComponent<CoopPlayerMotor>();
        if (localShift != reading.Value.Number)
        {
            view = player.GetComponentInChildren<Camera>(true);
            motor.ReturnToShiftEntry();
            localShift = reading.Value.Number;
            tracked = true;
            guideKit = false;
            Debug.Log($"FIELD ready id={NetworkManager.LocalClientId} hash={hash:X} seed={run.Layout.FacilitySeed:X}");
        }
        room = RoomAt(player.transform.position);
        prompt = "";
        if (!view || !motor.ControlsCaptured) return;
        var kb = Keyboard.current;
        if (reading.Value.Phase != ShiftPhase.Active)
        {
            if (IsHost && kb != null && kb.rKey.wasPressedThisFrame)
            {
                if (reading.Value.Phase == ShiftPhase.Preparing) BeginShift();
                else PrepareNextShift();
            }
            return;
        }
        if(kb!=null && kb.kKey.wasPressedThisFrame) guideKit=!guideKit;
        if(reading.Value.Kit || !reading.Value.Damage) guideKit=false;
        if (kb==null || !Physics.Raycast(view.transform.position,view.transform.forward,out var hit,2.6f,~0,QueryTriggerInteraction.Ignore)) return;
        var c=hit.collider;
        int act=-1;
        if (c==exit) { prompt="R   Extract crew when stable"; if(kb.rKey.wasPressedThisFrame) act=Exit; }
        else if (c==stations[CoolingNodeKind.Valve])
        {
            prompt="1 Bypass    2 Isolate    3 Patch with kit    4 Open main";
            if(kb.digit1Key.wasPressedThisFrame) act=(int)CoolingIntent.OpenBypass;
            if(kb.digit2Key.wasPressedThisFrame) act=(int)CoolingIntent.CloseValve;
            if(kb.digit3Key.wasPressedThisFrame) act=(int)CoolingIntent.PatchMain;
            if(kb.digit4Key.wasPressedThisFrame) act=(int)CoolingIntent.OpenMain;
        }
        else if (c==stations[CoolingNodeKind.Gauge])
        {
            prompt="R   Reset after cooling     Spill "+reading.Value.Spill+" mL";
            if(kb.rKey.wasPressedThisFrame) act=(int)CoolingIntent.ResetProcess;
        }
        else if (c==stations[CoolingNodeKind.Breaker])
        {
            prompt="R   Switch breaker";
            if(kb.rKey.wasPressedThisFrame) act=(int)(reading.Value.Power ? CoolingIntent.Deenergize : CoolingIntent.Energize);
        }
        else if (c==stations[CoolingNodeKind.RepairKit])
        {
            prompt=reading.Value.Kit ? "Kit in team inventory" : "R   Collect team repair kit";
            if(kb.rKey.wasPressedThisFrame) act=(int)CoolingIntent.CollectKit;
        }
        if(act>=0) UseRpc(act,reading.Value.Rev,hash,reading.Value.Number);
    }

    void OnGUI()
    {
        if (!IsSpawned) return;
        if (!Ready) { GUI.Box(new Rect(310,20,320,40),"Waiting for matching facility hash"); return; }
        var s=reading.Value;
        var panel = new Rect(Screen.width - 365, 12, 352, 168);
        GUI.Box(panel, $"PUMP ANNEX  /  SHIFT {s.Number}   ROOM {room}");
        string quota = s.Mode == ShiftMode.Solo ? "" :
            $"\nQuota {s.QuotaProgress}/{ShiftLifecycle.ContractQuota}  ·  {s.ShiftsRemaining} shifts left" +
            (s.Quota == QuotaResult.Pending ? "" : $"  ·  {s.Quota}");
        if (s.Phase != ShiftPhase.Active)
        {
            string status = s.Phase == ShiftPhase.Preparing ? "PREPARATION  /  Entry airlock" :
                s.Phase == ShiftPhase.Failed ? "SHIFT FAILED  /  Evacuation window expired" :
                s.Damage ? "EXTRACTED  /  Bypass stabilized" : "EXTRACTED  /  Main repaired";
            string action = s.Phase == ShiftPhase.Preparing
                ? (IsHost ? "R  Start when the crew is in the airlock" : "Waiting for host to start")
                : (IsHost ? "R  Prepare next shift" : "Waiting for host to prepare next shift");
            GUI.Label(new Rect(panel.x + 12, 38, 330, 134),
                $"{status}\nEarned {s.ShiftFlux} Flux  ·  Bank {s.BankedFlux}{quota}\n{action}\nEsc  Session menu");
            return;
        }

        var alarms=(CoolingAlarm)s.Alarms;
        bool stable=s.Stable;
        var kind=!s.Power ? CoolingNodeKind.Breaker : s.Route==(int)CoolantRouting.Closed ||
            (s.Damage && s.Route==(int)CoolantRouting.Main) ? CoolingNodeKind.Valve : CoolingNodeKind.Gauge;
        if(guideKit) { stable=false; kind=CoolingNodeKind.RepairKit; }
        int goal=stable ? run.Layout.Extraction : run.Stations[kind].Room;
        Vector3 point=stable ? exit.bounds.center : stations[kind].bounds.center;
        var next=run.NextPortal(room,goal);
        if(next!=null) point=next.AlongZ ? new Vector3(next.Line,1,next.Start+next.Width*.5f) :
            new Vector3(next.Start+next.Width*.5f,1,next.Line);
        string objective=guideKit ? "Yellow kit rack" : stable ? "Green extraction" : kind==CoolingNodeKind.Valve ? "Orange valve / bypass or repair" :
            kind==CoolingNodeKind.Gauge ? "Cyan gauge / cool and reset" : "Purple breaker / restore power";
        int seconds = (s.RemainingTicks + ShiftLifecycle.TicksPerSecond - 1) / ShiftLifecycle.TicksPerSecond;
        GUI.Label(new Rect(panel.x+12,38,330,135),
            $"{s.Heat} J  ·  {s.Flow} mL/s  ·  {s.Spill} mL spilled\n{alarms}  ·  {seconds / 60}:{seconds % 60:00} remaining\n" +
            $"{objective}  [{goal}]\nK  Toggle kit route  ·  Team kit {s.Kit}\nE  Door or salvage  ·  F  Throw");
        if (!view || !view.enabled) return;
        var dir=view.transform.InverseTransformDirection(point-view.transform.position);
        float angle=Mathf.Atan2(dir.x,dir.z)*Mathf.Rad2Deg;
        GUI.Box(new Rect(Screen.width/2-100,45,200,28), (angle < -10 ? "LEFT " : angle>10 ? "RIGHT " : "AHEAD ")+
            $"{Mathf.Abs(angle):F0}°   /   {dir.magnitude:F1} m");
        GUI.Label(new Rect(Screen.width/2-4,Screen.height/2-10,20,25),"+");
        if(prompt.Length>0) GUI.Box(new Rect(Screen.width/2-200,Screen.height*.55f,400,28),prompt);
    }
}
