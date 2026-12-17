using System;
using UnityEditor;
using UnityEditor.Build.Reporting;

public static class AnnexQaBuild
{
    public static void Build()
    {
        if (UnityEngine.Application.unityVersion != "6000.6.7f1")
            throw new InvalidOperationException("Unexpected Unity version: " + UnityEngine.Application.unityVersion);

        BuildReport result = BuildPipeline.BuildPlayer(new BuildPlayerOptions
        {
            scenes = new[] { "Assets/ContainmentShift/Scenes/Annex_Greybox.unity" },
            locationPathName = "build/Annex/Annex.x86_64",
            target = BuildTarget.StandaloneLinux64,
            options = BuildOptions.Development
        });
        if (result.summary.result != BuildResult.Succeeded)
            throw new InvalidOperationException("Annex build failed: " + result.summary.result);
    }
}
