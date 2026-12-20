#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_eco023_w25.py - ECO-023 step 1: 25 W envelope feasibility with proposed hardware
(T1 Coilcraft POE51Q-24ED 22.2uH/4.7A/Lk 0.11uH, R_CS 0.20 ohm, UC3843 slope comp 0.28 Vpp,
 U7 INA241A3 8V/us 1.1MHz, U8 LMV393 0.35us, OCP comparator on unfiltered I_SENSE, POUT_MAX 25 W).

Only reads the v4.3 netlist (netlist_v43_u8fix.json); the baseline final_v43 matrix uses
the default cfg of build_v42_full.py (SLPP=0, INA240/LM393, R_CS 0.30) and is unaffected.
"""
import os, subprocess, sys, time, json, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_v42_full as B

OUT = HERE / 'cir' / 'eco023_w25'
OUT.mkdir(exist_ok=True)
LT = 'D:/tool/soft/LTspice/LTspice/LTspice.exe'
NET = str(HERE / 'netlist_v43_u8fix.json')
MAXW = int(os.environ.get('E23_MAXW', '6'))
TIMEOUT = int(os.environ.get('E23_TIMEOUT', '2400'))

# ECO-023 D2-D5 hardware configuration under test
ECO23 = dict(
    lm_uH=22.2, lk_uH=0.11,
    t1_label="Coilcraft POE51Q-24ED (ECO-023 D2): Lm=22.2uH +-10%, Isat=4.7A, 1:1:0.5, Lk=0.11uH",
    rcs_scale=0.20 / 0.30,                      # R_CS 0.30 -> 0.20 ohm (2 x 0.10)
    slope_comp_pp=0.28,                         # D3: CT buffer + R_slope 5.1k / C_slope 100nF into ISENSE
    u7_model="INA241_V42", u8_model="LMV393_V42",
    ocp_fast=1,                                 # D5: U8 pin2 senses I_SENSE before RS4/C34
    pout_max=25.0,
)
common = dict(netjson=NET, save_set='gate', tboot_ms=2.0, maxstep='300n', reltol='5e-3', trtol=15,
              mode='cold', iset=1.0, load_resistive=True)
common.update(ECO23)

cases = {
    'w25_22v':        dict(common, vin=22, vset=24.0, iload=1.0, tstop=0.36),
    'w25_22v_lmmin':  dict(common, vin=22, vset=24.0, iload=1.0, tstop=0.36, lm_uH=22.2 * 0.9),
    'w25_24v':        dict(common, vin=24, vset=24.0, iload=1.0, tstop=0.36),
    'w25_36v':        dict(common, vin=24, vset=36.0, iload=0.69, tstop=0.44),
    'w25_55v':        dict(common, vin=24, vset=55.0, iload=0.45, tstop=0.54),
    # ECO-023 B: hardware OCP path with INA241A3 + LMV393 + unfiltered I_SENSE comparator input
    'e23_ocp_5v_2ohm': dict(common, vin=24, vset=5.0, iset=3.0, iload=2.5, ilim_cap=99.0, tstop=0.27),
}


def run_one(n):
    p = B.build_case(n, dict(cases[n]))
    dst = OUT / p.name
    shutil.copy(p, dst)
    logp = OUT / (n + '.log')
    t0 = time.time()
    try:
        rc = subprocess.run([LT, '-b', str(dst)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=TIMEOUT).returncode
    except subprocess.TimeoutExpired:
        rc = -9
    done = logp.exists() and 'Total elapsed time' in logp.read_text(errors='replace')
    return n, {'rc': rc, 'wall_s': round(time.time() - t0, 1), 'done': done}


def main():
    only = sys.argv[1:] if len(sys.argv) > 1 else list(cases)
    print('running', len(only), 'cases maxw', MAXW, flush=True)
    status = {}
    with ThreadPoolExecutor(max_workers=MAXW) as ex:
        futs = {ex.submit(run_one, n): n for n in only}
        for f in as_completed(futs):
            n = futs[f]
            try:
                _, st = f.result()
            except Exception as e:
                st = {'rc': -1, 'error': repr(e), 'done': False}
            status[n] = st
            print('finished %-18s %s' % (n, st), flush=True)
            (OUT / 'run_status.json').write_text(json.dumps(status, indent=1), encoding='utf-8')
    print('ECO023_W25_DONE', flush=True)


if __name__ == '__main__':
    main()
