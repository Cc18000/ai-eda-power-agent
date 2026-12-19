#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_v42_schematic.py — generate schematic v4.2 (ECO-018 stock-recovery LCSC swaps on the v4.1 circuit) from a pristine template project copy
in the EDA workspace, export netlist/SVGs/DRC, and sync the project into hardware/eda/main_power_v42.

Steps (same CLI session):
  1) open temp copy D:/work/YJ/Lceda_Pro/projects/PV42_<HHMMSS> headless
  2) invoke poe40q/_gen_create.js  -> project-library device POE40Q-24ED (C39327599), in-memory only
  3) invoke gen_main_power_v42.js  -> 8 pages, 129 parts, 65 nets (v4.1 circuit, ECO-018 part numbers)
  4) invoke export_main_power_v42.js -> netlist / SVG bundle / DRC
  5) close session; extract_svgs_v42.py -> 8 standalone SVGs
  6) copy project into hardware/eda/main_power_v42/MainPower_24V_Isolated (eprj3 normalized)
"""
import json, os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
WS = Path('D:/work/YJ/Lceda_Pro/projects')
SRC = WS / 'MainPower_Template'  # pristine blank template (same base v2.0 used; NOT the GUI project)
DELIV = ROOT / 'hardware/eda/main_power_v42'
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
    NAME = 'PV42_' + time.strftime('%H%M%S')
    dst = WS / NAME
    if dst.exists():
        raise SystemExit('exists: ' + str(dst))
    shutil.copytree(SRC, dst)
    old = dst / 'MainPower_Template.eprj3'
    new = dst / (NAME + '.eprj3')
    p = json.loads(old.read_text(encoding='utf-8'))
    p['name'] = NAME
    p['content'] = 'AI_EDA main power schematic v4.2 (ECO-018: in-stock LCSC swaps on the v4.1 circuit - C15874 SS310, C23212, C1589, C167967, C2992384, C544529 INA240 TSSOP-8 pin remap, C53190548; 8 pages, 129 parts)'
    new.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding='utf-8', newline='\n')
    old.unlink()
    r = run(['open', '--path', str(new).replace('\\', '/'), '--headless', 'true'], 150)
    j = parse(r.stdout)
    assert j and j.get('ok'), r.stdout[-500:]
    sid = j['value']['sessionId']
    print('session', sid, NAME, flush=True)
    DELIV.mkdir(parents=True, exist_ok=True)
    rc = 1
    try:
        # 1) project-library custom device T1 = POE40Q-24ED (must run first in this session)
        r = run(['invoke', '--session', sid, '--code-file', str(TOOLS / 'poe40q/_gen_create.js'), '--timeout', '180000'], 260)
        j = parse(r.stdout)
        if not j or not j.get('ok'):
            print('CREATEFAIL', r.stdout[-2000:], r.stderr[-600:]); return 1
        (DELIV / 'poe40q_create_report.json').write_text(r.stdout[r.stdout.find('{"ok"'):r.stdout.rfind('}') + 1], encoding='utf-8', newline='\n')
        cv = j['value']
        print('poe40q create: sym', cv.get('symUuid'), 'fp', cv.get('fpUuid'), 'dev', cv.get('devUuid'), 'device', (cv.get('device') or {}).get('name'), 'symPins', len(cv.get('symPins') or []), 'fpPads', len(cv.get('fpPads') or []), flush=True)
        if not cv.get('devUuid') or not cv.get('device'):
            print('CREATE incomplete', json.dumps(cv.get('steps'), ensure_ascii=False)[:800]); return 1

        # 2) schematic generator
        r = run(['invoke', '--session', sid, '--code-file', str(TOOLS / 'gen_main_power_v42.js'), '--timeout', '480000'], 560)
        j = parse(r.stdout)
        if not j or not j.get('ok'):
            print('GENFAIL', r.stdout[-3000:], r.stderr[-600:]); return 1
        (DELIV / 'gen_report.json').write_text(r.stdout[r.stdout.find('{"ok"'):r.stdout.rfind('}') + 1], encoding='utf-8', newline='\n')
        v = j['value']
        print('gen: placed', v.get('partCount'), 'pages', v.get('pageCount'), 'name', (v.get('schematic') or {}).get('name'), 'errors', v.get('errorCount'), 'warnings', len(v.get('warnings') or []), 'collisions', v.get('collisionCount'), 'nc', len(v.get('ncPins') or []), 'marked', len(v.get('noConnectMarked') or []), 'attrHidden', v.get('attrHidden'), flush=True)
        print('gen layout:', v.get('layout'), 'grid aligned', (v.get('grid') or {}).get('alignedParts'), 'shifted', (v.get('grid') or {}).get('shiftedParts'), 'partial', (v.get('grid') or {}).get('partialParts'), flush=True)
        if v.get('errors'): print('ERR SAMPLE', json.dumps(v['errors'][:10], ensure_ascii=False))
        if v.get('warnings'): print('WARN SAMPLE', json.dumps(v['warnings'][:12], ensure_ascii=False))
        if v.get('collisions'): print('COLL SAMPLE', json.dumps(v['collisions'][:12], ensure_ascii=False))

        # 3) export
        r = run(['invoke', '--session', sid, '--code-file', str(TOOLS / 'export_main_power_v42.js'), '--timeout', '300000'], 380)
        j = parse(r.stdout)
        if not j or not j.get('ok'):
            print('EXPORTFAIL', r.stdout[-2000:], r.stderr[-400:]); return 1
        (DELIV / 'export_report.json').write_text(r.stdout[r.stdout.find('{"ok"'):r.stdout.rfind('}') + 1], encoding='utf-8', newline='\n')
        ev = j['value']
        print('export: pages', ev.get('pages'), 'files', [(f['name'], f.get('size'), f.get('ok')) for f in ev.get('files', [])], 'errs', ev.get('errs'), flush=True)
        ds = ev.get('drcSummary') or {}
        print('DRC total', ds.get('total'), 'byType', ds.get('byType'), 'byRule', ds.get('byRule'), flush=True)
        if ds.get('items'): print('DRC items sample', json.dumps(ds['items'][:10], ensure_ascii=False))
        rc = 0
    finally:
        run(['session', 'close', sid], 60)
    ex = subprocess.run([sys.executable, str(TOOLS / 'extract_svgs_v42.py'), '--out', str(DELIV)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    print('extract:', (ex.stdout + ex.stderr).strip()[-400:], flush=True)
    target = DELIV / 'MainPower_24V_Isolated'
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(dst, target)
    ep = target / (NAME + '.eprj3')
    epj = json.loads(ep.read_text(encoding='utf-8'))
    epj['name'] = 'MainPower_24V_Isolated'
    epj['content'] = 'AI_EDA main power schematic v4.2 (ECO-018: in-stock LCSC swaps on the v4.1 circuit - C15874 SS310, C23212, C1589, C167967, C2992384, C544529 INA240 TSSOP-8 pin remap, C53190548; 8 pages, 129 parts)'
    ep.write_text(json.dumps(epj, ensure_ascii=False, indent=2), encoding='utf-8', newline='\n')
    ep.rename(target / 'MainPower_24V_Isolated.eprj3')
    print('synced ->', target, flush=True)
    return rc


if __name__ == '__main__':
    sys.exit(main())
