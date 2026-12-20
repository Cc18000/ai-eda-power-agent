#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""explain_v43_data.py - extract verified numbers + figures for docs/learn_v43 (14W baseline).

Outputs:
  docs/learn_v43/data.json
  docs/learn_v43/img/*.png   (plus copies of the annotated overview)
Reads:
  hardware/sim_v43/MainPower_v43_demo.raw/.log
  tools/sim/ltspice/v42/cir/final_v43/{ocp_5v_2ohm,short_12v,swovp_12v,ovp_59v_hw,vbo72_ovp}.raw
"""
from __future__ import annotations
import json
import shutil
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SIM = REPO / "hardware" / "sim_v43"
FIN = HERE / "cir" / "final_v43"
EARLY = HERE / "cir" / "prot_early"


def FR(name):
    a = FIN / (name + ".raw")
    return a if a.exists() else (EARLY / (name + ".raw"))
OUT = REPO / "docs" / "learn_v43"
IMG = OUT / "img"
IMG.mkdir(parents=True, exist_ok=True)


class Raw:
    def __init__(self, path):
        self.path = str(path)
        with open(path, "rb") as f:
            head = f.read(40000).decode("utf-16-le", errors="ignore")
        self.nvars = int(head.split("No. Variables:")[1].split()[0])
        self.npts = int(head.split("No. Points:")[1].split()[0])
        i = head.find("Binary:")
        j = i
        while head[j] not in "\r\n":
            j += 1
        while head[j] in "\r\n":
            j += 1
        self.off = j * 2
        names = []
        invar = False
        for ln in head.split("\n"):
            if ln.strip().startswith("Variables:"):
                invar = True
                continue
            if invar:
                parts = ln.strip().split("\t")
                if len(parts) >= 2 and parts[0].isdigit():
                    names.append(parts[1].strip())
        self.dt = np.dtype([("t", "<f8"), ("v", "<f4", (self.nvars - 1,))])
        self.mm = np.memmap(self.path, dtype=self.dt, mode="r", offset=self.off, shape=(self.npts,))
        self.t = np.asarray(self.mm["t"], dtype=float)
        self.idx = {n.lower(): k - 1 for k, n in enumerate(names) if k > 0}

    def col(self, name, i0=0, i1=None):
        k = self.idx[name.lower()]
        if i1 is None:
            i1 = self.npts
        return np.asarray(self.mm["v"][i0:i1, k], dtype=float)

    def window(self, t0, t1):
        i0 = max(0, int(np.searchsorted(self.t, t0)) - 20)
        i1 = min(self.npts, int(np.searchsorted(self.t, t1)) + 20)
        return i0, i1


def first_cross(t, v, thr, rising=True, tmin=0.0):
    m = t >= tmin
    vv = v[m]
    c = (vv > thr) if rising else (vv < thr)
    if not c.any():
        return None
    return float(t[m][int(np.argmax(c))])


def main():
    out = {}
    # ================= demo =================
    R = Raw(SIM / "MainPower_v43_demo.raw")
    t = R.t
    sel0, sel1 = np.searchsorted(t, 0.2900), np.searchsorted(t, 0.3000) + 1
    sel = (t > 0.290) & (t <= 0.300)

    def m(name, sl=sel):
        # time-weighted average (avoid bias from non-uniform LTspice time steps)
        v = R.col(name)[sl]
        tt = t[sl]
        return float(np.trapezoid(v, tt) / (tt[-1] - tt[0]))

    def pp(name, sl=sel):
        return float(np.ptp(R.col(name)[sl]))

    d = {"t_end": float(t[-1])}
    for key, nm in [("m_bst", "V(m_bst)"), ("m_hoff", "V(m_hoff)"), ("m_ben", "V(m_ben)"), ("m_run", "V(m_run)")]:
        d["t_" + key[2:]] = first_cross(t, R.col(nm), 0.5)
    d["t_vboost_64p5"] = first_cross(t, R.col("V(vboost)"), 64.5)
    vt = R.col("V(vout_term)")
    vo = R.col("V(vout)")
    vout_ss = m("V(vout_term)")
    d["t_vout_90"] = first_cross(t, vo, 0.9 * m("V(vout)") if False else 0.9 * vout_ss)
    d["t_vout_99"] = first_cross(t, vo, 0.99 * vout_ss)
    d["vout_term_max"] = float(vt.max())
    d["vout_term_max_t"] = float(t[int(np.argmax(vt))])
    d["vout_max"] = float(vo.max())
    d["vout_max_t"] = float(t[int(np.argmax(vo))])
    d["vout_term_overshoot_mv"] = float((vt.max() - 12.0) * 1e3)
    d["vout_overshoot_mv"] = float((vo.max() - 12.0) * 1e3)

    st = {}
    for key, nm in [("vin", "V(vin)"), ("vbus", "V(vbus)"), ("vboost", "V(vboost)"), ("vout", "V(vout)"),
                    ("vout_term", "V(vout_term)"), ("irsh", "I(Rsh)")]:
        st[key] = m(nm)
        st[key + "_pp"] = pp(nm)
    st["vboost_max"] = float(R.col("V(vboost)")[t > 0.15].max())
    st["il2_max"] = float(R.col("I(L2)")[sel].max())
    st["il3_max"] = float(R.col("I(L3)")[sel].max())
    st["duty_boost"] = m("V(m_d5)")
    st["duty_buck"] = m("V(m_d6)")
    st["v12_pri"] = m("V(X12V_PRI)")
    st["v12_sec"] = m("V(X12V_SEC)")
    st["v5_sec"] = m("V(X5V_SEC)")
    st["v5_mcu"] = m("V(X5V_MCU)")
    st["v3v3"] = m("V(X3V3)")
    st["bkin_end"] = float(R.col("V(BKIN)")[-1])
    st["bkin_min_after100ms"] = float(R.col("V(BKIN)")[t > 0.1].min())
    st["flt_max"] = float(R.col("V(m_flt)").max())
    st["fb_ref"] = m("V(FB_REF)")
    st["vrec_p"] = m("V(REC_P)")
    st["ocp_th"] = m("V(OCP_TH)")
    st["ovp_ref"] = m("V(OVP_REF)")
    st["iin"] = -m("I(V_J1)")
    st["pin"] = st["vin"] * st["iin"]
    st["pout"] = st["vout_term"] * st["irsh"]
    st["eff_pct"] = 100.0 * st["pout"] / st["pin"]
    # boost soft-start ramp check
    st["vbref_at_50ms"] = float(R.col("V(m_vbref)")[np.searchsorted(t, 0.05)])
    st["vboost_at_50ms"] = float(R.col("V(vboost)")[np.searchsorted(t, 0.05)])
    d["steady"] = st
    out["demo"] = d

    # ================= protection cases =================
    prot = {}

    p = FR("ocp_5v_2ohm")
    if p.exists():
        R2 = Raw(p)
        t2 = R2.t
        thr = float(np.mean(R2.col("V(OCP_TH)")[t2 > 0.15]))
        irsh = R2.col("I(Rsh)")
        iout_adc = R2.col("V(IOUT_ADC)")
        bkin = R2.col("V(BKIN)")
        pwm = R2.col("V(PWM_BUCK)")
        flt = R2.col("V(m_flt)")
        t_cross = first_cross(t2, irsh, thr / 2.5, tmin=0.10)
        t_adc = first_cross(t2, iout_adc, thr, tmin=0.10)
        t_bkin = first_cross(t2, bkin, 1.0, rising=False, tmin=t_cross or 0.10)
        hi = np.where((t2 > (t_cross or 0.10)) & (pwm > 2.5))[0]
        t_lastpwm = float(t2[hi[-1]]) if len(hi) else None
        prot["ocp"] = {
            "ocp_th_v": thr, "thr_current_a": thr / 2.5,
            "irsh_peak": float(irsh.max()), "irsh_peak_t": float(t2[int(np.argmax(irsh))]),
            "t_irsh_cross": t_cross, "t_iout_adc_cross": t_adc, "t_bkin_fall": t_bkin,
            "t_last_pwm_high": t_lastpwm, "t_flt": first_cross(t2, flt, 0.5, tmin=(t_cross or 0.10)),
            "delay_irsh_to_bkin_us": (t_bkin - t_cross) * 1e6 if (t_bkin and t_cross) else None,
            "delay_irsh_to_adc_us": (t_adc - t_cross) * 1e6 if (t_adc and t_cross) else None,
            "delay_adc_to_bkin_us": (t_bkin - t_adc) * 1e6 if (t_bkin and t_adc) else None,
            "delay_irsh_to_lastpwm_us": (t_lastpwm - t_cross) * 1e6 if (t_lastpwm and t_cross) else None,
            "bkin_min": float(bkin.min()), "bkin_end": float(bkin[-1]),
        }
        del R2

    p = FR("short_12v")
    if p.exists():
        R2 = Raw(str(p))
        t2 = R2.t
        bkin = R2.col("V(BKIN)")
        flt = R2.col("V(m_flt)")
        ir2 = R2.col("I(Rsh)")
        thr2 = float(np.mean(R2.col("V(OCP_TH)")[t2 > 0.1]))
        tc2 = first_cross(t2, ir2, thr2 / 2.5, tmin=0.10)
        ta2 = first_cross(t2, R2.col("V(IOUT_ADC)"), thr2, tmin=0.10)
        tb2 = first_cross(t2, bkin, 1.0, rising=False, tmin=(tc2 or 0.10) + 1e-9)
        prot["short"] = {
            "ocp_th_v": thr2, "thr_current_a": thr2 / 2.5,
            "irsh_peak": float(ir2.max()),
            "t_irsh_cross": tc2, "t_iout_adc_cross": ta2, "t_bkin_fall": tb2,
            "delay_irsh_to_bkin_us": (tb2 - tc2) * 1e6 if (tb2 and tc2) else None,
            "delay_adc_to_bkin_us": (tb2 - ta2) * 1e6 if (tb2 and ta2) else None,
            "t_flt": first_cross(t2, flt, 0.5, tmin=(tc2 or 0.10)),
            "bkin_end": float(bkin[-1]), "flt_end": float(flt[-1]),
        }
        del R2

    p = FR("swovp_12v")
    if p.exists():
        R2 = Raw(p)
        t2 = R2.t
        vo2 = R2.col("V(vout)")
        flt = R2.col("V(m_flt)")
        t_trig = first_cross(t2, vo2, 14.0, tmin=0.28)
        t_fl = first_cross(t2, flt, 0.5, tmin=0.28)
        prot["swovp"] = {
            "t_vout_cross_14v": t_trig, "t_flt": t_fl,
            "delay_ms": (t_fl - t_trig) * 1e3 if (t_fl and t_trig) else None,
            "vout_peak": float(vo2[t2 > 0.28].max()),
            "vout_term_peak": float(R2.col("V(vout_term)")[t2 > 0.28].max()),
        }
        del R2

    p = FR("ovp_59v_hw")
    if p.exists():
        R2 = Raw(p)
        t2 = R2.t
        bkin = R2.col("V(BKIN)")
        vo2 = R2.col("V(vout)")
        t_b = first_cross(t2, bkin, 1.0, rising=False, tmin=0.2)
        k = np.searchsorted(t2, t_b) if t_b else None
        prot["hwovp"] = {
            "t_bkin_fall": t_b,
            "vout_at_trip": float(vo2[k - 1]) if (k is not None and k > 0) else None,
            "vout_peak": float(vo2.max()), "vout_peak_t": float(t2[int(np.argmax(vo2))]),
            "vout_end": float(vo2[-1]),
            "t_flt": first_cross(t2, R2.col("V(m_flt)"), 0.5),
        }
        del R2

    p = FR("vbo72_ovp")
    if p.exists():
        R2 = Raw(p)
        t2 = R2.t
        vb = R2.col("V(VBOOST)")
        flt = R2.col("V(m_flt)")
        t72 = first_cross(t2, vb, 72.0, tmin=0.28)
        tfl = first_cross(t2, flt, 0.5, tmin=0.28)
        prot["vbo72"] = {
            "t_vboost_cross_72v": t72, "t_flt": tfl,
            "delay_ms": (tfl - t72) * 1e3 if (tfl and t72) else None,
            "vboost_peak": float(vb[t2 > 0.28].max()),
        }
        del R2
    out["protection"] = prot
    (OUT / "data.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))

    # ================= figures =================
    plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3})
    sl = (t >= 0) & (t <= 0.14)
    tv = t[sl] * 1e3
    fig, ax = plt.subplots(2, 1, figsize=(10, 5.2), sharex=True)
    ax[0].plot(tv, R.col("V(m_vbref)")[sl], label="Vbref (reference)", lw=1.2)
    ax[0].plot(tv, R.col("V(vboost)")[sl], label="Vboost (actual)", lw=1.5)
    ax[0].set_ylabel("V"); ax[0].legend(loc="lower right"); ax[0].set_title("Boost soft start: reference ramp 0.4 V/ms -> 65 V")
    ax[1].plot(tv, R.col("V(m_d5)")[sl], color="tab:orange", lw=1.2)
    ax[1].set_ylabel("Boost duty"); ax[1].set_xlabel("time (ms)")
    fig.tight_layout(); fig.savefig(IMG / "04_boost_softstart.png", dpi=120); plt.close(fig)

    selb = (t >= 0.185) & (t <= 0.27)
    tb = t[selb] * 1e3
    fig, ax = plt.subplots(2, 1, figsize=(10, 5.2), sharex=True)
    ax[0].plot(tb, R.col("V(m_vref)")[selb], label="Vref (reference)", lw=1.2)
    ax[0].plot(tb, R.col("V(vout)")[selb], label="Vout", lw=1.4)
    ax[0].plot(tb, R.col("V(vout_term)")[selb], label="Vout_term (after F2)", lw=1.2, ls="--")
    ax[0].axhline(12, color="gray", ls=":", lw=0.8)
    ax[0].set_ylabel("V"); ax[0].legend(loc="lower right"); ax[0].set_title("Buck soft start: 0.25 V/ms ramp to 12 V (after 191.4 ms)")
    ax[1].plot(tb, R.col("V(m_d6)")[selb], color="tab:green", lw=1.2)
    ax[1].set_ylabel("Buck duty"); ax[1].set_xlabel("time (ms)")
    fig.tight_layout(); fig.savefig(IMG / "05_buck_softstart.png", dpi=120); plt.close(fig)

    # switching details
    def cycles(t0, t1, fname, title):
        i0, i1 = R.window(t0, t1)
        tw = R.t[i0:i1] * 1e6
        fig, ax = plt.subplots(3, 1, figsize=(10, 6.2), sharex=True)
        if "flyback" in fname:
            ax[0].plot(tw, R.col("V(SW_FLY)", i0, i1), label="SW_FLY (Q1 drain): low = Q1 ON", lw=1.0)
            ax[1].plot(tw, -R.col("I(L_T1P)", i0, i1), label="primary current (into T1)", color="tab:red", lw=1.0)
            ax[1].axhline(0, color="gray", lw=0.6)
            ax[2].plot(tw, -R.col("I(L_T1S)", i0, i1), label="secondary current (out of T1)", color="tab:blue", lw=1.0)
            ax[2].axhline(0, color="gray", lw=0.6)
        elif "boost" in fname:
            ax[0].plot(tw, R.col("V(SW_BOOST)", i0, i1), label="SW_BOOST", lw=1.0)
            ax[0].plot(tw, R.col("V(G5)", i0, i1), label="G5 gate", lw=0.8, alpha=0.8)
            ax[1].plot(tw, R.col("I(L2)", i0, i1), label="I(L2)", color="tab:orange", lw=1.0)
            ax[2].plot(tw, R.col("V(VBOOST)", i0, i1), label="Vboost", color="tab:purple", lw=1.0)
        else:
            ax[0].plot(tw, R.col("V(SW_BUCK)", i0, i1), label="SW_BUCK", lw=1.0)
            ax[0].plot(tw, R.col("V(G6)", i0, i1), label="G6 gate", lw=0.8, alpha=0.8)
            ax[1].plot(tw, R.col("I(L3)", i0, i1), label="I(L3)", color="tab:green", lw=1.0)
            ax[2].plot(tw, R.col("V(VOUT_TERM)", i0, i1), label="Vout_term", color="tab:blue", lw=1.0)
        for a in ax:
            a.set_ylabel("V" if a is ax[0] or a is ax[2] else "A"); a.legend(loc="upper right")
        ax[0].set_title(title)
        ax[2].set_xlabel("time (us)")
        fig.tight_layout(); fig.savefig(IMG / fname, dpi=120); plt.close(fig)

    cycles(0.0500, 0.050032, "06_flyback_cycles.png", "Flyback switching detail @50 ms: Q1 ON (primary stores) / Q1 OFF (secondary delivers)")
    cycles(0.2975, 0.2977, "07_boost_cycles.png", "Boost switching detail @297.5 ms (steady 12 V output)")
    cycles(0.2975, 0.2977, "08_buck_cycles.png", "Buck switching detail @297.5 ms (steady 12 V / 0.98 A)")

    # OCP trip zoom
    if "ocp" in prot and prot["ocp"]["t_irsh_cross"]:
        tc = prot["ocp"]["t_irsh_cross"]
        R2 = Raw(str(FR("ocp_5v_2ohm")))
        i0, i1 = R2.window(tc - 40e-6, tc + 40e-6)
        tw = (R2.t[i0:i1] - tc) * 1e6
        fig, ax = plt.subplots(3, 1, figsize=(10, 6.4), sharex=True)
        ax[0].plot(tw, R2.col("I(Rsh)", i0, i1), label="I(Rsh) output current", lw=1.2, color="tab:red")
        ax[0].axhline(prot["ocp"]["thr_current_a"], color="gray", ls="--", lw=0.9, label="OCP threshold")
        ax[1].plot(tw, R2.col("V(IOUT_ADC)", i0, i1), label="IOUT_ADC (INA240 out)", lw=1.2, color="tab:orange")
        ax[1].plot(tw, R2.col("V(OCP_TH)", i0, i1), label="OCP_TH", lw=1.0, ls="--")
        ax[2].plot(tw, R2.col("V(BKIN)", i0, i1), label="BKIN", lw=1.4, color="tab:green")
        ax[2].plot(tw, R2.col("V(PWM_BUCK)", i0, i1), label="PWM_BUCK", lw=1.0, alpha=0.8)
        ax[0].set_ylabel("A"); ax[1].set_ylabel("V"); ax[2].set_ylabel("V")
        for a in ax:
            a.legend(loc="upper right")
        ax[0].set_title("Hardware OCP trip (5 V / 2 ohm overload): I(Rsh) -> INA240 -> LM393 -> BKIN")
        ax[2].set_xlabel("time from I(Rsh) threshold crossing (us)")
        fig.tight_layout(); fig.savefig(IMG / "09_ocp_trip.png", dpi=120); plt.close(fig)
        del R2

    if "swovp" in prot and prot["swovp"]["t_vout_cross_14v"]:
        tc = prot["swovp"]["t_vout_cross_14v"]
        R2 = Raw(str(FR("swovp_12v")))
        i0, i1 = R2.window(tc - 0.25e-3, tc + 1.2e-3)
        tw = (R2.t[i0:i1] - tc) * 1e3
        fig, ax = plt.subplots(2, 1, figsize=(10, 5.0), sharex=True)
        ax[0].plot(tw, R2.col("V(VOUT)", i0, i1), label="Vout", lw=1.3)
        ax[0].plot(tw, R2.col("V(VOUT_TERM)", i0, i1), label="Vout_term", lw=1.1, ls="--")
        ax[0].axhline(14.0, color="gray", ls=":", lw=0.9, label="SW OVP threshold (Vset+2 V)")
        ax[1].plot(tw, R2.col("V(m_flt)", i0, i1), label="m_flt (latched)", lw=1.3, color="tab:red")
        ax[1].plot(tw, R2.col("V(PWM_BUCK)", i0, i1), label="PWM_BUCK (0/3.3 V, 50 kHz)", lw=0.8, color="tab:green")
        ax[0].set_ylabel("V"); ax[1].set_ylabel("V / logic")
        ax[0].legend(loc="upper right"); ax[1].legend(loc="upper right")
        ax[0].set_title("Software OVP trip (output forced up): Vout > 14 V -> fault latch -> PWM off")
        ax[1].set_xlabel("time from Vout=14 V (ms)")
        fig.tight_layout(); fig.savefig(IMG / "10_swovp_trip.png", dpi=120); plt.close(fig)
        del R2

    if "hwovp" in prot and prot["hwovp"]["t_bkin_fall"]:
        tb = prot["hwovp"]["t_bkin_fall"]
        R2 = Raw(str(FR("ovp_59v_hw")))
        i0, i1 = R2.window(tb - 0.010, tb + 0.010)
        tw = (R2.t[i0:i1] - tb) * 1e3
        fig, ax = plt.subplots(2, 1, figsize=(10, 5.0), sharex=True)
        ax[0].plot(tw, R2.col("V(VOUT)", i0, i1), label="Vout", lw=1.3)
        ax[1].plot(tw, R2.col("V(BKIN)", i0, i1), label="BKIN", lw=1.3, color="tab:green")
        ax[1].plot(tw, R2.col("V(PWM_BUCK)", i0, i1), label="PWM_BUCK (0/3.3 V, 50 kHz)", lw=0.8, color="tab:blue")
        ax[1].plot(tw, R2.col("V(m_flt)", i0, i1), label="m_flt (latched)", lw=1.2, color="tab:red")
        ax[0].set_ylabel("V"); ax[1].set_ylabel("V / duty")
        ax[0].legend(loc="lower right"); ax[1].legend(loc="upper right")
        ax[0].set_title("Hardware OVP trip (Vset=59 V, SW OVP off): Vout ~57.8 V -> BKIN low -> latch")
        ax[1].set_xlabel("time from BKIN falling (ms)")
        fig.tight_layout(); fig.savefig(IMG / "11_hwovp_trip.png", dpi=120); plt.close(fig)
        del R2

    for nm in ("00_phases_annotated.png", "01_startup_overview.png", "03_switching_steady.png"):
        src = SIM / "figures" / nm
        if src.exists():
            shutil.copy(src, IMG / nm)
    print("figures:", sorted(p.name for p in IMG.glob("*.png")))


if __name__ == "__main__":
    main()
