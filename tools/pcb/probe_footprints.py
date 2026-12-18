#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
tools/pcb/probe_footprints.py — v1.6 PCB 前置：从嘉立创 EDA 客户端系统库读取真实封装几何

输入：hardware/bom/BOM_v1.6.csv（位号 / 数量 / LCSC / 封装文本）
输出：hardware/pcb/eda_footprint_probe_v16.json
      [{lcsc, des:[...], status, name, footprintName, bodyBBox/fullBBox (mil) ...}]（另附 mm 换算）
做法：把位号→LCSC 列表嵌进 JS，交给 lceda-pro invoke（需一个已打开的会话，默认用
     D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated 的会话）在客户端内调
     lib_Device.getByLcscIds → lib_Footprint.getGeometry(footprintUuid, libraryUuid)。
说明：只有“抓取几何”这一步需要 EDA 客户端；place_check.py 与测试只读已入库的 JSON。
用法：python tools/pcb/probe_footprints.py [--session <id>] [--cli <path>]
"""
import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
BOM = os.path.join(ROOT, 'hardware', 'bom', 'BOM_v1.6.csv')
OUT = os.path.join(ROOT, 'hardware', 'pcb', 'eda_footprint_probe_v16.json')
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
MIL2MM = 0.0254

# BOM 中不做 PCB 封装的位号前缀（结构/线材/辅材/DNP/PCB 本身）
NON_PCB_PREFIX = ('MAT', 'J1P', 'J2P', 'HS', 'TPAD', 'ST', 'SC', 'SW', 'BASE', 'ENCL',
                  'W1', 'W2', 'TRM', 'DUP', 'TP', 'SNBR', 'SNBC', 'INJ', 'PCB')


def is_pcb_des(des):
    if des.startswith('ST'):  # ST1..ST8 尼龙柱（安装孔），非封装
        return False
    return not des.startswith(NON_PCB_PREFIX)


def load_items():
    rows = list(csv.DictReader(io.open(BOM, encoding='utf-8-sig')))
    by_lcsc = {}
    order = []
    for r in rows:
        if int(r['Qty']) == 0:
            continue
        lcsc = (r['LCSC'] or '').strip()
        if not re.match(r'^C\d+$', lcsc):
            continue  # 自绕 / 外购 / 非 LCSC
        for d in [x.strip() for x in r['Designator'].split(',') if x.strip()]:
            if not is_pcb_des(d):
                continue
            if lcsc not in by_lcsc:
                by_lcsc[lcsc] = {'lcsc': lcsc, 'des': [], 'bomFootprint': r['Footprint'], 'mpn': r['MPN']}
                order.append(lcsc)
            by_lcsc[lcsc]['des'].append(d)
    return [by_lcsc[k] for k in order]


JS_TEMPLATE = r"""
const ITEMS = __ITEMS__;
const out = { items: [] };
for (const it of ITEMS) {
  const rec = { lcsc: it.lcsc, des: it.des };
  try {
    const d = await eda.lib_Device.getByLcscIds(it.lcsc);
    if (!d) { rec.status = 'not_in_lib'; out.items.push(rec); continue; }
    rec.status = 'ok';
    rec.name = d.name || '';
    rec.footprintName = d.footprintName || (d.footprint && d.footprint.name) || '';
    const fpu = d.footprintUuid || (d.footprint && d.footprint.uuid) || '';
    const lib = (d.footprint && d.footprint.libraryUuid) || d.libraryUuid || '';
    rec.footprintUuid = fpu; rec.libraryUuid = lib;
    let g = null;
    try { g = await eda.lib_Footprint.getGeometry(fpu, lib); } catch (e) { rec.geoErr = String(e); }
    if (g) {
      rec.bodyBBox = g.bodyBBox || null;
      rec.fullBBox = g.fullBBox || null;
      rec.courtyardBBox = g.courtyardBBox || null;
      rec.pads = (g.pads || []).map(p => ({
        n: p.padNumber, x: p.x, y: p.y, w: p.width, h: p.height, shape: p.shape,
        hole: p.holeDiameter || null, type: p.type || null
      }));
    } else if (!rec.geoErr) { rec.geoErr = 'geometry undefined'; }
  } catch (e) { rec.status = 'error'; rec.err = String(e); }
  out.items.push(rec);
}
return out;
"""


def pick_session(cli, session):
    if session:
        return session
    r = subprocess.run([cli, 'session', 'list'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    txt = r.stdout
    i = txt.find('{"ok"')
    if i < 0:
        raise SystemExit('cannot list sessions:\n' + txt[:500])
    data = json.loads(txt[i:])
    cands = [s for s in data['value'] if s.get('status') == 'alive' and s.get('origin') == 'cli'
             and 'MainPower' in (s.get('path') or '')]
    if not cands:
        raise SystemExit('no alive MainPower session; open one with: lceda-pro open --path <eprj3> --headless true')
    return cands[-1]['sessionId']


def to_mm(bb):
    if not bb:
        return None
    return {k: round(bb[k] * MIL2MM, 4) for k in ('minX', 'minY', 'maxX', 'maxY')}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--session', default=os.environ.get('AI_EDA_EDA_SESSION', ''))
    ap.add_argument('--cli', default=CLI)
    a = ap.parse_args()

    items = load_items()
    sess = pick_session(a.cli, a.session)
    js = JS_TEMPLATE.replace('__ITEMS__', json.dumps(items, ensure_ascii=False))
    fd, tmp = tempfile.mkstemp(suffix='.js', prefix='probe_fp_')
    os.close(fd)
    with io.open(tmp, 'w', encoding='utf-8') as f:
        f.write(js)
    try:
        r = subprocess.run([a.cli, 'invoke', '--session', sess, '--code-file', tmp, '--timeout', '180000'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    txt = r.stdout
    i = txt.find('{"ok"')
    if i < 0:
        print(txt[-2000:], file=sys.stderr)
        raise SystemExit('invoke failed (no JSON).')
    resp = json.loads(txt[i:])
    if not resp.get('ok'):
        print(txt[-2000:], file=sys.stderr)
        raise SystemExit('invoke returned ok=false')
    got = {x['lcsc']: x for x in resp['value']['items']}
    probe = {
        'source': 'JLCEDA Pro 4.1.128 client system library (lib_Device.getByLcscIds + lib_Footprint.getGeometry)',
        'bom': 'hardware/bom/BOM_v1.6.csv',
        'note': 'BBox 单位 mil（客户端库坐标）；mm 字段为 ×0.0254 换算（Y 向上；courtyard=库 courtyardBBox 若存在，否则用 fullBBox）。courtyard 未含装配间隙，由 footprint_lock_v16.json 统一加 guard。',
        'items': [],
    }
    n_ok = 0
    for it in items:
        g = got.get(it['lcsc'], {'status': 'missing'})
        rec = {'lcsc': it['lcsc'], 'des': it['des'], 'bomFootprint': it['bomFootprint'], 'mpn': it['mpn'],
               'status': g.get('status', 'missing')}
        if g.get('status') == 'ok':
            n_ok += 1
            rec.update({
                'name': g.get('name'), 'footprintName': g.get('footprintName'),
                'footprintUuid': g.get('footprintUuid'),
                'bodyBBox': g.get('bodyBBox'), 'fullBBox': g.get('fullBBox'),
                'courtyardBBox': g.get('courtyardBBox'),
                'padCount': len(g.get('pads') or []),
                'pads': g.get('pads') or [],
                'geoErr': g.get('geoErr'),
            })
            rec['bodyBBox_mm'] = to_mm(rec['bodyBBox'])
            rec['fullBBox_mm'] = to_mm(rec['fullBBox'])
            rec['courtyardBBox_mm'] = to_mm(rec['courtyardBBox'])
        probe['items'].append(rec)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with io.open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(probe, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print('probed %d lcsc groups (%d ok), wrote %s' % (len(items), n_ok, OUT))
    for rec in probe['items']:
        if rec['status'] != 'ok':
            print('  NOT_IN_LIB:', rec['lcsc'], ','.join(rec['des']), '|', rec['bomFootprint'][:50])


if __name__ == '__main__':
    main()
