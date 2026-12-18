using System;
using UnityEngine;

namespace ContainmentShift.ProcGen
{
    public static class ProcGenProfileAsset
    {
        public static ProcGenProfile LoadDefault()
        {
            var asset = Resources.Load<TextAsset>("ProcGen/CS_ProcGen_Profile_v1");
            if (asset == null)
                throw new InvalidOperationException("The shipped ProcGen profile asset is missing.");
            return ProcGenProfile.LoadDefault(asset.text);
        }
    }
}
