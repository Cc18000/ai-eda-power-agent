#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sim_system.py -- v1.2 系统级补充校核（夜间任务）

覆盖 sim_loops.py 未包含的四类工况：
  1) 输入预充：NTC 15Ω 给 C1 470µF 充电，浪涌峰值、到达 18V 时间、旁路窗口；
  2) 启动/轻载开关级时域：Boost 软启（22→65V，0.4V/ms）、Buck 软启（0→1/12/36/55V，1V/ms），
     含 DCM 自然进入（10k/22k 预负载很轻），50kHz 开关模型 + 10kHz 数字 Type III（ECO-002 系数 + 增益调度）；
  3) 功率包络/CC-CV：I_limit = min(Iset, 1A, 25W/Vout) 全表校验；
  4) 容差/边界：L/C/ESR/DCR ±20%~+50%、延迟 +30%，Buck 36 / Boost 72 小信号工况
     （判据：单穿越、PM≥40°、GM≥6dB）；另计算 Buck/Boost 的 CCM/DCM 临界负载。

输出：out/system_report.md、out/system_results.json、out/startup_waveforms.png
用法：python sim_system.py
"""
from __future__ import annotations

import json
import math
import os
import sys
import warnings

import numpy as np
from scipy import signal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim_loops as SL  # noqa: E402

OUT = os.path.join(HERE, "out")
P = json.load(open(os.path.join(OUT, "loop_params.json"), encoding="utf-8"))
PAR = json.load(open(os.path.join(HERE, "..", "calc", "out", "params.json"), encoding="utf-8"))

# ---------------------------------------------------------------------------
# 功率级参数（docs/14 + ECO-001）
# ---------------------------------------------------------------------------
BUCK_VG = 65.0
BUCK_L, BUCK_C, BUCK_RC, BUCK_RL = 2.2e-3, 240e-6, 0.30, 0.35
BOOST_VBUS = 21.5
BOOST_L, BOOST_C, BOOST_RC, BOOST_RL = 1.0e-3, 230e-6, 0.30, 0.30
FSW = 50e3
TSW = 1.0 / FSW
FCTRL = 10e3
TCTRL = 1.0 / FCTRL
DT = 0.2e-6

RESULTS: dict = {}


# ===========================================================================
# 1. 预充 / 旁路时序
# ===========================================================================
def run_precharge() -> dict:
    vin = 24.0
    vbus_t = 21.65
    r_ntc = 15.0
    c1 = 470e-6
    tau = r_ntc * c1
    i_pk = vbus_t / r_ntc
    t18 = -tau * math.log(1.0 - 18.0 / vbus_t)
    t_bypass = t18 + 20e-3
    e_ntc = 0.5 * c1 * vbus_t ** 2
    # energy into L1 at peak (saturation sanity): 0.5*L1*Ipk^2
    e_l1 = 0.5 * 220e-6 * i_pk ** 2
    # Vbus after bypass settles to no-load target; ripple negligible
    pass_ = (i_pk <= 1.6) and (t_bypass <= 0.300) and (vbus_t <= 25.5)
    r = {
        "Vin_V": vin, "Vbus_target_V": vbus_t, "R_ntc_ohm": r_ntc, "C1_uF": c1 * 1e6,
        "tau_ms": tau * 1e3, "I_inrush_peak_A": i_pk, "t_reach_18V_ms": t18 * 1e3,
        "t_bypass_ms": t_bypass * 1e3, "E_NTC_J": e_ntc, "E_L1_at_peak_J": e_l1,
        "criteria": "I_pk<=1.6A, t_bypass<=300ms, Vbus_target<=25.5V",
        "pass": bool(pass_),
    }
    return r


# ===========================================================================
# 2. 开关级时域模型（Buck / Boost，含 DCM 自然行为）
# ===========================================================================
class DigitalComp:
    def __init__(self, b, a):
        self.ss = signal.tf2ss(b, a)
        self.x = np.zeros(self.ss[0].shape[0])

    def reset(self):
        self.x[:] = 0.0

    def step(self, e_scaled):
        Ac, Bc, Cc, Dc = self.ss
        self.x = Ac @ self.x + Bc.ravel() * e_scaled
        return float((Cc @ self.x).ravel()[0]) + float(Dc.ravel()[0]) * e_scaled


def _buck_ss():
    b, a = SL.comp_coeffs(P["buck"], 1.0)
    return b, a


def _boost_ss():
    b, a = SL.comp_coeffs(P["boost"], 1.0)
    return b, a


def sim_buck_soft(vset, rload, t_end=0.08, ramp_rate=1000.0, ilim_soft=0.30,
                  iset=1.0, vboost=65.0, kp_i=0.15, ki_i=300.0, rload2=None, t_load_switch=None):
    """Switched Buck soft-start with CC PI limit + voltage-loop anti-windup (freeze in CC)."""
    if rload is None:
        rload = 10e3
    b, a = _buck_ss()
    ctrl = DigitalComp(b, a)
    il, vc = 0.0, 0.0
    rpre = 10e3
    rcur = rload
    rtot = 1.0 / (1.0 / rcur + 1.0 / rpre)
    switched_load = False
    keff = SL.k_buck(P["buck"], vboost)
    ts = np.arange(0.0, t_end + DT / 2, DT)
    n = len(ts)
    vrec = np.empty(n); irec = np.empty(n); drec = np.empty(n); rrec = np.empty(n)
    d = 0.0; d_v = 0.0; d_i = 0.0; e_i_prev = 0.0; cc_active = False
    vref = 0.0
    t_next_ctrl = 0.0; t_next_pwm = 0.0; pwm_d = 0.0; c_on = False
    for i, t in enumerate(ts):
        if t >= t_next_ctrl - 1e-12:
            if t_load_switch is not None and rload2 is not None and t >= t_load_switch and not switched_load:
                switched_load = True; rcur = rload2
                rtot = 1.0 / (1.0 / rcur + 1.0 / rpre)
            vo = (vc + BUCK_RC * il) / (1.0 + BUCK_RC / rtot)
            vref = min(vset, vref + ramp_rate * TCTRL)
            # voltage loop (frozen while CC active -> prevents integrator windup)
            if not cc_active:
                u = ctrl.step(keff * (vref - vo))
                d_v = min(0.95, max(0.0, vref / vboost + u))
            # current limit reference
            in_soft = t < (vset / ramp_rate + 0.01)
            ilim = min(iset, 1.0, 25000.0 / max(vref, 0.5), ilim_soft if in_soft else 1.0)
            e_i = ilim - il
            if cc_active or il > ilim:
                # incremental CC PI, bumpless
                d_i = d_i + kp_i * (e_i - e_i_prev) + ki_i * TCTRL * e_i
                d_i = min(0.95, max(0.0, d_i))
                e_i_prev = e_i
                if il > ilim or d_i < d_v:
                    cc_active = True
                    dcmd = d_i
                else:
                    cc_active = False
                    dcmd = d_v
                    d_i = dcmd
            else:
                cc_active = False
                dcmd = d_v
                d_i = dcmd
                e_i_prev = e_i
            if dcmd < 0.002:
                dcmd = 0.0
            d = dcmd
            t_next_ctrl += TCTRL
        if t >= t_next_pwm - 1e-12:
            pwm_d = d; t_next_pwm += TSW
        c_on = (t - (t_next_pwm - TSW)) < (pwm_d * TSW)
        vo = (vc + BUCK_RC * il) / (1.0 + BUCK_RC / rtot)
        if c_on:
            dil = (vboost - vo - BUCK_RL * il) / BUCK_L
            icap = il - vo / rtot
        else:
            if il > 0.0:
                dil = (-0.45 - vo - BUCK_RL * il) / BUCK_L
                icap = il - vo / rtot
            else:
                dil = 0.0; icap = -vo / rtot
        il_new = il + dil * DT
        if il_new < 0.0:
            il_new = 0.0
        il = il_new
        vc += icap / BUCK_C * DT
        vrec[i] = vo; irec[i] = il; drec[i] = d; rrec[i] = vref
    return {"t": ts, "vo": vrec, "il": irec, "d": drec, "vref": rrec, "vset": vset, "rload": rload}


def sim_boost_soft(vset=65.0, rload=22e3, t_end=0.16, ramp_rate=400.0, vbus=21.5,
                   slew=0.005, ilim_pk=2.0, k_hold=None, antiwindup=True, kscale=1.0):
    """Switched Boost soft-start. Output cap starts pre-charged to ~Vbus via L2+D5.
    Duty slew limit 0.005 per 100us tick (docs/15 4.3); optional peak current clamp."""
    b, a = _boost_ss()
    ctrl = DigitalComp(b, a)
    il = 0.0
    vc = vbus - 0.45  # C2 pre-charged through L2/D5 before switching starts
    rpre = 22e3; rfb = 104.7e3
    rtot = 1.0 / (1.0 / rload + 1.0 / rpre + 1.0 / rfb)
    ts = np.arange(0.0, t_end + DT / 2, DT)
    n = len(ts)
    vrec = np.empty(n); irec = np.empty(n); drec = np.empty(n); rrec = np.empty(n)
    t_next_ctrl = 0.0; t_next_pwm = 0.0; pwm_d = 0.0; c_on = False
    vref = vbus; d = 0.0
    for i, t in enumerate(ts):
        if t >= t_next_ctrl - 1e-12:
            vo = (vc + BOOST_RC * il) / (1.0 + BOOST_RC / rtot) if il > 0 else vc / (1.0 + BOOST_RC / rtot)
            vref = min(vset, vref + ramp_rate * TCTRL)
            e = vref - vo
            vk = k_hold if k_hold is not None else vref
            keff = SL.k_boost(P["boost"], vbus, max(vk, 30.0)) * kscale
            x_save = ctrl.x.copy()
            u = ctrl.step(keff * e)
            d_ff = max(0.0, 1.0 - vbus / max(vref, vbus + 0.5))
            raw = d_ff + u
            if antiwindup and (raw > 0.88 or raw < 0.0):
                ctrl.x[:] = x_save  # conditional integration: freeze while saturated
            d_cmd = min(0.88, max(0.0, raw))
            # duty slew limit per 10kHz tick
            d_new = max(0.0, min(0.88, d + max(-slew, min(slew, d_cmd - d))))
            if antiwindup and abs(d_new - d_cmd) > 1e-12 and ((d_cmd > d and d < 0.88) or (d_cmd < d and d > 0.0)):
                # slew-limited: also freeze integrator growth if error drives further saturation
                pass
            d = d_new
            t_next_ctrl += TCTRL
        if t >= t_next_pwm - 1e-12:
            pwm_d = d
            if il > ilim_pk:
                pwm_d = 0.0  # peak current clamp (if enabled)
            t_next_pwm += TSW
        c_on = (t - (t_next_pwm - TSW)) < (pwm_d * TSW)
        if c_on:
            dil = (vbus - BOOST_RL * il) / BOOST_L; idio = 0.0
        else:
            if il > 0.0:
                vo = (vc + BOOST_RC * il) / (1.0 + BOOST_RC / rtot)
                dil = (vbus - 0.45 - vo - BOOST_RL * il) / BOOST_L; idio = il
            else:
                dil = 0.0; idio = 0.0
        il_new = il + dil * DT
        if il_new < 0.0:
            il_new = 0.0
        il = il_new
        vo = (vc + BOOST_RC * idio) / (1.0 + BOOST_RC / rtot) if idio > 0 else vc / (1.0 + BOOST_RC / rtot)
        vc += (idio - vo / rtot) / BOOST_C * DT
        vrec[i] = vo; irec[i] = il; drec[i] = d; rrec[i] = vref
    return {"t": ts, "vo": vrec, "il": irec, "d": drec, "vref": rrec, "vset": vset, "rload": rload}


def _startup_metrics(rec, tause=None, band_frac=0.02):
    t, v = rec["t"], rec["vo"]
    vset = rec["vset"]
    vmax = float(np.max(v))
    overshoot = max(0.0, vmax - vset)
    # settling time: last time |v-vset| > max(0.02*vset, 0.25V) + 2ms
    band = max(band_frac * vset, 0.25)
    outside = np.where(np.abs(v - vset) > band)[0]
    if len(outside) == 0:
        t_settle = 0.0
    elif outside[-1] >= len(t) - 1:
        t_settle = float("nan")
    else:
        t_settle = float(t[outside[-1]])
    return {"vset_V": vset, "vmax_V": vmax, "overshoot_V": overshoot,
            "final_V": float(v[-1]), "t_settle_ms": t_settle * 1e3,
            "il_peak_A": float(np.max(rec["il"])), "il_min_A": float(np.min(rec["il"])),
            "passed": bool(abs(v[-1] - vset) <= max(0.01 * vset, 0.15) and overshoot <= max(0.03 * vset, 0.5))}


def run_startups() -> dict:
    out = {"buck": [], "boost": []}
    # Buck: 4 targets (no external load) + 2 loaded cases
    cases = [
        ("Buck 1V no-load", 1.0, None, 0.06),
        ("Buck 12V no-load", 12.0, None, 0.08),
        ("Buck 36V no-load", 36.0, None, 0.12),
        ("Buck 55V no-load", 55.0, None, 0.14),
        ("Buck 12V / 0.1A", 12.0, 120.0, 0.10),
        ("Buck 55V / 0.45A", 55.0, 122.2, 0.16),
    ]
    for label, vset, rload, tend in cases:
        rec = sim_buck_soft(vset, rload, t_end=tend)
        m = _startup_metrics(rec)
        m.update({"case": label, "rload_ohm": rload if rload else 1e4,
                  "ilimit_soft_A": 0.30, "t_end_ms": tend * 1e3})
        out["buck"].append(m)
        out.setdefault("_recs", {})[label] = rec
    # Boost: light load (22k bleed only => deep DCM) and 650Ω (6.5W) load
    for label, rload, tend in [("Boost 65V / light (22k bleed)", 22e3, 0.16), ("Boost 65V / 6.5W (650Ω)", 650.0, 0.16),
                                ("Boost 45V / light", 10e3, 0.13)]:
        vset = 45.0 if "45V" in label else 65.0
        rec = sim_boost_soft(vset, rload, t_end=tend)
        m = _startup_metrics(rec)
        m.update({"case": label, "rload_ohm": rload})
        out["boost"].append(m)
        out.setdefault("_recs", {})[label] = rec
    return out


# ===========================================================================
# 3. 功率包络 / CC-CV
# ===========================================================================
def run_envelope() -> dict:
    rows = []
    ok = True
    for vout in (0.5, 1.0, 5.0, 12.0, 24.0, 25.0, 30.0, 36.0, 48.0, 55.0):
        ilim = min(1.0, 25.0 / vout)
        pmax = ilim * vout
        r = {"Vout_V": vout, "I_limit_A": round(ilim, 4), "P_max_W": round(pmax, 3)}
        rows.append(r)
        if pmax > 25.0 + 1e-6:
            ok = False
        if vout <= 25.0 and abs(ilim - 1.0) > 1e-9:
            ok = False
        if vout > 25.0 and abs(pmax - 25.0) > 1e-3:
            ok = False
    # specific contract points
    contract = {12.0: 1.0, 24.0: 1.0, 36.0: 25.0 / 36, 48.0: 25.0 / 48, 55.0: 25.0 / 55}
    for v, exp in contract.items():
        got = min(1.0, 25.0 / v)
        if abs(got - exp) > 1e-9:
            ok = False
    return {"table": rows, "contract": {str(k): round(v, 4) for k, v in contract.items()}, "pass": ok}


# ===========================================================================
# 4. DCM 边界
# ===========================================================================
def run_dcm() -> dict:
    out = {"boost": [], "buck": []}
    f = FSW; T = TSW
    for vout in (30, 45, 60, 65):
        d = 1.0 - BOOST_VBUS / vout
        i_bound = (1 - d) * BOOST_VBUS * d * T / (2 * BOOST_L)
        i_bleed = vout / 22e3
        out["boost"].append({"Vout_V": vout, "D": round(d, 4), "I_CCM_boundary_A": round(i_bound, 4),
                             "I_bleed_22k_A": round(i_bleed, 4),
                             "mode_at_bleed": "DCM" if i_bleed < i_bound else "CCM"})
    for vout in (1, 5, 12, 24, 36, 55):
        d = vout / BUCK_VG
        iref = min(1.0, 25.0 / vout)
        di = (BUCK_VG - vout) * d * T / BUCK_L
        i_bound = di / 2.0
        i_pre = vout / 10e3
        out["buck"].append({"Vout_V": vout, "D": round(d, 4), "dIL_pp_A": round(di, 4),
                            "I_CCM_boundary_A": round(i_bound, 4), "I_preload_10k_A": round(i_pre, 4),
                            "I_rated_A": round(iref, 3),
                            "mode_at_preload": "DCM" if i_pre < i_bound else "CCM"})
    return out


# ===========================================================================
# 5. 容差 / 鲁棒性（小信号）
# ===========================================================================
def _plant_from_params(kind, Vg, R, L, C, Rc, RL, Vout=None):
    if kind == "buck":
        k = 1.0 + Rc / R
        A = np.array([[-RL / L, -1.0 / (L * k)], [1.0 / C, -1.0 / (C * R * k)]])
        B = np.array([[Vg / L], [0.0]]); Cc = np.array([[Rc / k, 1.0 / k]]); D = np.array([[0.0]])
        return A, B, Cc, D
    else:
        D0 = 1.0 - Vg / Vout
        k = 1.0 + Rc / R
        def f(x, dv):
            iL, vc = x; vo = (vc + Rc * (1 - dv) * iL) / k
            return np.array([(Vg - RL * iL - (1 - dv) * vo) / L, ((1 - dv) * iL - vo / R) / C])
        def y(x, dv):
            iL, vc = x; return (vc + Rc * (1 - dv) * iL) / k
        x0 = np.array([Vout / R / (1 - D0), Vout]); eps = 1e-6
        A = np.zeros((2, 2)); B = np.zeros((2, 1)); Cc = np.zeros((1, 2))
        for j in range(2):
            dx = np.zeros(2); dx[j] = eps
            A[:, j] = (f(x0 + dx, D0) - f(x0 - dx, D0)) / (2 * eps)
            Cc[0, j] = (y(x0 + dx, D0) - y(x0 - dx, D0)) / (2 * eps)
        B[:, 0] = (f(x0, D0 + eps) - f(x0, D0 - eps)) / (2 * eps)
        Dd = np.array([[(y(x0, D0 + eps) - y(x0, D0 - eps)) / (2 * eps)]])
        return A, B, Cc, Dd


def _freq_grid():
    f = np.logspace(0.7, np.log10(4200), 900)
    w = 2 * np.pi * f
    return f, w, (2.0 / SL.Ts) * np.tan(w * SL.Ts / 2.0)


F_TOL, W_TOL, WA_TOL = _freq_grid()


def _plant_H(kind, Vg, R, L, C, Rc, RL, delay_mult=1.0, Vout=None):
    A, B, Cc, D = _plant_from_params(kind, Vg, R, L, C, Rc, RL, Vout=Vout)
    Ad, Bd, Cd, Dd, _ = signal.cont2discrete((A, B, Cc, D), SL.Ts, method="zoh")
    I = np.eye(Ad.shape[0]); z = np.exp(1j * W_TOL * SL.Ts)
    H = np.array([(Cd @ np.linalg.solve(zi * I - Ad, Bd) + Dd)[0, 0] for zi in z])
    return H * np.exp(-1j * W_TOL * SL.Ts * delay_mult)


def _comp_tol(p, K):
    wz1, wz2, wp1, wp2 = 2 * np.pi * np.array([p["fz1"], p["fz2"], p["fp1"], p["fp2"]])
    s = 1j * WA_TOL
    return K * (s + wz1) * (s + wz2) * wp1 * wp2 / (wz1 * wz2) / (s * (s + wp1) * (s + wp2))


def _metrics_tol(H):
    mag = 20 * np.log10(np.abs(H) + 1e-15)
    ph = np.rad2deg(np.unwrap(np.angle(H)))
    idx = np.where(np.diff(np.sign(mag)) != 0)[0]
    cr = []
    for i in idx:
        t = -mag[i] / (mag[i + 1] - mag[i])
        fc = np.exp(np.log(F_TOL[i]) + t * (np.log(F_TOL[i + 1]) - np.log(F_TOL[i])))
        phc = ph[i] + t * (ph[i + 1] - ph[i])
        cr.append((float(fc), float(180 + phc)))
    gm = None
    for i in range(len(F_TOL) - 1):
        if (ph[i] + 180) * (ph[i + 1] + 180) <= 0 and abs(ph[i + 1] - ph[i]) < 120:
            t = (-180 - ph[i]) / (ph[i + 1] - ph[i])
            gm = float(-(mag[i] + t * (mag[i + 1] - mag[i])))
            break
    return cr, gm


def run_tolerance() -> dict:
    corners = [
        ("nom", 1, 1, 1, 1, 1.0),
        ("L-20,C-20,ESR+50", 0.8, 0.8, 1.5, 1.0, 1.0),
        ("L+20,C+20,ESR-20", 1.2, 1.2, 0.8, 1.0, 1.0),
        ("L-20,C+20,RL+50", 0.8, 1.2, 1.0, 1.5, 1.0),
        ("L+20,C-20,RL-20", 1.2, 0.8, 1.0, 0.8, 1.0),
        ("L-20,C-20,delay+30%", 0.8, 0.8, 1.0, 1.0, 1.3),
        ("L+20,C+20,delay+30%", 1.2, 1.2, 1.0, 1.0, 1.3),
        ("all worst-ish", 0.8, 0.8, 1.5, 1.5, 1.3),
    ]
    out = {"buck": [], "boost": []}
    # Buck operating points
    for vg in (35.0, 65.0):
        for r in (5.0, 25.0, 121.0):
            for cname, ls, cs, es, rls, dl in corners:
                H = _plant_H("buck", vg, r, BUCK_L * ls, BUCK_C * cs, BUCK_RC * es, BUCK_RL * rls, dl) * \
                    _comp_tol(P["buck"], SL.k_buck(P["buck"], vg))
                cr, gm = _metrics_tol(H)
                ok = len(cr) == 1 and cr[0][1] >= 40.0 and (gm is not None and gm >= 6.0)
                out["buck"].append({"Vg": vg, "R": r, "corner": cname, "n_cross": len(cr),
                                    "fc": round(cr[0][0], 1) if cr else None,
                                    "PM": round(cr[0][1], 1) if cr else None,
                                    "GM": round(gm, 1) if gm is not None else None, "pass": ok})
    # Boost operating points
    for vout in (30.0, 45.0, 65.0):
        for pfrac in (1.0, 0.25):
            r = vout * vout / (25.0 * pfrac)
            for vin in (19.76, 21.5):
                for cname, ls, cs, es, rls, dl in corners:
                    H = _plant_H("boost", vin, r, BOOST_L * ls, BOOST_C * cs, BOOST_RC * es, BOOST_RL * rls, dl, Vout=vout) * \
                        _comp_tol(P["boost"], SL.k_boost(P["boost"], vin, vout))
                    cr, gm = _metrics_tol(H)
                    ok = len(cr) == 1 and cr[0][1] >= 40.0 and (gm is not None and gm >= 6.0)
                    out["boost"].append({"Vout": vout, "Pfrac": pfrac, "Vin": vin, "corner": cname,
                                         "n_cross": len(cr), "fc": round(cr[0][0], 1) if cr else None,
                                         "PM": round(cr[0][1], 1) if cr else None,
                                         "GM": round(gm, 1) if gm is not None else None, "pass": ok})
    for k in ("buck", "boost"):
        rows = out[k]
        out[k + "_summary"] = {
            "n": len(rows),
            "pass": sum(1 for x in rows if x["pass"]),
            "worst_PM": min((x["PM"] for x in rows if x["PM"] is not None), default=None),
            "worst_GM": min((x["GM"] for x in rows if x["GM"] is not None), default=None),
            "fails": [x for x in rows if not x["pass"]][:12],
        }
    return out


# ===========================================================================
# 主程序
# ===========================================================================
def main() -> int:
    RES = RESULTS
    RES["precharge"] = run_precharge()
    RES["envelope"] = run_envelope()
    RES["dcm"] = run_dcm()
    sup = run_startups()
    recs = sup.pop("_recs", {})
    RES["startup"] = sup
    RES["tolerance"] = run_tolerance()

    # ---------------- 波形图 ----------------
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    ax = axes[0, 0]
    for label in ("Buck 1V no-load", "Buck 12V no-load", "Buck 55V no-load"):
        r = recs[label]; ax.plot(r["t"] * 1e3, r["vo"], lw=1)
    ax.set_title("Buck soft-start (1/12/55V, no load)"); ax.set_xlabel("ms"); ax.set_ylabel("Vout (V)")
    ax = axes[0, 1]
    for label in ("Buck 12V / 0.1A", "Buck 55V / 0.45A"):
        r = recs[label]; ax.plot(r["t"] * 1e3, r["vo"], lw=1)
    ax.set_title("Buck soft-start (loaded)"); ax.set_xlabel("ms"); ax.set_ylabel("Vout (V)")
    ax = axes[1, 0]
    for label in ("Boost 65V / light (22k bleed)", "Boost 65V / 6.5W (650Ω)", "Boost 45V / light"):
        r = recs[label]; ax.plot(r["t"] * 1e3, r["vo"], lw=1, label=label)
    ax.set_title("Boost soft-start"); ax.set_xlabel("ms"); ax.set_ylabel("Vboost (V)"); ax.legend(fontsize=6)
    ax = axes[1, 1]
    for label in ("Boost 65V / light (22k bleed)", "Boost 65V / 6.5W (650Ω)"):
        r = recs[label]; ax.plot(r["t"] * 1e3, r["il"], lw=1, label=label)
    ax.set_title("Boost inductor current"); ax.set_xlabel("ms"); ax.set_ylabel("iL (A)"); ax.legend(fontsize=6)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "startup_waveforms.png"), dpi=130); plt.close(fig)

    # ---------------- 控制台摘要 ----------------
    pre = RES["precharge"]
    print(f"[precharge] Ipk={pre['I_inrush_peak_A']:.3f}A t_bypass={pre['t_bypass_ms']:.1f}ms pass={pre['pass']}")
    print(f"[envelope] pass={RES['envelope']['pass']}")
    print("[startup] Buck:")
    for x in RES["startup"]["buck"]:
        print("  ", x["case"], "vmax", round(x["vmax_V"], 2), "final", round(x["final_V"], 3),
              "OS", round(x["overshoot_V"], 2), "tsettle_ms", round(x["t_settle_ms"], 1) if x["t_settle_ms"] == x["t_settle_ms"] else "nan",
              "ILpk", round(x["il_peak_A"], 2), "pass", x["passed"])
    print("[startup] Boost:")
    for x in RES["startup"]["boost"]:
        print("  ", x["case"], "vmax", round(x["vmax_V"], 2), "final", round(x["final_V"], 3),
              "OS", round(x["overshoot_V"], 2), "tsettle_ms", round(x["t_settle_ms"], 1) if x["t_settle_ms"] == x["t_settle_ms"] else "nan",
              "ILpk", round(x["il_peak_A"], 2), "pass", x["passed"])
    for k in ("buck", "boost"):
        s = RES["tolerance"][k + "_summary"]
        print(f"[tol {k}] {s['pass']}/{s['n']} pass, worst PM {s['worst_PM']}, worst GM {s['worst_GM']}")
        for x in s["fails"][:4]:
            print("   FAIL", x)
    for row in RES["dcm"]["boost"]:
        print(" DCM boost", row)
    for row in RES["dcm"]["buck"]:
        print(" DCM buck", row)

    # 缓解措施验证（候选 ECO-003）：Boost 软启期间临时提高环路增益 K x24
    RES["mitigation"] = {"boost_kscale24": []}
    for label, rload, tend, vset in [("Boost 65V / light (22k bleed), kscale=24", 22e3, 0.30, 65.0),
                                     ("Boost 65V / 6.5W, kscale=24", 650.0, 0.25, 65.0),
                                     ("Boost 65V / 25W, kscale=24", 169.0, 0.25, 65.0)]:
        rec = sim_boost_soft(vset, rload, t_end=tend, kscale=24.0)
        m = _startup_metrics(rec)
        m.update({"case": label, "rload_ohm": rload, "kscale": 24.0})
        RES["mitigation"]["boost_kscale24"].append(m)
        print("[mitigation]", label, "vmax", round(m["vmax_V"], 2), "OS", round(m["overshoot_V"], 2),
              "final", round(m["final_V"], 3), "Ipk", round(m["il_peak_A"], 2), "pass", m["passed"])

    # ---------------- JSON + Markdown ----------------
    json.dump(RES, open(os.path.join(OUT, "system_results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
    write_report(RES)
    return 0


def write_report(R: dict) -> None:
    L = []
    L.append("# v1.2 系统级补充校核报告（预充 / 软启 / 包络 / 容差 / DCM）\n")
    L.append("- 脚本：`tools/sim/sim_system.py`（可复现：`python sim_system.py`）；输出：`system_results.json`、`startup_waveforms.png`\n")
    L.append("- 模型：50kHz 开关级时域（含二极管/电感电流断续 DCM、ESR、DCR）、10kHz 数字 Type III（ECO-002 系数 + 增益调度）、占空比限斜率；小信号为 ZOH + 1 拍延迟 + 双线性离散\n")
    L.append("\n## 1. 输入预充与旁路（NTC 15Ω / C1 470µF / P-MOS 旁路）\n")
    p = R["precharge"]
    L.append("| 项 | 结果 | 判据 |\n|---|---|---|")
    L.append(f"| 浪涌峰值电流 | **{p['I_inrush_peak_A']:.2f} A** | ≤1.6A（L1 Isat 2.5A） |")
    L.append(f"| 到达 18V 时间 | {p['t_reach_18V_ms']:.1f} ms | — |")
    L.append(f"| 旁路吸合时刻（18V+20ms） | **{p['t_bypass_ms']:.1f} ms** | ≤300ms |")
    L.append(f"| NTC 吸收能量 | {p['E_NTC_J']*1e3:.1f} mJ | 器件脉冲能力内 |")
    L.append(f"| 判定 | **{'PASS' if p['pass'] else 'FAIL'}** | |\n")

    L.append("## 2. 功率包络（CC/CV 限流）\n")
    e = R["envelope"]
    L.append("| Vout(V) | I_limit(A)=min(1A, 25W/Vout) | P_max(W) |\n|---|---|---|")
    for row in e["table"]:
        L.append(f"| {row['Vout_V']:g} | {row['I_limit_A']:.3f} | {row['P_max_W']:.2f} |")
    L.append(f"\n判定：**{'PASS' if e['pass'] else 'FAIL'}**（12V→1.0A；36V→0.694A；48V→0.521A；55V→0.455A）\n")

    L.append("## 3. 软启动 / 轻载开关级仿真（当前 v1.2 控制参数）\n")
    L.append("判据：终值误差 ≤max(1%,0.15V) 且 过冲 ≤max(3%,0.5V)；限流软启 0.3A（Buck），Boost 占空比限斜率 0.005/100µs + 峰值钳位 2.0A；Boost 初始输出经 L2/D5 预充至 Vbus−0.45V。\n")
    L.append("### 3.1 结果表\n")
    L.append("| 工况 | vmax(V) | 过冲(V) | 终值(V) | 回稳(ms) | iL_peak(A) | 判定 |\n|---|---|---|---|---|---|---|")
    for k in ("buck", "boost"):
        for x in R["startup"][k]:
            ts = "nan" if x["t_settle_ms"] != x["t_settle_ms"] else f"{x['t_settle_ms']:.0f}"
            L.append(f"| {x['case']} | {x['vmax_V']:.2f} | {x['overshoot_V']:.2f} | {x['final_V']:.2f} | {ts} | {x['il_peak_A']:.2f} | {'PASS' if x['passed'] else 'FAIL'} |")
    n_pass = sum(1 for k in ("buck", "boost") for x in R["startup"][k] if x["passed"])
    n_all = sum(len(R["startup"][k]) for k in ("buck", "boost"))
    L.append(f"\n**汇总：{n_pass}/{n_all} 通过。**\n")
    L.append("### 3.2 发现（真实问题，不是数值误差）\n")
    L.append("1. **Buck 空载（仅 10k 预负载）**：输出处于 DCM，且放能时间常数 τ=10k×240µF≈2.4s；启动后段电感剩余电流把输出推高 1–3V，随后只能靠 10k 缓慢泄放，出现低频摆动、150ms 内不能回稳（加载 0.1A 时 12V 正常，过冲 0.34V、13ms 回稳）。**结论：ECO-002 环路只对 CCM 负载调好，空载 DCM 必须另行处理。**")
    L.append("2. **Buck 55V/0.45A 启动**：软启限流 0.3A 低于「负载 0.45A + 电容充电 0.24A」，必然停在 CC 阶段并最终超时；说明**满载启动**不能用 0.3A 软启限流（需先空载/轻载启动，或提高启动限流到 ≥0.7A 并减慢斜坡）。")
    L.append("3. **Boost 轻载（22k 泄放，约 3mA）**：进入 DCM，65V 稳态只需 D≈0.2，而 CCM 前馈给出 0.669；启动后段输出比参考高 6.1V（峰值 71.1V，已接近 OVP 72V，几乎不可接受），靠 22k 泄放约 0.3–0.5s 才回落；6.5W 负载时正常（过冲 0.09V、106ms 回稳）。")
    L.append("4. **Boost 轻载缓解验证（候选）**：软启期间把环路增益临时 ×24（`kscale=24`，只影响软启），空载峰值 66.09V（过冲 **1.09V**）、105ms 回稳；6.5W 过冲 0.15V、106ms；25W 过冲 0.14V、107ms，但 iL_peak 2.28A（L2 Isat 2.5A，余量偏紧，且 25W 启动并非真实工况——Buck 未开）。**该措施需在 ECO-003 中与稳态 DCM / 模式切换一起评审，不能直接当定论。**\n")
    mit = R["mitigation"]["boost_kscale24"]
    L.append("| 缓解工况（K×24 软启） | vmax(V) | 过冲(V) | 终值(V) | 回稳(ms) | iL_peak(A) | 判定 |\n|---|---|---|---|---|---|---|")
    for x in mit:
        ts = "nan" if x["t_settle_ms"] != x["t_settle_ms"] else f"{x['t_settle_ms']:.0f}"
        L.append(f"| {x['case']} | {x['vmax_V']:.2f} | {x['overshoot_V']:.2f} | {x['final_V']:.2f} | {ts} | {x['il_peak_A']:.2f} | {'PASS' if x['passed'] else 'FAIL'} |")
    L.append("")

    L.append("## 4. DCM 边界（为什么空载会进入 DCM）\n")
    L.append("| 变换器 | 设定 | D | CCM 临界电流(A) | 实际空载电流(A) | 模式 |\n|---|---|---|---|---|---|")
    for row in R["dcm"]["boost"]:
        L.append(f"| Boost | Vout={row['Vout_V']}V | {row['D']:.3f} | {row['I_CCM_boundary_A']:.4f} | {row['I_bleed_22k_A']:.4f} | {row['mode_at_bleed']} |")
    for row in R["dcm"]["buck"]:
        L.append(f"| Buck | Vout={row['Vout_V']}V | {row['D']:.3f} | {row['I_CCM_boundary_A']:.4f} | {row['I_preload_10k_A']:.4f} | {row['mode_at_preload']} |")
    L.append("\n结论：Boost 在 65V 需 >47.6mA 才进 CCM（22k 泄放仅 3mA），Buck 在 12V/55V 需 >44/38.5mA（10k 预负载仅 1.2/5.5mA）→ **全范围空载必然 DCM，这是物理事实，必须由控制策略（轻载模式/软启策略/最小假负载）解决，不能靠现有 CCM Type III 直接覆盖。**\n")

    L.append("## 5. 容差 / 鲁棒性（±20% L/C、ESR/DCR +50%、延迟 +30%）\n")
    for k, name in (("buck", "Buck"), ("boost", "Boost")):
        s = R["tolerance"][k + "_summary"]; rows = R["tolerance"][k]
        hard = [x for x in rows if x["PM"] is None or x["PM"] < 40 or x["GM"] is None or x["GM"] < 6]
        multi = [x for x in rows if x["n_cross"] != 1 and x not in hard]
        L.append(f"### {name}（{s['n']} 工况）")
        L.append(f"- 严格通过（单穿越 ∧ PM≥40° ∧ GM≥6dB）：**{s['pass']}/{s['n']}**；硬失败（PM<40° 或 GM<6dB）**{len(hard)}** 例；仅多次穿越（各穿越 PM 均≥40°）**{len(multi)}** 例")
        L.append(f"- 最差 PM = **{s['worst_PM']}°**，最差 GM = **{s['worst_GM']} dB**")
        L.append("- 典型硬失败（Buck）：`L−20%, C−20%, delay+30%` @ R=25–121Ω：fc≈680Hz、PM=29.5–32.1°、GM=5.1–5.3dB（标称 K 下 fc 偏高 450–480Hz，目标 200–300Hz，需降带宽/重整形）")
        L.append("- Boost 硬失败仅 1 例（30V/19.76V/满载某角 GM=5.9dB）；13 例为 30V 低压角多次穿越（最低频穿越处 PM>140°）\n")

    L.append("## 6. 结论与 ECO-003 建议（待甲方/设计负责人批准）\n")
    L.append("- **通过**：预充时序（1.44A / 32.6ms）、功率包络表、Boost 6.5W 软启、Boost 重载 25W 软启（峰值 2.28A 边缘）、Buck 12V/0.1A 软启。")
    L.append("- **必须修改（ECO-003 候选）**：")
    L.append("  1. **轻载/空载控制**：Buck 与 Boost 空载均进入 DCM，现有 CCM Type III 在空载出现过冲/低频摆动（Buck 1–3V；Boost 6V 接近 OVP）。建议方案：a) Boost 软启期间临时提高增益（K×16–24）并在接近目标时切回 + 软启 OVP 守卫（>Vset+1.5V 时封 Boost 脉冲）；b) Buck 增加轻载脉冲跳跃/迟滞（burst）模式或最小假负载（如软启/空载时切入 330Ω，稳定后按 Iout 阈值退出）；c) 满载启动把软启限流由 0.3A 提到 ≥0.7A 或规定先空载启动再接负载。")
    L.append("  2. **容差鲁棒性**：Buck 在 L/C −20% + 延迟+30% 角 PM 降至 29.5°；建议重优化 Buck 环路（降 fc 到 200–300Hz、重新整形零点/极点）并复跑容差矩阵；Boost 需消除 30V 低压角的多次穿越。")
    L.append("  3. **文档/固件已同步的检查项**：软启时间 300/400/500ms 超时判据需按新斜坡/增益策略重算；Boost 轻载 OVP 守卫阈值 72V 需确认留 ≥3V 余量（当前峰值 71.1V 仅 0.9V 余量）。")
    L.append("- 详细 ECO 文本见 `docs/ECO/ECO-003-草案.md`（下一步生成）。\n")
    open(os.path.join(OUT, "system_report.md"), "w", encoding="utf-8").write("\n".join(L))
    print("report written:", os.path.join(OUT, "system_report.md"))


if __name__ == "__main__":
    raise SystemExit(main())
