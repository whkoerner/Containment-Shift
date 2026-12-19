#!/usr/bin/env python3
"""Convert a ComfyUI UI-format workflow (official template) to API prompt format using /object_info.
usage: ui2api.py template.ui.json object_info.json out.api.json"""
import json, sys
ui = json.load(open(sys.argv[1])); info = json.load(open(sys.argv[2]))
SKIP = {'Note', 'MarkdownNote', 'Reroute'}
nodes = {n['id']: n for n in ui['nodes']}
links = {l[0]: l for l in ui['links']}
def resolve(origin, slot):
    n = nodes[origin]
    while n['type'] == 'Reroute':
        lk = links[n['inputs'][0]['link']]; origin, slot = lk[1], lk[2]; n = nodes[origin]
    return origin, slot
WIDGET_T = {'INT', 'FLOAT', 'STRING', 'BOOLEAN', 'COMBO'}
api = {}; report = []
for nid, n in nodes.items():
    t = n['type']
    if t in SKIP: continue
    if n.get('mode') in (2, 4):
        report.append('skipped muted/bypassed %s %s' % (nid, t)); continue
    d = info.get(t)
    if d is None: raise SystemExit('unknown node type %s' % t)
    spec = {}
    spec.update(d['input'].get('required', {})); spec.update(d['input'].get('optional', {}))
    wv = list(n.get('widgets_values') or [])
    inputs = {}
    linked = {i['name']: i for i in n.get('inputs', []) if i.get('link') is not None}
    for name, s in spec.items():
        typ = s[0]; opts = s[1] if len(s) > 1 else {}
        is_widget = isinstance(typ, list) or typ in WIDGET_T
        if name in linked:
            lk = links[linked[name]['link']]; o, sl = resolve(lk[1], lk[2])
            inputs[name] = [str(o), sl]
            if is_widget and ('widget' in linked[name]) and wv:
                wv.pop(0)  # widget slot consumed even when link overrides
                if opts.get('control_after_generate') and wv: wv.pop(0)
            continue
        if is_widget:
            if not wv:
                continue
            inputs[name] = wv.pop(0)
            if opts.get('control_after_generate') and wv: wv.pop(0)
    api[str(nid)] = {'class_type': t, 'inputs': inputs, '_meta': {'title': n.get('title') or t}}
    if wv: report.append('leftover widgets %s %s %r' % (nid, t, wv))
json.dump(api, open(sys.argv[3], 'w'), indent=1)
print('nodes', len(api)); print('\n'.join(report))
