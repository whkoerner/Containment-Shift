using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using ContainmentShift.ProcGen;

// Usage: dotnet run -c Release -- [seedsPerArchetype=1000] [masterSeed=1] [markdownPath] [hashPath] [qaJsonPath]
// Replay: dotnet run -c Release -- --case archetype facilitySeed qaJsonPath
// Seeds are derived from the master seed through the region/facility hierarchy, so a sweep is itself reproducible.
public static class Sweep
{
    public static int Main(string[] args)
    {
        if (args.Length > 0 && (args[0] == "--world-demo" || args[0] == "--world-benchmark"))
            return WorldGenDemo.Run(args);
        bool replay = args.Length > 0 && args[0] == "--case";
        int count = 1000;
        if ((replay && args.Length != 4) || (!replay && (args.Length > 5 ||
            (args.Length > 0 && (!int.TryParse(args[0], out count) || count <= 0)))))
        {
            Console.Error.WriteLine("Use [positive count] [master seed] [Markdown path] [hash path] [QA JSON path], or --case <archetype> <facility seed> <QA JSON path>.");
            return 2;
        }
        if (replay) count = 1;
        ulong master = !replay && args.Length > 1 ? Seeds.ParseMasterSeed(args[1]) : 1UL;
        ulong caseSeed = replay ? Seeds.ParseMasterSeed(args[2]) : 0;
        string reportPath = !replay && args.Length > 2 ? args[2] : null;
        string hashPath = !replay && args.Length > 3 ? args[3] : null;
        string qaPath = replay ? args[3] : args.Length > 4 ? args[4] : null;
        var hashes = new System.Text.StringBuilder();
        ContentCatalog cat = DefaultCatalog.Create();
        List<string> catErrors = cat.Validate();
        if (catErrors.Count > 0) { Console.WriteLine("catalog invalid: " + string.Join("; ", catErrors)); return 2; }

        var facilities = cat.Facilities.Where(fac => !replay || fac.Id == args[1]).ToArray();
        if (facilities.Length == 0)
        {
            Console.Error.WriteLine("Unknown facility archetype: " + args[1]);
            return 2;
        }
        var qa = qaPath == null ? null : new ServiceQaReport(qaPath);

        var md = new System.Text.StringBuilder();
        md.Append("## ProcGen sweep\n\n- generator ").Append(FacilityGenerator.Version).Append(", ").Append(cat.Version).Append(" ").Append(Seeds.Hex(cat.Hash()))
          .Append(replay ? "\n- facility seed " + Seeds.Hex(caseSeed) : "\n- master seed " + Seeds.Hex(master) + ", " + count + " seeds per archetype")
          .Append("\n- runtime: ")
          .Append(System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription).Append(" on ")
          .Append(System.Runtime.InteropServices.RuntimeInformation.OSDescription).Append(", plain .NET, not Unity\n\n");
        int problems = 0;
        foreach (FacilityArchetype fac in facilities)
        {
            var rep = new VarietyReport { Archetype = fac.Id };
            var serviceStats = qa == null ? null : new ServiceQaReport.Results();
            int nondeterministic = 0, roundTripFail = 0;
            for (int i = 0; i < count; i++)
            {
                int? reportIndex = replay ? (int?)null : i;
                ulong seed = replay ? caseSeed : SeedTree.Facility(SeedTree.Region(master, i % 1000 - 500, i / 1000), (ulong)i);
                var sw = Stopwatch.StartNew();
                GenerationResult res = FacilityGenerator.Generate(cat, fac.Id, seed);
                sw.Stop();
                rep.Seeds++;
                rep.Millis.Add(sw.Elapsed.TotalMilliseconds);
                rep.Attempts.Add(res.AttemptsUsed);
                if (!res.Success)
                {
                    string reason = res.RejectedReasons.LastOrDefault() ?? "No layout returned";
                    hashes.Append(fac.Id).Append(' ').Append(Seeds.Hex(seed)).Append(" FAILED\n");
                    rep.Failed++;
                    rep.FailingSeeds.Add(Seeds.Hex(seed) + " (" + reason + ")");
                    qa?.AddFailure(fac.Id, reportIndex, seed, "generation", reason);
                    continue;
                }
                rep.Succeeded++;
                if (res.FallbackUsed) rep.FallbackUsed++;
                string text = Manifest.Serialize(res.Layout);
                ulong manifestHash = Manifest.Hash(text);
                hashes.Append(fac.Id).Append(' ').Append(Seeds.Hex(seed)).Append(' ').Append(Seeds.Hex(manifestHash)).Append(' ').Append(res.Layout.Rooms.Count).Append(' ').Append(res.AttemptsUsed).Append('\n');
                if (i % 10 == 0)
                {
                    var repeated = FacilityGenerator.Generate(cat, fac.Id, seed);
                    if (!repeated.Success || Manifest.Serialize(repeated.Layout) != text)
                    {
                        nondeterministic++;
                        rep.FailingSeeds.Add(Seeds.Hex(seed) + " (nondeterministic)");
                        qa?.AddFailure(fac.Id, reportIndex, seed, "determinism", "Repeated generation diverged", Seeds.Hex(manifestHash));
                    }
                }
                FacilityLayout parsed = Manifest.Parse(text);
                var issues = LayoutValidator.Validate(parsed, cat);
                if (Manifest.Serialize(parsed) != text || issues.Count > 0)
                {
                    roundTripFail++;
                    rep.FailingSeeds.Add(Seeds.Hex(seed) + " (manifest round trip)");
                    qa?.AddFailure(fac.Id, reportIndex, seed, "round_trip",
                        issues.Count > 0 ? string.Join(", ", issues) : "Round-trip text diverged", Seeds.Hex(manifestHash));
                }
                rep.Features.Add(LayoutMetrics.Measure(res.Layout, cat));
                qa?.AddLayout(serviceStats, res.Layout, reportIndex, manifestHash);
            }
            md.Append(rep.ToMarkdown());
            md.Append("- determinism re-checks (every 10th seed): ").Append(count / 10 + (count % 10 > 0 ? 1 : 0)).Append(", mismatches ").Append(nondeterministic)
              .Append("; manifest round-trip + re-validation failures: ").Append(roundTripFail).Append("\n\n");
            qa?.Complete(serviceStats, rep, nondeterministic, roundTripFail);
            problems += rep.Failed + nondeterministic + roundTripFail;
            Console.Error.WriteLine(fac.Id + ": done");
        }
        string output = md.ToString();
        Console.WriteLine(output);
        if (reportPath != null && reportPath != "-") File.WriteAllText(reportPath, output);
        if (hashPath != null && hashPath != "-") File.WriteAllText(hashPath, hashes.ToString());
        qa?.Write(cat, master, count, replay ? Seeds.Hex(caseSeed) : null);
        return problems == 0 && (qa == null || qa.FailureCount == 0) ? 0 : 1;
    }
}
