using System;
using System.Collections.Generic;

namespace ContainmentShift.ProcGen
{
    // Single deck only. Use generated door spans, never infer a portal from adjacent rooms.
    public sealed class FieldPaths
    {
        readonly Dictionary<(int x,int z),int> floor = new Dictionary<(int,int),int>();
        readonly HashSet<((int,int),(int,int))> portals = new HashSet<((int,int),(int,int))>();
        static readonly (int x,int z)[] Steps = {(0,-1),(1,0),(0,1),(-1,0)};

        public FieldPaths(FacilityLayout layout)
        {
            if (layout.FloorCount != 1) throw new ArgumentException("Expected a single deck.");
            foreach (Room room in layout.Rooms)
                for (int x=0; x<room.Rect.W; x++)
                    for (int z=0; z<room.Rect.D; z++)
                        if (!Cell.Blocks(room.CellAt(x,z))) floor.Add((room.Rect.X+x,room.Rect.Z+z),room.Id);
            foreach (var link in layout.Connections)
            {
                if (link.Kind != ConnectionKind.Door) continue;
                for (int t=link.Start;t<link.Start+link.Width;t++)
                {
                    var a=link.AlongZ ? (link.Line-1,t) : (t,link.Line-1);
                    var b=link.AlongZ ? (link.Line,t) : (t,link.Line);
                    portals.Add((a,b));
                    portals.Add((b,a));
                }
            }
        }

        public List<(int x,int z)> Route((int x,int z) start, (int x,int z) goal,
            Func<int,int,bool> obstructed=null)
        {
            if (!floor.ContainsKey(start) || !floor.ContainsKey(goal)) return null;
            var prev = new Dictionary<(int,int),(int,int)> { [start]=start };
            var queue = new Queue<(int x,int z)>();
            queue.Enqueue(start);
            while(queue.Count>0)
            {
                var a=queue.Dequeue();
                if(a==goal)
                {
                    var path=new List<(int,int)>();
                    while(a!=start) { path.Add(a); a=prev[a]; }
                    path.Reverse();
                    return path;
                }
                foreach(var step in Steps)
                {
                    var b=(a.x+step.x,a.z+step.z);
                    if(prev.ContainsKey(b) || !floor.TryGetValue(b,out int room) ||
                       (room!=floor[a] && !portals.Contains((a,b))) ||
                       (obstructed!=null && obstructed(b.Item1,b.Item2))) continue;
                    prev.Add(b,a);
                    queue.Enqueue(b);
                }
            }
            return null;
        }
    }
}
