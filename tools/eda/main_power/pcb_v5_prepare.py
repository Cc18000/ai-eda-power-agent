#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pcb_v5_prepare.py — fresh PCB working copy from schematic v4.2 (grafts blank PCB1/Board1 shell from v20 placeholder),
links schematic->PCB via real JLCEDA CLI, imports changes (129 comps / 65 nets), dumps real pad geometry.
Usage: python tools/eda/main_power/pcb_v5_prepare.py [--name PVL5_HHMMSS]
"""
import json, io, os, shutil, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
WS = Path('D:/work/YJ/Lceda_Pro/projects')
SRC = ROOT / 'hardware/eda/main_power_v42/MainPower_24V_Isolated'
SHELL = ROOT / 'hardware/eda/main_power_v20/MainPower_24V_Isolated'   # empty PCB1/Board1 shell (not the placed v20 PCB deliverable)
OUT = ROOT / 'hardware/eda/main_power_pcb_v42/reports'
TOOLS = ROOT / 'tools/eda/main_power'
BOARD_UUID = '4dd560debfa88392'

def run(a, t=240):
    return subprocess.run([CLI] + a, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=t)

def parse(t):
    i = t.find('{"ok"')
    if i < 0: return None
    try: return json.loads(t[i:t.rfind('}') + 1])
    except Exception: return None

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    name = 'PVL5_' + time.strftime('%H%M%S')
    if '--name' in sys.argv:
        name = sys.argv[sys.argv.index('--name') + 1]
    dst = WS / name
    if dst.exists(): raise SystemExit('exists ' + str(dst))
    shutil.copytree(SRC, dst)
    shutil.copytree(SHELL / 'pcb', dst / 'pcb'); shutil.copytree(SHELL / 'panel', dst / 'panel')
    old = dst / 'MainPower_24V_Isolated.eprj3'; new = dst / (name + '.eprj3')
    ep = json.loads(old.read_text(encoding='utf-8'))
    sh = json.loads((SHELL / 'MainPower_24V_Isolated.eprj3').read_text(encoding='utf-8'))
    ep['name'] = name
    ep['profile']['boards'] = sh['profile']['boards']
    ep['profile']['pcbs'] = sh['profile']['pcbs']
    ep['profile']['panels'] = sh['profile']['panels']
    for s in ep['profile']['schematics'].values(): s['board'] = BOARD_UUID
    if not ep['config'].get('settings'):
        ep['config']['settings'] = sh['config']['settings']
    new.write_text(json.dumps(ep, ensure_ascii=False, indent=2), encoding='utf-8', newline='\n'); old.unlink()
    print('work copy:', dst, flush=True)
    r = run(['open', '--path', str(new).replace('\\', '/'), '--headless', 'true'], 180)
    j = parse(r.stdout); assert j and j.get('ok'), r.stdout[-800:] + r.stderr[-400:]
    sid = j['value']['sessionId']; print('session', sid, flush=True)
    try:
        for js, outn in (('pcb_10_link_import.js', '01_link_import.json'), ('pcb_40_dump_geom.js', '31_geom_raw.json')):
            r = run(['invoke', '--session', sid, '--code-file', str(TOOLS / js), '--timeout', '300000'], 420)
            j = parse(r.stdout)
            if not j or not j.get('ok'):
                print(js, 'FAIL', r.stdout[-1500:], r.stderr[-500:]); return 1
            (OUT / outn).write_text(r.stdout[r.stdout.find('{"ok"'):r.stdout.rfind('}') + 1], encoding='utf-8', newline='\n')
            v = j['value']
            if js.startswith('pcb_10'):
                print('link/import:', v.get('importOk'), 'comps', v.get('compsAfter'), 'nets', v.get('netsAfter'), 'linkedBefore', v.get('linkedBefore'), 'createdBoard', v.get('createdBoard'), flush=True)
            else:
                print('geom comps', len(v.get('comps') or []), 'pads', len(v.get('allPads') or []), flush=True)
                for c in (v.get('comps') or [])[:4]:
                    print(' ', c['des'], round(c['x'], 1), round(c['y'], 1), c['rot'], c['layer'], len(c.get('refs') or []), flush=True)
    finally:
        run(['session', 'close', sid], 60)
    (OUT / 'work_copy.txt').write_text(str(dst).replace('\\', '/') + '\n', encoding='utf-8')
    return 0

if __name__ == '__main__':
    sys.exit(main())
