#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pcb_v5_geom2.py — dump_v5.json (fresh EDA readback of work copy PVL5_025124) -> reports/geom_v5.json
per-component pads relative to component origin (mm, design coords x-right / y-up; EDA y flipped)."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
REP = ROOT / 'hardware/eda/main_power_pcb_v42/reports'
K = 39.37007874015748
v = json.loads((REP / 'dump_v5.json').read_text(encoding='utf-8'))
pads = v['allPads']
geo, used, unmatched = {}, set(), 0
for c in v['comps']:
    des = c['des']; ps = []
    for r in c['refs']:
        cands = [p for p in pads if p['id'].endswith(r['pid']) and p['num'] == r['num'] and p['id'] not in used]
        if not cands:
            unmatched += 1; continue
        p = min(cands, key=lambda q: (q['x'] - c['x']) ** 2 + (q['y'] - c['y']) ** 2); used.add(p['id'])
        w, h = p['pad'][1] / K, p['pad'][2] / K
        ps.append({'num': p['num'], 'net': p.get('net') or '', 'dx': round((p['x'] - c['x']) / K, 3), 'dy': round(-(p['y'] - c['y']) / K, 3),
                   'w': round(w, 3), 'h': round(h, 3), 'shape': p['pad'][0], 'layer': p['layer'],
                   'hole': ({'shape': p['hole'][0], 'd': p['hole'][1] / K} if p.get('hole') else None), 'rot': p.get('rot', 0), 'metal': p.get('metal', True)})
    geo[des] = {'pads': ps, 'rot0': c['rot'], 'layer0': c['layer'], 'x0': c['x'], 'y0': c['y']}
(REP / 'geom_v5.json').write_text(json.dumps(geo, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('comps', len(geo), 'pads assigned', len(used), 'of', len(pads), 'unmatched', unmatched)
l2 = geo['L2']['pads']; print('L2 pads:', [(p['num'], p['dx'], p['dy'], p['w'], p['h'], p['hole']['d']) for p in l2])
