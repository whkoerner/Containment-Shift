using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using ContainmentShift.ProcGen;

// Usage: dotnet run -c Release -- [seedsPerArchetype=1000] [masterSeed=1] [reportPath]
// Seeds are derived from the master seed through the region/facility hierarchy, so a sweep is itself reproducible.
public static class Sweep
{
    public static int Main(string[] args)
    {
        int count = args.Length > 0 ? int.Parse(args[0]) : 1000;
        ulong master = args.Length > 1 ? Seeds.ParseMasterSeed(args[1]) : 1UL;
        string reportPath = args.Length > 2 ? args[2] : null;
        string hashPath = args.Length > 3 ? args[3] : null;   // same format as the Unity Editor tool, for cross-runtime diffing
        var hashes = new System.Text.StringBuilder();
        ContentCatalog cat = DefaultCatalog.Create();
        List<string> catErrors = cat.Validate();
        if (catErrors.Count > 0) { Console.WriteLine("catalog invalid: " + string.Join("; ", catErrors)); return 2; }

        var md = new System.Text.StringBuilder();
        md.Append("## ProcGen sweep\n\n- generator ").Append(FacilityGenerator.Version).Append(", ").Append(cat.Version).Append(" ").Append(Seeds.Hex(cat.Hash()))
          .Append("\n- master seed ").Append(Seeds.Hex(master)).Append(", ").Append(count).Append(" seeds per archetype\n- runtime: ")
          .Append(System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription).Append(" on ")
          .Append(System.Runtime.InteropServices.RuntimeInformation.OSDescription).Append(", plain .NET, not Unity\n\n");
        int problems = 0;
        foreach (FacilityArchetype fac in cat.Facilities)
        {
            var rep = new VarietyReport { Archetype = fac.Id };
            int nondeterministic = 0, roundTripFail = 0;
            for (int i = 0; i < count; i++)
            {
                ulong seed = SeedTree.Facility(SeedTree.Region(master, i % 1000 - 500, i / 1000), (ulong)i);
                var sw = Stopwatch.StartNew();
                GenerationResult res = FacilityGenerator.Generate(cat, fac.Id, seed);
                sw.Stop();
                rep.Seeds++;
                rep.Millis.Add(sw.Elapsed.TotalMilliseconds);
                rep.Attempts.Add(res.AttemptsUsed);
                if (!res.Success) { hashes.Append(fac.Id).Append(' ').Append(Seeds.Hex(seed)).Append(" FAILED\n"); rep.Failed++; rep.FailingSeeds.Add(Seeds.Hex(seed) + " (" + res.RejectedReasons.LastOrDefault() + ")"); continue; }
                rep.Succeeded++;
                if (res.FallbackUsed) rep.FallbackUsed++;
                string text = Manifest.Serialize(res.Layout);
                hashes.Append(fac.Id).Append(' ').Append(Seeds.Hex(seed)).Append(' ').Append(Seeds.Hex(Manifest.Hash(text))).Append(' ').Append(res.Layout.Rooms.Count).Append(' ').Append(res.AttemptsUsed).Append('\n');
                if (i % 10 == 0)
                {
                    string again = Manifest.Serialize(FacilityGenerator.Generate(cat, fac.Id, seed).Layout);
                    if (again != text) { nondeterministic++; rep.FailingSeeds.Add(Seeds.Hex(seed) + " (nondeterministic)"); }
                }
                FacilityLayout parsed = Manifest.Parse(text);
                if (Manifest.Serialize(parsed) != text || LayoutValidator.Validate(parsed, cat).Count > 0) { roundTripFail++; rep.FailingSeeds.Add(Seeds.Hex(seed) + " (manifest round trip)"); }
                rep.Features.Add(LayoutMetrics.Measure(res.Layout, cat));
            }
            md.Append(rep.ToMarkdown());
            md.Append("- determinism re-checks (every 10th seed): ").Append(count / 10 + (count % 10 > 0 ? 1 : 0)).Append(", mismatches ").Append(nondeterministic)
              .Append("; manifest round-trip + re-validation failures: ").Append(roundTripFail).Append("\n\n");
            problems += rep.Failed + nondeterministic + roundTripFail;
            Console.Error.WriteLine(fac.Id + ": done");
        }
        string output = md.ToString();
        Console.WriteLine(output);
        if (reportPath != null && reportPath != "-") File.WriteAllText(reportPath, output);
        if (hashPath != null) File.WriteAllText(hashPath, hashes.ToString());
        return problems == 0 ? 0 : 1;
    }
}
