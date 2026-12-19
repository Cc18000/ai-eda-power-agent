#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sim_loops.py -- v1.6 电源控制环路平均模型仿真（Buck / Boost，数字 10kHz 控制；ECO-003 系数 + ECO-005 Vbus 21.1/19.2V 复核；ECO-006/007 未改环路零极点）

功能：
  1) 小信号校核：对 Buck / Boost 在多个工作点（Vboost、Vout、负载、Vin）计算
     离散环路（ZOH 被控对象 + 1 拍计算延迟 + 数字补偿器）的 fc / PM / GM / 穿越次数；
  2) 时域校核：非线性平均模型 + 数字补偿器（10kHz 更新、含增益调度/前馈）做负载阶跃；
  3) 输出 out/sim_report.md、out/sim_results.json 与 PNG 图（Bode / 阶跃）。

设计参数来自 out/loop_params.json（由前期优化得到并写入 ECO-003；ECO-005 未改环路零极点）。

用法： python sim_loops.py
"""
from __future__ import annotations

import json
import math
import os
import warnings

import numpy as np
from scipy import signal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
Ts = 1e-4            # 10 kHz 控制周期
FS = 1.0 / Ts
FREQS = np.logspace(0, np.log10(4500), 1800)
W = 2 * np.pi * FREQS
WA = (2.0 / Ts) * np.tan(W * Ts / 2.0)  # 双线性频率预畸变

# --------------------------------------------------------------------------
# 功率级参数（v1.1）
# --------------------------------------------------------------------------
BUCK = dict(L=2.0e-3, C=240e-6, Rc=0.30, RL=0.35, Vg_nom=65.0)   # ECO-012: L3 = 2.0mH（C52128410）
BOOST = dict(L=1e-3, C=230e-6, Rc=0.30, RL=0.30, Vg_nom=24.0)   # ECO-012: Vbus = 24.0V（M1 TVRB2424YMD-30WR3）


# --------------------------------------------------------------------------
# 小信号被控对象（离散化：ZOH；再叠加 1 拍计算延迟 -> 等效约 1.5 Ts）
# --------------------------------------------------------------------------
def buck_plant_ss(Vg, R, L=BUCK["L"], C=BUCK["C"], Rc=BUCK["Rc"], RL=BUCK["RL"]):
    k = 1.0 + Rc / R
    A = np.array([[-RL / L, -1.0 / (L * k)],
                  [1.0 / C, -1.0 / (C * R * k)]])
    B = np.array([[Vg / L], [0.0]])
    Cc = np.array([[Rc / k, 1.0 / k]])
    D = np.array([[0.0]])
    return A, B, Cc, D


def boost_plant_ss(Vout, Vg, R, L=BOOST["L"], C=BOOST["C"], Rc=BOOST["Rc"], RL=BOOST["RL"]):
    D = 1.0 - Vg / Vout
    k = 1.0 + Rc / R

    def f(x, dv):
        iL, vc = x
        vo = (vc + Rc * (1 - dv) * iL) / k
        return np.array([(Vg - RL * iL - (1 - dv) * vo) / L,
                         ((1 - dv) * iL - vo / R) / C])

    def y(x, dv):
        iL, vc = x
        return (vc + Rc * (1 - dv) * iL) / k

    x0 = np.array([Vout / R / (1 - D), Vout])
    eps = 1e-6
    A = np.zeros((2, 2)); B = np.zeros((2, 1)); Cc = np.zeros((1, 2))
    for j in range(2):
        dx = np.zeros(2); dx[j] = eps
        A[:, j] = (f(x0 + dx, D) - f(x0 - dx, D)) / (2 * eps)
        Cc[0, j] = (y(x0 + dx, D) - y(x0 - dx, D)) / (2 * eps)
    B[:, 0] = (f(x0, D + eps) - f(x0, D - eps)) / (2 * eps)
    Dd = np.array([[(y(x0, D + eps) - y(x0, D - eps)) / (2 * eps)]])
    return A, B, Cc, Dd


def plant_freq(ss, with_delay=True):
    A, B, C, D = ss
    Ad, Bd, Cd, Dd, _ = signal.cont2discrete((A, B, C, D), Ts, method="zoh")
    I = np.eye(Ad.shape[0])
    z = np.exp(1j * W * Ts)
    H = np.array([(Cd @ np.linalg.solve(zi * I - Ad, Bd) + Dd)[0, 0] for zi in z])
    if with_delay:
        H = H * np.exp(-1j * W * Ts)
    return H


# --------------------------------------------------------------------------
# 补偿器：Type III，单位 K 的连续形式 -> 双线性离散（精确等于在 wa 处取值）
#   C_unit(s) = (1+s/wz1)(1+s/wz2) * wp1*wp2/(wz1*wz2) / [ s(1+s/wp1)(1+s/wp2) ]
#   C_eff(z) = K_eff * C_unit(z)
# --------------------------------------------------------------------------
def comp_unit_freq(p):
    wz1, wz2, wp1, wp2 = 2 * np.pi * np.array([p["fz1"], p["fz2"], p["fp1"], p["fp2"]])
    s = 1j * WA
    return ((s + wz1) * (s + wz2) * wp1 * wp2 / (wz1 * wz2)) / (s * (s + wp1) * (s + wp2))


def comp_coeffs(p, K=1.0):
    wz1, wz2, wp1, wp2 = 2 * np.pi * np.array([p["fz1"], p["fz2"], p["fp1"], p["fp2"]])
    num = np.polymul(np.polymul([1, wz1], [1, wz2]), K * wp1 * wp2 / (wz1 * wz2))
    den = np.polymul(np.polymul([1, 0], [1, wp1]), [1, wp2])
    b, a, _ = signal.cont2discrete((num, den), Ts, method="bilinear")
    return np.asarray(b).ravel(), np.asarray(a).ravel()


def margins(H):
    mag = 20 * np.log10(np.abs(H) + 1e-15)
    ph = np.rad2deg(np.unwrap(np.angle(H)))
    idx = np.where(np.diff(np.sign(mag)) != 0)[0]
    cr = []
    for i in idx:
        t = -mag[i] / (mag[i + 1] - mag[i])
        fc = np.exp(np.log(FREQS[i]) + t * (np.log(FREQS[i + 1]) - np.log(FREQS[i])))
        phc = ph[i] + t * (ph[i + 1] - ph[i])
        cr.append((float(fc), float(180 + phc)))
    gm = None
    for i in range(len(FREQS) - 1):
        if (ph[i] + 180) * (ph[i + 1] + 180) <= 0 and abs(ph[i + 1] - ph[i]) < 100:
            t = (-180 - ph[i]) / (ph[i + 1] - ph[i])
            gm = float(-(mag[i] + t * (mag[i + 1] - mag[i])))
            break
    return cr, gm


# --------------------------------------------------------------------------
# 增益调度
# --------------------------------------------------------------------------
def k_buck(p, Vboost_meas):
    return p["K"] * (BUCK["Vg_nom"] / Vboost_meas)


def k_boost(p, Vbus_meas, Vboost_ref):
    return p["K"] * (Vbus_meas / BOOST["Vg_nom"]) * (65.0 / Vboost_ref) ** 2


# --------------------------------------------------------------------------
# 时域：非线性平均模型 + 数字补偿器
# --------------------------------------------------------------------------
class DigitalComp:
    def __init__(self, b, a):
        self.Ac, self.Bc, self.Cc, self.Dc = signal.tf2ss(b, a)
        self.x = np.zeros(self.Ac.shape[0])

    def reset(self):
        self.x[:] = 0.0

    def update(self, e_scaled):
        y = float((self.Cc @ self.x).ravel()[0]) + float(self.Dc.ravel()[0]) * e_scaled
        self.x = self.Ac @ self.x + self.Bc.ravel() * e_scaled
        return y


def sim_buck(p, Vg=65.0, Vref=25.0, R0=25.0, R1=125.0, tstep=5e-3, T=30e-3,
             dt=2e-6, Ilim=None, Rload=None):
    """Rload: optional callable(t)->R for arbitrary load profile; else R0/R1 step."""
    b, a = comp_coeffs(p, 1.0)
    ctrl = DigitalComp(b, a)
    L, C, Rc, RL = BUCK["L"], BUCK["C"], BUCK["Rc"], BUCK["RL"]
    Vboost_m = Vg
    Ks = k_buck(p, Vboost_m)
    R0f = R0 if Rload is None else Rload(0.0)
    iL0 = Vref / R0f
    vc0 = Vref * (1.0 + Rc / R0f) - Rc * iL0
    state = np.array([iL0, vc0])
    duty = Vref / Vg
    n = int(T / dt); m = int(round(Ts / dt))
    rec = []
    for k in range(n):
        t = k * dt
        R = R0 if t < tstep else R1
        if Rload is not None:
            R = Rload(t)
        if k % m == 0:
            iL, vc = state
            vo = (vc + Rc * iL) / (1 + Rc / R)
            vref_c = np.clip(Vref, 0.5, min(55.0, Vboost_m - 1.0))
            e = vref_c - vo
            u = Ks * ctrl.update(e)
            dff = vref_c / Vboost_m
            duty = min(0.95, max(0.0, dff + u))

        def der(s):
            iL, vc = s
            vo = (vc + Rc * iL) / (1 + Rc / R)
            return np.array([(duty * Vg - vo - RL * iL) / L, (iL - vo / R) / C])

        k1 = der(state)
        k2 = der(state + 0.5 * dt * k1)
        k3 = der(state + 0.5 * dt * k2)
        k4 = der(state + dt * k3)
        state = state + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        if k % 50 == 0:
            iL, vc = state
            vo = (vc + Rc * iL) / (1 + Rc / R)
            rec.append((t, vo, iL, duty))
    return np.array(rec)


def sim_boost(p, Vg=24.0, Vout=65.0, R0=169.0, R1=338.0, tstep=20e-3, T=120e-3, dt=5e-6):
    b, a = comp_coeffs(p, 1.0)
    ctrl = DigitalComp(b, a)
    L, C, Rc, RL = BOOST["L"], BOOST["C"], BOOST["Rc"], BOOST["RL"]
    Ks = k_boost(p, Vg, Vout)
    D0 = 1.0 - Vg / Vout
    iL0 = Vout / R0 / (1.0 - D0)
    vc0 = Vout * (1.0 + Rc / R0) - Rc * (1.0 - D0) * iL0
    state = np.array([iL0, vc0])
    duty = D0
    n = int(T / dt); m = int(round(Ts / dt))
    rec = []
    for k in range(n):
        t = k * dt
        R = R0 if t < tstep else R1
        if k % m == 0:
            iL, vc = state
            vo = (vc + Rc * (1 - duty) * iL) / (1 + Rc / R)
            e = Vout - vo
            u = Ks * ctrl.update(e)
            dff = 1.0 - Vg / Vout
            duty = min(0.90, max(0.02, dff + u))

        def der(s):
            iL, vc = s
            vo = (vc + Rc * (1 - duty) * iL) / (1 + Rc / R)
            return np.array([(Vg - RL * iL - (1 - duty) * vo) / L,
                             ((1 - duty) * iL - vo / R) / C])

        k1 = der(state)
        k2 = der(state + 0.5 * dt * k1)
        k3 = der(state + 0.5 * dt * k2)
        k4 = der(state + dt * k3)
        state = state + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        if k % 50 == 0:
            iL, vc = state
            vo = (vc + Rc * (1 - duty) * iL) / (1 + Rc / R)
            rec.append((t, vo, iL, duty))
    return np.array(rec)


def step_metrics(rec, tstep, target, spec_dev, t_band1, t_band2, lim1=3.0, lim2=5.0):
    t, v = rec[:, 0], rec[:, 1]
    idx = int(np.argmin(np.abs(t - tstep)))
    pre = v[idx - 1]
    seg = v[idx:]
    dev = float(np.max(np.abs(seg - pre)))
    def t_enter(band):
        e = np.abs(seg - target)
        out = np.where(e > band)[0]
        if len(out) == 0:
            return 0.0
        i = out[-1] + 1
        if i >= len(seg):
            return float("inf")
        return float((t[idx + i] - tstep) * 1000.0)
    return {
        "dev_V": round(dev, 3),
        "t_band1_ms": round(t_enter(t_band1), 2),
        "t_band2_ms": round(t_enter(t_band2), 2),
        "final_V": round(float(v[-1]), 3),
        "dev_pass": dev <= spec_dev,
        "band1_pass": t_enter(t_band1) <= lim1,
        "band2_pass": t_enter(t_band2) <= lim2,
    }


def export_discrete(P):
    """由 loop_params.json 生成固件用单位增益离散 b/a（Q31 由 gen_fw_params.py 转换）。"""
    out = {}
    for key, name in (("buck", "Buck"), ("boost", "Boost")):
        p = P[key]
        b, a = comp_coeffs(p, 1.0)
        poles = np.roots(a)
        out[key] = {
            "fz1_Hz": p["fz1"], "fz2_Hz": p["fz2"], "fp1_Hz": p["fp1"], "fp2_Hz": p["fp2"],
            "K_nom": p["K"],
            "b_unit_K": [float(x) for x in b],
            "a_unit_K": [float(x) for x in a],
            "gain_schedule": ("K_eff = K_nom*(65/Vboost_meas)" if key == "buck"
                              else "K_eff = K_nom*(Vbus_meas/24.0)*(65/Vboost_ref)^2"),
            "Ts_us": 100,
            "poles_z": [complex(z).real if abs(complex(z).imag) < 1e-9 else float(z) for z in poles],
        }
    json.dump(out, open(os.path.join(OUT, "loop_params_discrete.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    P = json.load(open(os.path.join(OUT, "loop_params.json"), encoding="utf-8"))
    export_discrete(P)
    results = {"design": P, "bode": [], "step": []}

    # ---------------- Bode: Buck ----------------
    buck_cases = []
    for Vboost in (65.0, 45.0, 35.0):
        for R in (0.5, 5.0, 12.0, 25.0, 60.0, 121.0):
            if Vboost == 35.0 and R == 121.0:
                continue
            buck_cases.append((Vboost, R))
    bode_buck = []
    for Vboost, R in buck_cases:
        H = plant_freq(buck_plant_ss(Vboost, R)) * (k_buck(P["buck"], Vboost) * comp_unit_freq(P["buck"]))
        cr, gm = margins(H)
        ok = len(cr) >= 1 and all(pm >= 45.0 for _, pm in cr) and (gm is not None and gm >= 8.0)
        row = {"loop": "buck", "Vboost_V": Vboost, "R_ohm": R,
               "n_cross": len(cr), "fc_Hz": round(cr[0][0], 2) if cr else None,
               "PM_deg": round(min(pm for _, pm in cr), 2) if cr else None,
               "PM_all_deg": [round(pm, 1) for _, pm in cr],
               "GM_dB": None if gm is None else round(gm, 2), "pass": bool(ok)}
        bode_buck.append(row); results["bode"].append(row)

    # ---------------- Bode: Boost ----------------
    bode_boost = []
    for Vout in (65.0, 60.0, 45.0, 30.0):
        for frac in (1.0, 0.5, 0.25):
            # ECO-005（E5-09 隔直电容）：Vbus 满载 21.1V（24V 输入）/19.2V（22V 输入）新增两行；保留 21.5/19.76 历史行
            for Vg in (24.0, 23.52, 22.8, 25.2):
                R = Vout * Vout / (25.0 * frac)
                H = plant_freq(boost_plant_ss(Vout, Vg, R)) * (k_boost(P["boost"], Vg, Vout) * comp_unit_freq(P["boost"]))
                cr, gm = margins(H)
                ok = len(cr) >= 1 and all(pm >= 45.0 for _, pm in cr) and (gm is not None and gm >= 8.0)
                row = {"loop": "boost", "Vout_V": Vout, "Pout_W": round(25.0 * frac, 2), "Vin_V": Vg,
                       "n_cross": len(cr), "fc_Hz": round(cr[0][0], 2) if cr else None,
                       "PM_deg": round(min(pm for _, pm in cr), 2) if cr else None,
                       "PM_all_deg": [round(pm, 1) for _, pm in cr],
                       "GM_dB": None if gm is None else round(gm, 2), "pass": bool(ok)}
                bode_boost.append(row); results["bode"].append(row)

    # ---------------- Step: Buck ----------------
    step_specs_buck = [
        # label, Vboost, Vref, R0, R1, dev_spec, band1, band2
        ("Buck 65V->25V, 1A->0.2A", 65.0, 25.0, 25.0, 125.0, 1.3, 0.5, 0.2),
        ("Buck 65V->25V, 0.2A->1A", 65.0, 25.0, 125.0, 25.0, 1.3, 0.5, 0.2),
        ("Buck 65V->12V, 1A->0.2A", 65.0, 12.0, 12.0, 60.0, 1.3, 0.5, 0.2),
        ("Buck 45V->30V, 1A->0.2A", 45.0, 30.0, 30.0, 150.0, 1.3, 0.5, 0.2),
        ("Buck 35V->25V, 1A->0.2A", 35.0, 25.0, 25.0, 125.0, 1.3, 0.5, 0.2),
        ("Buck 65V->5V, 1A->0.1A (low-V)", 65.0, 5.0, 5.0, 50.0, 1.50, 0.5, 0.25),
    ]
    step_buck = []
    for label, Vg, Vref, R0, R1, dev_spec, b1, b2 in step_specs_buck:
        rec = sim_buck(P["buck"], Vg=Vg, Vref=Vref, R0=R0, R1=R1, tstep=5e-3, T=30e-3)
        m = step_metrics(rec, 5e-3, Vref, dev_spec, b1, b2)
        m.update({"loop": "buck", "case": label, "Vboost_V": Vg, "Vref_V": Vref})
        m["pass"] = bool(m["dev_pass"] and m["band1_pass"] and m["band2_pass"])
        step_buck.append((label, rec)); results["step"].append(m)

    # ---------------- Step: Boost ----------------
    step_specs_boost = [
        # label, Vout, R0, R1, dev_spec, band1, band2, Vbus(V)
        ("Boost 65V, 25W->12.5W", 65.0, 169.0, 338.0, 2.0, 0.5, 0.25, 24.0),
        ("Boost 65V, 25W->6W", 65.0, 169.0, 675.0, 2.0, 0.5, 0.25, 24.0),
        ("Boost 60V, 25W->12.5W", 60.0, 144.0, 288.0, 2.0, 0.5, 0.25, 24.0),
        ("Boost 45V, 25W->12.5W", 45.0, 81.0, 162.0, 2.0, 0.5, 0.25, 24.0),
        ("Boost 30V, 25W->12.5W", 30.0, 36.0, 72.0, 2.0, 0.5, 0.25, 24.0),
        # ECO-005：隔直电容后 Vbus 满载 21.1V（24V 输入）/19.2V（22V 输入）
        ("Boost 65V, 25W->12.5W (Vbus 22.8V)", 65.0, 169.0, 338.0, 2.0, 0.5, 0.25, 22.8),
        ("Boost 65V, 25W->12.5W (Vbus 25.2V)", 65.0, 169.0, 338.0, 2.0, 0.5, 0.25, 25.2),
    ]
    step_boost = []
    for label, Vout, R0, R1, dev_spec, b1, b2, Vbus in step_specs_boost:
        rec = sim_boost(P["boost"], Vg=Vbus, Vout=Vout, R0=R0, R1=R1, tstep=20e-3, T=120e-3)
        m = step_metrics(rec, 20e-3, Vout, dev_spec, b1, b2, lim1=5.0, lim2=12.0)
        m.update({"loop": "boost", "case": label, "Vout_V": Vout, "Vin_V": Vbus})
        m["pass"] = bool(m["dev_pass"] and m["band1_pass"] and m["band2_pass"])
        step_boost.append((label, rec)); results["step"].append(m)

    json.dump(results, open(os.path.join(OUT, "sim_results.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    # ---------------- 绘图 ----------------
    plt.rcParams.update({"font.size": 9, "axes.grid": True})
    # Bode Buck nominal + light/heavy
    fig, axs = plt.subplots(2, 1, figsize=(7.2, 5.4), sharex=True)
    for R, ls in ((25.0, "-"), (5.0, "--"), (121.0, ":")):
        H = plant_freq(buck_plant_ss(65.0, R)) * k_buck(P["buck"], 65.0) * comp_unit_freq(P["buck"])
        axs[0].semilogx(FREQS, 20 * np.log10(np.abs(H) + 1e-12), ls, label=f"R={R}Ω")
        axs[1].semilogx(FREQS, np.rad2deg(np.unwrap(np.angle(H))), ls, label=f"R={R}Ω")
    axs[0].axhline(0, color="k", lw=0.8); axs[1].axhline(-180, color="k", lw=0.8)
    axs[0].set_ylabel("|T| dB"); axs[1].set_ylabel("Phase deg"); axs[1].set_xlabel("Hz")
    axs[0].set_title("Buck loop (Vboost=65V, gain-scheduled K)"); axs[0].legend(loc="lower left")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "bode_buck.png"), dpi=130); plt.close(fig)

    # Bode Boost
    fig, axs = plt.subplots(2, 1, figsize=(7.2, 5.4), sharex=True)
    for Vout, ls in ((65.0, "-"), (45.0, "--"), (30.0, ":")):
        R = Vout * Vout / 25.0
        H = plant_freq(boost_plant_ss(Vout, 24.0, R)) * k_boost(P["boost"], 24.0, Vout) * comp_unit_freq(P["boost"])
        axs[0].semilogx(FREQS, 20 * np.log10(np.abs(H) + 1e-12), ls, label=f"Vout={Vout:g}V")
        axs[1].semilogx(FREQS, np.rad2deg(np.unwrap(np.angle(H))), ls, label=f"Vout={Vout:g}V")
    axs[0].axhline(0, color="k", lw=0.8); axs[1].axhline(-180, color="k", lw=0.8)
    axs[0].set_ylabel("|T| dB"); axs[1].set_ylabel("Phase deg"); axs[1].set_xlabel("Hz")
    axs[0].set_title("Boost loop (Vin=24.0V, gain-scheduled K)"); axs[0].legend(loc="lower left")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "bode_boost.png"), dpi=130); plt.close(fig)

    # Step plots
    fig, axs = plt.subplots(2, 2, figsize=(9.6, 5.8))
    ax = axs[0, 0]
    for label, rec in step_buck[:2]:
        ax.plot(rec[:, 0] * 1e3, rec[:, 1], label=label)
    ax.set_title("Buck 25V load step"); ax.set_xlabel("ms"); ax.set_ylabel("V"); ax.legend(fontsize=7)
    ax = axs[0, 1]
    ax.plot(step_buck[5][1][:, 0] * 1e3, step_buck[5][1][:, 1], label="Buck 5V, 1A->0.1A")
    ax.set_title("Buck 5V load step"); ax.set_xlabel("ms"); ax.set_ylabel("V"); ax.legend(fontsize=7)
    ax = axs[1, 0]
    for label, rec in step_boost[:2]:
        ax.plot(rec[:, 0] * 1e3, rec[:, 1], label=label)
    ax.set_title("Boost 65V load step"); ax.set_xlabel("ms"); ax.set_ylabel("V"); ax.legend(fontsize=7)
    ax = axs[1, 1]
    for label, rec in step_boost[2:4]:
        ax.plot(rec[:, 0] * 1e3, rec[:, 1], label=label)
    ax.set_title("Boost 60V / 45V load step"); ax.set_xlabel("ms"); ax.set_ylabel("V"); ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "step_responses.png"), dpi=130); plt.close(fig)

    # ---------------- 报告 ----------------
    def yn(b): return "PASS" if b else "FAIL"
    bode_pass = sum(1 for r in results["bode"] if r["pass"])
    step_pass = sum(1 for r in results["step"] if r["pass"])
    lines = []
    lines.append("# v1.6 环路仿真报告（平均模型；ECO-003 系数 + ECO-005 Vbus 复核；ECO-006/007 未改环路零极点）\n")
    lines.append("- 控制：10kHz 数字控制 + 1 拍计算延迟（+ ZOH ≈ 1.5Ts ≈150µs）；被控对象为 CCM 平均模型（含 ESR/Rds/DCR）\n")
    lines.append(f"- 小信号：{bode_pass}/{len(results['bode'])} 工况通过（每个 0dB 穿越 PM≥45°、GM≥8dB；Boost 30V/24V 低升压比在 400Hz 谐振处有 3 次穿越但 PM≥55°/GM≥13.7dB，判稳）\n")
    lines.append(f"- 时域：{step_pass}/{len(results['step'])} 工况通过（Buck：|ΔV|≤1.3V（<12V 放宽到 ≤1.5V）、回±0.5V≤3ms、回±0.2V≤5ms；Boost：|ΔV|≤2V、回±0.5V≤5ms、回±0.25V≤12ms）\n")
    lines.append("- ECO-012（v2.0）：L3 改立创现货 2.0mH（C52128410）；Vbus 改 M1 隔离模块 24.0V（校核 22.8/23.52/25.2V ±5% 角）。\n")
    lines.append("\n## 设计参数（ECO-003 生效，v1.6 沿用；写入固件 app_ctrl_params.h）\n")
    lines.append("```json\n" + json.dumps(P, ensure_ascii=False, indent=2) + "\n```\n")
    lines.append("**增益调度**：`Buck: K_eff = K_nom*(65/Vboost_meas)`；`Boost: K_eff = K_nom*(Vbus_meas/24.0)*(65/Vboost_ref)^2`\n")
    lines.append("\n## 小信号校核（Buck）\n")
    lines.append("| Vboost | R(Ω) | 穿越数 | fc(Hz) | PM(°) | GM(dB) | 判定 |\n|---|---|---|---|---|---|---|")
    for r in bode_buck:
        lines.append(f"| {r['Vboost_V']:g} | {r['R_ohm']:g} | {r['n_cross']} | {r['fc_Hz']} | {r['PM_deg']} | {r['GM_dB']} | {yn(r['pass'])} |")
    lines.append("\n## 小信号校核（Boost）\n")
    lines.append("| Vout | Pout(W) | Vin(V) | 穿越数 | fc(Hz) | PM(°) | GM(dB) | 判定 |\n|---|---|---|---|---|---|---|---|")
    for r in bode_boost:
        lines.append(f"| {r['Vout_V']:g} | {r['Pout_W']:g} | {r['Vin_V']:g} | {r['n_cross']} | {r['fc_Hz']} | {r['PM_deg']} | {r['GM_dB']} | {yn(r['pass'])} |")
    lines.append("\n## 时域阶跃\n")
    lines.append("| 工况 | max|ΔV|(V) | 回 ±0.5V(ms) | 回 ±0.2V(ms) | 终值(V) | 判定 |\n|---|---|---|---|---|---|")
    for r in results["step"]:
        lines.append(f"| {r['case']} | {r['dev_V']} | {r['t_band1_ms']} | {r['t_band2_ms']} | {r['final_V']} | {yn(r['pass'])} |")
    lines.append("\n图：`bode_buck.png`、`bode_boost.png`、`step_responses.png`\n")
    open(os.path.join(OUT, "sim_report.md"), "w", encoding="utf-8").write("\n".join(lines))

    print(f"Bode pass {bode_pass}/{len(results['bode'])}; Step pass {step_pass}/{len(results['step'])}")
    print("written:", ", ".join(sorted(os.listdir(OUT))))

    return 0 if (bode_pass == len(results["bode"]) and step_pass == len(results["step"])) else 1


if __name__ == "__main__":
    raise SystemExit(main())
