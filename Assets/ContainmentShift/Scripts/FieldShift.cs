using System;
using System.Collections.Generic;
using System.Linq;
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
    public bool Kit, Damage, Power, Complete;
    public void NetworkSerialize<T>(BufferSerializer<T> s) where T : IReaderWriter
    {
        s.SerializeValue(ref Hash); s.SerializeValue(ref Rev); s.SerializeValue(ref Tick);
        s.SerializeValue(ref Heat); s.SerializeValue(ref Flow); s.SerializeValue(ref Spill);
        s.SerializeValue(ref Alarms); s.SerializeValue(ref Route); s.SerializeValue(ref Kit);
        s.SerializeValue(ref Damage); s.SerializeValue(ref Power); s.SerializeValue(ref Complete);
    }
    public bool Equals(ShiftReading b) => Hash == b.Hash && Tick == b.Tick && Rev == b.Rev && Complete == b.Complete;
}

// Fixed site so that all peers use the same in-scene network IDs. No client supplies a target position.
public sealed partial class FieldShift : NetworkBehaviour
{
    public const int Site = 31;
    const int Exit = 100;
    readonly NetworkVariable<ShiftReading> reading = new NetworkVariable<ShiftReading>();
    readonly Dictionary<CoolingNodeKind, Collider> stations = new Dictionary<CoolingNodeKind, Collider>();
    ShiftRun run;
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
        var manager=FindFirstObjectByType<Unity.Netcode.NetworkManager>();
        manager.NetworkConfig.ConnectionApproval=true;
        manager.ConnectionApprovalCallback=(request,response) =>
        {
            response.Approved=manager.ConnectedClients.Count < 4;
            response.CreatePlayerObject=response.Approved;
            response.Pending=false;
            if(!response.Approved) response.Reason="Crew is full";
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
        Bind();
        var r = run.Layout.Rooms[run.Layout.Extraction].Rect;
        var beacon = GameObject.CreatePrimitive(PrimitiveType.Cube);
        beacon.name = "Extraction";
        beacon.transform.position = new Vector3(r.X + r.W / 2f, .8f, r.Z + r.D / 2f);
        beacon.transform.localScale = new Vector3(.65f,1.6f,.65f);
        exit = beacon.GetComponent<Collider>();
        Paint(exit, Color.green);
        foreach(var prop in FindObjectsByType<ContainmentShift.Grab.NetworkedGrabbable>(FindObjectsSortMode.None))
            Paint(prop.GetComponent<Collider>(), new Color(1,.55f,.12f));
        foreach(var door in FindObjectsByType<ContainmentShift.Door.NetworkedDoor>(FindObjectsSortMode.None))
            Paint(door.GetComponentInChildren<Collider>(), new Color(.12f,.5f,.65f));
    }

    static void Paint(Collider c, Color color)
    {
        var m = new Material(Resources.Load<Shader>("ProcGenFlat"));
        m.color = color;
        c.GetComponent<Renderer>().sharedMaterial = m;
    }

    void Bind()
    {
        if (ShiftRun.TryStart(demo.Layout, ProcGenProfileAsset.LoadDefault(),
                item => Clear(stations.First(p => run.Stations[p.Key] == item).Value), out run) != CoolingPlanIssue.None)
            throw new InvalidOperationException("Unsupported cooling site");
        if (stations.Count != 0) return;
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
        if (IsServer) { Bind(); Publish(); }
    }

    void Publish()
    {
        var s = run.State;
        reading.Value = new ShiftReading { Hash=hash, Tick=s.Tick, Rev=s.Revision, Heat=s.StoredHeatJ,
            Flow=s.FlowMlPerTick*10, Spill=s.SpilledMl, Alarms=(int)s.Alarms, Route=(int)s.Routing,
            Kit=s.HasRepairKit, Damage=s.MainDamaged, Power=s.PumpPowered, Complete=run.Outcome.HasValue };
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
    void UseRpc(int action, long rev, ulong siteHash, RpcParams info=default)
    {
        var sender = info.Receive.SenderClientId;
        if (!IsServer || hash!=siteHash || run.Outcome.HasValue || rev!=run.State.Revision ||
            !NetworkManager.ConnectedClients.TryGetValue(sender,out var client) || !client.PlayerObject) return;
        var pos = client.PlayerObject.transform.position;
        eye = pos + Vector3.up*1.6f;
        int here = RoomAt(pos);
        if (here < 0) return;
        bool applied;
        if (action == Exit) applied = here == run.Layout.Extraction && Clear(exit) && run.TryExtract(here);
        else
        {
            var intent = (CoolingIntent)action;
            if (!CoolingSimulation.TryGetTargetKind(intent,out var kind) ||
                !run.Stations.TryGetValue(kind,out var item) || here!=item.Room) return;
            applied = run.Operate(intent,rev)==CoolingCommandResult.Applied;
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
        if (IsServer && !run.Outcome.HasValue)
        {
            elapsed += Time.deltaTime;
            while (elapsed>=.1f) { elapsed-=.1f; run.Tick(); Publish(); }
        }
        var player = NetworkManager.LocalClient?.PlayerObject;
        if (!Ready || !player) return;
        if (!tracked)
        {
            view=player.GetComponentInChildren<Camera>(true);
            if (view) player.transform.rotation=Quaternion.Euler(0,180,0);
            tracked=true;
            Debug.Log($"FIELD ready id={NetworkManager.LocalClientId} hash={hash:X} seed={run.Layout.FacilitySeed:X}");
        }
        room=RoomAt(player.transform.position);
        prompt="";
        if (!view || !player.GetComponent<CoopPlayerMotor>().ControlsCaptured || reading.Value.Complete) return;
        var kb=Keyboard.current;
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
        if(act>=0) UseRpc(act,reading.Value.Rev,hash);
    }

    void OnGUI()
    {
        if (!IsSpawned) return;
        if (!Ready) { GUI.Box(new Rect(310,20,320,40),"Waiting for matching facility hash"); return; }
        var s=reading.Value;
        var alarms=(CoolingAlarm)s.Alarms;
        bool stable=alarms==CoolingAlarm.None;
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
        var panel=new Rect(Screen.width-365,12,352,140);
        GUI.Box(panel,"PUMP ANNEX    /    31       ROOM "+room);
        GUI.Label(new Rect(panel.x+12,38,330,110),
            $"{s.Heat} J     {s.Flow} mL/s     {(CoolantRouting)s.Route}\n{alarms}\n"+
            (s.Complete ? (s.Damage ? "EXTRACTED   /   Bypass" : "EXTRACTED   /   Main repaired")+"\nEsc to disconnect" :
            $"{objective}   [{goal}]\nK   /   toggle kit route     Team kit {s.Kit}\nE door or salvage     F throw"));
        if (!view || !view.enabled || s.Complete) return;
        var dir=view.transform.InverseTransformDirection(point-view.transform.position);
        float angle=Mathf.Atan2(dir.x,dir.z)*Mathf.Rad2Deg;
        GUI.Box(new Rect(Screen.width/2-100,45,200,28), (angle < -10 ? "LEFT " : angle>10 ? "RIGHT " : "AHEAD ")+
            $"{Mathf.Abs(angle):F0}°   /   {dir.magnitude:F1} m");
        GUI.Label(new Rect(Screen.width/2-4,Screen.height/2-10,20,25),"+");
        if(prompt.Length>0) GUI.Box(new Rect(Screen.width/2-200,Screen.height*.55f,400,28),prompt);
    }
}
