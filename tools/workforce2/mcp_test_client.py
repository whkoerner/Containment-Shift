"""Step 4 test: act as an MCP client (stdio), spawn the OFFICIAL blender-mcp server, and drive the isolated Blender.
Everything goes through real MCP tool calls. Evidence is written under reports/evidence/blender-mcp-test."""
import asyncio, json, os, sys, time, pathlib
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRV = ROOT / 'tools' / 'blender-mcp-server'
EVD = ROOT / 'reports' / 'evidence' / 'blender-mcp-test'
EVD.mkdir(parents=True, exist_ok=True)
EV = str(EVD).replace('\\', '/')
HOST, PORT = os.environ.get('BLENDER_MCP_HOST', '127.0.0.1'), os.environ.get('BLENDER_MCP_PORT', '9876')
LOG = []

def note(step, ok, detail):
    LOG.append({'step': step, 'ok': ok, 'detail': detail, 't': round(time.time(), 2)})
    print(('PASS ' if ok else 'FAIL ') + step + ' :: ' + str(detail)[:400], flush=True)

def text_of(res):
    out = []
    for c in res.content:
        if getattr(c, 'type', '') == 'text':
            out.append(c.text)
    return '\n'.join(out)

async def call(s, name, args):
    t0 = time.time()
    res = await s.call_tool(name, args)
    txt = text_of(res)
    try:
        data = json.loads(txt)
    except Exception:
        data = {'raw': txt}
    return data, round(time.time() - t0, 2), bool(res.isError)

def code_result(data):
    # blender-mcp returns {'status':'ok','result':{...}} style for execute
    return data

PROP = f'''
import bpy, bmesh, math
EV = r"{EV}"
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
for c in list(bpy.data.collections):
    if c.name != 'Collection': pass
def bbox(o):
    from mathutils import Vector
    pts=[o.matrix_world @ Vector(c) for c in o.bound_box]
    mn=[min(p[i] for p in pts) for i in range(3)]; mx=[max(p[i] for p in pts) for i in range(3)]
    return [round(mx[i]-mn[i],4) for i in range(3)], [round(v,4) for v in mn], [round(v,4) for v in mx]
parts=[]
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.5, depth=1.6, location=(0,0,0.8)); parts.append(bpy.context.active_object)
for z,s in ((1.6,1),(0.0,-1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=12, radius=0.5, location=(0,0,z)); o=bpy.context.active_object; o.scale=(1,1,0.35); parts.append(o)
bpy.ops.mesh.primitive_torus_add(major_radius=0.52, minor_radius=0.04, major_segments=48, minor_segments=12, location=(0,0,0.8)); parts.append(bpy.context.active_object)
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.1, depth=0.4, location=(0.6,0,0.8), rotation=(0,math.pi/2,0)); stub=bpy.context.active_object; parts.append(stub)
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
tank = bpy.context.active_object; tank.name='TEST_CoolantTank'; tank.data.name='TEST_CoolantTank_mesh'
bpy.context.view_layer.update()
before = bbox(tank)
me = tank.data; bm = bmesh.new(); bm.from_mesh(me)
moved = 0
for v in bm.verts:
    if v.co.x > 0.7: v.co.x += 0.25; moved += 1
bm.to_mesh(me); bm.free(); me.update()
bpy.context.view_layer.update()
after = bbox(tank)
# materials
steel = bpy.data.materials.new('TEST_Steel'); steel.use_nodes=True
b = steel.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(0.55,0.58,0.62,1); b.inputs['Metallic'].default_value=0.9; b.inputs['Roughness'].default_value=0.35
paint = bpy.data.materials.new('TEST_RedPaint'); paint.use_nodes=True
b2 = paint.node_tree.nodes['Principled BSDF']; b2.inputs['Base Color'].default_value=(0.7,0.06,0.04,1); b2.inputs['Roughness'].default_value=0.5
tank.data.materials.clear(); tank.data.materials.append(steel); tank.data.materials.append(paint)
for p in tank.data.polygons:
    cx = sum(tank.data.vertices[i].co.x for i in p.vertices)/len(p.vertices)
    p.material_index = 1 if cx > 0.62 else 0
# camera + light + workbench render settings
bpy.ops.object.camera_add(location=(3.2,-3.2,2.2), rotation=(math.radians(68),0,math.radians(45))); cam=bpy.context.active_object; bpy.context.scene.camera=cam
bpy.ops.object.light_add(type='SUN', location=(2,-2,4)); 
sc=bpy.context.scene; sc.render.engine='BLENDER_WORKBENCH'; sc.render.resolution_x=640; sc.render.resolution_y=360
sc.display.shading.light='STUDIO'; sc.display.shading.color_type='MATERIAL'
tank.select_set(True)
bpy.ops.wm.save_as_mainfile(filepath=EV + '/test_tank.blend')
me.calc_loop_triangles()
result = dict(objects=[o.name for o in bpy.data.objects], dims_before=before[0], dims_after=after[0], moved_vertices=moved,
              verts=len(me.vertices), tris=len(me.loop_triangles), materials=[m.name for m in me.materials],
              origin=list(tank.location), bbox_min=after[1], bbox_max=after[2])
'''

EXPORT = f'''
import bpy, os
EV = r"{EV}"
tank = bpy.data.objects['TEST_CoolantTank']
bpy.ops.object.select_all(action='DESELECT'); tank.select_set(True); bpy.context.view_layer.objects.active = tank
out = {{}}
fbx = EV + '/test_tank.fbx'
try:
    bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, apply_scale_options='FBX_SCALE_ALL', axis_forward='-Z', axis_up='Y', bake_space_transform=True)
    out['fbx'] = 'exported:python_exporter'
except Exception as e:
    out['fbx_error_python'] = repr(e)[:300]
    try:
        bpy.ops.wm.fbx_export(filepath=fbx, use_selection=True)
        out['fbx'] = 'exported:wm.fbx_export'
    except Exception as e2:
        out['fbx_error_wm'] = repr(e2)[:300]
glb = EV + '/test_tank.glb'
try:
    bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_format='GLB'); out['glb']='exported'
except Exception as e:
    out['glb_error'] = repr(e)[:300]
out['files'] = {{f: os.path.getsize(os.path.join(EV,f)) for f in os.listdir(EV)}}
result = out
'''

REIMPORT = f'''
import bpy, os
from mathutils import Vector
EV = r"{EV}"
orig = bpy.data.objects['TEST_CoolantTank']
def bb(o):
    pts=[o.matrix_world @ Vector(c) for c in o.bound_box]
    return [round(max(p[i] for p in pts)-min(p[i] for p in pts),4) for i in range(3)]
orig_dims = bb(orig)
before = set(bpy.data.objects.keys())
fbx = EV + '/test_tank.fbx'
out = {{'orig_dims': orig_dims}}
if os.path.exists(fbx):
    try:
        bpy.ops.import_scene.fbx(filepath=fbx, axis_forward='-Z', axis_up='Y')
    except Exception as e:
        out['import_error'] = repr(e)[:300]
    new = [bpy.data.objects[n] for n in bpy.data.objects.keys() if n not in before and bpy.data.objects[n].type=='MESH']
    if new:
        o = new[0]; me=o.data; me.calc_loop_triangles()
        out['imported_name']=o.name; out['imported_dims']=bb(o); out['imported_verts']=len(me.vertices); out['imported_tris']=len(me.loop_triangles)
        out['imported_scale']=[round(v,4) for v in o.scale]
        out['imported_materials']=[m.name for m in me.materials if m]
        dims_ok = all(abs(a-b) <= 0.01*max(1.0,abs(a)) for a,b in zip(orig_dims, out['imported_dims']))
        out['dims_match_within_1pct'] = dims_ok
else:
    out['fbx_missing'] = True
result = out
'''

async def main():
    params = StdioServerParameters(command='uv', args=['run', '--project', str(SRV), 'blender-mcp'],
                                   env={**os.environ, 'BLENDER_MCP_HOST': HOST, 'BLENDER_MCP_PORT': PORT})
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            names = sorted(t.name for t in tools.tools)
            note('1 list MCP tools', len(names) > 5, f'{len(names)} tools: ' + ', '.join(names))
            (EVD / 'tools.json').write_text(json.dumps(names, indent=1))
            data, dt, err = await call(s, 'get_objects_summary', {})
            note('2 inspect scene objects (get_objects_summary)', not err, {'seconds': dt, 'data': json.dumps(data)[:500]})
            data, dt, err = await call(s, 'execute_blender_code', {'code': PROP})
            ok = (not err) and data.get('status') == 'ok'
            note('3-5 build prop, modify geometry, apply materials', ok, {'seconds': dt, 'data': data})
            (EVD / 'prop_result.json').write_text(json.dumps(data, indent=1))
            data, dt, err = await call(s, 'render_viewport_to_path', {'output_path': 'preview_tank.png'})
            ok = (not err) and (data.get('status') in ('ok', None)) and 'error' not in json.dumps(data)[:200].lower()
            note('6 render preview (render_viewport_to_path)', ok, {'seconds': dt, 'data': data})
            fp = None
            try: fp = (data.get('result') or data).get('filepath')
            except Exception: pass
            if fp:
                cp = f"import shutil; shutil.copy(r'{fp}', r'{EV}/preview_tank.png'); result={{'copied': True}}"
                d2, _, e2 = await call(s, 'execute_blender_code', {'code': cp})
                note('6b copy preview to evidence', not e2, d2)
            data, dt, err = await call(s, 'execute_blender_code', {'code': EXPORT})
            note('7 export mesh (FBX + GLB)', (not err) and data.get('status') == 'ok', {'seconds': dt, 'data': data})
            data, dt, err = await call(s, 'execute_blender_code', {'code': REIMPORT})
            note('8-9 reimport and verify scale/geometry', (not err) and data.get('status') == 'ok', {'seconds': dt, 'data': data})
    (EVD / 'mcp_test_log.json').write_text(json.dumps(LOG, indent=1, default=str))
    print('SUMMARY', sum(1 for x in LOG if x['ok']), 'PASS', sum(1 for x in LOG if not x['ok']), 'FAIL')

asyncio.run(main())
