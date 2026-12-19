using System;
using UnityEngine;

namespace ContainmentShift.Playground
{
    /// <summary>One asset the Studio staged into the playground. Filled by the editor builder from import.json files.</summary>
    [Serializable]
    public class PlaygroundAsset
    {
        public string id;
        public string displayName;
        public string status;          // lifecycle state as recorded by the Studio, e.g. "experimental"
        public string warnings;        // validation failures shown on screen (never hidden)
        public string source;          // where the Studio exported it from
        public float heightM;
        public GameObject[] lods;      // LOD0 first
        public AnimationClip[] clips;
        public Material material;      // LOD0 material (kept for older catalogs)
        public Material[] lodMaterials; // one per LOD: each LOD has its own UV layout and maps
    }

    public class PlaygroundCatalog : MonoBehaviour
    {
        public PlaygroundAsset[] assets = new PlaygroundAsset[0];
        public Transform[] areaSpawns = new Transform[0];
        public string[] areaNames = new string[0];
        public string buildInfo = "";
    }
}
