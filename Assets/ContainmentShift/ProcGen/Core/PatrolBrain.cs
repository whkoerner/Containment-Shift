using System;

namespace ContainmentShift.ProcGen
{
    public enum AlertState { Patrol, Investigate, Search, Pursue, Return }

    public sealed class PatrolProfile
    {
        public readonly int Hearing, Vision, SearchTicks, MemoryTicks, Leash;
        public PatrolProfile(int hearing=12,int vision=8,int searchTicks=20,int memoryTicks=12,int leash=25)
        {
            if (hearing<0 || vision<0 || searchTicks<1 || memoryTicks<1 || leash<1)
                throw new ArgumentOutOfRangeException();
            Hearing=hearing; Vision=vision; SearchTicks=searchTicks; MemoryTicks=memoryTicks; Leash=leash;
        }
    }

    // Host supplies a visible target after occlusion and a single sound event per fixed tick.
    // Grid distances in metres. Pathfinding, locomotion and contact responses are external.
    public sealed class PatrolBrain
    {
        readonly PatrolProfile profile;
        readonly (int x,int z)[] patrol;
        int waypoint, remaining;
        public AlertState State { get; private set; }
        public (int x,int z) Goal { get; private set; }
        public bool InContact { get; private set; }

        public PatrolBrain(PatrolProfile profile, params (int x,int z)[] patrol)
        {
            this.profile=profile ?? throw new ArgumentNullException(nameof(profile));
            if (patrol==null || patrol.Length==0) throw new ArgumentException(nameof(patrol));
            this.patrol=((int,int)[])patrol.Clone();
            Goal=patrol[0];
            foreach(var p in patrol)
                if (Distance(Goal,p)>profile.Leash) throw new ArgumentException(nameof(patrol));
        }

        static long Distance((int x,int z) a,(int x,int z) b) =>
            Math.Abs((long)a.x-b.x)+Math.Abs((long)a.z-b.z);

        public void Step((int x,int z) here, (int x,int z)? visible=null,
                         (int x,int z)? sound=null, bool blocked=false)
        {
            InContact=false;
            var home=patrol[0];
            if (Distance(here,home)>profile.Leash || blocked || State==AlertState.Return)
            {
                Goal=home;
                waypoint=0;
                State=here==home ? AlertState.Patrol : AlertState.Return;
                return;
            }
            if (visible.HasValue && Distance(here,visible.Value)<=profile.Vision &&
                Distance(home,visible.Value)<=profile.Leash)
            {
                State=AlertState.Pursue;
                Goal=visible.Value;
                InContact=Distance(here,Goal)<=1;
                remaining=profile.MemoryTicks;
                return;
            }
            if (sound.HasValue && Distance(here,sound.Value)<=profile.Hearing &&
                Distance(home,sound.Value)<=profile.Leash)
            {
                State=AlertState.Investigate;
                Goal=sound.Value;
                remaining=profile.MemoryTicks;
                return;
            }
            if (State==AlertState.Patrol)
            {
                if (here==Goal) Goal=patrol[waypoint=(waypoint+1)%patrol.Length];
            }
            else if (State==AlertState.Search)
            {
                if (--remaining==0) { State=AlertState.Return; Goal=home; }
            }
            else if (here==Goal || --remaining==0)
            {
                State=AlertState.Search;
                Goal=here;
                remaining=profile.SearchTicks;
            }
        }
    }
}
