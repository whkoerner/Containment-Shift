using System;
using System.Collections.Generic;
using System.Linq;
using ContainmentShift.ProcGen;
using ContainmentShift.Door;
using Unity.Netcode;
using UnityEngine;

// Experimental host option -fieldPatrol. A non-solid sensor, no damage or change to the mission.
public sealed partial class FieldShift
{
    readonly NetworkVariable<Vector3> patrolPoint=new NetworkVariable<Vector3>();
    readonly Dictionary<ulong,(int,int)> previous=new Dictionary<ulong,(int,int)>();
    PatrolBrain brain;
    FieldPaths grid;
    GameObject marker;
    (int x,int z) cell;
    float patrolTime;
    bool stuck;

    public override void OnNetworkDespawn()
    {
        if(marker) Destroy(marker);
        brain=null;
        previous.Clear();
        stuck=false;
        patrolTime=0;
        base.OnNetworkDespawn();
    }

    static Vector3 Center((int x,int z) p) => new Vector3(p.x+.5f,1,p.z+.5f);

    void LateUpdate()
    {
        if(!Ready) return;
        if(IsServer && brain==null)
        {
            if(!Environment.GetCommandLineArgs().Contains("-fieldPatrol")) return;
            grid=new FieldPaths(run.Layout);
            cell=(-1,-6);
            brain=new PatrolBrain(new PatrolProfile(12,8,12,18,32),cell,(-7,-25));
            patrolPoint.Value=Center(cell);
        }
        if(patrolPoint.Value==Vector3.zero) return;
        if(!marker)
        {
            marker=GameObject.CreatePrimitive(PrimitiveType.Capsule);
            marker.name="Patrol sensor";
            marker.transform.localScale=new Vector3(.45f,.8f,.45f);
            marker.transform.position=patrolPoint.Value;
            var shape=marker.GetComponent<Collider>();
            shape.enabled=false;
            Paint(shape,new Color(1,.12f,.35f));
        }
        if(IsServer && !reading.Value.Complete)
        {
            patrolTime+=Time.deltaTime;
            while(patrolTime>=.4f) { patrolTime-=.4f; SenseAndMove(); }
        }
        marker.transform.position=Vector3.MoveTowards(marker.transform.position,patrolPoint.Value,Time.deltaTime*3);
    }

    void SenseAndMove()
    {
        (int,int)? visible=null, noise=null;
        float near=float.MaxValue, loud=float.MaxValue;
        foreach(var client in NetworkManager.ConnectedClientsList.OrderBy(c=>c.ClientId))
        {
            if(!client.PlayerObject) continue;
            var p=client.PlayerObject.transform.position;
            if(RoomAt(p)<0) continue;
            var to=(Mathf.FloorToInt(p.x),Mathf.FloorToInt(p.z));
            var d=p+Vector3.up-Center(cell);
            var distance=Mathf.Abs(to.Item1-cell.x)+Mathf.Abs(to.Item2-cell.z);
            if(previous.TryGetValue(client.ClientId,out var old) && old!=to && distance<loud)
            { loud=distance; noise=to; }
            previous[client.ClientId]=to;
            if(distance<near && !Physics.RaycastAll(Center(cell),d.normalized,d.magnitude,~0,QueryTriggerInteraction.Ignore)
                .Any(hit=>!hit.collider.GetComponentInParent<CoopPlayerMotor>()))
            { near=distance; visible=to; }
        }
        brain.Step(cell,visible,noise,stuck);
        var door=FindFirstObjectByType<NetworkedDoor>();
        var path=grid.Route(cell,brain.Goal,(x,z)=>door && !door.IsOpen && z==-5 && (x==-1 || x==-2));
        stuck=path==null;
        if(path!=null && path.Count>0) cell=path[0];
        patrolPoint.Value=Center(cell);
    }
}
