#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""layout_v18_apply.py — 把 hardware/pcb/placement_v18.json 应用到 v1.8 工程副本（真实嘉立创 EDA CLI）
- 复制 hardware/eda/main_power_v18/MainPower_24V_Isolated → <workdir>/MainPower_PCB_v18（不改源工程）
- 链接原理图→PCB、导入 140 器件/75 网、4 层、100×100 板框、140 器件双面放置、4 孔+禁布+隔离带+铣槽
- 回读并保存报告到 hardware/eda/main_power_pcb_v18/reports/；把副本工程复制回 hardware/eda/main_power_pcb_v18/MainPower_PCB_v18
用法：python tools/eda/main_power/layout_v18_apply.py [--keep-session]
"""
import argparse, io, json, os, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
WORKDIR = 'D:/work/YJ/Lceda_Pro/projects'
PROJ = 'MainPower_PCB_v18_l2'
SRC = os.path.join(ROOT, 'hardware', 'eda', 'main_power_v18', 'MainPower_24V_Isolated')
OUT = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb_v18')
PLACEMENT = os.path.join(ROOT, 'hardware', 'pcb', 'placement_v18.json')
TMP = os.path.join(ROOT, '.workbuddy', 'overnight', 'layout_apply')
JS_LINK = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_10_link_import.js')
JS_PLACE = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'layout_v18_place.tmpl.js')
JS_MECH = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_25_mech.tmpl.js')
JS_CHECK = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_30_check.js')

def load(p): return json.loads(io.open(p, encoding='utf-8').read())
def write(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    io.open(p, 'w', encoding='utf-8', newline='\n').write(json.dumps(o, ensure_ascii=False, indent=1) + '\n')
def run(args, timeout=180):
    return subprocess.run([CLI] + args, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
def parse(txt):
    i = txt.find('{"ok"')
    if i < 0: return None
    j = txt.rfind('}')
    try: return json.loads(txt[i:j + 1])
    except Exception: return None
def sessions():
    r = run(['session', 'list'], 60); j = parse(r.stdout); return (j or {}).get('value') or []
def open_proj(path):
    r = run(['open', '--path', path, '--headless', 'true'], 150); j = parse(r.stdout)
    if not j or not j.get('ok'): raise RuntimeError('open failed: %s %s' % (r.stdout[-500:], r.stderr[-300:]))
    return j['value']['sessionId']
def invoke(sid, js, timeout_s=240000):
    r = run(['invoke', '--session', sid, '--code-file', js, '--timeout', str(timeout_s)], timeout_s / 1000.0 + 90)
    j = parse(r.stdout)
    if not j or not j.get('ok'): raise RuntimeError('invoke failed %s: %s | %s' % (os.path.basename(js), (r.stdout or '')[-600:], (r.stderr or '')[-300:]))
    return j.get('value')

def prepare():
    target = os.path.join(WORKDIR, PROJ)
    if os.path.isdir(target):
        for s in sessions():
            if s.get('status') == 'alive' and (s.get('path') or '').replace('\\', '/').lower().startswith(target.replace('\\', '/').lower()):
                run(['session', 'close', s['sessionId']], 60)
        shutil.rmtree(target, ignore_errors=True)
    os.makedirs(WORKDIR, exist_ok=True)
    shutil.copytree(SRC, target)
    old = os.path.join(target, 'MainPower_24V_Isolated.eprj3'); new = os.path.join(target, PROJ + '.eprj3')
    if os.path.isfile(old):
        p = load(old); p['name'] = PROJ
        io.open(new, 'w', encoding='utf-8', newline='\n').write(json.dumps(p, ensure_ascii=False, indent=2))
        os.remove(old)
    return target, new

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--keep-session', action='store_true'); a = ap.parse_args()
    os.makedirs(TMP, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    P = load(PLACEMENT); B = P['board']
    target, eprj = prepare()
    sid = open_proj(eprj); print('session', sid)
    try:
        rep1 = invoke(sid, JS_LINK, 240000); write(os.path.join(OUT, 'reports', '01_link_import.json'), rep1)
        print('link/import:', rep1.get('importOk'), rep1.get('compsAfter'), rep1.get('netsAfter'))
        cfg = {'board': B, 'outline_width_mil': 10,
               'items': [{'des': it['des'], 'x_mm': it['x_mm'], 'y_mm': it['y_mm'], 'rot': int(it['rot']), 'layer': 1 if it['side'] == 'top' else 2} for it in P['items']]}
        js = io.open(JS_PLACE, encoding='utf-8').read().replace('/*__CFG__*/null', json.dumps(cfg, ensure_ascii=False))
        jsp = os.path.join(TMP, 'place_v18_run.js'); io.open(jsp, 'w', encoding='utf-8', newline='\n').write(js)
        rep2 = invoke(sid, jsp, 300000); write(os.path.join(OUT, 'reports', '02_place.json'), rep2)
        print('place:', rep2.get('placed'), 'missing', len(rep2.get('missing') or []), 'layers', rep2.get('copperLayerNames'))
        mech = {'board': B, 'hole_d_mm': 3.2, 'holes': [{'x_mm': h[0], 'y_mm': h[1]} for h in P['holes_mm']], 'hole_keepout_r_mm': P['hole_keepout_r_mm'],
                'hole_rules': [2, 5, 6, 7, 8], 'region_line_mil': 10,
                'band': {'x0_mm': P['isolation_band_x_mm'][0], 'y0_mm': 0.0, 'x1_mm': P['isolation_band_x_mm'][1], 'y1_mm': B['h_mm']},
                'band_rules': [2, 5, 6, 7, 8],
                'slot': {'x0_mm': P['milling_slot_x_mm'][0], 'y0_mm': 0.0, 'x1_mm': P['milling_slot_x_mm'][1], 'y1_mm': B['h_mm']}, 'slot_layer': 14, 'slot_width_mil': 10}
        js = io.open(JS_MECH, encoding='utf-8').read().replace('/*__CFG__*/null', json.dumps(mech, ensure_ascii=False))
        jsp = os.path.join(TMP, 'mech_v18_run.js'); io.open(jsp, 'w', encoding='utf-8', newline='\n').write(js)
        rep25 = invoke(sid, jsp, 180000); write(os.path.join(OUT, 'reports', '02b_mech.json'), rep25)
        print('mech: holes', len(rep25.get('holes') or []), 'band', (rep25.get('bandRegion') or {}).get('id'), 'slot', bool(rep25.get('slot')))
        rep3 = invoke(sid, JS_CHECK, 300000); write(os.path.join(OUT, 'reports', '03_check.json'), rep3)
        print('check: comps', len(rep3.get('comps') or []), 'nets', rep3.get('nNets'), 'drcPass', rep3.get('drcPass'))
    finally:
        if not a.keep_session:
            run(['session', 'close', sid], 60)
    dst = os.path.join(OUT, PROJ)
    if os.path.isdir(dst): shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(target, dst)
    print('copied to', dst)

if __name__ == '__main__': main()
