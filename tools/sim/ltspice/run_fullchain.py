#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_fullchain.py — generate + run the downstream Boost+Buck case matrix and parse .meas results."""
import json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_fullchain as B

LSP = r"D:/tool/soft/LTspice/LTspice/LTspice.exe"
CASES = [
    # name, kwargs
    ("st_0p5", dict(vset=0.5, ilim=1.0, i0=1.0)),
    ("st_5",   dict(vset=5.0, ilim=1.0, i0=1.0)),
    ("st_12",  dict(vset=12.0, ilim=1.0, i0=1.0)),
    ("st_24",  dict(vset=24.0, ilim=16/24, i0=0.6667)),
    ("st_36",  dict(vset=36.0, ilim=16/36, i0=0.4444)),
    ("st_55",  dict(vset=55.0, ilim=16/55, i0=0.2909)),
    ("step12", dict(vset=12.0, ilim=1.0, i0=0.1, i1=0.95, tstep=0.02)),
    ("step24", dict(vset=24.0, ilim=16/24, i0=0.2, i1=0.65, tstep=0.02)),
    ("ocp",    dict(vset=5.0, ilim=3.0, i0=2.5)),
    ("ovp",    dict(vset=59.0, ilim=1.0, i0=0.1)),
]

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
    errs = [l for l in txt.splitlines() if ("trouble" in l.lower() or "simulation failed" in l.lower() or "fatal" in l.lower())]
    res["_errors"] = errs[:3]
    res["_elapsed"] = None
    for l in txt.splitlines():
        if l.lower().startswith("total elapsed time"):
            try: res["_elapsed"] = float(l.split(":")[1].strip().split()[0])
            except Exception: pass
    return res

def main(only=None, timeout=400):
    out = {}
    for name, kw in CASES:
        if only and name not in only:
            continue
        kw.setdefault("tstop", 0.04)
        kw.setdefault("maxstep", "80n")
        p = B.build(name, prebias=True, **kw)
        cir = os.path.join(HERE, "cir", name + ".cir")
        raw = os.path.join(HERE, "cir", name + ".raw")
        log = os.path.join(HERE, "cir", name + ".log")
        for f in (raw, log):
            if os.path.exists(f): os.remove(f)
        try:
            subprocess.run([LSP, "-b", cir], timeout=timeout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        except subprocess.TimeoutExpired:
            pass
        r = parse_log(log)
        # derived
        if "vout_avg" in r and "irsh_avg" in r and "ivbus_avg" in r and abs(r["ivbus_avg"]) > 1e-6:
            pout = r["vout_avg"] * r["irsh_avg"]
            pin = 21.2 * abs(r["ivbus_avg"])
            r["pout_W"] = round(pout, 3); r["pin_W"] = round(pin, 3); r["eff"] = round(pout / pin, 4)
        r["_case"] = dict(kw)
        out[name] = r
        if os.path.exists(raw):
            os.remove(raw)
        print(name, "OK" if r.get("_elapsed") else "FAILED", "vout=%.3f vboost=%.3f irsh=%.3f il3max=%.2f eff=%s err=%s" % (
            r.get("vout_avg", float("nan")), r.get("vboost_avg", float("nan")), r.get("irsh_avg", float("nan")), r.get("il3_max", float("nan")), r.get("eff"), r.get("_errors")), flush=True)
    json.dump(out, open(os.path.join(HERE, "out", "fullchain_results.json"), "w", encoding="utf-8"), indent=1)
    return out

if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    main(only=sys.argv[1:] or None)
