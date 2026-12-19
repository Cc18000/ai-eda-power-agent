import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import build_fullchain as FC, run_fullchain as RF
OUT = os.path.join(HERE, "out")
res = {}
for nm, kw in (("start_12v_0p9A", dict(vset=12.0, ilim=1.0, i0=0.9, i1=0.9, tstop=0.25)),
               ("start_5v_1A", dict(vset=5.0, ilim=1.0, i0=1.0, i1=1.0, tstop=0.25)),
               ("start_55v_0p27A", dict(vset=55.0, ilim=16/55, i0=0.27, i1=0.27, tstop=0.25))):
    p = FC.build(nm, prebias=False, maxstep="100n", **kw)
    raw = p[:-4] + ".raw"
    for f in (raw, p[:-4] + ".log"):
        if os.path.exists(f): os.remove(f)
    t = time.time(); to = False
    try:
        import subprocess
        subprocess.run([RF.LSP, "-b", p], timeout=220, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        to = True
    r = RF.parse_log(p[:-4] + ".log"); r["_wall_s"] = time.time() - t; r["_timeout"] = to; r["_case"] = kw
    if os.path.exists(raw): os.remove(raw)
    res[nm] = r
    print(nm, "vout_avg", r.get("vout_avg"), "vboost_avg", r.get("vboost_avg"), "vout_max", r.get("vout_max"), "to", to, "wall", round(r["_wall_s"],1), "err", r.get("_errors"), flush=True)
json.dump(res, open(os.path.join(OUT, "startup_results.json"), "w", encoding="utf-8"), indent=1)
