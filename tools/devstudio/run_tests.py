"""Fixed test runner used by the local developer (never edited by the model). Imports each given test file and runs every test_* function
and unittest TestCase in it. Exit 0 only if all pass and at least one test ran. Usage: python run_tests.py <file.py> [<file.py> ...]"""
import importlib.util, pathlib, sys, traceback, unittest
ran = failed = 0
for f in sys.argv[1:]:
    p = pathlib.Path(f).resolve(); sys.path.insert(0, str(p.parent))
    spec = importlib.util.spec_from_file_location(p.stem, p); m = importlib.util.module_from_spec(spec)
    try: spec.loader.exec_module(m)
    except Exception: print("IMPORT FAIL", p.name); traceback.print_exc(); failed += 1; continue
    for n in sorted(dir(m)):
        o = getattr(m, n)
        if n.startswith("test_") and callable(o):
            ran += 1
            try: o(); print("PASS", p.name, n)
            except Exception: failed += 1; print("FAIL", p.name, n); traceback.print_exc()
        elif isinstance(o, type) and issubclass(o, unittest.TestCase) and o is not unittest.TestCase:
            r = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromTestCase(o)); ran += r.testsRun; failed += len(r.failures) + len(r.errors)
print("RAN %d FAILED %d" % (ran, failed)); sys.exit(0 if ran and not failed else 1)
