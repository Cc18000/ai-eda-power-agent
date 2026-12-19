#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_v41_stock_alt.py — verify candidate stock-recovery LCSC parts resolve/place in the JLCEDA library.

Uses a pristine template copy in the EDA workspace (never the signed-off / GUI projects), headless CLI,
runs probe_v41_stock_alt.js, saves hardware/bom/probe_v41_stock_alt.json, closes session, deletes temp copy.
"""
import json, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
WS = Path('D:/work/YJ/Lceda_Pro/projects')
SRC = WS / 'MainPower_Template'
OUT = ROOT / 'hardware/bom/probe_v41_stock_alt.json'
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
    NAME = 'PV41SA_' + time.strftime('%H%M%S')
    dst = WS / NAME
    if dst.exists():
        raise SystemExit('exists: ' + str(dst))
    shutil.copytree(SRC, dst)
    old = dst / 'MainPower_Template.eprj3'
    new = dst / (NAME + '.eprj3')
    p = json.loads(old.read_text(encoding='utf-8'))
    p['name'] = NAME
    p['content'] = 'AI_EDA v4.1 stock-recovery library probe (temp copy)'
    new.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding='utf-8', newline='\n')
    old.unlink()
    r = run(['open', '--path', str(new).replace('\\', '/'), '--headless', 'true'], 150)
    j = parse(r.stdout)
    if not j or not j.get('ok'):
        print('OPENFAIL', r.stdout[-800:], r.stderr[-400:])
        return 1
    sid = j['value']['sessionId']
    print('session', sid, NAME, flush=True)
    rc = 1
    try:
        r = run(['invoke', '--session', sid, '--code-file', str(TOOLS / 'probe_v41_stock_alt.js'), '--timeout', '180000'], 260)
        j = parse(r.stdout)
        if not j or not j.get('ok'):
            print('PROBEFAIL', r.stdout[-2000:], r.stderr[-400:])
            return 1
        v = j['value']
        v['probed_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
        v['project'] = NAME
        OUT.write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
        for id_, d in v.get('devices', {}).items():
            pl = v.get('placed', {}).get(id_, {})
            pins = v.get('pins', {}).get(id_, [])
            print(id_, '|', (d or {}).get('name'), '| fp=', (d or {}).get('fp'), '| placed=', 'ok' if pl.get('pid') else pl.get('err', 'no'), '| pins=', len(pins), flush=True)
        rc = 0
    finally:
        run(['session', 'close', sid], 60)
        shutil.rmtree(dst, ignore_errors=True)
    return rc


if __name__ == '__main__':
    sys.exit(main())
