#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_eco016_fly.py - ECO-016 flyback switching-level case runner (parallel LTspice, raw-file metrics).

Usage:
  python run_eco016_fly.py batch <batch.json> [workers]     # list of {name, kwargs}
Each case: build_flyback.build(**kwargs) -> LTspice -b -> metrics from .raw -> merged into out/eco016_fly.json
"""
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_flyback as FB  # noqa: E402

LSP = r"D:/tool/soft/LTspice/LTspice/LTspice.exe"
CIR = os.path.join(HERE, "cir")
OUT = os.path.join(HERE, "out")
RES = os.path.join(OUT, os.environ.get("ECO_FLY_RES", "eco016_fly.json"))
VBUS_TGT = 21.21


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


def _tm(x, t):
    """time-weighted (trapezoidal) mean - mandatory: LTspice raw samples are NOT uniformly spaced
    (tiny steps at switching transitions), so a plain sample mean is strongly biased."""
    import numpy as np
    return float(np.trapezoid(x, t) / (t[-1] - t[0]))


def metrics(name, vin, iload, win=0.005, i1=None, tstep=None, lm=27.8, kw=None):
    import numpy as np
    from raw_reader import RawFile
    raw = os.path.join(CIR, name + ".raw")
    log = os.path.join(CIR, name + ".log")
    f = {"case": name, "vin": vin, "iload": iload, "lm": lm, "win_s": win}
    if kw:
        f["params"] = {k: v for k, v in kw.items() if k not in ("name",)}
    try:
        txt = open(log, encoding="utf-8", errors="ignore").read()
        f["elapsed"] = None
        for l in txt.splitlines():
            if l.lower().startswith("total elapsed time"):
                f["elapsed"] = float(l.split(":")[1].split()[0])
        f["errors"] = [l for l in txt.splitlines() if ("trouble" in l.lower() or "simulation failed" in l.lower() or "fatal" in l.lower())][:3]
    except Exception as e:
        f["log_err"] = str(e)
    r = RawFile(raw)
    d = r.data
    t = d["time"]
    t1 = float(t[-1])
    f["tend"] = t1
    m = t >= max(0.0, t1 - win)
    tw = t[m]
    T = tw[-1] - tw[0]
    g = d["V(g1)"][m]
    idx = [i for i in range(1, len(g)) if g[i] > 6 >= g[i - 1]]
    f["fsw_Hz"] = (len(idx) - 1) / float(tw[-1] - tw[idx[0]]) if len(idx) > 2 else None
    f["duty"] = float(np.trapezoid((g > 6).astype(float), tw) / T)
    vb = d["V(vbus)"]
    vbw = vb[m]
    f.update(vbus_mean=_tm(vbw, tw), vbus_min=float(vbw.min()), vbus_max=float(vbw.max()), vbus_pp=float(vbw.max() - vbw.min()))
    # slow ripple: pp of time-weighted 0.5 ms block averages (shows limit cycles, removes switching ripple)
    nb = max(4, int(round(win / 0.0005)))
    edges = np.linspace(tw[0], tw[-1], nb + 1)
    blk = []
    for k in range(nb):
        mm = (t >= edges[k]) & (t < edges[k + 1] + 1e-12)
        if mm.sum() > 2:
            blk.append(_tm(vb[mm], t[mm]))
    f["vbus_slow_pp"] = (max(blk) - min(blk)) if blk else None
    sw = d["V(sw)"]
    f["vds_max"] = float(sw.max())
    f["vds_max_win"] = float(sw[m].max())
    cl = d["V(clamp)"][m]
    f["clamp_max"] = float(cl.max())
    f["p_rcd_W"] = float(np.trapezoid((cl - vin) ** 2, tw) / T / 1175.0)
    lp = d["I(Lp)"][m]
    f["ipk_pri"] = float(-lp.min())
    f["ipk_pri_p999"] = float(np.percentile(-lp, 99.9))
    rcs = 0.30
    if kw and kw.get("rcs"):
        rcs = kw["rcs"]
    cs = d["V(cs)"][m]
    f["vcs_max"] = float(cs.max())
    f["ipk_cs"] = float(cs.max() / rcs)
    f["ipk_pri_all"] = float(-d["I(Lp)"].min())
    f["vcs_max_all"] = float(d["V(cs)"].max())
    kk = int(np.argmin(d["I(Lp)"]))
    f["ipk_pri_all_tms"] = float(t[kk] * 1e3)
    f["ipk_pri_all_vbus"] = float(vb[kk])
    k3 = t >= 0.003
    f["ipk_pri_after3ms"] = float(-d["I(Lp)"][k3].min())
    lp_t = d["I(Lp)"][m]
    f["ipri_valley"] = float(-lp_t.max())
    f["irms_pri"] = float((np.trapezoid(lp_t ** 2, tw) / T) ** 0.5)
    f["ipk_sec"] = float(-d["I(Ls)"][m].min())
    iin = d["I(Vin)"][m]
    iv = d["I(Vvcc)"][m]
    f["pin_vin_W"] = float(-vin * np.trapezoid(iin, tw) / T)
    f["p_vcc_W"] = float(12.0 * np.trapezoid(iv, tw) / T)
    vb_mean = f["vbus_mean"]
    il_mean = iload
    if i1 is not None and tstep is not None and t1 > tstep + 1e-3:
        # average load over the window: fraction of window after step
        fpost = max(0.0, min(1.0, (tw[-1] - tstep) / T))
        il_mean = iload * (1 - fpost) + i1 * fpost
    pout = float(vb_mean * il_mean + vb_mean ** 2 / 4700.0)
    f["pout_W"] = pout
    f["eff_stage"] = pout / max(1e-9, f["pin_vin_W"])
    f["eff_total"] = pout / max(1e-9, f["pin_vin_W"] + 12.0 * f["p_vcc_W"])
    cp = d["V(comp)"][m]
    f.update(comp_mean=_tm(cp, tw), comp_min=float(cp.min()), comp_max=float(cp.max()))
    led = d["I(Vsen_LED)"][m]
    f.update(iLED_mA_mean=float(np.trapezoid(led, tw) / T * 1e3), iLED_mA_max=float(led.max() * 1e3), iLED_mA_min=float(led.min() * 1e3))
    # ---- ECO-017: TL431 cathode current (through Vsen_TL), Vk, Ik_min compliance ----
    if "I(Vsen_TL)" in d:
        ik = d["I(Vsen_TL)"][m]
        ikm = float(np.trapezoid(ik, tw) / T * 1e3)
        ikmin = (kw or {}).get("ik_min", 1e-3)
        if ikmin is None:
            ikmin = 0.0
        f.update(ikTL_mA_mean=ikm, ikTL_mA_min=float(ik.min() * 1e3), ikTL_mA_max=float(ik.max() * 1e3))
        vk = d["V(opto_k)"][m]
        f.update(vk_mean=_tm(vk, tw), vk_min=float(vk.min()), vk_max=float(vk.max()))
        if ikmin and ikmin > 0:
            below = (ik < 0.95 * ikmin).astype(float)
            f["ik_below_ikmin_pct"] = float(np.trapezoid(below, tw) / T * 100.0)
        rb = (kw or {}).get("r_bias", 10e3)
        if rb and rb > 0:
            f["iRBIAS_mA_mean"] = float(np.trapezoid(vb[m] - vk, tw) / T / rb * 1e3)
    # ---- CS comparator -> gate propagation delay (measured: cs crosses Vth -> gate falls) ----
    if "V(th)" in d:
        cs_all = d["V(cs)"]; th_all = d["V(th)"]; g_all = d["V(g1)"]
        if "V(ond)" in d:
            tg = d["V(ond)"]
        else:
            tg = g_all
        w = t >= max(0.0, t1 - win)
        tt = t[w]; cc = cs_all[w] - th_all[w]; gg = g_all[w]; oo = tg[w]
        # gate on/off transitions from g1 (threshold 6 V); gate-off event = g falls through 6 V
        gi = np.where((gg[1:] < 6.0) & (gg[:-1] >= 6.0))[0]
        dly = []
        for i in gi:
            # only if a real on-pulse: look back for cs-th crossing from below within 1 us
            j0 = max(0, i - 400)
            seg = cc[j0:i + 1]
            k = np.where((seg[1:] >= 0) & (seg[:-1] < 0))[0]
            if len(k) and not (cc[i] < -0.01 and seg[-1] < cc[k[-1]] - 0.05):
                jx = j0 + k[-1]
                dly.append((tt[i] - tt[jx]) * 1e9)
        if dly:
            f["cs_gate_delay_ns_median"] = float(np.median(dly))
            f["cs_gate_delay_ns_p10"] = float(np.percentile(dly, 10))
    fb = d["V(fb_ref)"][m]
    f.update(fb_mean=_tm(fb, tw), fb_min=float(fb.min()), fb_max=float(fb.max()))
    # start-up behaviour: first time >= 90% target, overshoot, post-90% dip
    if vb[0] < 5.0:
        k90 = int(np.argmax(vb >= 0.9 * VBUS_TGT))
        f["vbus_max_all"] = float(vb.max())
        if vb[k90] >= 0.9 * VBUS_TGT:
            f["t_vbus90_ms"] = float(t[k90]) * 1e3
            f["vbus_overshoot"] = float(vb.max() - VBUS_TGT)
            post = vb[k90:]
            runmax = np.maximum.accumulate(post)
            f["vbus_post90_dip"] = float((runmax - post).max())
        else:
            f["t_vbus90_ms"] = None
    # load step metrics
    if i1 is not None and tstep is not None and t1 > tstep + 2e-3:
        pre = (t >= tstep - 0.6e-3) & (t < tstep - 0.05e-3)
        post = t >= tstep
        f["step_pre"] = _tm(vb[pre], t[pre])
        f["step_min"] = float(vb[post].min())
        f["step_max"] = float(vb[post].max())
        f["step_under"] = f["step_pre"] - f["step_min"]
        f["step_over"] = f["step_max"] - f["step_pre"]
        f["step_final"] = _tm(vb[t >= t1 - 0.5e-3], t[t >= t1 - 0.5e-3])
        res = {}
        for band in (0.10, 0.15, 0.30):
            ks = np.where(np.abs(vb - f["step_final"]) > band)[0]
            ks = ks[t[ks] >= tstep]
            res["t_settle_%dms" % int(band * 1000)] = float(t[ks[-1]] - tstep) * 1e3 if len(ks) else 0.0
        f.update(res)
        ps = post & (t < tstep + 12e-3)
        f["step_comp_min"] = float(d["V(comp)"][ps].min())
        f["step_comp_max"] = float(d["V(comp)"][ps].max())
        f["step_vbus_pp_last5ms"] = float(vb[t >= t1 - 0.005].max() - vb[t >= t1 - 0.005].min())
    os.remove(raw)
    return f


def _one(case):
    name = case["name"]
    kw = dict(case)
    kw.pop("name")
    timeout = kw.pop("timeout", 420)
    win = kw.pop("win", 0.005)
    p = FB.build(name=name, **kw)
    el, to = run_cir(p, timeout=timeout)
    try:
        r = metrics(name, kw.get("vin", 24.0), kw.get("iload", 0.0), win=win, i1=kw.get("i1"),
                    tstep=kw.get("tstep") if kw.get("i1") is not None else None, lm=kw.get("lm", 27.8), kw=kw)
    except Exception as e:
        r = {"case": name, "error": repr(e), "elapsed": el}
    r["_wall_s"] = el
    r["_timeout"] = to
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
                res[r["case"]] = r
                print("%-34s vin=%s i=%s -> vbus=%.3f pp=%.3f comp=[%.2f,%.2f] ipk=%.2f vds=%.1f eff=%.3f wall=%.0fs %s" % (
                    r["case"], r.get("vin"), r.get("iload"), r.get("vbus_mean", float("nan")), r.get("vbus_pp", float("nan")),
                    r.get("comp_min", float("nan")), r.get("comp_max", float("nan")), r.get("ipk_pri", float("nan")),
                    r.get("vds_max", float("nan")), r.get("eff_stage", float("nan")), r.get("_wall_s", 0),
                    ("ERR " + str(r.get("error") or r.get("errors") or ""))[:60]), flush=True)
                json.dump(res, open(RES, "w", encoding="utf-8"), indent=1)
        print("batch done in %.0fs" % (time.time() - t0))
    elif mode == "show":
        res = json.load(open(RES, encoding="utf-8"))
        for k, r in res.items():
            print(k, json.dumps({a: (round(b, 4) if isinstance(b, float) else b) for a, b in r.items() if a != "params"}, ensure_ascii=False)[:600])


if __name__ == "__main__":
    main()
