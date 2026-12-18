using System; using System.Linq; using System.Reflection; using System.Diagnostics; using NUnit.Framework; using ContainmentShift.Door;
class Run { static int Main() {
 int pass=0, fail=0; var t=typeof(ContainmentShift.Door.Tests.DoorModelTests);
 foreach (var m in t.GetMethods().Where(m=>m.GetCustomAttribute<TestAttribute>()!=null)) {
  try { m.Invoke(Activator.CreateInstance(t),null); pass++; Console.WriteLine("PASS "+m.Name); }
  catch(Exception e){ fail++; Console.WriteLine("FAIL "+m.Name+" :: "+(e.InnerException??e).Message); } }
 var dm=new DoorModel(false,0); var w=Stopwatch.StartNew(); const int N=10_000_000; for(int i=0;i<N;i++) dm.TryToggle(dm.Revision, i, 1f, 3.5f, true); w.Stop();
 Console.WriteLine($"perf: {N:N0} TryToggle calls in {w.ElapsedMilliseconds} ms ({w.Elapsed.TotalMilliseconds*1e6/N:F1} ns/call), revision {dm.Revision}");
 Console.WriteLine($"{pass} passed, {fail} failed"); return fail; } }
