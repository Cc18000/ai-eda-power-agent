#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pcb_v5_geom.py — convert 31_geom_raw.json (mil, EDA coords) into reports/geom_v42.json
(per-component pads relative to component origin in mm, design coords x-right / y-up; EDA y is flipped: dy_design = -(pad.y - comp.y))."""
import json, io, sys, collections
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
REP = ROOT / 'hardware/eda/main_power_pcb_v42/reports'
K = 39.37007874015748
raw = json.loads((REP / '31_geom_raw.json').read_text(encoding='utf-8'))
v = raw['value'] if 'value' in raw else raw
pads = v['allPads']
geo = {}
unmatched = 0
used = set()
for c in v['comps']:
    des = c['des']; ps = []
    for r in c['refs']:
        cands = [p for p in pads if p['id'].endswith(r['pid']) and p['num'] == r['num'] and (p.get('net') or '') == (r.get('net') or '') and p['id'] not in used]
        if not cands:
            unmatched += 1; continue
        p = min(cands, key=lambda q: (q['x'] - c['x']) ** 2 + (q['y'] - c['y']) ** 2); used.add(p['id'])
        dx = (p['x'] - c['x']) / K; dy = -(p['y'] - c['y']) / K
        pad = p['pad']; hole = p.get('hole'); shape = pad[0]
        w, h = pad[1] / K, pad[2] / K
        hol = {'shape': hole[0], 'd': hole[1] / K} if hole else None
        ps.append({'num': p['num'], 'net': p.get('net') or '', 'dx': round(dx, 3), 'dy': round(dy, 3), 'w': round(w, 3), 'h': round(h, 3),
                   'shape': shape, 'layer': p['layer'], 'hole': hol, 'rot': p.get('rot', 0), 'metal': p.get('metal', True), 'raw': pad})
    geo[des] = {'pads': ps, 'rot0': c['rot'], 'layer0': c['layer'], 'x0': c['x'], 'y0': c['y']}
(REP / 'geom_v42.json').write_text(json.dumps(geo, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('comps', len(geo), 'pads assigned', len(used), 'of', len(pads), 'unmatched', unmatched)

def bbox(ps):
    xs = [p['dx'] - p['w'] / 2 for p in ps] + [p['dx'] + p['w'] / 2 for p in ps]
    ys = [p['dy'] - p['h'] / 2 for p in ps] + [p['dy'] + p['h'] / 2 for p in ps]
    return min(xs), min(ys), max(xs), max(ys)
if '--list' in sys.argv:
    for des in sorted(geo, key=lambda d: -(bbox(geo[d]['pads'])[2] - bbox(geo[d]['pads'])[0]) * (bbox(geo[d]['pads'])[3] - bbox(geo[d]['pads'])[1])):
        g = geo[des]; ps = g['pads']
        if not ps: print(des, 'NO PADS'); continue
        x0, y0, x1, y1 = bbox(ps)
        holes = [(p['num'], round(p['dx'], 2), round(p['dy'], 2), round(p['hole']['d'], 2)) for p in ps if p['hole']]
        p0 = ps[0]
        print('%-5s n=%2d bbox=(%6.2f,%6.2f)-(%6.2f,%6.2f) W=%5.2f H=%5.2f p0=(%s %sx%s @%.2f,%.2f n%s) hole=%s' % (des, len(ps), x0, y0, x1, y1, x1 - x0, y1 - y0,
              p0['shape'], p0['w'], p0['h'], p0['dx'], p0['dy'], p0['num'], holes[:2]))
