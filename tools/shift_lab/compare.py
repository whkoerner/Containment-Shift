"""Replay one reviewed change in a temporary checkout. Inputs never select code or paths."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FIX = '50e86b5fbbeb48d8be28c0cbbe6ad7e804f8d02f'
TEST = 'ResearchLab15RemainsTraversableWithScrapValveOnAisle'
CASE = {'case': 'research_wing', 'index': 15, 'patch': 'nonblocking_loot'}


def classify(log):
    advice = {'CS1503': 'argument type mismatch, check the API overload',
              'CS0246': 'unresolved type or namespace, check assembly references',
              'CS0103': 'unknown name, check declaration and scope'}
    return {code: advice.get(code, 'manual compiler review')
            for code in sorted(set(re.findall(r'error (CS[0-9]{4})\b', log)))}


def validate(case):
    if case != CASE or type(case.get('index')) is not int:
        raise ValueError('unapproved proposal')


def compare(case, nunit):
    validate(case)
    dll = nunit.resolve(strict=True)
    if dll.name != 'nunit.framework.dll' or any(c in str(dll) for c in ';,$%'):
        raise ValueError('operator must supply trusted NUnit')
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / 'replay'
        def git(*args):
            subprocess.run(['git', 'worktree', *args], cwd=ROOT, check=True, timeout=90)
        git('add', '--detach', str(root), FIX)
        try:
            path = root / 'Assets/ContainmentShift/ProcGen/Core/PreviewCollision.cs'
            source = path.read_text()
            key = 'kind == ItemKind.Equipment'
            if source.count(key) != 1:
                raise RuntimeError('fixture drift')
            results = {}
            for phase, text in [('before', source.replace(key, 'kind == ItemKind.Loot || '+key)),
                                ('after', source)]:
                path.write_text(text)
                proc = subprocess.run(['dotnet', 'run', '--project', 'tools/procgen/tests',
                                       '-c', 'Release', '-p:NUnitDll='+str(dll)],
                                      cwd=root, capture_output=True, text=True, timeout=120)
                out = proc.stdout + proc.stderr
                failures = re.findall(r'^FAIL (\w+)', out, re.M)
                results[phase] = dict(exit=proc.returncode, errors=classify(out), failures=failures,
                                      passed=len(re.findall(r'^PASS ', out, re.M)),
                                      cleared='PASS '+TEST+' (' in out)
            a, b = results.values()
            ok = (a['exit']==1 and a['failures']==[TEST] and a['passed']==35 and not a['errors']
                  and b['exit']==0 and not b['failures'] and b['passed']==36 and b['cleared'] and not b['errors'])
            return dict(commit=FIX, proposal=case, results=results, verified=ok)
        finally:
            git('remove', '--force', str(root))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--proposal', required=True, type=json.loads)
    parser.add_argument('--trusted-nunit', type=Path, required=True)
    parser.add_argument('--approved-replay', action='store_true', required=True)
    args = parser.parse_args()
    report = compare(args.proposal, args.trusted_nunit)
    print(json.dumps(report))
    raise SystemExit(0 if report['verified'] else 1)
