"""Local test-authoring experiment. No model code, file names or commands are executed."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
PG = ROOT / 'Assets/ContainmentShift/ProcGen'
SCHEMA = {'type': 'object', 'properties': {
    'index': {'type': 'integer', 'minimum': 0, 'maximum': 9999},
    'wait': {'type': 'integer', 'minimum': 8, 'maximum': 60}},
    'required': ['index', 'wait'], 'additionalProperties': False}
TASK = 'Design a regression case for an overheated pump annex. Choose a facility index and seconds to wait before bypass. Return only index and wait.'
TEMPLATE = """using System;
using System.IO;
using ContainmentShift.ProcGen;
var profile = ProcGenProfile.LoadDefault(File.ReadAllText("profile.json"));
var game = ShiftSession.Start(INDEXUL, profile);
void Require(bool ok) { if (!ok) throw new Exception("Shift regression"); }
void Reach(int room) {
    for(int i=0; i<128 && game.Room!=room; ++i) Require(game.Walk(game.Next(room)));
    Require(game.Room==room);
}
for(int i=0; i<WAIT; ++i) game.Wait();
Require(game.State.ProcessTripped && !game.Extract());
foreach(var action in new[]{CoolingIntent.OpenBypass, CoolingIntent.ResetProcess}) {
    Reach(game.Target(action));
    if(action==CoolingIntent.ResetProcess) for(int i=0; i<5; i++) game.Wait();
    Require(game.Use(action)==CoolingCommandResult.Applied);
}
Reach(game.Exit);
Require(game.Extract() && !game.Extract());
Console.WriteLine("SHIFT_PASS " + game.Seed);
"""


def render(case):
    if not isinstance(case, dict) or set(case) != {'index', 'wait'}:
        raise ValueError('expected index and wait')
    for key, field in SCHEMA['properties'].items():
        v = case[key]
        if type(v) is not int or not field['minimum'] <= v <= field['maximum']:
            raise ValueError('invalid ' + key)
    return TEMPLATE.replace('INDEX', str(case['index'])).replace('WAIT', str(case['wait']))


def propose(model, feedback, timeout):
    context = (PG / 'Core/ShiftSession.cs').read_text()
    body = dict(model=model, stream=False, format=SCHEMA, keep_alive=0,
                messages=[dict(role='user', content=TASK + '\n' + context + '\n' + feedback)])
    req = urllib.request.Request('http://127.0.0.1:11435/api/chat', json.dumps(body).encode(),
                                 {'Content-Type': 'application/json'})
    class LocalOnly(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            raise ValueError('redirect refused')
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), LocalOnly())
    with client.open(req, timeout=timeout) as response:
        return json.loads(json.load(response)['message']['content'])


def execute(source, remaining):
    with tempfile.TemporaryDirectory() as directory:
        d = Path(directory)
        for f in (PG / 'Core').glob('*.cs'):
            shutil.copyfile(f, d / f.name)
        shutil.copyfile(PG / 'Unity/Resources/ProcGen/CS_ProcGen_Profile_v1.json', d / 'profile.json')
        (d / 'Program.cs').write_text(source)
        (d / 'Trial.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
            '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType>'
            '</PropertyGroup></Project>')
        (d / 'NuGet.Config').write_text('<configuration><packageSources><clear/></packageSources></configuration>')
        for args in (['build', '--disable-build-servers', '-v:q'], ['bin/Debug/net8.0/Trial.dll']):
            p = subprocess.run(['dotnet', *args], cwd=d, timeout=remaining(), capture_output=True,
                               text=True, env=dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT='1'))
            if p.returncode:
                raise RuntimeError((p.stdout + p.stderr)[-1200:].replace(str(d), '<trial>'))
        if not p.stdout.startswith('SHIFT_PASS '):
            raise RuntimeError('missing result marker')
        return p.stdout.strip()


def run(folder, model, seconds, ask=propose, check=execute):
    start = time.monotonic()
    folder.mkdir(parents=True, exist_ok=False)
    report = dict(model=model, budget_s=seconds, attempts=[], status='started')

    def remaining():
        left = seconds - (time.monotonic() - start)
        if left <= 0:
            raise TimeoutError('budget exhausted')
        return left

    def save():
        report['elapsed_s'] = round(time.monotonic() - start, 3)
        tmp = folder / 'report.tmp'
        tmp.write_text(json.dumps(report, indent=2))
        tmp.replace(folder / 'report.json')

    feedback = ''
    save()
    for i in range(2):
        entry = {'attempt': i + 1}
        report['attempts'].append(entry)
        try:
            case = ask(model, feedback, remaining())
            code = render(case)
            entry['case'] = case
            (folder / f'case-{i+1}.cs.txt').write_text(code)
            save()
            entry['result'] = check(code, remaining)
            remaining()
            report['status'] = 'passed'
            save()
            return True
        except (ValueError, KeyError, TypeError) as error:
            feedback = 'Previous proposal rejected. Use integers within the schema.'
            entry['error'] = str(error)[:300]
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
            entry['error'] = str(error)[:1200]
            break  # do not change the seed to hide a regression
        save()
    report['status'] = 'failed'
    save()
    return False


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--seconds', type=int, default=120)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--fixture', action='store_true')
    mode.add_argument('--approve-local', action='store_true')
    a = parser.parse_args()
    if not 1 <= a.seconds <= 600:
        parser.error('budget must be 1 to 600 seconds')
    ok = run(a.output, 'fixture', a.seconds, lambda *_: {'index': 27, 'wait': 10}) if a.fixture else run(
        a.output, 'qwen3.5:9b', a.seconds)
    raise SystemExit(0 if ok else 1)
