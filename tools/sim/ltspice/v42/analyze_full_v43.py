#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""analyze_full_v43.py - evaluate the comprehensive v4.3 verification matrix (8 old gates + 17 new cases).

Outputs: tools/sim/ltspice/v42/cir/verify_v43/verify_v43_summary.json / .md
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from raw_read import read_raw

GATE = HERE / "cir" / "gate_v43"
VER = HERE / "cir" / "verify_v43"

# kind: cold / cc / noload / boost / step_up / step_down / line / swovp / vbo72 / short / ocp / ovp
CASES = {
    # ---- existing 8 gates ----
    "cold_0p5v_R":   dict(dir=GATE, kind="cold", vset=0.5,  vin=24, iload=0.95),
    "cold_5v_R":     dict(dir=GATE, kind="cold", vset=5.0,  vin=24, iload=0.95),
    "cold_24v_R":    dict(dir=GATE, kind="cold", vset=24.0, vin=24, iload=0.55),
    "cold_55v_R":    dict(dir=GATE, kind="cold", vset=55.0, vin=24, iload=0.235),
    "cold_22v_24v_R": dict(dir=GATE, kind="cold", vset=24.0, vin=22, iload=0.55),
    "cold_26v_24v_R": dict(dir=GATE, kind="cold", vset=24.0, vin=26, iload=0.55),
    "ocp_5v_2ohm":   dict(dir=GATE, kind="ocp", vset=5.0, vin=24, iload=2.5),
    "ovp_59v_hw":    dict(dir=GATE, kind="ovp", vset=59.0, vin=24, iload=0.09),
    # ---- new 17 cases ----
    "cold_1v_R":     dict(dir=VER, kind="cold", vset=1.0,  vin=24, iload=0.95),
    "cold_36v_R":    dict(dir=VER, kind="cold", vset=36.0, vin=24, iload=0.36),
    "cold_48v_R":    dict(dir=VER, kind="cold", vset=48.0, vin=24, iload=0.27),
    "cc_5v_0p2a":    dict(dir=VER, kind="cc", vset=5.0,  vin=24, iload=0.60, iset=0.20, iexp=0.20),
    "cc_12v_0p5a":   dict(dir=VER, kind="cc", vset=12.0, vin=24, iload=1.00, iset=0.50, iexp=0.50),
    "cc_24v_env":    dict(dir=VER, kind="cc", vset=24.0, vin=24, iload=0.75, iset=1.00, iexp=14.0/24.0),
    "cc_55v_env":    dict(dir=VER, kind="cc", vset=55.0, vin=24, iload=0.35, iset=1.00, iexp=14.0/55.0),
    "noload_12v":    dict(dir=VER, kind="noload", vset=12.0, vin=24, iload=0.0),
    "boost30_12v":   dict(dir=VER, kind="boost", vset=12.0, vin=24, iload=0.95, vbset=30.0),
    "boost45_12v":   dict(dir=VER, kind="boost", vset=12.0, vin=24, iload=0.95, vbset=45.0),
    "boost60_12v":   dict(dir=VER, kind="boost", vset=12.0, vin=24, iload=0.95, vbset=60.0),
    "step_up_12v_0_1":   dict(dir=VER, kind="step_up", vset=12.0, vin=24, iload=0.0, iload2=1.0, tstep=0.27),
    "step_down_12v_1_0": dict(dir=VER, kind="step_down", vset=12.0, vin=24, iload=1.0, iload2=0.0, tstep=0.27),
    "line_step_22_26":   dict(dir=VER, kind="line", vset=24.0, vin=22.0, vin2=26.0, iload=0.55, tstep=0.27),
    "swovp_12v":     dict(dir=VER, kind="swovp", vset=12.0, vin=24, iload=0.20),
    "vbo72_ovp":     dict(dir=VER, kind="vbo72", vset=12.0, vin=24, iload=0.98),
    "short_12v":     dict(dir=VER, kind="short", vset=12.0, vin=24, iload=30.0),
}


def parse_log(p: Path) -> dict:
    d = {}
    if not p.exists():
        return d
    txt = p.read_text(encoding="utf-8", errors="replace")
    for m in re.finditer(r"^([a-z0-9_]+):\s+(.*)$", txt, re.M):
        line = m.group(2)
        mm = re.search(r"\bAT\s+([-+0-9.eE]+)", line) or re.search(r"=\s*([-+0-9.eE]+)", line)
        if mm:
            try:
                d[m.group(1)] = float(mm.group(1))
            except ValueError:
                pass
    m = re.search(r"Total elapsed time:\s+([0-9.]+)", txt)
    d["_elapsed"] = float(m.group(1)) if m else None
    d["_meas_fail"] = re.findall(r'Measurement "([^"]+)" FAIL', txt)
    return d


def evaluate(name, spec):
    outdir = spec["dir"]
    logp = outdir / (name + ".log")
    rawp = outdir / (name + ".raw")
    m = parse_log(logp)
    rec = {"case": name, "spec": spec, "meas": m, "fails": [], "notes": [], "metrics": {}}
    if not logp.exists():
        rec["fails"].append("missing log")
        return rec
    if not rawp.exists():
        rec["fails"].append("missing raw")
        return rec

    rd = read_raw(str(rawp), max_points=550000)
    t = rd["t"]; tstop = float(t[-1])
    N = {n.lower(): i for i, n in enumerate(rd["names"])}

    def C(n):
        k = n.lower()
        return rd["V"][:, N[k] - 1].astype(float) if k in N else None

    def avg(v, t0=None, t1=None):
        t0 = 0.0 if t0 is None else t0
        t1 = tstop if t1 is None else t1
        s = (t >= t0) & (t <= t1)
        return float(v[s].mean()) if s.any() else float("nan")

    def pp(v, t0, t1):
        s = (t >= t0) & (t <= t1)
        return float(np.ptp(v[s])) if s.any() else float("nan")

    win0 = max(0.0, tstop - 0.010)
    vt = C("V(VOUT_TERM)"); vo = C("V(VOUT)"); vb = C("V(VBOOST)"); vbus = C("V(VBUS)")
    ir = C("I(Rsh)"); il2 = C("I(L2)"); il3 = C("I(L3)"); iv = C("I(V_J1)")
    flt = C("V(m_flt)"); bkin = C("V(BKIN)"); run = C("V(m_run)"); ben = C("V(m_ben)"); hoff = C("V(m_hoff)")
    gd = C("V(m_gd)"); ovs = C("V(m_ovs)")
    mvout = C("V(m_vout)"); miout = C("V(m_iout)"); mvbus = C("V(m_vbus)"); mvboost = C("V(m_vboost)")
    met = {}
    met["tstop"] = tstop
    met["vout_term_avg"] = avg(vt, win0); met["vout_term_end"] = float(vt[-1])
    met["vout_avg"] = avg(vo, win0); met["vout_pp"] = pp(vo, win0, tstop)
    met["vout_term_pp"] = pp(vt, win0, tstop)
    met["vout_max"] = float(vo.max()); met["vout_term_max"] = float(vt.max())
    met["vboost_avg"] = avg(vb, win0); met["vboost_pp"] = pp(vb, win0, tstop); met["vboost_max"] = float(vb.max())
    met["vbus_avg"] = avg(vbus, win0); met["vbus_pp"] = pp(vbus, win0, tstop)
    met["irsh_avg"] = avg(ir, win0); met["irsh_pp"] = pp(ir, win0, tstop)
    met["il2_max"] = float(il2.max()); met["il3_max"] = float(il3.max())
    met["vin_avg"] = avg(C("V(VIN_PROT)"), win0)
    met["iin_avg"] = avg(iv, win0); met["iin_peak"] = float(np.abs(iv).max())
    met["flt_max"] = float(flt.max()); met["flt_end"] = float(flt[-1])
    idx = np.where(flt > 0.5)[0]
    met["t_flt"] = float(t[idx[0]]) if len(idx) else None
    sel = t > 0.15
    met["bkin_min_after150ms"] = float(bkin[sel].min()) if sel.any() else None
    met["bkin_end"] = float(bkin[-1])
    met["t_run"] = float(t[np.where(run > 0.5)[0][0]]) if (run > 0.5).any() else None
    met["t_ben"] = float(t[np.where(ben > 0.5)[0][0]]) if (ben > 0.5).any() else None
    met["t_hoff"] = float(t[np.where(hoff > 0.5)[0][0]]) if (hoff > 0.5).any() else None
    met["gd_max"] = float(gd.max()); met["ovs_max"] = float(ovs.max())
    # monitoring readback (ADC chain RC outputs) vs true values over steady window
    if mvout is not None and miout is not None:
        s = (t >= win0)
        met["vout_read_err_mv"] = float((mvout[s].mean() - vo[s].mean()) * 1e3)
        met["iout_read_err_ma"] = float((miout[s].mean() - ir[s].mean()) * 1e3)
        if mvbus is not None and mvboost is not None:
            met["vbus_read_err_mv"] = float((mvbus[s].mean() - vbus[s].mean()) * 1e3)
            met["vboost_read_err_mv"] = float((mvboost[s].mean() - vb[s].mean()) * 1e3)
    # efficiency (steady)
    if abs(met["iin_avg"]) > 1e-6:
        pin = met["vin_avg"] * abs(met["iin_avg"])
        pout = met["vout_term_avg"] * met["irsh_avg"]
        met["p_in"] = pin; met["p_out"] = pout; met["eff_pct"] = 100.0 * pout / pin if pin > 0 else float("nan")

    kind = spec["kind"]
    vset = spec.get("vset", 0); fails = rec["fails"]

    # common sanity
    if met["il2_max"] > 2.5:
        fails.append("I(L2) peak %.2fA > 2.5A" % met["il2_max"])
    if met["flt_max"] < 0.5 and (met["bkin_min_after150ms"] is not None and met["bkin_min_after150ms"] < 2.5):
        fails.append("BKIN low in normal case (min %.2fV after 150ms)" % met["bkin_min_after150ms"])

    if kind == "cold":
        tol = 0.01 * vset + 0.1
        err = met["vout_term_avg"] - vset
        met["vout_err_mv"] = err * 1e3; met["vout_tol_mv"] = tol * 1e3
        if abs(err) > tol:
            fails.append("Vout_term %.4f vs %g (err %+.1fmV > tol %.0fmV)" % (met["vout_term_avg"], vset, err * 1e3, tol * 1e3))
        if met["vout_pp"] > 0.100:
            fails.append("Vout ripple %.1fmVpp > 100mV" % (met["vout_pp"] * 1e3))
        if abs(met["vboost_avg"] - 65.0) > 1.0:
            fails.append("Vboost avg %.2f not within 65±1V" % met["vboost_avg"])
        if met["vboost_max"] > 69.0:
            fails.append("Vboost max %.2f > 69V" % met["vboost_max"])
        if met["flt_max"] > 0.1:
            fails.append("fault latched (flt_max %.2f)" % met["flt_max"])
        if met["t_run"] is None:
            fails.append("never reached RUN")
        if met["vout_term_max"] - vset > 0.200:
            fails.append("startup overshoot Vout_term +%.1fmV > 200mV" % ((met["vout_term_max"] - vset) * 1e3))
    elif kind == "boost":
        vbset = spec["vbset"]
        tol = 0.01 * vset + 0.1
        err = met["vout_term_avg"] - vset
        met["vout_err_mv"] = err * 1e3
        if abs(err) > tol:
            fails.append("Vout_term %.3f vs %g (err %+.1fmV)" % (met["vout_term_avg"], vset, err * 1e3))
        if abs(met["vboost_avg"] - vbset) > 1.0:
            fails.append("Vboost avg %.2f vs set %g (> ±1V)" % (met["vboost_avg"], vbset))
        if met["vboost_max"] > vbset + 4.0:
            fails.append("Vboost max %.2f too high" % met["vboost_max"])
        if met["vout_pp"] > 0.100 or met["vboost_pp"] > 1.5:
            fails.append("ripple high: Vout %.1fmVpp Vboost %.2fVpp" % (met["vout_pp"] * 1e3, met["vboost_pp"]))
        if met["flt_max"] > 0.1:
            fails.append("fault latched (flt_max %.2f)" % met["flt_max"])
        if met["t_run"] is None:
            fails.append("never reached RUN")
    elif kind in ("cc", "short"):
        iexp = spec.get("iexp", 1.0)
        ierr = met["irsh_avg"] - iexp
        met["i_err_ma"] = ierr * 1e3
        # ±(2% + 10mA)
        itol = 0.02 * iexp + 0.010
        if abs(ierr) > itol:
            fails.append("Iout avg %.4f vs %.4f (err %+.1fmA > tol %.0fmA)" % (met["irsh_avg"], iexp, ierr * 1e3, itol * 1e3))
        if met["vout_term_avg"] >= vset - 0.05:
            fails.append("not in CC: Vout_term %.3f ≈ set %g" % (met["vout_term_avg"], vset))
        if kind == "short" and met["vout_term_avg"] > 1.0:
            fails.append("short output not collapsed: %.2fV" % met["vout_term_avg"])
        if met["flt_max"] > 0.1:
            fails.append("fault latched within run (flt_max %.2f)" % met["flt_max"])
        if met["il2_max"] > 2.5:
            fails.append("I(L2) peak %.2fA" % met["il2_max"])
    elif kind == "noload":
        err = met["vout_term_avg"] - vset
        met["vout_err_mv"] = err * 1e3
        if abs(err) > 0.15:
            fails.append("no-load Vout %.3f vs %g" % (met["vout_term_avg"], vset))
        # long-window envelope (last 100 ms) to detect low-frequency oscillation
        s = t >= (tstop - 0.10)
        met["vout_env_pp_100ms"] = float(np.ptp(vt[s]))
        met["vboost_env_pp_100ms"] = float(np.ptp(vb[s]))
        if met["vout_env_pp_100ms"] > 0.20:
            fails.append("no-load Vout envelope %.1fmVpp in last 100ms" % (met["vout_env_pp_100ms"] * 1e3))
        if met["vboost_env_pp_100ms"] > 1.5:
            fails.append("no-load Vboost envelope %.2fVpp in last 100ms" % met["vboost_env_pp_100ms"])
        if abs(met["vboost_avg"] - 65.0) > 1.0:
            fails.append("Vboost avg %.2f" % met["vboost_avg"])
        if met["flt_max"] > 0.1:
            fails.append("fault latched")
        if met["t_run"] is None:
            fails.append("never reached RUN")
    elif kind in ("step_up", "step_down", "line"):
        ts = spec["tstep"]
        pre = (t >= ts - 0.015) & (t < ts - 0.001)
        after = (t >= ts + 0.0005) & (t <= tstop)
        base = float(vt[pre].mean())
        if kind == "step_up":
            extreme = float(vt[after].min()); dev = extreme - base
            metric = "droop"
        elif kind == "step_down":
            extreme = float(vt[after].max()); dev = extreme - base
            metric = "overshoot"
        else:
            # line step: max absolute deviation from 24V
            base = vset
            dev = float(np.max(np.abs(vt[after] - vset)))
            extreme = base + dev if abs(vt[after].max() - vset) >= abs(vt[after].min() - vset) else base - dev
            metric = "deviation"
        met["pre_avg"] = base; met["extreme"] = extreme; met[metric] = dev
        limit = 0.5 if kind in ("step_up", "step_down") else 0.34
        if abs(dev) > limit:
            fails.append("%s %.3fV exceeds %.2fV" % (metric, dev, limit))
        # recovery: last time outside ±0.2V around 12V (or ±0.2 around 24V for line)
        tgt = 12.0 if kind in ("step_up", "step_down") else vset
        band = 0.2
        mask = (t >= ts) & (np.abs(vt - tgt) > band)
        if mask.any():
            t_rec = float(t[mask][-1]) - ts
        else:
            t_rec = 0.0
        met["t_recover_ms"] = t_rec * 1e3
        if t_rec > 0.020:
            fails.append("recovery %.1fms > 20ms" % (t_rec * 1e3))
        if kind != "line":
            fin_avg = met["vout_term_avg"]; fin_err = fin_avg - vset
            met["final_err_mv"] = fin_err * 1e3
            if abs(fin_err) > 0.25:
                fails.append("final Vout %.3f vs %g" % (fin_avg, vset))
        if met["flt_max"] > 0.1:
            fails.append("fault latched (flt_max %.2f)" % met["flt_max"])
        if kind == "line" and abs(met["vbus_avg"] - 21.2) > 1.0:
            fails.append("Vbus offset %.2fV" % met["vbus_avg"])
    elif kind in ("swovp", "vbo72"):
        if met["t_flt"] is None:
            fails.append("no fault latch after injection")
        else:
            # fault should be latched near injection time 0.27
            if met["t_flt"] > 0.290:
                fails.append("fault too late %.1fms" % (met["t_flt"] * 1e3))
            # output should decay after fault
            if met["vout_term_end"] > (14.5 if kind == "swovp" else 11.0):
                fails.append("output not shut down (end %.2fV)" % met["vout_term_end"])
            if kind == "swovp":
                # Vout at trip should be near software OVP threshold 14V
                i_tr = int(np.searchsorted(t, met["t_flt"]))
                met["vout_at_trip"] = float(vo[i_tr])
                if not (13.0 <= met["vout_at_trip"] <= 15.0):
                    fails.append("SW OVP trip at %.2fV (expect ~14V)" % met["vout_at_trip"])
            else:
                met["vboost_at_trip"] = float(vb[int(np.searchsorted(t, met["t_flt"]))])
                if met["vboost_at_trip"] < 70.0:
                    fails.append("Vboost 72V OVP trip at %.2fV" % met["vboost_at_trip"])
    elif kind == "ocp":
        if met["flt_max"] < 0.5:
            fails.append("OCP did not latch fault")
        if met["bkin_min_after150ms"] is not None and met["bkin_min_after150ms"] > 1.0:
            fails.append("BKIN not pulled low after 150ms")
        if met["irsh_avg"] > 0.2:
            fails.append("output current not cut off (avg %.3fA)" % met["irsh_avg"])
    elif kind == "ovp":
        if met["flt_max"] < 0.5:
            fails.append("HW OVP did not latch fault")
        if met["bkin_min_after150ms"] is not None and met["bkin_min_after150ms"] > 1.0:
            fails.append("BKIN not pulled low after 150ms")
        if not (56.0 <= met["vout_max"] <= 59.5):
            fails.append("HW OVP peak %.2fV outside 56–59.5V" % met["vout_max"])
    rec["metrics"] = met
    rec["pass"] = len(fails) == 0
    return rec


def main():
    names = list(CASES)
    results = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        for rec in ex.map(lambda n: evaluate(n, CASES[n]), names):
            results[rec["case"]] = rec
            print(rec["case"], "PASS" if rec.get("pass") else "FAIL", rec["fails"], flush=True)
    out = VER / "verify_v43_summary.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")

    # markdown summary table
    lines = ["# v4.3 完整验证矩阵结果（25 工况：8 旧门禁 + 17 新增）", "",
             "| 工况 | 类型 | 结果 | Vout_term (V) | I(Rsh) (A) | Vboost avg (V) | Vboost max (V) | Vbus (V) | I(L2) max (A) | 效率/读数误差 | 备注/失败项 |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for n in names:
        r = results[n]; mt = r.get("metrics", {}); sp = CASES[n]; kind = sp["kind"]
        def f(k, fmt="%.3f", default="-"):
            v = mt.get(k)
            return (fmt % v) if isinstance(v, (int, float)) and np.isfinite(v) else default
        if kind in ("cc", "short"):
            extra = "Ierr %.1fmA" % mt.get("i_err_ma", float("nan"))
        elif mt.get("eff_pct") is not None:
            extra = "η %.1f%%" % mt["eff_pct"]
        else:
            extra = "-"
        note = "ok" if r.get("pass") else "; ".join(r["fails"])
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            n, kind, "PASS" if r.get("pass") else "**FAIL**",
            f("vout_term_avg", "%.4f"), f("irsh_avg", "%.4f"), f("vboost_avg", "%.3f"),
            f("vboost_max", "%.3f"), f("vbus_avg", "%.3f"), f("il2_max", "%.3f"), extra, note))
    (VER / "verify_v43_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("summary written", out)


if __name__ == "__main__":
    main()
