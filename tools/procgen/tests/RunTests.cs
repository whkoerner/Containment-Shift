using System;
using System.Diagnostics;
using System.Linq;
using System.Reflection;
using NUnit.Framework;

// Runs the same EditMode test methods under plain .NET without a test adapter.
static class RunTests
{
    static int Main()
    {
        int pass = 0, fail = 0;
        var tests = typeof(ContainmentShift.ProcGen.Tests.ProcGenTests).Assembly.GetTypes()
            .SelectMany(type => type.GetMethods().Where(method => method.DeclaringType == type &&
                method.GetCustomAttribute<TestAttribute>() != null))
            .OrderBy(method => method.DeclaringType.FullName, StringComparer.Ordinal)
            .ThenBy(method => method.Name, StringComparer.Ordinal);
        foreach (var method in tests)
        {
            var timer = Stopwatch.StartNew();
            try
            {
                method.Invoke(Activator.CreateInstance(method.DeclaringType), null);
                pass++;
                Console.WriteLine($"PASS {method.Name} ({timer.ElapsedMilliseconds} ms)");
            }
            catch (Exception error)
            {
                fail++;
                Console.WriteLine($"FAIL {method.Name} :: {error.InnerException ?? error}");
            }
        }
        Console.WriteLine($"{pass} passed, {fail} failed");
        return fail == 0 ? 0 : 1;
    }
}
