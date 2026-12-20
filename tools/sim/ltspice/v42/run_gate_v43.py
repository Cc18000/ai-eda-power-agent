#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_gate_v43.py - v4.3 whole-circuit gate suite (parallel LTspice runs), outputs under cir/gate_v43/."""
import os, subprocess, sys, time, json, shutil
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_v42_full as B
CIR = HERE / 'cir'
OUT = CIR / 'gate_v43'
OUT.mkdir(exist_ok=True)
LT = 'D:/tool/soft/LTspice/LTspice/LTspice.exe'
NET = str(HERE / 'netlist_v43_u8fix.json')
common = dict(netjson=NET, save_set='gate', tboot_ms=2.0, maxstep='300n', reltol='5e-3', trtol=15, mode='cold')
cases = {
 # steady / startup points (resistive load ~0.95*Irated so CV has margin)
 'cold_0p5v_R': dict(common, vin=24, vset=0.5, iset=1.0, iload=0.95, load_resistive=True, tstop=0.28),
 'cold_5v_R':   dict(common, vin=24, vset=5.0, iset=1.0, iload=0.95, load_resistive=True, tstop=0.28),
 'cold_24v_R':  dict(common, vin=24, vset=24.0, iset=1.0, iload=0.55, load_resistive=True, tstop=0.34),
 'cold_55v_R':  dict(common, vin=24, vset=55.0, iset=1.0, iload=0.235, load_resistive=True, tstop=0.40),
 'cold_22v_24v_R': dict(common, vin=22, vset=24.0, iset=1.0, iload=0.55, load_resistive=True, tstop=0.34),
 'cold_26v_24v_R': dict(common, vin=26, vset=24.0, iset=1.0, iload=0.55, load_resistive=True, tstop=0.34),
 # protection: OCP injection (5V, 2 ohm load, CC limit overridden) and hardware OVP (Vset 59, SW OVP disabled)
 'ocp_5v_2ohm': dict(common, vin=24, vset=5.0, iset=3.0, iload=2.5, ilim_cap=99.0, load_resistive=True, tstop=0.27),
 'ovp_59v_hw':  dict(common, vin=24, vset=59.0, iset=0.1, iload=0.09, load_resistive=True, swovp_en=0, tstop=0.37),
}
only = sys.argv[1:] if len(sys.argv) > 1 else list(cases)
procs = {}
for name in only:
    cfg = dict(cases[name])
    p = B.build_case(name, cfg)
    dst = OUT / p.name
    shutil.copy(p, dst)
    logp = OUT / (name + '.log')
    procs[name] = (subprocess.Popen([LT, '-b', str(dst)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), time.time(), logp)
    print('started', name, flush=True)
status = {}
for name, (proc, t0, logp) in procs.items():
    try:
        rc = proc.wait(timeout=900)
    except subprocess.TimeoutExpired:
        proc.kill(); rc = -9
    status[name] = {'rc': rc, 'wall_s': round(time.time() - t0, 1), 'done': logp.exists() and 'Total elapsed time' in logp.read_text(errors='replace')}
    print('finished', name, status[name], flush=True)
(OUT / 'run_status.json').write_text(json.dumps(status, indent=1), encoding='utf-8')
