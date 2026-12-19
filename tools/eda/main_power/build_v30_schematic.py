#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_v30_schematic.py — generate schematic v3.0 (ECO-013) from pristine template project copy in EDA workspace,
export netlist/SVGs/DRC, and sync project into hardware/eda/main_power_v30."""
import json, shutil, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
WS = Path('D:/work/YJ/Lceda_Pro/projects')
SRC = WS / 'MainPower_Template'
DELIV = ROOT / 'hardware/eda/main_power_v30'

def run(a, t=180):
    return subprocess.run([CLI] + a, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=t)

def parse(t):
    i = t.find('{"ok"')
    if i < 0: return None
    try: return json.loads(t[i:t.rfind('}') + 1])
    except Exception: return None

def main():
    NAME = 'MainPower_V30_' + time.strftime('%H%M%S')
    dst = WS / NAME
    shutil.copytree(SRC, dst)
    old = dst / 'MainPower_Template.eprj3'
    new = dst / (NAME + '.eprj3')
    p = json.loads(old.read_text(encoding='utf-8')); p['name'] = NAME
    new.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding='utf-8', newline='\n'); old.unlink()
    r = run(['open', '--path', str(new).replace('\\', '/'), '--headless', 'true'], 150)
    j = parse(r.stdout); assert j and j.get('ok'), r.stdout[-500:]
    sid = j['value']['sessionId']; print('session', sid, NAME, flush=True)
    rc = 1
    try:
        r = run(['invoke', '--session', sid, '--code-file', str(ROOT / 'tools/eda/main_power/gen_main_power_v30.js'), '--timeout', '480000'], 580)
        j = parse(r.stdout)
        if not j or not j.get('ok'):
            print('GENFAIL', r.stdout[-2000:], r.stderr[-500:]); return 1
        DELIV.mkdir(parents=True, exist_ok=True)
        (DELIV / 'gen_report.json').write_text(r.stdout[r.stdout.find('{"ok"'):r.stdout.rfind('}') + 1], encoding='utf-8', newline='\n')
        v = j['value']
        print('gen: placed', v.get('partCount'), 'pages', v.get('pageCount'), 'name', (v.get('schematic') or {}).get('name'),
              'errors', v.get('errorCount'), 'warnings', len(v.get('warnings') or []), 'collisions', v.get('collisionCount'),
              'nc', len(v.get('ncPins') or []), 'marked', len(v.get('noConnectMarked') or []), 'attrHidden', v.get('attrHidden'), flush=True)
        if v.get('errors'): print('ERR SAMPLE', json.dumps(v['errors'][:8], ensure_ascii=False))
        if v.get('warnings'): print('WARN SAMPLE', json.dumps(v['warnings'][:8], ensure_ascii=False))
        if v.get('collisions'): print('COLL SAMPLE', json.dumps(v['collisions'][:8], ensure_ascii=False))
        r = run(['invoke', '--session', sid, '--code-file', str(ROOT / 'tools/eda/main_power/export_main_power_v30.js'), '--timeout', '240000'], 320)
        j = parse(r.stdout)
        if not j or not j.get('ok'):
            print('EXPORTFAIL', r.stdout[-1500:], r.stderr[-400:]); return 1
        (DELIV / 'export_report.json').write_text(r.stdout[r.stdout.find('{"ok"'):r.stdout.rfind('}') + 1], encoding='utf-8', newline='\n')
        ev = j['value']; print('export: pages', ev.get('pages'), 'files', [(f['name'], f.get('size'), f.get('ok')) for f in ev.get('files', [])], 'errs', ev.get('errs'), flush=True)
        ds = ev.get('drcSummary') or {}
        print('DRC total', ds.get('total'), 'byType', ds.get('byType'), 'byRule', ds.get('byRule'), flush=True)
        rc = 0
    finally:
        run(['session', 'close', sid], 60)
    ex = subprocess.run([sys.executable, str(ROOT / 'tools/eda/main_power/extract_svgs_v30.py'), '--out', str(DELIV)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    print('extract:', (ex.stdout + ex.stderr).strip()[-300:], flush=True)
    target = DELIV / 'MainPower_24V_Isolated'
    if target.exists(): shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(dst, target)
    ep = target / (NAME + '.eprj3')
    epj = json.loads(ep.read_text(encoding='utf-8')); epj['name'] = 'MainPower_24V_Isolated'
    ep.write_text(json.dumps(epj, ensure_ascii=False, indent=2), encoding='utf-8', newline='\n')
    ep.rename(target / 'MainPower_24V_Isolated.eprj3')
    print('synced ->', target, flush=True)
    return rc

if __name__ == '__main__':
    sys.exit(main())
