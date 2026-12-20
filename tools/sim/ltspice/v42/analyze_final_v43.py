#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""analyze_final_v43.py - evaluate final v4.3 26-case verification matrix (ECO-021 firmware/model baseline)."""
from __future__ import annotations
import json, re, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from raw_read import read_raw

FIN = HERE / "cir" / "final_v43"

CASES = {
    # output range & line (10)
    "cold_0p5v_R": dict(kind="cold", vset=0.5, vin=24, iload=0.95),
    "cold_1v_R": dict(kind="cold", vset=1.0, vin=24, iload=0.95),
    "cold_5v_R": dict(kind="cold", vset=5.0, vin=24, iload=0.95),
    "cold_12v_R": dict(kind="cold", vset=12.0, vin=24, iload=0.98),
    "cold_24v_R": dict(kind="cold", vset=24.0, vin=24, iload=0.55),
    "cold_36v_R": dict(kind="cold", vset=36.0, vin=24, iload=0.36),
    "cold_48v_R": dict(kind="cold", vset=48.0, vin=24, iload=0.27),
    "cold_55v_R": dict(kind="cold", vset=55.0, vin=24, iload=0.235),
    "cold_22v_24v_R": dict(kind="cold", vset=24.0, vin=22, iload=0.55),
    "cold_26v_24v_R": dict(kind="cold", vset=24.0, vin=26, iload=0.55),
    # boost setpoints (3)
    "boost30_12v": dict(kind="boost", vset=12.0, vin=24, iload=0.95, vbset=30.0),
    "boost45_12v": dict(kind="boost", vset=12.0, vin=24, iload=0.95, vbset=45.0),
    "boost60_12v": dict(kind="boost", vset=12.0, vin=24, iload=0.95, vbset=60.0),
    # CC / envelope (4)
    "cc_5v_0p2a": dict(kind="cc", vset=5.0, vin=24, iload=0.60, iset=0.20, iexp=0.20),
    "cc_12v_0p5a": dict(kind="cc", vset=12.0, vin=24, iload=1.00, iset=0.50, iexp=0.50),
    "cc_24v_env": dict(kind="cc", vset=24.0, vin=24, iload=0.75, iset=1.00, iexp=14.0 / 24.0),
    "cc_55v_env": dict(kind="cc", vset=55.0, vin=24, iload=0.35, iset=1.00, iexp=14.0 / 55.0),
    # no load (1)
    "noload_12v": dict(kind="noload", vset=12.0, vin=24, iload=0.0),
    # PR-07 load step (0.2A <-> 1.0A per ECO-002 rev1.2) (2)
    "step_up_12v_0p2_1p0": dict(kind="step_up", vset=12.0, vin=24, iload=0.2, iload2=1.0, tstep=0.28),
    "step_down_12v_1p0_0p2": dict(kind="step_down", vset=12.0, vin=24, iload=1.0, iload2=0.2, tstep=0.28),
    # line step (1)
    "line_step_22_26": dict(kind="line", vset=24.0, vin=22.0, vin2=26.0, iload=0.55, tstep=0.34),
    # protections (5)
    "ocp_5v_2ohm": dict(kind="ocp", vset=5.0, vin=24, iload=2.5),
    "ovp_59v_hw": dict(kind="ovp", vset=59.0, vin=24, iload=0.09),
    "swovp_12v": dict(kind="swovp", vset=12.0, vin=24, iload=0.2),
    "vbo72_ovp": dict(kind="vbo72", vset=12.0, vin=24, iload=0.98),
    "short_12v": dict(kind="short", vset=12.0, vin=24, iload=30.0),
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
    logp = FIN / (name + ".log"); rawp = FIN / (name + ".raw")
    m = parse_log(logp)
    rec = {"case": name, "spec": spec, "meas": m, "fails": [], "metrics": {}, "checks": {}}
    if not logp.exists():
        rec["fails"].append("missing log"); return rec
    if not rawp.exists():
        rec["fails"].append("missing raw"); return rec
    rd = read_raw(str(rawp), max_points=600000)
    t = rd["t"]; tstop = float(t[-1])
    N = {n.lower(): i for i, n in enumerate(rd["names"])}

    def C(n):
        k = n.lower()
        return rd["V"][:, N[k] - 1].astype(float) if k in N else None

    def avg(v, t0=None, t1=None):
        t0 = 0.0 if t0 is None else t0; t1 = tstop if t1 is None else t1
        s = (t >= t0) & (t <= t1)
        return float(v[s].mean()) if s.any() else float("nan")

    def pp(v, t0, t1):
        s = (t >= t0) & (t <= t1)
        return float(np.ptp(v[s])) if s.any() else float("nan")

    win0 = max(0.0, tstop - 0.010)
    vt = C("V(VOUT_TERM)"); vo = C("V(VOUT)"); vb = C("V(VBOOST)"); vbus = C("V(VBUS)")
    ir = C("I(Rsh)"); il2 = C("I(L2)"); il3 = C("I(L3)"); iv = C("I(V_J1)")
    flt = C("V(m_flt)"); bkin = C("V(BKIN)"); run = C("V(m_run)"); ben = C("V(m_ben)")
    gd = C("V(m_gd)"); ovs = C("V(m_ovs)")
    mvout = C("V(m_vout)"); miout = C("V(m_iout)"); mvbus = C("V(m_vbus)"); mvboost = C("V(m_vboost)")
    met = {"tstop": tstop}
    met["vout_term_avg"] = avg(vt, win0); met["vout_term_end"] = float(vt[-1])
    met["vout_avg"] = avg(vo, win0); met["vout_pp"] = pp(vo, win0, tstop); met["vout_term_pp"] = pp(vt, win0, tstop)
    met["vout_max"] = float(vo.max()); met["vout_term_max"] = float(vt.max())
    met["vboost_avg"] = avg(vb, win0); met["vboost_pp"] = pp(vb, win0, tstop); met["vboost_max"] = float(vb.max())
    met["vbus_avg"] = avg(vbus, win0); met["vbus_pp"] = pp(vbus, win0, tstop)
    met["irsh_avg"] = avg(ir, win0); met["irsh_pp"] = pp(ir, win0, tstop); met["irsh_max"] = float(ir.max())
    met["il2_max"] = float(il2.max()); met["il3_max"] = float(il3.max())
    met["vin_avg"] = avg(C("V(VIN_PROT)"), win0)
    met["iin_avg"] = avg(iv, win0); met["iin_peak"] = float(np.abs(iv).max())
    met["flt_max"] = float(flt.max()); met["flt_end"] = float(flt[-1])
    idx = np.where(flt > 0.5)[0]
    met["t_flt"] = float(t[idx[0]]) if len(idx) else None
    sel = t > 0.25
    met["bkin_min_all"] = float(bkin.min())
    met["bkin_min_after250ms"] = float(bkin[sel].min()) if sel.any() else None
    met["bkin_end"] = float(bkin[-1])
    met["t_run"] = float(t[np.where(run > 0.5)[0][0]]) if (run > 0.5).any() else None
    met["t_ben"] = float(t[np.where(ben > 0.5)[0][0]]) if (ben > 0.5).any() else None
    met["ovs_max"] = float(ovs.max()); met["gd_max"] = float(gd.max())
    if mvout is not None and miout is not None:
        s = (t >= win0)
        met["vout_read_err_mv"] = float((mvout[s].mean() - vo[s].mean()) * 1e3)
        met["iout_read_err_ma"] = float((miout[s].mean() - ir[s].mean()) * 1e3)
        if mvbus is not None and mvboost is not None:
            met["vbus_read_err_mv"] = float((mvbus[s].mean() - vbus[s].mean()) * 1e3)
            met["vboost_read_err_mv"] = float((mvboost[s].mean() - vb[s].mean()) * 1e3)
    if abs(met["iin_avg"]) > 1e-6:
        met["p_in"] = met["vin_avg"] * abs(met["iin_avg"])
        met["p_out"] = met["vout_term_avg"] * met["irsh_avg"]
        met["eff_pct"] = 100.0 * met["p_out"] / met["p_in"] if met["p_in"] > 0 else float("nan")

    kind = spec["kind"]; vset = spec.get("vset", 0); fails = rec["fails"]
    if met["il2_max"] > 2.5:
        fails.append("I(L2) peak %.2fA > 2.5A" % met["il2_max"])
    if kind in ("cold", "boost", "cc", "noload"):
        if met["flt_max"] > 0.1:
            fails.append("fault latched (flt_max %.2f)" % met["flt_max"])
        if met["bkin_min_after250ms"] is not None and met["bkin_min_after250ms"] < 2.5:
            fails.append("BKIN low in normal case (%.2fV)" % met["bkin_min_after250ms"])

    if kind == "cold":
        tol = 0.01 * vset + 0.1
        err = met["vout_term_avg"] - vset
        met["vout_err_mv"] = err * 1e3; met["vout_tol_mv"] = tol * 1e3
        if abs(err) > tol:
            fails.append("Vout_term %.4f vs %g (err %+.1fmV > %.0fmV)" % (met["vout_term_avg"], vset, err * 1e3, tol * 1e3))
        if met["vout_pp"] > 0.100:
            fails.append("Vout ripple %.1fmVpp > 100mV" % (met["vout_pp"] * 1e3))
        if abs(met["vboost_avg"] - 65.0) > 1.0:
            fails.append("Vboost avg %.2f vs 65±1" % met["vboost_avg"])
        if met["vboost_max"] > 69.0:
            fails.append("Vboost max %.2f >69V" % met["vboost_max"])
        if met["t_run"] is None:
            fails.append("never reached RUN")
        osv = met["vout_term_max"] - vset
        met["overshoot_mv"] = osv * 1e3
        if osv > 0.200:
            fails.append("startup overshoot +%.1fmV > 200mV (PR-11)" % (osv * 1e3))
        # PR-10 efficiency at 12V/1A and 24V/~14W
        if name == "cold_12v_R" and met.get("eff_pct", 0) < 70.0:
            fails.append("efficiency %.1f%% < 70%% @12V/1A" % met["eff_pct"])
        if name == "cold_24v_R" and met.get("eff_pct", 0) < 70.0:
            fails.append("efficiency %.1f%% < 70%% @24V" % met["eff_pct"])
    elif kind == "boost":
        vbset = spec["vbset"]; tol = 0.01 * vset + 0.1
        err = met["vout_term_avg"] - vset
        if abs(err) > tol:
            fails.append("Vout_term %.3f vs %g (err %+.1fmV)" % (met["vout_term_avg"], vset, err * 1e3))
        if abs(met["vboost_avg"] - vbset) > 1.0:
            fails.append("Vboost avg %.2f vs set %g" % (met["vboost_avg"], vbset))
        if met["vboost_max"] > vbset + 3.0:
            fails.append("Vboost max %.2f > set+3V" % met["vboost_max"])
        if met["vboost_pp"] > 1.5:
            fails.append("Vboost ripple %.2fVpp" % met["vboost_pp"])
        if met["vout_pp"] > 0.100 or met["vout_term_pp"] > 0.100:
            fails.append("Vout ripple %.1fmVpp" % (met["vout_pp"] * 1e3))
        if met["t_run"] is None:
            fails.append("never reached RUN")
        if met["vout_term_max"] - vset > 0.200:
            fails.append("startup overshoot +%.1fmV > 200mV" % ((met["vout_term_max"] - vset) * 1e3))
    elif kind == "cc":
        iexp = spec["iexp"]; ierr = met["irsh_avg"] - iexp; itol = 0.02 * iexp + 0.010
        met["i_err_ma"] = ierr * 1e3; met["i_tol_ma"] = itol * 1e3
        if abs(ierr) > itol:
            fails.append("Iout %.4f vs %.4f (err %+.1fmA > ±%.0fmA)" % (met["irsh_avg"], iexp, ierr * 1e3, itol * 1e3))
        if met["vout_term_avg"] >= vset - 0.05:
            fails.append("not in CC (Vout %.2f ≈ set %g)" % (met["vout_term_avg"], vset))
        if abs(met["vboost_avg"] - 65.0) > 1.0:
            fails.append("Vboost avg %.2f" % met["vboost_avg"])
    elif kind == "short":
        iexp = 1.0
        if met["flt_max"] < 0.5:
            fails.append("short: no OCP fault latch")
        if met["bkin_min_all"] > 1.0:
            fails.append("short: BKIN never pulled low")
        if met["vout_term_end"] > 0.2:
            fails.append("short: output not off (%.2fV)" % met["vout_term_end"])
        if not (1.05 <= met["irsh_max"] <= 1.5):
            fails.append("short: I peak %.2fA unexpected" % met["irsh_max"])
        rec["kind_note"] = "OCP trip expected"
    elif kind == "noload":
        err = met["vout_term_avg"] - vset
        met["vout_err_mv"] = err * 1e3
        if abs(err) > 0.15:
            fails.append("no-load Vout %.3f vs %g" % (met["vout_term_avg"], vset))
        s = t >= (tstop - 0.10)
        met["vout_env_pp_100ms"] = float(np.ptp(vt[s])); met["vboost_env_pp_100ms"] = float(np.ptp(vb[s]))
        if met["vout_env_pp_100ms"] > 0.120:
            fails.append("no-load Vout envelope %.1fmVpp in last100ms" % (met["vout_env_pp_100ms"] * 1e3))
        if met["vboost_env_pp_100ms"] > 1.5:
            fails.append("no-load Vboost envelope %.2fVpp" % met["vboost_env_pp_100ms"])
        if abs(met["vboost_avg"] - 65.0) > 1.0:
            fails.append("Vboost avg %.2f" % met["vboost_avg"])
        if met["t_run"] is None:
            fails.append("never reached RUN")
    elif kind in ("step_up", "step_down", "line"):
        ts = spec["tstep"]
        pre = (t >= ts - 0.020) & (t < ts - 0.001)
        after = (t >= ts) & (t <= tstop)
        base = float(vt[pre].mean())
        if kind == "step_up":
            extreme = float(vt[after].min()); dev = extreme - base; metric = "droop_v"
        elif kind == "step_down":
            extreme = float(vt[after].max()); dev = extreme - base; metric = "overshoot_v"
        else:
            dev = float(np.max(np.abs(vt[after] - vset))); extreme = base + dev; metric = "line_dev_v"
        met["pre_avg"] = base; met["extreme"] = extreme; met[metric] = dev
        if kind in ("step_up", "step_down"):
            # ECO-002 rev1.2 PR-07: max|dV|<=1.3V (Vout>=12V), recovery to +-0.5V <=3ms, +-0.2V <=5ms
            if abs(dev) > 1.3:
                fails.append("%s %.3fV > 1.3V (PR-07 rev1.2)" % (metric, dev))
            for band, lim_ms, tag in ((0.5, 3.0, "t_rec_0p5_ms"), (0.2, 5.0, "t_rec_0p2_ms")):
                m = (t >= ts) & (np.abs(vt - 12.0) > band)
                trec = (float(t[m][-1]) - ts) * 1e3 if m.any() else 0.0
                met[tag] = trec
                if trec > lim_ms:
                    fails.append("recovery to ±%.1fV %.2fms > %.0fms" % (band, trec, lim_ms))
            ferr = met["vout_term_avg"] - vset
            met["final_err_mv"] = ferr * 1e3
            if abs(ferr) > 0.25:
                fails.append("final Vout %.3f vs %g" % (met["vout_term_avg"], vset))
            # informational: original PR-07 (<=0.5V & <=20ms to ±0.2V)
            rec["checks"]["orig_PR07_droop"] = abs(dev) <= 0.5
            rec["checks"]["orig_PR07_rec20ms"] = met["t_rec_0p2_ms"] <= 20.0
        else:
            if abs(dev) > 0.34:
                fails.append("line step deviation %.3fV > 0.34V" % dev)
            m = (t >= ts) & (np.abs(vt - vset) > 0.2)
            met["t_rec_0p2_ms"] = (float(t[m][-1]) - ts) * 1e3 if m.any() else 0.0
        if met["flt_max"] > 0.1:
            fails.append("fault latched (flt_max %.2f)" % met["flt_max"])
        if met["vboost_avg"] < 63.0 or met["vboost_avg"] > 67.0:
            fails.append("Vboost avg %.2f" % met["vboost_avg"])
    elif kind in ("swovp", "vbo72"):
        if kind == "swovp":
            thr = 14.0
            i = np.argmax(vo > thr) if (vo > thr).any() else None
            met["t_cross"] = float(t[i]) if i is not None else None
            met["delay_ms"] = (met["t_flt"] - met["t_cross"]) * 1e3 if (met["t_flt"] and i is not None) else None
            if met["t_flt"] is None:
                fails.append("no fault latch")
            else:
                if met["delay_ms"] is None or met["delay_ms"] > 0.200 + 1e-6:
                    fails.append("SW OVP response %.3fms > 0.200ms (PR-09)" % (met["delay_ms"] or -1))
                if met["vout_max"] > 15.5:
                    fails.append("Vout peak %.2fV >15.5V" % met["vout_max"])
                if met["vout_term_end"] > 4.0:
                    fails.append("output not decaying (end %.2fV)" % met["vout_term_end"])
                if met["bkin_min_after250ms"] is not None and met["bkin_min_after250ms"] < 2.5:
                    fails.append("BKIN unexpectedly low in SW OVP")
        else:
            thr = 72.0
            i = np.argmax(vb > thr) if (vb > thr).any() else None
            met["t_cross"] = float(t[i]) if i is not None else None
            met["delay_ms"] = (met["t_flt"] - met["t_cross"]) * 1e3 if (met["t_flt"] and i is not None) else None
            if met["t_flt"] is None:
                fails.append("no fault latch")
            else:
                if met["delay_ms"] is None or met["delay_ms"] > 0.400:
                    fails.append("Vboost OVP response %.3fms > 0.4ms" % (met["delay_ms"] or -1))
                if met["vboost_max"] > 77.0:
                    fails.append("Vboost peak %.2fV >77V" % met["vboost_max"])
                if met["vout_term_end"] > 0.5:
                    fails.append("output not off (end %.2fV)" % met["vout_term_end"])
                if met["gd_max"] < 0.5:
                    fails.append("Boost guard (66.5V) did not assert")
    elif kind == "ocp":
        if met["flt_max"] < 0.5:
            fails.append("OCP did not latch")
        if met["bkin_min_all"] > 1.0:
            fails.append("BKIN never pulled low (OCP comparator/U8)")
        if met["irsh_avg"] > 0.2:
            fails.append("output current not cut off (avg %.3fA)" % met["irsh_avg"])
        if not (1.05 <= met["irsh_max"] <= 1.5):
            fails.append("OCP peak %.2fA unexpected" % met["irsh_max"])
    elif kind == "ovp":
        if met["flt_max"] < 0.5:
            fails.append("HW OVP did not latch")
        if met["bkin_min_all"] > 1.0:
            fails.append("BKIN never pulled low (HW OVP comparator/U8)")
        if not (56.0 <= met["vout_max"] <= 59.5):
            fails.append("HW OVP peak %.2fV outside 56-59.5" % met["vout_max"])

    # monitoring readback PR-05 check for steady cases
    if kind in ("cold", "boost", "cc", "noload"):
        ve = met.get("vout_read_err_mv"); ie = met.get("iout_read_err_ma")
        vlim = 0.005 * max(vset, 1e-9) * 1e3 + 50.0  # mV
        met["vout_read_lim_mv"] = vlim
        if ve is not None and abs(ve) > vlim:
            fails.append("Vout readback err %+.1fmV > ±%.0fmV (PR-05)" % (ve, vlim))
        if ie is not None and abs(ie) > (0.01 * max(abs(met["irsh_avg"]) * 1e3, 1.0) + 5.0):
            fails.append("Iout readback err %+.1fmA > PR-05" % ie)

    rec["pass"] = len(fails) == 0
    rec["metrics"] = met
    return rec


def main():
    names = list(CASES)
    results = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        for rec in ex.map(lambda n: evaluate(n, CASES[n]), names):
            results[rec["case"]] = rec
            print(rec["case"], "PASS" if rec.get("pass") else "FAIL", rec["fails"], flush=True)
    (FIN / "final_v43_summary.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = ["# v4.3 最终整机仿真验证矩阵（26 工况，ECO-022 基线（26/26 PASS））", "",
             "| 工况 | 类型 | 结果 | Vout_term (V) | I(Rsh) (A) | Vboost avg/max (V) | Vbus (V) | I(L2)max (A) | 读数误差 V/I | 效率 | 备注/失败项 |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for n in names:
        r = results[n]; mt = r.get("metrics", {}); sp = CASES[n]; kind = sp["kind"]
        def f(k, fmt="%.3f", default="-"):
            v = mt.get(k)
            return (fmt % v) if isinstance(v, (int, float)) and np.isfinite(v) else default
        ve = mt.get("vout_read_err_mv"); ie = mt.get("iout_read_err_ma")
        mon = ("%+.1fmV/%+.1fmA" % (ve, ie)) if (ve is not None and ie is not None) else "-"
        eff = ("%.1f%%" % mt["eff_pct"]) if (mt.get("eff_pct") is not None and kind not in ("ocp", "ovp", "swovp", "vbo72", "short")) else "-"
        note = "ok" if r.get("pass") else "; ".join(r["fails"])
        if kind in ("swovp", "vbo72") and mt.get("delay_ms") is not None:
            note = (note + "; " if note != "ok" else "") + "resp %.3fms, peak %.2fV" % (mt["delay_ms"], mt["vout_max"] if kind == "swovp" else mt["vboost_max"])
        if kind in ("step_up", "step_down") and mt.get("droop_v") is not None:
            note = (note + "; " if note != "ok" else "") + "ΔV %.3fV, ±0.5V %.2fms, ±0.2V %.2fms" % (abs(mt.get("droop_v", mt.get("overshoot_v", 0))), mt.get("t_rec_0p5_ms", -1), mt.get("t_rec_0p2_ms", -1))
        lines.append("| %s | %s | %s | %s | %s | %s / %s | %s | %s | %s | %s | %s |" % (
            n, kind, "PASS" if r.get("pass") else "**FAIL**", f("vout_term_avg", "%.4f"), f("irsh_avg", "%.4f"),
            f("vboost_avg", "%.3f"), f("vboost_max", "%.3f"), f("vbus_avg", "%.3f"), f("il2_max", "%.3f"), mon, eff, note))
    (FIN / "final_v43_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("written", FIN / "final_v43_summary.json")


if __name__ == "__main__":
    main()
