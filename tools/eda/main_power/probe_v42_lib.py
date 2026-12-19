#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_v42_lib.py — run probe_v42_lib.js in a temp project copy PV42_probe_<HHMMSS> (real EDA CLI, headless).

Copies the pristine MainPower_Template -> D:/work/YJ/Lceda_Pro/projects/PV42_probe_<HHMMSS>,
opens headless, invokes probe_v42_lib.js, writes hardware/bom/probe_v42_lib.json, closes the
session and removes the temporary project copy (only our own PV42_probe_* dir is touched).
"""
import json, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
WS = Path('D:/work/YJ/Lceda_Pro/projects')
SRC = WS / 'MainPower_Template'
TOOLS = ROOT / 'tools/eda/main_power'


def run(a, t=180):
    return subprocess.run([CLI] + a, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=t)


def parse(t):
    i = t.find('{"ok"')
    if i < 0:
        return None
    try:
        return json.loads(t[i:t.rfind('}') + 1])
    except Exception:
        return None


def main():
    NAME = 'PV42_probe_' + time.strftime('%H%M%S')
    dst = WS / NAME
    if dst.exists():
        raise SystemExit('exists: ' + str(dst))
    shutil.copytree(SRC, dst)
    old = dst / 'MainPower_Template.eprj3'
    new = dst / (NAME + '.eprj3')
    p = json.loads(old.read_text(encoding='utf-8'))
    p['name'] = NAME
    p['content'] = 'AI_EDA v4.2 ECO-018 library probe (temp; deleted after run)'
    new.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding='utf-8', newline='\n')
    old.unlink()
    r = run(['open', '--path', str(new).replace('\\', '/'), '--headless', 'true'], 150)
    j = parse(r.stdout)
    if not (j and j.get('ok')):
        print('OPENFAIL', r.stdout[-1000:], r.stderr[-500:]); return 1
    sid = j['value']['sessionId']
    print('session', sid, NAME, flush=True)
    try:
        r = run(['invoke', '--session', sid, '--code-file', str(TOOLS / 'probe_v42_lib.js'), '--timeout', '240000'], 300)
        j = parse(r.stdout)
        if not j or not j.get('ok'):
            print('PROBEFAIL', r.stdout[-3000:], r.stderr[-600:]); return 1
        v = j['value']
        (ROOT / 'hardware/bom/probe_v42_lib.json').write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding='utf-8')
        for lc in v.get('primary', []) + v.get('fallback', []) + v.get('bom_only', []):
            d = (v.get('devices') or {}).get(lc)
            if not d or d.get('err') or d.get('error'):
                print(lc, 'FAILED', json.dumps(d, ensure_ascii=False)[:200]); continue
            pins = (v.get('pins') or {}).get(lc) or []
            print(lc, '|', d.get('name'), '|', (d.get('other') or {}).get('Supplier Footprint'), '| fp:', ((v.get('placed') or {}).get(lc) or {}).get('footprint'), '| pins:', [(x['n'], x['nm'], x['side'], x['x'], x['y']) for x in pins])
        return 0
    finally:
        run(['session', 'close', sid], 60)
        time.sleep(1.0)
        shutil.rmtree(dst, ignore_errors=True)
        print('removed temp', dst, 'exists' if dst.exists() else 'ok', flush=True)


if __name__ == '__main__':
    sys.exit(main())
