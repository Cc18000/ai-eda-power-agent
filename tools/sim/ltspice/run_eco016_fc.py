#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_eco016_fc.py - parallel runner for the ECO-016 downstream full-chain cases (seq start-up, corner steady, steps, OVP).

Usage: python run_eco016_fc.py batch <batch.json> [workers]
Each case: {"name":..., "timeout":..., "win":... (unused) , ...kwargs passed to build_fullchain.build()}
Results merged into out/eco016_fc.json; metrics come from the .meas block in the LTspice log.
"""
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_fullchain as FC  # noqa: E402

LSP = r"D:/tool/soft/LTspice/LTspice/LTspice.exe"
CIR = os.path.join(HERE, "cir")
OUT = os.path.join(HERE, "out")
RES = os.path.join(OUT, os.environ.get("ECO_FC_RES", "eco016_fc.json"))


def parse_log(path):
    res = {}
    if not os.path.exists(path):
        return res
    txt = open(path, encoding="utf-8", errors="ignore").read()
    for ln in txt.splitlines():
        m = re.match(r"^([A-Za-z0-9_]+):.*?=\s*([-+0-9.eE]+)", ln.strip())
        if m:
            try:
                res[m.group(1).lower()] = float(m.group(2))
            except ValueError:
                pass
    res["_errors"] = [l for l in txt.splitlines() if ("trouble" in l.lower() or "simulation failed" in l.lower() or "fatal" in l.lower())][:3]
    res["_elapsed"] = None
    for l in txt.splitlines():
        if l.lower().startswith("total elapsed time"):
            try:
                res["_elapsed"] = float(l.split(":")[1].strip().split()[0])
            except Exception:
                pass
    res["_warn_relax"] = sum(1 for l in txt.splitlines() if "tolerance relaxed" in l.lower())
    return res


def _one(case):
    name = case["name"]
    kw = dict(case)
    kw.pop("name")
    timeout = kw.pop("timeout", 300)
    p = FC.build(name, **kw)
    cir = os.path.join(CIR, name + ".cir")
    for f in (os.path.join(CIR, name + ".raw"), os.path.join(CIR, name + ".log")):
        if os.path.exists(f):
            os.remove(f)
    t = time.time()
    to = False
    try:
        subprocess.run([LSP, "-b", cir], timeout=timeout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        to = True
    r = parse_log(os.path.join(CIR, name + ".log"))
    vbus = kw.get("vbus", 21.2)
    if "vout_avg" in r and "irsh_avg" in r and abs(r.get("ivbus_avg", 0)) > 1e-6:
        r["pout_W"] = round(r["vout_avg"] * r["irsh_avg"], 3)
        r["pin_W"] = round(vbus * abs(r["ivbus_avg"]), 3)
        r["eff"] = round(r["pout_W"] / r["pin_W"], 4)
    r["_case"] = kw
    r["_wall_s"] = round(time.time() - t, 1)
    r["_timeout"] = to
    raw = os.path.join(CIR, name + ".raw")
    if os.path.exists(raw):
        os.remove(raw)
    return r


def main():
    mode = sys.argv[1]
    if mode == "batch":
        cases = json.load(open(sys.argv[2], encoding="utf-8"))
        workers = int(sys.argv[3]) if len(sys.argv) > 3 else 6
        os.makedirs(OUT, exist_ok=True)
        res = json.load(open(RES, encoding="utf-8")) if os.path.exists(RES) else {}
        t0 = time.time()
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(_one, c): c["name"] for c in cases}
            for fu in as_completed(futs):
                r = fu.result()
                nm = r["_case"].get("name") or ""
                res[fu_to_name(futs, fu)] = r
                print("%-26s vout=%.3f boost=%.2f vout_max=%.3f flt=%.2f eff=%s wall=%ss %s" % (
                    fu_to_name(futs, fu), r.get("vout_avg", float("nan")), r.get("vboost_avg", float("nan")), r.get("vout_max", float("nan")),
                    r.get("flt_max", float("nan")), r.get("eff"), r.get("_wall_s"),
                    ("TO" if r.get("_timeout") else "") + (" ERR " + str(r.get("_errors"))[:70] if r.get("_errors") else "")), flush=True)
                json.dump(res, open(RES, "w", encoding="utf-8"), indent=1)
        print("batch done in %.0fs" % (time.time() - t0))


def fu_to_name(futs, fu):
    return futs[fu]


if __name__ == "__main__":
    main()
