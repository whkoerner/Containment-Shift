using UnityEngine;

namespace ContainmentShift.Grab
{
    /// <summary>Authored prop positions in Annex_GrabTest.unity, shared by the scene builder and the scripted tests.</summary>
    public static class GrabTestLayout
    {
        public const string SceneName = "Annex_GrabTest";
        public static readonly Vector3 CrateA = new Vector3(0f, 0.25f, 3f);          // 2 kg
        public static readonly Vector3 CrateB = new Vector3(2f, 0.3f, 3f);           // 4 kg, contested
        public static readonly Vector3 ToolboxC = new Vector3(-2f, 0.175f, 3f);      // 8 kg, behind the obstruction pillar
        public static readonly Vector3 PipeD = new Vector3(4f, 0.1f, 3f);            // 12 kg
        public static readonly Vector3 GeneratorE = new Vector3(-4.5f, 0.5f, 3f);    // 40 kg, too heavy
        public static readonly Vector3 PedestalCrateF = new Vector3(7f, 1.45f, 3f);  // 2 kg at eye height (input test)
        public static readonly Vector3 PassageCentre = new Vector3(0f, 0f, 8f);      // 1.2 m gap in a wall
        public static readonly Vector3 BinCentre = new Vector3(0f, 0f, 11f);         // drop target
    }
}
