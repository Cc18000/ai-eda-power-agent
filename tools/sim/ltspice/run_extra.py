#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_extra.py — flyback extra runs (frozen vs fixA diagnostics), startup full-chain runs,
and collection of all flyback waveform metrics into tools/sim/ltspice/out/extra_results.json."""
import json, os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_flyback as FB
import build_fullchain as FC
import run_fullchain as RF
from raw_reader import RawFile

LSP = r"D:/tool/soft/LTspice/LTspice/LTspice.exe"
CIR = os.path.join(HERE, "cir")
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)


def run_cir(path, timeout=300):
    log = path[:-4] + ".log"
    raw = path[:-4] + ".raw"
    for f in (log, raw):
        if os.path.exists(f):
            os.remove(f)
    t = time.time()
    to = False
    try:
        subprocess.run([LSP, "-b", path], timeout=timeout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        to = True
    return time.time() - t, to


def fly_metrics(name, vin, iload, win):
    raw = os.path.join(CIR, name + ".raw")
    log = os.path.join(CIR, name + ".log")
    f = {"case": name, "vin": vin, "iload": iload}
    try:
        txt = open(log, encoding="utf-8", errors="ignore").read()
        f["elapsed"] = None
        for l in txt.splitlines():
            if l.lower().startswith("total elapsed time"):
                f["elapsed"] = float(l.split(":")[1].split()[0])
        f["errors"] = [l for l in txt.splitlines() if ("trouble" in l.lower() or "simulation failed" in l.lower())][:2]
    except Exception as e:
        f["log_err"] = str(e)
    r = RawFile(raw)
    d = r.data
    t = d["time"]
    t1 = float(t[-1])
    f["tend"] = t1
    m = t >= max(0.0, t1 - win)
    f["fsw_Hz"] = None
    try:
        g = d["V(g1)"][m]
        tt = t[m]
        idx = [i for i in range(1, len(g)) if g[i] > 6 >= g[i - 1]]
        if len(idx) > 2 and tt[-1] > tt[0]:
            f["fsw_Hz"] = (len(idx) - 1) / float(tt[-1] - tt[idx[0]])
        f["duty"] = float((g > 6).mean())
    except Exception as e:
        f["edge_err"] = str(e)
    vb = d["V(vbus)"][m]
    f.update(vbus_mean=float(vb.mean()), vbus_min=float(vb.min()), vbus_max=float(vb.max()), vbus_pp=float(vb.max() - vb.min()))
    sw = d["V(sw)"][m]
    swin = d["V(sw)"][t >= 0]
    f.update(vds_max=float(swin.max()), sw_mean=float(sw.mean()), sw_max_win=float(sw.max()))
    cl = d["V(clamp)"][m]
    f.update(clamp_mean=float(cl.mean()), clamp_max=float(cl.max()),
             p_rcd_W=float(((cl - vin) ** 2).mean() / 1175.0))
    lp = d["I(Lp)"][m]
    ls = d["I(Ls)"][m]
    f.update(ipk_pri=float(-lp.min()), ipri_reset_max=float(lp.max()), ipk_sec=float(-ls.min()),
             isec_reset_max=float(ls.max()))
    # RMS primary current (approx, over window)
    f["irms_pri"] = float((lp ** 2).mean() ** 0.5)
    try:
        il1 = d["I(L1)"][m]
        f["iL1_mean"] = float(il1.mean())
    except Exception:
        pass
    try:
        iin = d["I(Vin)"][m]
        iv = d["I(Vvcc)"][m]
        f["pin_vin_W"] = float(-vin * iin.mean())
        f["p_vcc_W"] = float(-12.0 * iv.mean())
        pout = float(vb.mean() * iload + vb.mean() ** 2 / 4700.0)
        f["pout_W"] = pout
        f["eff_stage"] = pout / max(1e-9, f["pin_vin_W"])
        # bias power drawn from 24V through 78M12 (linear reg): 24V * Ivcc
        f["eff_total"] = pout / max(1e-9, f["pin_vin_W"] + vin * (-iv.mean()))
    except Exception as e:
        f["pwr_err"] = str(e)
    cp = d["V(comp)"][m]
    f.update(comp_mean=float(cp.mean()), comp_min=float(cp.min()), comp_max=float(cp.max()))
    try:
        led = d["I(Vsen_LED)"][m]
        f.update(iLED_mA_mean=float(led.mean() * 1e3), iLED_mA_max=float(led.max() * 1e3))
        fb = d["V(fb_ref)"][m]
        f.update(fb_mean=float(fb.mean()), fb_min=float(fb.min()), fb_max=float(fb.max()))
    except Exception:
        pass
    os.remove(raw)  # raw files are large; metrics captured above
    return f


def main():
    res = {"flyback": [], "startup": {}}
    # ---- 1) flyback diagnostics: as-frozen (2 ms) and fixA-only (2 ms) ----
    for nm, cfg, ts in (("fly_frozen_24_2ms", "frozen", "2m"), ("fly_fixA_24_2ms", "fixA", "2m")):
        p = FB.build(24.0, 0.892, ts, 27.8, nm, cfg=cfg)
        el, to = run_cir(p, timeout=60)
        try:
            res["flyback"].append(fly_metrics(nm, 24.0, 0.892, 0.001))
        except Exception as e:
            res["flyback"].append({"case": nm, "error": str(e), "elapsed": el, "timeout": to})
        print("done", nm, flush=True)
    # ---- 2) flyback fixA+proposed compensation (fixC: Rztl 47k, Rz 10k) at 3 load points ----
    for nm, vin, iload, lm, ts in (("fly_fixC_24_0A", 24.0, 0.0, 27.8, "30m"),
                                   ("fly_fixC_24_0p9A", 24.0, 0.892, 27.8, "45m"),
                                   ("fly_fixC_22_0p9A", 22.0, 0.892, 23.6, "45m")):
        p = FB.build(vin, iload, ts, lm, nm, cfg="fixA", rz=10000, rztl=47000)
        el, to = run_cir(p, timeout=240)
        try:
            res["flyback"].append(fly_metrics(nm, vin, iload, 0.005))
        except Exception as e:
            res["flyback"].append({"case": nm, "error": str(e), "elapsed": el, "timeout": to})
        print("done", nm, flush=True)
    # ---- 3) full-chain startup (soft-start ramps, no prebias) ----
    for nm, kw in (("start_12v_0p9A", dict(vset=12.0, ilim=1.0, i0=0.9, i1=0.9, tstop=0.25)),
                   ("start_5v_1A", dict(vset=5.0, ilim=1.0, i0=1.0, i1=1.0, tstop=0.25))):
        p = FC.build(nm, prebias=False, maxstep="100n", **kw)
        el, to = run_cir(p, timeout=240)
        r = RF.parse_log(os.path.join(CIR, nm + ".log"))
        r["_wall_s"] = el
        r["_timeout"] = to
        r["_case"] = kw
        raw = os.path.join(CIR, nm + ".raw")
        if os.path.exists(raw):
            os.remove(raw)
        res["startup"][nm] = r
        print("done", nm, r.get("vout_avg"), r.get("vboost_avg"), to, flush=True)
    json.dump(res, open(os.path.join(OUT, "extra_results.json"), "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
