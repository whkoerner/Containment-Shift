using System; using System.Diagnostics; using System.Linq; using System.Reflection; using NUnit.Framework;
// Minimal reflection runner so the suite runs without a test adapter or network access.
static class RunTests { static int Main() {
  int pass = 0, fail = 0;
  foreach (var t in new[] { typeof(ContainmentShift.ProcGen.Tests.ProcGenTests), typeof(ContainmentShift.ProcGen.Tests.ManifestSyncTests) })
  foreach (var m in t.GetMethods().Where(m => m.GetCustomAttribute<TestAttribute>() != null)) {
    var sw = Stopwatch.StartNew();
    try { m.Invoke(Activator.CreateInstance(t), null); pass++; Console.WriteLine($"PASS {m.Name} ({sw.ElapsedMilliseconds} ms)"); }
    catch (Exception e) { fail++; Console.WriteLine($"FAIL {m.Name} :: {(e.InnerException ?? e).Message}"); } }
  Console.WriteLine($"{pass} passed, {fail} failed"); return fail; } }
