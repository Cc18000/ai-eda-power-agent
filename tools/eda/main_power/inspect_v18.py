#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""inspect_v18.py — 在 v1.8 快照副本上回读焊盘几何 + DRC 明细（只读探测，不写回工作区工程）"""
import io, json, os, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
WORKDIR = 'D:/work/YJ/Lceda_Pro/projects'
SRC = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb_v18', 'MainPower_PCB_v18_l2')
PROJ = 'MainPower_PCB_v18_insp'
OUT = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb_v18', 'reports')

def run(args, timeout=180):
    return subprocess.run([CLI] + args, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
def parse(txt):
    i = txt.find('{"ok"')
    if i < 0: return None
    j = txt.rfind('}')
    try: return json.loads(txt[i:j+1])
    except Exception: return None
def sessions():
    r = run(['session', 'list'], 60); j = parse(r.stdout); return (j or {}).get('value') or []
def invoke(sid, js, t=240000):
    r = run(['invoke', '--session', sid, '--code-file', js, '--timeout', str(t)], t/1000.0+90)
    j = parse(r.stdout)
    if not j or not j.get('ok'): raise RuntimeError('invoke failed: %s | %s' % ((r.stdout or '')[-800:], (r.stderr or '')[-300:]))
    return j.get('value')

def main():
    target = os.path.join(WORKDIR, PROJ)
    if os.path.isdir(target):
        for s in sessions():
            if s.get('status') == 'alive' and (s.get('path') or '').replace('\\','/').lower().startswith(target.replace('\\','/').lower()):
                run(['session', 'close', s['sessionId']], 60)
        shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(SRC, target)
    old = os.path.join(target, 'MainPower_PCB_v18_l2.eprj3'); new = os.path.join(target, PROJ + '.eprj3')
    p = json.loads(io.open(old, encoding='utf-8').read()); p['name'] = PROJ
    io.open(new, 'w', encoding='utf-8', newline='\n').write(json.dumps(p, ensure_ascii=False, indent=2)); os.remove(old)
    r = run(['open', '--path', new, '--headless', 'true'], 150); j = parse(r.stdout)
    if not j or not j.get('ok'): raise RuntimeError('open failed: ' + r.stdout[-400:])
    sid = j['value']['sessionId']; print('session', sid)
    try:
        pads = invoke(sid, os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_31_dump_pads.js'))
        io.open(os.path.join(OUT, '31_pads.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(pads, ensure_ascii=False, indent=1))
        print('pads: comps', len(pads.get('comps') or []), 'allPads', len(pads.get('allPads') or []))
        det = invoke(sid, os.path.join(ROOT, 'tools', 'eda', 'main_power', 'layout_v18_drc_detail.js'), 300000)
        io.open(os.path.join(OUT, '32_drc_detail.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(det, ensure_ascii=False, indent=1))
        print('drc detail n', det.get('n'), det.get('counts'))
    finally:
        run(['session', 'close', sid], 60)
if __name__ == '__main__': main()
