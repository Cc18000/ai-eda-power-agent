#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_bom_v30.py — build hardware/bom/BOM_v3.0.csv from the generated v3.0 PARTS table + LCSC_MAP_v1.7 metadata."""
import json, io, csv, subprocess, re
from collections import OrderedDict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]

PARTS = json.loads(subprocess.check_output(['node', '-e', '''
const fs=require("fs"); let s=fs.readFileSync(process.argv[1],"utf8");
let a=s.indexOf("const PARTS = ["); let b=s.indexOf("];",a)+2;
process.stdout.write(JSON.stringify(new Function(s.slice(a,b)+"; return PARTS;")()));
''', str(ROOT / 'tools/eda/main_power/gen_main_power_v30.js')], text=True, encoding='utf-8'))
MAP = {it['designator']: it for it in json.loads((ROOT / 'hardware/bom/LCSC_MAP_v1.7.json').read_text(encoding='utf-8'))['items']}
PROBE = json.loads((ROOT / 'hardware/bom/probe_v30_lib.json').read_text(encoding='utf-8'))['devices']
v17rows = list(csv.DictReader(io.open(ROOT / 'hardware/bom/BOM_v1.7.csv', encoding='utf-8-sig')))
cat, fn = {}, {}
for r in v17rows:
    for d in re.split(r'[,，\s]+', r['Designator'].strip()):
        if d and d not in cat:
            cat[d] = r['Category']; fn[d] = r['Function']

def footprint(des, p):
    cid = p['id']
    if des == 'F1': return 'FUSE-TH_L22.6-W9.0-H13.5（5×20mm 保险丝座）'
    if des == 'T1': return 'XFMR-TH_6P-L19.0-W17.0-P5.00-D0.8-S11.0（EE30 骨架）'
    if des == 'L1': return 'IND-SMD_L13.4-W12.6-H6.5'
    if des == 'L2': return 'IND-TH_33.0×15.6（立式插件）'
    if des == 'L3': return 'IND-TH_32.0×28.0（插件）'
    if des in ('C_DC1', 'C_DC2'): return 'CAP-TH_L18.0-W7.0-P15.0（薄膜）'
    if cid == 'C96446': return 'C0603'
    if cid in ('C5273828', 'C51484194', 'C52128410'):
        return 'IND-SMD_L13.4-W12.6-H6.5' if cid == 'C5273828' else ('IND-TH_33.0×15.6（立式插件）' if cid == 'C51484194' else 'IND-TH_32.0×28.0（插件）')
    dev = PROBE.get(cid)
    if dev:
        sf = (dev.get('other') or {}).get('Supplier Footprint') or ''
        if sf == '0603': return 'R0603' if des.startswith('R') else 'C0603'
        if sf == '0805': return 'R0805' if des.startswith('R') else 'C0805'
        if sf: return sf
    return MAP.get(des, {}).get('footprint_bom') or ''

groups = OrderedDict()
for p in sorted(PARTS, key=lambda x: x['d']):
    des = p['d']; cid = p['lcsc']
    if des == 'T1': cid = '自绕（外购磁材）'   # 唯一自制件（手绕 EE30），与原理图 Supplier Part 一致
    key = (cid, p['v'], p['mpn'], footprint(des, p))
    groups.setdefault(key, []).append(des)
rows = []
for (cid, val, mpn, fp), dess in groups.items():
    rows.append({'Designator': ','.join(dess), 'Qty': len(dess), 'Category': cat.get(dess[0], ''),
                 'Value_or_Spec': val, 'MPN': mpn, 'LCSC': cid, 'Footprint': fp, 'Function': fn.get(dess[0], '')})
rows.append({'Designator': 'F1-FUSE', 'Qty': 1, 'Category': '保护',
             'Value_or_Spec': '0218002.MXP（2A/250V 慢断/延时型玻璃管保险丝，5×20mm，Littelfuse 218 系列）',
             'MPN': '0218002.MXP', 'LCSC': 'C142702', 'Footprint': '5×20mm 玻璃管 Ø5.2×L20（装于 F1 座）',
             'Function': 'F1 座内可更换保险管（配件，不单独上 PCB）'})
cols = ['Designator', 'Qty', 'Category', 'Value_or_Spec', 'MPN', 'LCSC', 'Footprint', 'Function']
with io.open(ROOT / 'hardware/bom/BOM_v3.0.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
print('BOM_v3.0 rows', len(rows), 'electronic qty', sum(r['Qty'] for r in rows if str(r['LCSC']).startswith('C') and r['Designator'] != 'F1-FUSE'))
