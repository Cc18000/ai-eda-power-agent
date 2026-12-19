#!/usr/bin/env python3
import json, io, os, shutil, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
WS = Path('D:/work/YJ/Lceda_Pro/projects')
SRC = ROOT / 'hardware/eda/main_power_v20/MainPower_24V_Isolated'
OUT = ROOT / 'hardware/eda/main_power_pcb_v20/reports'
def run(a, t=180): return subprocess.run([CLI]+a, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=t)
def parse(t):
    i = t.find('{"ok"')
    return json.loads(t[i:t.rfind('}')+1]) if i >= 0 else None
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    name = 'MainPower_PCB_v20_' + time.strftime('%H%M%S')
    dst = WS / name
    if dst.exists(): shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(SRC, dst)
    old = dst / 'MainPower_24V_Isolated.eprj3'; new = dst / (name + '.eprj3')
    p = json.loads(old.read_text(encoding='utf-8')); p['name'] = name
    new.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding='utf-8', newline='\n'); old.unlink()
    r = run(['open', '--path', str(new).replace('\\','/'), '--headless', 'true'], 150); j = parse(r.stdout); assert j and j.get('ok'), r.stdout[-400:]
    sid = j['value']['sessionId']; print('session', sid)
    try:
        r = run(['invoke', '--session', sid, '--code-file', str(ROOT/'tools/eda/main_power/pcb_10_link_import.js'), '--timeout', '240000'], 360)
        j = parse(r.stdout)
        if not j or not j.get('ok'): print('LINKFAIL', r.stdout[-1200:]); return 1
        (OUT/'01_link_import.json').write_text(r.stdout[r.stdout.find('{"ok"'):r.stdout.rfind('}')+1], encoding='utf-8', newline='\n')
        v = j['value']; print('link/import:', v.get('importOk'), 'comps', v.get('compsAfter'), 'nets', v.get('netsAfter'))
        r = run(['invoke', '--session', sid, '--code-file', str(ROOT/'tools/eda/main_power/pcb_40_dump_geom.js'), '--timeout', '240000'], 360)
        j = parse(r.stdout)
        if not j or not j.get('ok'): print('DUMPFAIL', r.stdout[-1200:]); return 1
        (OUT/'31_geom.json').write_text(r.stdout[r.stdout.find('{"ok"'):r.stdout.rfind('}')+1], encoding='utf-8', newline='\n')
        cs = j['value'].get('comps') or []
        print('geom comps', len(cs), 'pads', len(j['value'].get('allPads') or []))
        for c in cs[:3]: print(' ', c['des'], round(c['x'],1), round(c['y'],1), c['rot'], c['layer'], len(c.get('refs') or []))
    finally:
        run(['session', 'close', sid], 60)
    return 0
if __name__ == '__main__': sys.exit(main())
