#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pcb_v5_run.py — open the PVL5 work copy (from hardware/eda/main_power_pcb_v42/reports/work_copy.txt) in a real JLCEDA CLI session,
invoke one or more JS files in order and save each result envelope value. Usage: pcb_v5_run.py out_prefix js1.js [js2.js ...]"""
import json, io, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
OUT = ROOT / 'hardware/eda/main_power_pcb_v42/reports'

def run(a, t=240):
    return subprocess.run([CLI] + a, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=t)

def parse(t):
    i = t.find('{"ok"')
    if i < 0: return None
    try: return json.loads(t[i:t.rfind('}') + 1])
    except Exception: return None

def main():
    wc = Path((OUT / 'work_copy.txt').read_text(encoding='utf-8').strip())
    eprj = next(wc.glob('*.eprj3'))
    jobs = sys.argv[1:]
    r = run(['open', '--path', str(eprj).replace('\\', '/'), '--headless', 'true'], 180)
    j = parse(r.stdout)
    if not j or not j.get('ok'): print('OPENFAIL', r.stdout[-800:], r.stderr[-400:]); return 1
    sid = j['value']['sessionId']; print('session', sid, flush=True)
    rc = 0
    try:
        for job in jobs:
            outn, js = job.split('=', 1)
            t0 = time.time()
            r = run(['invoke', '--session', sid, '--code-file', str(Path(js).resolve()), '--timeout', '420000'], 520)
            j = parse(r.stdout)
            if not j or not j.get('ok'):
                print('FAIL', js, r.stdout[-1500:], r.stderr[-500:], flush=True); rc = 1; break
            val = j['value']
            (OUT / outn).write_text(json.dumps(val, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
            print('ok', js, '->', outn, 'in %.1fs' % (time.time() - t0), flush=True)
            if isinstance(val, dict):
                for k in ('placed', 'missing', 'compsAfter', 'importOk', 'saved', 'drcPass', 'error', 'holes', 'bandRegion'):
                    if k in val: print('   ', k, str(val[k])[:200], flush=True)
    finally:
        run(['session', 'close', sid], 60)
    return rc

if __name__ == '__main__':
    sys.exit(main())
