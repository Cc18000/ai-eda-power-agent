#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""layout_v51_apply.py — 把 hardware/pcb/placement_v51.json（v5.1 隔离域纠正版）应用到 PVL5 work copy（真实嘉立创 EDA CLI；129 件；隔离带只禁铜；复用已建 mech）
步骤：open work copy → place(顶层/底层+旋转+板框+4层) → mech(4 孔 r=4.6 禁布 + 隔离带 X37.5–43.5 规则 5/6/7/8，无槽) → check → DRC 明细
校验：129/129 placed；与 placement_v51.json 逐件 0 mismatch；DRC 仅 Connection Error（未布线）；无走线/过孔/铺铜。
产物：reports/01_place_v51.json, 02_mech_v51.json, 03_check_v51.json, 04_drc_v51.json, layout_v51_report.json；工程副本 → MainPower_PCB_v51_placed/
用法：python tools/eda/main_power/layout_v51_apply.py
"""
import io, json, os, shutil, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
OUT = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb_v42', 'reports')
DEST = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb_v42', 'MainPower_PCB_v51_placed')
P = json.load(io.open(os.path.join(ROOT, 'hardware', 'pcb', 'placement_v51.json'), encoding='utf-8'))
K = 39.37007874015748
JS_PLACE = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'layout_v5_place.tmpl.js')
JS_MECH = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_25_mech_v19.tmpl.js')
JS_CHECK = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'layout_v5_check.js')
JS_DRC = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'layout_v18_drc_detail.js')
TMP = os.path.join(ROOT, '.workbuddy', 'v51tmp')


def write(p, o):
    io.open(p, 'w', encoding='utf-8', newline='\n').write(json.dumps(o, ensure_ascii=False, indent=1) + '\n')


def run(args, t=240):
    return subprocess.run([CLI] + args, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=t)


def parse(t):
    i = t.find('{"ok"')
    if i < 0: return None
    try: return json.loads(t[i:t.rfind('}') + 1])
    except Exception: return None


def invoke(sid, js, timeout_s=300000):
    r = run(['invoke', '--session', sid, '--code-file', js, '--timeout', str(timeout_s)], timeout_s / 1000.0 + 120)
    j = parse(r.stdout)
    if not j or not j.get('ok'):
        raise RuntimeError('invoke failed %s: %s | %s' % (os.path.basename(js), (r.stdout or '')[-900:], (r.stderr or '')[-400:]))
    return j.get('value')


def main():
    os.makedirs(TMP, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    wc = open(os.path.join(OUT, 'work_copy.txt'), encoding='utf-8').read().strip()
    eprj = [f for f in os.listdir(wc) if f.endswith('.eprj3')][0]
    r = run(['open', '--path', os.path.join(wc, eprj).replace('\\', '/'), '--headless', 'true'], 180)
    j = parse(r.stdout)
    if not j or not j.get('ok'):
        raise SystemExit('open failed: %s %s' % (r.stdout[-600:], r.stderr[-300:]))
    sid = j['value']['sessionId']; print('session', sid, flush=True)
    B = P['board']
    rc = 0
    try:
        # 1) place
        cfg = {'board': B, 'outline_width_mil': 10,
               'items': [{'des': it['des'], 'x_mm': it['x_mm'], 'y_mm': it['y_mm'], 'rot': int(it['rot']), 'layer': 1 if it['side'] == 'top' else 2} for it in P['items']]}
        js = io.open(JS_PLACE, encoding='utf-8').read().replace('/*__CFG__*/null', json.dumps(cfg, ensure_ascii=False))
        p = os.path.join(TMP, 'place_v51_run.js'); io.open(p, 'w', encoding='utf-8', newline='\n').write(js)
        rep1 = invoke(sid, p, 360000); write(os.path.join(OUT, '01_place_v51.json'), rep1)
        print('place:', rep1.get('placed'), 'missing', rep1.get('missing'), 'layers', rep1.get('copperLayerNames'), 'saved', rep1.get('saved'), flush=True)
        # 2) mech
        mech = {'board': B, 'hole_d_mm': 3.2, 'holes': [{'x_mm': h[0], 'y_mm': h[1]} for h in P['holes_mm']], 'hole_keepout_r_mm': 4.6,
                'hole_rules': [2, 5, 6, 7, 8], 'region_line_mil': 10,
                'band': {'x0_mm': P['isolation_band_x_mm'][0], 'y0_mm': 0.0, 'x1_mm': P['isolation_band_x_mm'][1], 'y1_mm': B['h_mm']},
                'band_rules': [5, 6, 7, 8]}
        if '--no-mech' in sys.argv:
            rep2 = json.load(io.open(os.path.join(OUT, '02_mech_v51.json'), encoding='utf-8'))
        else:
            js = io.open(JS_MECH, encoding='utf-8').read().replace('/*__CFG__*/null', json.dumps(mech, ensure_ascii=False))
            p = os.path.join(TMP, 'mech_v51_run.js'); io.open(p, 'w', encoding='utf-8', newline='\n').write(js)
            rep2 = invoke(sid, p, 240000); write(os.path.join(OUT, '02_mech_v51.json'), rep2)
        print('mech: holes', len([h for h in (rep2.get('holes') or []) if not h.get('error')]), 'keepouts', len([k for k in (rep2.get('keepouts') or []) if not k.get('error')]),
              'band', (rep2.get('bandRegion') or {}).get('id'), 'bandRules', (rep2.get('bandRegion') or {}).get('ruleType'), 'saved', rep2.get('saved'), flush=True)
        # 3) check
        rep3 = invoke(sid, JS_CHECK, 360000); write(os.path.join(OUT, '03_check_v51.json'), rep3)
        print('check: comps', len(rep3.get('comps') or []), 'nets', rep3.get('nNets'), 'drcPass', rep3.get('drcPass'), 'objs', rep3.get('drcObjTypes'), flush=True)
        # 4) drc detail
        rep4 = invoke(sid, JS_DRC, 360000); write(os.path.join(OUT, '04_drc_v51.json'), rep4)
        print('drc detail n', rep4.get('n'), 'counts', rep4.get('counts'), flush=True)
    finally:
        run(['session', 'close', sid], 60)

    # ---- 校验：回读坐标 vs placement ----
    comps = {c['des']: c for c in (rep3.get('comps') or [])}
    mism = []
    for it in P['items']:
        c = comps.get(it['des'])
        if not c:
            mism.append((it['des'], 'missing')); continue
        x = c['x'] / K; y = B['h_mm'] - c['y'] / K
        lay = 1 if it['side'] == 'top' else 2
        if abs(x - it['x_mm']) > 0.05 or abs(y - it['y_mm']) > 0.05 or int(c['rotation']) % 360 != int(it['rot']) % 360 or c['layer'] != lay:
            mism.append((it['des'], round(x, 2), round(y, 2), c['rotation'], c['layer'], 'vs', it['x_mm'], it['y_mm'], it['rot'], lay))
    if len(comps) != 129 or len(P['items']) != 129:
        mism.append(('count', len(comps)))
    copper = {'lines': len(rep3.get('copperLines') or []), 'vias': len(rep3.get('copperVias') or []), 'pours': len(rep3.get('copperPours') or [])}
    print('readback comps', len(comps), 'mismatch', len(mism), mism[:6], 'copper', copper, flush=True)

    # ---- 汇总报告 ----
    rep = json.load(io.open(os.path.join(ROOT, 'hardware', 'pcb', 'layout_v51_report.json'), encoding='utf-8'))
    obj = rep3.get('drcObjTypes') or {}
    by_rule = {}
    for x in (rep4.get('detail') or []):
        k = (x.get('group') or '').strip('/') + ' | ' + str(x.get('type'))
        by_rule[k] = by_rule.get(k, 0) + 1
    drc = {
        'engine': 'JLCEDA Pro real DRC (eda.pcb_Drc.check)',
        'drcPass': rep3.get('drcPass'), 'objTypes': obj, 'byRule': by_rule,
        'prohibitedDevices': rep3.get('drcProhibitedDevices') or [],
        'clearanceDetails': (rep4.get('clearance') or [])[:20], 'clearanceCount': len(rep4.get('clearance') or []),
        'connectionErrorCount': obj.get('Connection Error', 0), 'note': 'unrouted: Connection Error expected (65 nets); Clearance/Prohibited must be 0',
    }
    rep['drc'] = drc
    rep['eda_readback'] = {
        'project_copy': 'hardware/eda/main_power_pcb_v42/MainPower_PCB_v51_placed/',
        'work_copy': wc, 'comps_readback': len(comps), 'placed_mismatch': len(mism), 'mismatch_samples': mism[:8],
        'copper': copper, 'nets': rep3.get('nNets'), 'pcbNetlistComponents': rep3.get('pcbNetlistComponents'), 'pcbNetlistNets': rep3.get('pcbNetlistNets'),
        'outlines': [(o.get('layer'), o.get('lineWidth'), str(o.get('points'))[:80]) for o in (rep3.get('outlines') or [])],
        'mechPolylines': len(rep3.get('mechPolylines') or []),
        'regions': [{'layer': r.get('layer'), 'ruleType': r.get('ruleType'), 'src': str(r.get('src'))[:60]} for r in (rep3.get('regions') or [])],
        'mechHoles': [{'x_mil': round(p2.get('x'), 2), 'y_mil': round(p2.get('y'), 2), 'hole': p2.get('hole'), 'pad': p2.get('pad'), 'metal': p2.get('metallization'), 'layer': p2.get('layer')} for p2 in (rep3.get('mechPads') or [])],
        'stackupLayers': [(l.get('id'), l.get('name'), l.get('type')) for l in ((rep3.get('stackup') or {}).get('layers') or [])],
    }
    write(os.path.join(ROOT, 'hardware', 'pcb', 'layout_v51_report.json'), rep)
    write(os.path.join(OUT, 'layout_v51_report.json'), rep)

    # ---- 同步工程副本 ----
    if os.path.isdir(DEST): shutil.rmtree(DEST, ignore_errors=True)
    shutil.copytree(wc, DEST)
    io.open(os.path.join(OUT, 'v51_placed_copy.txt'), 'w', encoding='utf-8', newline='\n').write(DEST.replace('\\', '/') + '\n')
    print('copied ->', DEST, flush=True)
    ok = (len(comps) == 129 and not mism and copper == {'lines': 0, 'vias': 0, 'pours': 0}
          and obj.get('Clearance Error', 0) == 0 and obj.get('Device to Prohibited Region', 0) == 0)
    print('RESULT', 'OK' if ok else 'CHECK', json.dumps(drc['byRule'], ensure_ascii=False), flush=True)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
