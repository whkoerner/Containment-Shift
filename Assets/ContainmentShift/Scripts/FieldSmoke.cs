#if DEVELOPMENT_BUILD || UNITY_EDITOR
using System;
using System.Collections;
using System.Linq;
using ContainmentShift.ProcGen;
using ContainmentShift.Door;
using ContainmentShift.Grab;
using Unity.Netcode;
using UnityEngine;

public sealed partial class FieldShift
{
    IEnumerator Start()
    {
        var args = Environment.GetCommandLineArgs();
        if (!args.Contains("-fieldSmoke")) yield break;
        Application.runInBackground = true;
        var manager = Unity.Netcode.NetworkManager.Singleton;
        bool join = args.Contains("-peer");
        bool solo = args.Contains("-solo");
        bool started = join ? manager.StartClient() : manager.GetComponent<CoopNetworkDebugUI>().StartHost(solo);
        if (!started) { Application.Quit(1); yield break; }
        yield return new WaitUntil(() => Ready && tracked);
        if (join)
        {
            if (args.Contains("-cycle"))
            {
                manager.Shutdown();
                yield return new WaitUntil(()=>!manager.ShutdownInProgress && !manager.IsListening);
                yield return new WaitForSecondsRealtime(.8f);
                if (!manager.StartClient()) { Application.Quit(11); yield break; }
                yield return new WaitUntil(()=>Ready && tracked);
                Debug.Log("FIELD rejoined "+manager.LocalClientId);
            }
            // A peer in the lobby cannot remotely fix a valve or extract.
            UseRpc((int)CoolingIntent.OpenBypass,reading.Value.Rev,hash,reading.Value.Number);
            UseRpc(Exit,reading.Value.Rev,hash,reading.Value.Number);
            yield return new WaitUntil(() => reading.Value.Complete);
            yield return new WaitForSecondsRealtime(.3f);
            var hostAvatar=FindObjectsByType<CoopPlayerMotor>(FindObjectsSortMode.None).FirstOrDefault(m=>m.OwnerClientId==0);
            if (reading.Value.Damage || reading.Value.Alarms!=0 || reading.Value.Kit ||
                reading.Value.ShiftFlux < 150 || reading.Value.BankedFlux != reading.Value.ShiftFlux ||
                reading.Value.QuotaProgress != reading.Value.ShiftFlux || reading.Value.ShiftsRemaining != 2 ||
                !FindFirstObjectByType<NetworkedDoor>().IsOpen ||
                !hostAvatar ||
                RoomAt(hostAvatar.transform.position)!=run.Layout.Extraction)
            { Debug.LogError("FIELD replica mismatch"); Application.Quit(9); yield break; }
            long banked = reading.Value.BankedFlux;
            yield return new WaitUntil(() => localShift == 2 && reading.Value.Phase == ShiftPhase.Active);
            var own = manager.LocalClient.PlayerObject;
            if (reading.Value.BankedFlux != banked || reading.Value.ShiftFlux != 0 ||
                RoomAt(own.transform.position) != run.Layout.Entry ||
                FindFirstObjectByType<NetworkedDoor>().IsOpen)
            { Debug.LogError("FIELD peer restart mismatch"); Application.Quit(16); yield break; }
            Debug.Log("FIELD PEER PASS " + reading.Value.Rev);
            yield return new WaitForSecondsRealtime(1);
            Application.Quit(0);
            yield break;
        }
        if (args.Contains("-four"))
        {
            yield return new WaitUntil(() => manager.ConnectedClients.Count == 4);
            yield return new WaitForSecondsRealtime(.6f);
        }
        yield return new WaitUntil(BeginShift);
        if (reading.Value.Mode != (solo ? ShiftMode.Solo : ShiftMode.Cooperative))
        { Application.Quit(17); yield break; }
        if (args.Contains("-fieldTimeout"))
        {
            yield return new WaitUntil(() => reading.Value.Phase == ShiftPhase.Failed);
            if (reading.Value.BankedFlux != 0 || reading.Value.ShiftsRemaining != 2 || !PrepareNextShift())
            { Application.Quit(12); yield break; }
            Debug.Log("FIELD HOST PASS timeout and preparation");
            Application.Quit(0);
            yield break;
        }
        var cc = manager.LocalClient.PlayerObject.GetComponent<CharacterController>();
        var nav=new FieldPaths(run.Layout);
        bool Obstacle(int x,int z)
        {
            var p=new Vector3(x+.5f,0,z+.5f);
            return NetworkedGrabbable.All.Any(g=>(g.transform.position-p).sqrMagnitude<.63f);
        }
        void Walk(int x,int z)
        {
            Vector3 start=cc.transform.position;
            var path=nav.Route((Mathf.FloorToInt(start.x),Mathf.FloorToInt(start.z)),(x,z),Obstacle);
            if (path==null) throw new InvalidOperationException($"FIELD no path {start} to {x},{z}");
            foreach(var cell in path)
            {
                Vector3 target=new Vector3(cell.x+.5f,0,cell.z+.5f);
                for(int n=0;n<40;n++)
                {
                    var d=target-cc.transform.position;
                    d.y=0;
                    if(d.magnitude<.045f) break;
                    cc.Move(Vector3.ClampMagnitude(d,.065f)+Vector3.down*.025f);
                    if(n==39) throw new InvalidOperationException($"FIELD blocked {cc.transform.position} to {target}");
                }
            }
            Physics.SyncTransforms();
            Debug.Log($"FIELD walked {path.Count} cells to {cc.transform.position}");
        }
        void At(CoolingIntent action)
        {
            CoolingSimulation.TryGetTargetKind(action,out var kind);
            var item=run.Stations[kind];
            var rect=run.Layout.Rooms[item.Room].Rect;
            Walk(rect.X+item.AccessX,rect.Z+item.AccessZ);
            UseRpc((int)action,reading.Value.Rev,hash,reading.Value.Number);
        }
        yield return new WaitUntil(() => run.State.ProcessTripped);
        long before=reading.Value.Rev;
        UseRpc((int)CoolingIntent.OpenBypass,before,hash,reading.Value.Number);
        yield return new WaitForSecondsRealtime(.3f);
        if (reading.Value.Rev!=before) { Application.Quit(2); yield break; }
        Walk(-1,-3);
        var door=FindFirstObjectByType<NetworkedDoor>();
        door.RequestToggle();
        yield return new WaitForSecondsRealtime(1.2f);
        if (!door.IsOpen) { Application.Quit(3); yield break; }
        Walk(-1,-6);
        if (RoomAt(cc.transform.position)!=1) { Debug.LogError("FIELD door blocked"); Application.Quit(4); yield break; }
        var prop=FindObjectsByType<NetworkedGrabbable>(FindObjectsSortMode.None).First(g=>g.name=="Salvage 4");
        Walk(-7,-25);
        prop.RequestGrab();
        yield return new WaitForSecondsRealtime(.3f);
        if (!prop.IsHeldByLocal) { Debug.LogError("FIELD grab failed"); Application.Quit(5); yield break; }
        prop.SubmitAim(Vector3.left);
        prop.RequestThrow();
        yield return new WaitForSecondsRealtime(.4f);
        if (prop.IsHeld) { Application.Quit(6); yield break; }
        bool repair=args.Contains("-repair");
        foreach(var action in repair ? new[]{CoolingIntent.CollectKit,CoolingIntent.CloseValve,CoolingIntent.PatchMain,CoolingIntent.OpenMain}
            : new[]{CoolingIntent.OpenBypass})
        {
            before=reading.Value.Rev;
            At(action);
            yield return new WaitForSecondsRealtime(.35f);
            if (reading.Value.Rev==before) { Debug.LogError("FIELD refused "+action); Application.Quit(7); yield break; }
        }
        yield return new WaitUntil(() => reading.Value.Heat==0);
        At(CoolingIntent.ResetProcess);
        yield return new WaitForSecondsRealtime(.5f);
        Walk(12,-21);
        UseRpc(Exit,reading.Value.Rev,hash,reading.Value.Number);
        yield return new WaitForSecondsRealtime(2);
        if (!reading.Value.Complete || reading.Value.Damage==repair) { Application.Quit(8); yield break; }
        if (args.Contains("-restart"))
        {
            long banked = reading.Value.BankedFlux;
            int previousShift = reading.Value.Number;
            if (banked <= 0 || !PrepareNextShift()) { Application.Quit(13); yield break; }
            yield return new WaitUntil(() => localShift == previousShift + 1);
            if (reading.Value.Phase != ShiftPhase.Preparing || reading.Value.BankedFlux != banked ||
                !reading.Value.Damage || reading.Value.Kit || door.IsOpen || prop.IsHeld ||
                RoomAt(cc.transform.position) != run.Layout.Entry)
            { Application.Quit(14); yield break; }
            if (args.Contains("-four") && manager.ConnectedClients.Count != 4)
            { Application.Quit(18); yield break; }
            yield return new WaitUntil(BeginShift);
            Walk(-1,-3);
            UseRpc(Exit, reading.Value.Rev, hash, previousShift);
            if (reading.Value.Phase != ShiftPhase.Active || reading.Value.BankedFlux != banked)
            { Application.Quit(15); yield break; }
            Debug.Log("FIELD restarted with bank and fresh machinery");
            if (args.Contains("-four")) yield return new WaitForSecondsRealtime(2);
        }
        Debug.Log("FIELD HOST PASS repair="+repair);
        Application.Quit(0);
    }
}
#endif
