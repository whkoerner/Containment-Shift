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
        if (!(join ? manager.StartClient() : manager.StartHost())) { Application.Quit(1); yield break; }
        yield return new WaitUntil(() => Ready && tracked);
        if (join)
        {
            yield return new WaitUntil(() => reading.Value.Complete);
            Debug.Log("FIELD PEER PASS " + reading.Value.Rev);
            yield return new WaitForSecondsRealtime(1);
            Application.Quit(0);
            yield break;
        }
        if (args.Contains("-four")) yield return new WaitUntil(() => manager.ConnectedClients.Count == 4);
        var cc = manager.LocalClient.PlayerObject.GetComponent<CharacterController>();
        void Place(Vector3 p)
        {
            cc.enabled = false;
            cc.transform.position = p + Vector3.up*.06f;
            cc.enabled = true;
            Physics.SyncTransforms();
        }
        void At(CoolingIntent action)
        {
            CoolingSimulation.TryGetTargetKind(action,out var kind);
            var item=run.Stations[kind];
            var rect=run.Layout.Rooms[item.Room].Rect;
            Place(new Vector3(rect.X+item.AccessX+.5f,0,rect.Z+item.AccessZ+.5f));
            UseRpc((int)action,reading.Value.Rev,hash);
        }
        yield return new WaitUntil(() => run.State.ProcessTripped);
        long before=reading.Value.Rev;
        UseRpc((int)CoolingIntent.OpenBypass,before,hash);
        yield return new WaitForSecondsRealtime(.3f);
        if (reading.Value.Rev!=before) { Application.Quit(2); yield break; }
        Place(new Vector3(-1,0,-2.6f));
        var door=FindFirstObjectByType<NetworkedDoor>();
        door.RequestToggle();
        yield return new WaitForSecondsRealtime(1.2f);
        if (!door.IsOpen) { Application.Quit(3); yield break; }
        for(int i=0;i<45;i++) cc.Move(Vector3.back*.07f);
        if (RoomAt(cc.transform.position)!=1) { Debug.LogError("FIELD door blocked"); Application.Quit(4); yield break; }
        var prop=FindObjectsByType<NetworkedGrabbable>(FindObjectsSortMode.None).First(g=>g.name=="Salvage 4");
        Place(new Vector3(-6.5f,0,-24.5f));
        prop.RequestGrab();
        yield return new WaitForSecondsRealtime(.3f);
        if (!prop.IsHeldByLocal) { Debug.LogError("FIELD grab failed"); Application.Quit(5); yield break; }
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
        Place(new Vector3(12.5f,0,-20.5f));
        UseRpc(Exit,reading.Value.Rev,hash);
        yield return new WaitForSecondsRealtime(2);
        if (!reading.Value.Complete || reading.Value.Damage==repair) { Application.Quit(8); yield break; }
        Debug.Log("FIELD HOST PASS repair="+repair);
        Application.Quit(0);
    }
}
#endif
