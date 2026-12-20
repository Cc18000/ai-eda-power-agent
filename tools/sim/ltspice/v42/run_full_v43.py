#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_full_v43.py - v4.3 whole-circuit comprehensive verification suite (17 new cases + 8 existing gates).

Outputs under tools/sim/ltspice/v42/cir/verify_v43/. Runs up to MAXW LTspice batch jobs in parallel.
"""
import os, subprocess, sys, time, json, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_v42_full as B

CIR = HERE / "cir"
OUT = CIR / "verify_v43"
OUT.mkdir(exist_ok=True)
LT = "D:/tool/soft/LTspice/LTspice/LTspice.exe"
NET = str(HERE / "netlist_v43_u8fix.json")
MAXW = int(os.environ.get("V43_MAXW", "6"))
TIMEOUT = int(os.environ.get("V43_TIMEOUT", "1800"))

common = dict(netjson=NET, save_set="gate", tboot_ms=2.0, maxstep="300n", reltol="5e-3", trtol=15,
              mode="cold", iset=1.0, load_resistive=True)

cases = {
    # --- output range extension (0.5/5/12/24/55 already in gate_v43) ---
    "cold_1v_R":   dict(common, vin=24, vset=1.0,  iload=0.95, tstop=0.28),
    "cold_36v_R":  dict(common, vin=24, vset=36.0, iload=0.36, tstop=0.38),
    "cold_48v_R":  dict(common, vin=24, vset=48.0, iload=0.27, tstop=0.40),
    # --- CC / current limit & 14 W envelope ---
    "cc_5v_0p2a":    dict(common, vin=24, vset=5.0,  iset=0.20, iload=0.60, tstop=0.28),
    "cc_12v_0p5a":   dict(common, vin=24, vset=12.0, iset=0.50, iload=1.00, tstop=0.30),
    "cc_24v_env":    dict(common, vin=24, vset=24.0, iset=1.00, iload=0.75, tstop=0.34),
    "cc_55v_env":    dict(common, vin=24, vset=55.0, iset=1.00, iload=0.35, tstop=0.40),
    # --- no load (PR-14 / FR-12) ---
    "noload_12v":    dict(common, vin=24, vset=12.0, iload=0.0, tstop=0.36),
    # --- Boost programmable setpoints (FR-05): 30/45/60 V, Buck at 12 V/0.95 A ---
    "boost30_12v":   dict(common, vin=24, vset=12.0, iload=0.95, vbset=30.0, tstop=0.30),
    "boost45_12v":   dict(common, vin=24, vset=12.0, iload=0.95, vbset=45.0, tstop=0.30),
    "boost60_12v":   dict(common, vin=24, vset=12.0, iload=0.95, vbset=60.0, tstop=0.30),
    # --- load step PR-07 (0 <-> 1 A at 12 V) ---
    "step_up_12v_0_1":   dict(common, vin=24, vset=12.0, iload=0.0, iload2=1.0, tstep=0.27, tstop=0.33),
    "step_down_12v_1_0": dict(common, vin=24, vset=12.0, iload=1.0, iload2=0.0, tstep=0.27, tstop=0.33),
    # --- line step 22 -> 26 V at 24 V/0.55 A ---
    "line_step_22_26":   dict(common, vin=22.0, vin2=26.0, t_vin=0.27, vset=24.0, iload=0.55, tstop=0.33),
    # --- protections ---
    "swovp_12v":   dict(common, vin=24, vset=12.0, iload=0.20, inj=(1.2, 0.27, 0.005, "VOUT_TERM"), tstop=0.30),
    "vbo72_ovp":   dict(common, vin=24, vset=12.0, iload=0.98, inj=(2.0, 0.27, 0.005, "VBOOST"), tstop=0.30),
    "short_12v":   dict(common, vin=24, vset=12.0, iload=30.0, tstop=0.30),
}


def run_one(name, cfg):
    p = B.build_case(name, cfg)
    dst = OUT / p.name
    shutil.copy(p, dst)
    logp = OUT / (name + ".log")
    t0 = time.time()
    try:
        rc = subprocess.run([LT, "-b", str(dst)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            timeout=TIMEOUT).returncode
    except subprocess.TimeoutExpired:
        rc = -9
    done = logp.exists() and "Total elapsed time" in logp.read_text(errors="replace")
    return name, {"rc": rc, "wall_s": round(time.time() - t0, 1), "done": done}


def main():
    only = sys.argv[1:] if len(sys.argv) > 1 else list(cases)
    status = {}
    print(f"running {len(only)} cases, max workers={MAXW}", flush=True)
    with ThreadPoolExecutor(max_workers=MAXW) as ex:
        futs = {ex.submit(run_one, n, dict(cases[n])): n for n in only}
        for f in as_completed(futs):
            name = futs[f]
            try:
                _, st = f.result()
            except Exception as e:
                st = {"rc": -1, "error": repr(e), "done": False}
            status[name] = st
            print("finished %-22s %s" % (name, st), flush=True)
            (OUT / "run_status.json").write_text(json.dumps(status, indent=1), encoding="utf-8")
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
