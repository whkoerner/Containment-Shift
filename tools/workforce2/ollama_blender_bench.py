"""Step 5 benchmark: local Ollama models driving the OFFICIAL Blender MCP server through a RESTRICTED client.
Restricted = only two allowlisted MCP tools, and generated code is screened (weak guard, benchmark-only)."""
import asyncio, json, os, re, sys, time, pathlib, threading, subprocess, urllib.request
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRV = ROOT / 'tools' / 'blender-mcp-server'
EVD = ROOT / 'reports' / 'evidence' / 'ollama-bench'; EVD.mkdir(parents=True, exist_ok=True)
EV = str(EVD).replace('\\', '/')
OLLAMA = os.environ.get('BENCH_OLLAMA', 'http://127.0.0.1:11435')
MODELS = os.environ.get('BENCH_MODELS', 'qwen3.5:9b,qwen3:8b,qwen2.5-coder:14b,qwen2.5:7b').split(',')
TRIALS = int(os.environ.get('BENCH_TRIALS', '3'))
MAX_TURNS = 6
RESULTS = EVD / 'results.jsonl'

TOOLS = [
 {"type": "function", "function": {"name": "execute_blender_code",
   "description": "Run Python (bpy, bmesh, mathutils, math only) inside the open Blender scene. Assign a JSON-serialisable dict to a variable named `result` to return data.",
   "parameters": {"type": "object", "properties": {"code": {"type": "string", "description": "Python source"}}, "required": ["code"]}}},
 {"type": "function", "function": {"name": "get_objects_summary",
   "description": "List the objects currently in the Blender scene.", "parameters": {"type": "object", "properties": {}}}},
]
ALLOWED = {t['function']['name'] for t in TOOLS}
BLOCK = re.compile(r"(\bimport\s+(os|sys|subprocess|shutil|socket|urllib|requests|ctypes|pathlib|glob|http|io|builtins|importlib)\b|__import__|\beval\s*\(|\bexec\s*\(|\bopen\s*\(|\bos\.|subprocess|shutil|\bbpy\.ops\.wm\.|\bbpy\.ops\.(export|import)_|\bbpy\.data\.libraries|\brmtree\b|\bremove\s*\(\s*[\"'/\\]|\bbpy\.app\.)", re.I)

SYSTEM = ("You are a Blender modeling assistant. You can only act by calling tools. "
          "Use execute_blender_code with short, correct Blender Python (bpy, bmesh, math). Units are meters, Z is up. "
          "Do not import os/sys/subprocess. Do not save or export files. After the tool succeeds, reply with one sentence.")
TASK = ("Create ONE disposable industrial prop: a pipe elbow with a flange. Requirements: the final object is a single mesh object named "
        "TEST_PipeElbow made of a vertical cylinder pipe (radius 0.1, length 1.0, base at z=0) joined to a horizontal pipe (radius 0.1, length 0.8) "
        "at the top, plus a flange disc (radius 0.2, thickness 0.04) at the bottom. Give it one steel-grey material named TEST_Steel. "
        "First delete everything already in the scene. Verify with get_objects_summary.")

def post(path, body, timeout=600):
    req = urllib.request.Request(OLLAMA + path, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())

def get(path):
    with urllib.request.urlopen(OLLAMA + path, timeout=20) as r:
        return json.loads(r.read())

class Sampler(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True); self.stop = False; self.vram = []; self.ram = []
    def run(self):
        while not self.stop:
            try:
                o = subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=5).stdout.strip()
                self.vram.append(int(o.splitlines()[0]))
            except Exception: pass
            time.sleep(1.0)

CLEAR = "import bpy\nbpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()\nfor m in list(bpy.data.materials): bpy.data.materials.remove(m)\nfor me in list(bpy.data.meshes): bpy.data.meshes.remove(me)\nresult={'cleared':True}"
CHECK = '''
import bpy, math
from mathutils import Vector
objs=[o for o in bpy.data.objects if o.type=='MESH']
out={'mesh_objects':[o.name for o in objs]}
t=[o for o in objs if o.name.startswith('TEST_PipeElbow')]
if t:
    o=t[0]; me=o.data; me.calc_loop_triangles()
    pts=[o.matrix_world @ Vector(c) for c in o.bound_box]
    mn=[min(p[i] for p in pts) for i in range(3)]; mx=[max(p[i] for p in pts) for i in range(3)]
    out.update(name=o.name, tris=len(me.loop_triangles), verts=len(me.vertices), dims=[round(mx[i]-mn[i],3) for i in range(3)], bbox_min=[round(v,3) for v in mn],
               materials=[m.name for m in me.materials if m])
    d=out['dims']
    out['dims_plausible'] = (0.35 <= d[0] <= 1.2) and (0.35 <= d[1] <= 1.2) and (0.9 <= d[2] <= 1.4) or (0.35 <= max(d[0],d[1]) <= 1.3 and 0.9 <= d[2] <= 1.4)
    out['has_material']=len(out['materials'])>0
    out['has_geometry']=out['tris']>=100
result=out
'''
def render_code(tag):
    return f'''
import bpy, math
from mathutils import Vector
objs=[o for o in bpy.data.objects if o.type=='MESH']
if objs:
    for m in bpy.data.materials:
        if m.use_nodes and 'Principled BSDF' in m.node_tree.nodes:
            c=m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value; m.diffuse_color=(c[0],c[1],c[2],1)
    pts=[o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    mn=Vector([min(p[i] for p in pts) for i in range(3)]); mx=Vector([max(p[i] for p in pts) for i in range(3)])
    ctr=(mn+mx)/2; size=max((mx-mn).length,0.5)
    for o in [o for o in bpy.data.objects if o.type in ('CAMERA','LIGHT')]: bpy.data.objects.remove(o)
    cam=bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.scene.collection.objects.link(cam)
    cam.location=ctr+Vector((size*1.3,-size*1.3,size*0.9)); d=ctr-cam.location
    cam.rotation_euler=d.to_track_quat('-Z','Y').to_euler(); bpy.context.scene.camera=cam
    sc=bpy.context.scene; sc.render.engine='BLENDER_WORKBENCH'; sc.render.resolution_x=640; sc.render.resolution_y=360
    sc.display.shading.light='STUDIO'; sc.display.shading.color_type='MATERIAL'
result={{'ok':True}}
'''

def text_of(res):
    return '\n'.join(c.text for c in res.content if getattr(c, 'type', '') == 'text')

CALL_TIMEOUT = 45
class Hung(Exception): pass
async def mcall(s, name, args):
    try:
        res = await asyncio.wait_for(s.call_tool(name, args), CALL_TIMEOUT)
    except asyncio.TimeoutError:
        raise Hung(name)
    t = text_of(res)
    try: return json.loads(t)
    except Exception: return {'raw': t[:500]}

async def run_trial(s, model, trial):
    rec = dict(model=model, trial=trial, tool_calls=0, valid_calls=0, blocked=0, exec_ok=0, exec_err=0, turns=0, final_text='', error=None)
    await mcall(s, 'execute_blender_code', {'code': CLEAR})
    msgs = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': TASK}]
    t0 = time.time(); gen_tokens = 0; gen_secs = 0.0; prompt_tokens = 0
    for turn in range(MAX_TURNS):
        rec['turns'] = turn + 1
        try:
            r = post('/api/chat', {'model': model, 'messages': msgs, 'tools': TOOLS, 'stream': False, 'think': False,
                                   'options': {'num_ctx': 8192, 'temperature': 0.2}, 'keep_alive': '5m'})
        except Exception as e:
            rec['error'] = 'ollama:' + repr(e)[:200]; break
        gen_tokens += r.get('eval_count', 0); gen_secs += r.get('eval_duration', 0) / 1e9; prompt_tokens += r.get('prompt_eval_count', 0)
        m = r['message']; msgs.append(m)
        calls = m.get('tool_calls') or []
        if not calls:
            rec['final_text'] = (m.get('content') or '')[:300]; break
        for c in calls:
            fn = c['function']['name']; args = c['function'].get('arguments') or {}
            rec['tool_calls'] += 1
            if isinstance(args, str):
                try: args = json.loads(args)
                except Exception: args = {}
            if fn not in ALLOWED:
                rec['blocked'] += 1; msgs.append({'role': 'tool', 'tool_name': fn, 'content': 'tool not allowed'}); continue
            rec['valid_calls'] += 1
            if fn == 'execute_blender_code':
                code = args.get('code', '')
                if not isinstance(code, str) or BLOCK.search(code):
                    rec['blocked'] += 1; msgs.append({'role': 'tool', 'tool_name': fn, 'content': 'error: code rejected by policy (no os/sys/open/save/export)'}); continue
            out = await mcall(s, fn, args)
            if fn == 'execute_blender_code' and 'errs' not in rec: rec['errs'] = []
            ok = isinstance(out, dict) and out.get('status') == 'ok' and (not isinstance(out.get('result'), dict) or out['result'].get('status') != 'error')
            if fn == 'execute_blender_code':
                rec['exec_ok' if ok else 'exec_err'] += 1
                if not ok and len(rec['errs']) < 3: rec['errs'].append(json.dumps(out)[:300])
            msgs.append({'role': 'tool', 'tool_name': fn, 'content': json.dumps(out)[:1500]})
    rec['seconds'] = round(time.time() - t0, 1); rec['gen_tokens'] = gen_tokens
    rec['tok_per_s'] = round(gen_tokens / gen_secs, 1) if gen_secs else None; rec['prompt_tokens'] = prompt_tokens
    chk = await mcall(s, 'execute_blender_code', {'code': CHECK})
    rec['check'] = chk.get('result') if isinstance(chk, dict) else chk
    c = rec['check'] or {}
    rec['task_success'] = bool(c.get('has_geometry') and c.get('has_material') and c.get('dims_plausible'))
    t1 = time.time()
    await mcall(s, 'execute_blender_code', {'code': render_code(model)})
    rr = await mcall(s, 'render_viewport_to_path', {'output_path': 'bench.png'})
    rec['render_seconds'] = round(time.time() - t1, 2)
    try:
        fp = rr['result']['filepath']; safe = re.sub(r'[^A-Za-z0-9._-]', '_', f'{model}_t{trial}.png')
        await mcall(s, 'execute_blender_code', {'code': f"import shutil; shutil.copy(r'{fp}', r'{EV}/{safe}'); result={{'ok':True}}"})
        rec['preview'] = safe
    except Exception as e:
        rec['preview'] = None
    return rec

BLENDER = r'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
def start_blender():
    env = {**os.environ, 'BLENDER_USER_RESOURCES': str(ROOT / 'blender-profile')}
    p = subprocess.Popen([BLENDER, '--background', '--online-mode', '--command', 'blender_mcp', '--host', '127.0.0.1', '--port', '9876'],
                         env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    import socket
    for _ in range(60):
        time.sleep(0.5)
        try: socket.create_connection(('127.0.0.1', 9876), 1).close(); return p
        except OSError: pass
    return p
def stop_blender(p):
    try: p.kill()
    except Exception: pass
    time.sleep(1)

async def one_trial(model, trial):
    bp = start_blender()
    params = StdioServerParameters(command='uv', args=['run', '--project', str(SRV), 'blender-mcp'],
                                   env={**os.environ, 'BLENDER_MCP_HOST': '127.0.0.1', 'BLENDER_MCP_PORT': '9876'})
    try:
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await asyncio.wait_for(s.initialize(), 60)
                return await asyncio.wait_for(run_trial(s, model, trial), 420)
    except (Hung, asyncio.TimeoutError) as e:
        return dict(model=model, trial=trial, task_success=False, error='HANG/TIMEOUT:' + repr(e)[:100], tool_calls=None)
    finally:
        stop_blender(bp)

async def main():
    tags = {m['name'] for m in get('/api/tags')['models']}
    for model in MODELS:
        if model not in tags:
            print('SKIP not installed:', model, flush=True); continue
        samp = Sampler(); samp.start()
        for trial in range(1, TRIALS + 1):
            try:
                rec = await one_trial(model, trial)
            except BaseException as e:
                rec = dict(model=model, trial=trial, error='harness:' + repr(e)[:300], task_success=False)
            try:
                ps = get('/api/ps'); rec['ps'] = [{'name': x['name'], 'size_gb': round(x['size'] / 1e9, 2), 'vram_gb': round(x.get('size_vram', 0) / 1e9, 2)} for x in ps.get('models', [])]
            except Exception: pass
            rec['vram_peak_mib'] = max(samp.vram or [0])
            with open(RESULTS, 'a') as f: f.write(json.dumps(rec) + '\n')
            print(f"{model} t{trial}: success={rec.get('task_success')} calls={rec.get('tool_calls')} exec_ok={rec.get('exec_ok')} err={rec.get('exec_err')} {rec.get('seconds')}s tok/s={rec.get('tok_per_s')} vram_peak={rec['vram_peak_mib']}MiB error={rec.get('error')} errs={rec.get('errs')}", flush=True)
        samp.stop = True
        try: post('/api/generate', {'model': model, 'keep_alive': 0}, timeout=60)
        except Exception: pass
    print('BENCH DONE', flush=True)

asyncio.run(main())
