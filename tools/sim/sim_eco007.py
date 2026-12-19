#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sim_eco007.py -- ECO-007 仿真/复算部分（v1.6）：E7-01 / E7-02 / E7-03 / E7-04 / E7-10

内容
  1) E7-01 TVS6 钳位复算（纯计算）：新 SMAJ26A（Vrwm 26V / Vbr 28.9–31.9V / Vc 42.1V@9.8A，Rd≈1.35Ω）
     与旧 1SMA4752A（Vz 31.35–34.65V@7.5mA、Zzt 45Ω、Izm 27mA）在 VIN_PROT=26.4/35/40/45.4V 下
     的 VIN_U9、I_R9、P_R9、P_TVS6/Pz 与 78M12 35V 余量对照。
  2) E7-02/E7-10 F2 回退到电压反馈点之后（VOUT={Rsh-2,R1,R5,F2-1}；F2 开路=负载断开）：
     用 sim_system.sim_buck_eco（扩展 rpre=R5∥(R1+R6)=9.13k、第二段负载 rload3/t_load2、E7-10 CV 过冲封波
     vout>vref+300mV→duty=0 / <vref+100mV→释放）仿真 12V/1A、55V/0.45A 稳态后 F2 开路→可恢复 F2；
     评估 Vout 峰/过冲、duty 饱和、LOFC 条件、软 OVP（Vout>min(Vset+2V,58V) 连续 2 tick）、C3 电压、
     恢复后的跌落/恢复时间（对照原 PR-07 与 ECO-002 修订 PR-07）；相位扫描与 200mV 阈值灵敏度；
     并记录旧拓扑（F2 在环内）反事实（5ms 101.8V/15.1A；0.2ms 14.5V/5.3A）。
  3) E7-03 F2 PTC 压降与补偿（R_PTC 0.02–0.12Ω；补偿 vref_comp=vref+min(Iout×0.10Ω,150mV)）：
     无补偿 J2 压差、补偿后残差（+80/−20mV@1A）；环外 DC 前馈，不改环路零极点。
  4) E7-04 LOFC 0.2ms（2 tick）：反馈失效（Rsh 开路等，R-13）窗口内 L3 峰流与 C3 电压估算（12V/1A ≈5.3A）。

用法：python tools/sim/sim_eco007.py   （sim_system.py 的 main 亦自动调用）
输出：tools/sim/out/eco007_results.json、tools/sim/out/eco007_report.md
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

# ---- E7-01 参数 ----
R9_OHM = 22.0
U9_ABS_MAX_V = 35.0            # 78M12 绝对最大输入
TVS6_NEW = {"name": "SMAJ26A", "Vrwm": 26.0, "Vbr": (28.9, 30.4, 31.9), "Vc": 42.1, "Ipp": 9.8}
TVS6_NEW["Rd"] = (TVS6_NEW["Vc"] - TVS6_NEW["Vbr"][0]) / TVS6_NEW["Ipp"]  # ≈1.347Ω
TVS6_OLD = {"name": "1SMA4752A", "Vz": (31.35, 33.0, 34.65), "Izt": 7.5e-3, "Zzt": 45.0,
            "Zzk": 1000.0, "Izm": 27e-3, "Pd": 1.0}
LOAD_U9 = 0.020                # U9/分压/基准负载 20mA（15–30mA 范围内）
LOAD_U9_RANGE = (0.015, 0.020, 0.030)

# ---- E7-02 参数 ----
RPRE_OPEN = 1.0 / (1.0 / 10e3 + 1.0 / 105.1e3)   # R5 10k ∥ (R1 100k + R6 5.1k) = 9.131k（F2 断开后残留预负载）
RL55_TOTAL = 1.0 / (0.45 / 55.0 - 1.0 / RPRE_OPEN)  # 外部负载，使 55V 总电流 = 0.45A
C3_TOTAL_F = 250.1e-6          # C3 220µF + 3×10µF + 0.1µF（R3-1 口径）
L3_H = 2.0e-3                  # ECO-013: L3 = 2.0mH（C52128410）
OLD_TOP0 = dict(R=0.41, Vf=0.45, L=L3_H, C=C3_TOTAL_F, D=0.95, Vb=65.0)  # 复现 R3-1 总阻/二极管压降

# ---- E7-03 参数 ----
PTC_R_MIN, PTC_R_TYP, PTC_R_MAX = 0.02, 0.07, 0.12   # LUTE 2920L200/60GR：Rmin 20mΩ、R1max 120mΩ
R_PTC_COMP = 0.10
V_PTC_COMP_MAX = 0.150
PTC_POINTS = [("12V/1A", 12.0, 1.0), ("55V/0.45A", 55.0, 0.45), ("5V/1A", 5.0, 1.0), ("0.5V/1A", 0.5, 1.0)]


# ===========================================================================
# 1. E7-01 TVS6 钳位复算
# ===========================================================================
def _tvs6_new(vin_prot, vbr, rd=None, r9=R9_OHM):
    """SMAJ26A 自洽钳位：V=Vbr+Rd·I, I=(VIN_PROT−V)/R9（浪涌支路为主，忽略 20mA 负载，保守）。"""
    if rd is None:
        rd = TVS6_NEW["Rd"]
    v = (vbr + rd * vin_prot / r9) / (1.0 + rd / r9)
    i = (vin_prot - v) / r9
    return {"V": v, "I": i, "P_R9": i * i * r9, "P_TVS": v * i}


def _tvs6_old(vin_prot, vz, r9=R9_OHM, zzt=TVS6_OLD["Zzt"], izt=TVS6_OLD["Izt"], iload=LOAD_U9):
    """1SMA4752A 分段线性齐纳：V=Vz+Zzt·(Iz−Izt)、Iz=(VIN−V)/R9−Iload；Iz<Izt 按仅负载压降。"""
    v = (vz + zzt * (vin_prot / r9 - iload - izt)) / (1.0 + zzt / r9)
    itot = (vin_prot - v) / r9
    iz = itot - iload
    if iz < izt:
        v = vin_prot - r9 * iload
        itot = iload
        iz = 0.0
    return {"V": v, "I_total": itot, "Iz": iz, "P_R9": itot * itot * r9, "P_z": v * iz}


def calc_tvs6() -> dict:
    # 正常工况（26V 输入；26.4V 上限）——TVS6 不导通（<Vrwm 26V / <Vbr_min 28.9V）
    normal = []
    for vin in (26.0, 26.4):
        for il in LOAD_U9_RANGE:
            v = vin - R9_OHM * il
            normal.append({"VIN_PROT_V": vin, "I_load_A": il, "VIN_U9_V": round(v, 3),
                           "P_R9_mW": round(il * il * R9_OHM * 1e3, 2),
                           "tvs_conducting": bool(v >= TVS6_NEW["Vbr"][0]),
                           "above_Vrwm26": bool(v > TVS6_NEW["Vrwm"])})
    # 浪涌工况：VIN_PROT = 35 / 40 / 45.4V（TVS1 SMBJ28A Vc）
    surge_new = []
    surge_old = []
    for vin in (35.0, 40.0, 45.4):
        for idx, lab in enumerate(("Vbr_min", "Vbr_nom", "Vbr_max")):
            r = _tvs6_new(vin, TVS6_NEW["Vbr"][idx])
            surge_new.append({"VIN_PROT_V": vin, "item": lab, "Vbr_V": TVS6_NEW["Vbr"][idx],
                              "VIN_U9_V": round(r["V"], 3), "I_A": round(r["I"], 4),
                              "P_R9_W": round(r["P_R9"], 2), "P_TVS6_W": round(r["P_TVS"], 2),
                              "over_35V": bool(r["V"] > U9_ABS_MAX_V)})
        for idx, lab in enumerate(("Vz_min", "Vz_nom", "Vz_max")):
            r = _tvs6_old(vin, TVS6_OLD["Vz"][idx])
            surge_old.append({"VIN_PROT_V": vin, "item": lab, "Vz_V": TVS6_OLD["Vz"][idx],
                              "VIN_U9_V": round(r["V"], 3), "I_z_A": round(r["Iz"], 4),
                              "I_total_A": round(r["I_total"], 4),
                              "P_R9_W": round(r["P_R9"], 2), "P_z_W": round(r["P_z"], 2),
                              "over_35V": bool(r["V"] > U9_ABS_MAX_V),
                              "Iz_over_Izm": bool(r["Iz"] > TVS6_OLD["Izm"])})
    vmax_new = max(r["VIN_U9_V"] for r in surge_new)
    vmax_old = max(r["VIN_U9_V"] for r in surge_old)
    w45_new = [r for r in surge_new if r["VIN_PROT_V"] == 45.4]
    w45_old = [r for r in surge_old if r["VIN_PROT_V"] == 45.4]
    return {
        "r9_ohm": R9_OHM, "u9_abs_max_V": U9_ABS_MAX_V, "Rd_new_ohm": round(TVS6_NEW["Rd"], 3),
        "normal": normal, "surge_new": surge_new, "surge_old": surge_old,
        "normal_VIN_U9_min_max": [min(r["VIN_U9_V"] for r in normal), max(r["VIN_U9_V"] for r in normal)],
        "new_VIN_U9_max_all_V": round(vmax_new, 3), "new_margin_to_35V": round(U9_ABS_MAX_V - vmax_new, 2),
        "new_at_45p4_V": [w45_new[0]["VIN_U9_V"], w45_new[2]["VIN_U9_V"]],
        "new_at_45p4_P_R9": [w45_new[2]["P_R9_W"], w45_new[0]["P_R9_W"]],      # Vbr_max(最小电流) .. Vbr_min(最大电流)
        "new_at_45p4_P_TVS": [w45_new[2]["P_TVS6_W"], w45_new[0]["P_TVS6_W"]],
        "old_VIN_U9_max_all_V": round(vmax_old, 3),
        "old_at_45p4_V": [w45_old[0]["VIN_U9_V"], w45_old[2]["VIN_U9_V"]],
        "old_at_45p4_Pz": [w45_old[2]["P_z_W"], w45_old[0]["P_z_W"]],
        "old_at_45p4_Iz": [w45_old[2]["I_z_A"], w45_old[0]["I_z_A"]],
        "old_at_45p4_P_R9": [w45_old[2]["P_R9_W"], w45_old[0]["P_R9_W"]],
        "pass": bool(vmax_new <= U9_ABS_MAX_V and all(not r["tvs_conducting"] for r in normal)),
    }


# ===========================================================================
# 2. E7-02 F2 开路（新拓扑：F2 在反馈点之后 → 开路=负载断开）
# ===========================================================================
def _ovp_run_ms(mask_series, dt_ms):
    """最长连续 True 的时长(ms)。"""
    best = cur = 0
    for v in mask_series:
        cur = cur + 1 if v else 0
        if cur > best:
            best = cur
    return best * dt_ms


def _common_pred(t, vo, d, mode, vref, vset):
    """由录波预测固件保护：软 OVP（vout>min(vset+2V,58V) 连续≥2 tick=0.2ms）与 LOFC。"""
    thr = min(vset + 2.0, 58.0)
    dt_ms = float(t[1] - t[0]) * 1e3
    above = vo > thr + 1e-9
    run_ms = _ovp_run_ms(above, dt_ms)
    lofc = bool(np.any((((d >= 0.90) | (mode < 0.5)) & (vo < 0.25 * vref))))
    return {"ovp_threshold_V": thr, "time_above_ovp_ms": round(float(above.sum()) * dt_ms, 2),
            "max_cont_above_ovp_ms": round(run_ms, 2),
            "ovp_predicted": bool(run_ms >= 0.2 - 1e-9), "lofc_predicted": lofc}


def _recover_ms(t, vo, vset, t0, band):
    post = t >= t0
    out = np.where((np.abs(vo - vset) > band) & post)[0]
    if len(out) == 0:
        return 0.0
    if out[-1] >= len(t) - 1:
        return None
    return float((t[out[-1] + 1] - t0) * 1e3)


def _guard_metrics(t, vo, ov, t0, t1):
    """E7-10 过冲封波统计：guard 采样/时长、首触发时 vo、阈值（vref=设定，回差 300/100mV）。"""
    m = (t >= t0) & (t < t1) & (ov > 0.5)
    n = int(m.sum())
    dt_ms = float(t[1] - t[0]) * 1e3
    return {"guard_triggered": bool(n > 0), "guard_samples": n, "guard_ms": round(n * dt_ms, 2),
            "guard_trigger_vo_V": round(float(vo[m][0]), 3) if n else None,
            "guard_last_ms": round(float((t[m].max() - t0) * 1e3), 2) if n else None}


def eval_f2_standard(rec, t_open, t_close, vset, iload_nom):
    t, vo, il, d, vref, mode = rec[:, 0], rec[:, 1], rec[:, 2], rec[:, 3], rec[:, 4], rec[:, 5]
    ov = rec[:, 8] if rec.shape[1] > 8 else np.zeros_like(t)
    pre = (t >= t_open - 0.02) & (t < t_open)
    op = (t >= t_open) & (t < t_close)
    rs = t >= t_close
    pr = _common_pred(t[op], vo[op], d[op], mode[op], vref[op], vset)
    vmax_o, vmin_o = float(vo[op].max()), float(vo[op].min())
    vmax_r, vmin_r = float(vo[rs].max()), float(vo[rs].min())
    tail = t >= t[-1] - 0.01
    r05 = _recover_ms(t, vo, vset, t_close, 0.5)
    r02 = _recover_ms(t, vo, vset, t_close, 0.2)
    ev = {
        "label": f"{vset:g}V/{iload_nom:g}A", "vset_V": vset, "iload_nom_A": iload_nom,
        "pre_mean_V": round(float(vo[pre].mean()), 3),
        "pre_pp_mV": round(float((vo[pre].max() - vo[pre].min()) * 1e3), 1),
        "open_vmax_V": round(vmax_o, 3), "open_overshoot_V": round(vmax_o - vset, 3),
        "open_vmin_V": round(vmin_o, 3),
        "open_duty_max": round(float(d[op].max()), 4),
        "open_duty_saturated_ge0p90": bool(float(d[op].max()) >= 0.90),
        "open_burst_fraction": round(float(1.0 - mode[op].mean()), 3),
        "open_il_peak_A": round(float(il[op].max()), 3),
        **_guard_metrics(t, vo, ov, t_open, t_close),
        **pr,
        "restore_vmin_V": round(vmin_r, 3), "restore_dip_V": round(vset - vmin_r, 3),
        "restore_peak_V": round(vmax_r, 3),
        "restore_rec_0p5V_ms": round(r05, 2) if r05 is not None else None,
        "restore_rec_0p2V_ms": round(r02, 2) if r02 is not None else None,
        "restore_il_peak_A": round(float(il[rs].max()), 3),
        "restore_final_mean_V": round(float(vo[tail].mean()), 3),
        "restore_final_pp_mV": round(float((vo[tail].max() - vo[tail].min()) * 1e3), 1),
    }
    ev["c3_le_vset_plus2V"] = bool(vmax_o <= vset + 2.0 + 1e-9)
    ev["c3_le_vset_plus0p6V"] = bool(vmax_o <= vset + 0.6 + 1e-9)
    ev["c3_le_65V"] = bool(vmax_o <= 65.0)
    ev["no_94_102V_no_15A"] = bool(vmax_o < 65.0 and float(il[op].max()) < 2.5)
    return ev


def eval_f2_long_open(rec, t_open, vset, band):
    t, vo, il, d, vref, mode = rec[:, 0], rec[:, 1], rec[:, 2], rec[:, 3], rec[:, 4], rec[:, 5]
    ov = rec[:, 8] if rec.shape[1] > 8 else np.zeros_like(t)
    op = t >= t_open
    pr = _common_pred(t[op], vo[op], d[op], mode[op], vref[op], vset)
    vmax = float(vo[op].max()); vmin = float(vo[op].min())
    tail = t >= t[-1] - 0.10
    rec_ms = _recover_ms(t, vo, vset, t_open, band)
    dt_ms = float(t[1] - t[0]) * 1e3
    return {
        "vset_V": vset, "band_V": band,
        "open_vmax_V": round(vmax, 3), "open_overshoot_V": round(vmax - vset, 3),
        "open_vmin_V": round(vmin, 3),
        "time_above_vset_plus_band_ms": round(float((np.abs(vo - vset) > band)[op].sum()) * dt_ms, 1),
        "settle_back_band_ms": round(rec_ms, 1) if rec_ms is not None else None,
        "final_mean_V": round(float(vo[tail].mean()), 3),
        "final_pp_mV": round(float((vo[tail].max() - vo[tail].min()) * 1e3), 1),
        "open_duty_max": round(float(d[op].max()), 4),
        "open_il_peak_A": round(float(il[op].max()), 3),
        "open_burst_fraction": round(float(1.0 - mode[op].mean()), 3),
        **_guard_metrics(t, vo, ov, t_open, float(t[-1]) + 1.0),
        **pr,
    }


def eval_step_from_burst(rec, t_step, vset, iload_nom):
    t, vo, il, d, mode = rec[:, 0], rec[:, 1], rec[:, 2], rec[:, 3], rec[:, 5]
    ov = rec[:, 8] if rec.shape[1] > 8 else np.zeros_like(t)
    pre = (t >= t_step - 0.02) & (t < t_step)
    post = t >= t_step
    tail = t >= t[-1] - 0.01
    r02 = _recover_ms(t, vo, vset, t_step, 0.2)
    r05 = _recover_ms(t, vo, vset, t_step, 0.5)
    vmin = float(vo[post].min())
    return {
        "label": f"burst(open)→{vset:g}V/{iload_nom:g}A", "vset_V": vset, "iload_nom_A": iload_nom,
        "pre_mean_V": round(float(vo[pre].mean()), 3), "pre_pp_mV": round(float((vo[pre].max() - vo[pre].min()) * 1e3), 1),
        "vmin_V": round(vmin, 3), "droop_V": round(vset - vmin, 3),
        "vmax_V": round(float(vo[post].max()), 3),
        "recover_0p5V_ms": round(r05, 2) if r05 is not None else None,
        "recover_0p2V_ms": round(r02, 2) if r02 is not None else None,
        "final_mean_V": round(float(vo[tail].mean()), 3),
        "il_peak_A": round(float(il[post].max()), 3),
        "duty_max": round(float(d[post].max()), 4),
        "burst_fraction": round(float(1.0 - mode[post].mean()), 3),
        "ov_guard_triggered": bool((ov[post] > 0.5).any()),
    }


def old_topo_lc(v0, i0, t_end, R=OLD_TOP0["R"], Vf=OLD_TOP0["Vf"], L=OLD_TOP0["L"],
                C=OLD_TOP0["C"], D=OLD_TOP0["D"], Vb=OLD_TOP0["Vb"], dt=2e-7):
    """旧拓扑反事实：F2 在环内开路→反馈=0→duty=0.95 恒开，Buck 对隔离的 L3/C3 开环充电。
    平均开关模型 + 单向电流（D6 阻断反向）：L di/dt = D·Vb − Vc − R·i − (1−D)·Vf；C dVc/dt = i。
    """
    i, v = i0, v0
    peak_i, peak_v = i, v
    n = int(round(t_end / dt))
    for _ in range(n):
        def f(ii, vv):
            if ii <= 0.0:
                drive = D * Vb - vv - (1.0 - D) * Vf
                return (drive / L if drive > 0 else 0.0), 0.0
            return (D * Vb - vv - R * ii - (1.0 - D) * Vf) / L, ii / C
        k1 = f(i, v)
        k2 = f(i + 0.5 * dt * k1[0], v + 0.5 * dt * k1[1])
        k3 = f(i + 0.5 * dt * k2[0], v + 0.5 * dt * k2[1])
        k4 = f(i + dt * k3[0], v + dt * k3[1])
        i = max(0.0, i + dt * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]) / 6.0)
        v = v + dt * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]) / 6.0
        if i > peak_i:
            peak_i = i
        if v > peak_v:
            peak_v = v
    return {"peak_V": round(peak_v, 1), "peak_iL_A": round(peak_i, 1),
            "end_V": round(v, 1), "end_iL_A": round(i, 2),
            "energy_J": round(0.5 * C * peak_v * peak_v, 2)}


def run_f2_open(ss) -> dict:
    def sim(*args, **kw):
        return ss.sim_buck_eco(*args, **kw)

    # A/B：标准 60ms 开路 → 恢复 F2（负载回来）（12V/1A、55V/0.45A）
    recA = sim(12.0, 12.0, t_end=0.30, iset=1.0, ilim_max=1.0, rpre=RPRE_OPEN,
               rload2=math.inf, t_load=0.16, rload3=12.0, t_load2=0.22)
    recB = sim(55.0, RL55_TOTAL, t_end=0.38, iset=1.0, ilim_max=0.80, rpre=RPRE_OPEN,
               rload2=math.inf, t_load=0.24, rload3=RL55_TOTAL, t_load2=0.30)
    A = eval_f2_standard(recA, 0.16, 0.22, 12.0, 1.0)
    B = eval_f2_standard(recB, 0.24, 0.30, 55.0, 0.45)

    # C/D：长时间 F2 开路（观察回落：12V/1A 与 55V/0.45A）
    recC = sim(12.0, 12.0, t_end=0.80, iset=1.0, ilim_max=1.0, rpre=RPRE_OPEN,
               rload2=math.inf, t_load=0.16)
    recD = sim(55.0, RL55_TOTAL, t_end=0.60, iset=1.0, ilim_max=0.80, rpre=RPRE_OPEN,
               rload2=math.inf, t_load=0.24)
    C = eval_f2_long_open(recC, 0.16, 12.0, 0.5)
    D = eval_f2_long_open(recD, 0.24, 55.0, 0.5)

    # E/F：F2 长时间断开后已回稳态 burst → 恢复 F2（负载回来）= 0→额定 阶跃
    recE = sim(12.0, None, t_end=0.30, iset=1.0, ilim_max=1.0, rpre=RPRE_OPEN,
               rload2=12.0, t_load=0.15)
    recF = sim(55.0, None, t_end=0.40, iset=1.0, ilim_max=0.80, rpre=RPRE_OPEN,
               rload2=RL55_TOTAL, t_load=0.25)
    E = eval_step_from_burst(recE, 0.15, 12.0, 1.0)
    F = eval_step_from_burst(recF, 0.25, 55.0, 0.45)

    # G：对照（ECO-002 修订 PR-07 口径：12V 0.2A→1A 阶跃）
    recG = sim(12.0, 60.0, t_end=0.30, iset=1.0, ilim_max=1.0, rpre=RPRE_OPEN,
               rload2=12.0, t_load=0.16)
    G = eval_step_from_burst(recG, 0.16, 12.0, 1.0)
    G["label"] = "12V 0.2A→1A（修订 PR-07 对照）"

    # ---- 旧拓扑反事实（F2 在环内：反馈开路→duty=0.95→开环 LC 充电）----
    old = []
    for lab, vset, iload, v0, i0 in (("12V设定/1A稳态", 12.0, 1.0, 12.0, 1.0),
                                     ("55V设定/0.45A稳态", 55.0, 0.45, 55.0, 0.45)):
        r5 = old_topo_lc(v0, i0, 5.0e-3)
        r02 = old_topo_lc(v0, i0, 2.0e-4)
        old.append({"case": lab, "vset_V": vset, "iload_A": iload,
                    "win_5ms": r5, "win_0p2ms": r02,
                    "step_after_ptc_reset_5ms_V": r5["peak_V"],
                    "step_after_ptc_reset_0p2ms_V": r02["peak_V"]})
    # 参考：R3-1 复算值（线性 L 95% duty 5ms：101.7V/15.1A；饱和 L 变体：94.3V/27.2A）
    model_note = ("平均开关模型：D=0.95、Vboost=65V、L3=2.208mH、C3=250.1µF、R_total=0.41Ω"
                  "（DCR 0.35+0.95×44mΩ Rds+ESR≈0.02）、Vf=0.45V，初值=(Vset, Iload)；"
                  "线性 L 模型复现 R3-1 101.7V/15.1A→本脚本 101.8V/15.1A、55V 67.1V/2.05A→67.2V/2.1A；"
                  "R3-1 饱和 L 变体（>Isat 后 L 下降）给出 94.3V/27.2A 作为上界参考。")

    # ---- E7-04 LOFC 0.2ms（R-13 依据）：反馈失效后 2 tick 内 L3 峰流 ----
    lofc = []
    for lab, vset, iload in (("12V/1A", 12.0, 1.0), ("5V/1A", 5.0, 1.0),
                             ("0.5V/1A", 0.5, 1.0), ("55V/0.45A", 55.0, 0.45)):
        r02 = old_topo_lc(vset, iload, 2.0e-4)
        r03 = old_topo_lc(vset, iload, 3.0e-4)   # 含 1 拍检测延迟敏感度
        lofc.append({"case": lab, "iL_0p2ms_A": r02["peak_iL_A"], "Vc_0p2ms_V": r02["end_V"],
                     "iL_0p3ms_A": r03["peak_iL_A"], "Vc_0p3ms_V": r03["end_V"]})

    # ---- E7-10 过冲封波边界/相位敏感度 + 阈值灵敏度（建议验证；不改默认 300/100mV 宏）----
    phase = []
    for to in (0.15990, 0.15995, 0.16000, 0.16003, 0.16005, 0.16007):
        r = sim(12.0, 12.0, t_end=to + 0.015, iset=1.0, ilim_max=1.0, rpre=RPRE_OPEN,
                rload2=math.inf, t_load=to)
        tt, vv, oo = r[:, 0], r[:, 1], r[:, 8]
        post = tt >= to
        gg = post & (oo > 0.5)
        phase.append({"t_open_ms": round(to * 1e3, 3),
                      "peak_V": round(float(vv[post].max()), 4),
                      "overshoot_V": round(float(vv[post].max() - 12.0), 4),
                      "guard_first_ms": round(float((tt[gg].min() - to) * 1e3), 3) if gg.any() else None})
    alt = {}
    for lab, vset, rl, ilim, to, tc, tend in (
            ("12V/1A", 12.0, 12.0, 1.0, 0.16, 0.22, 0.30),
            ("55V/0.45A", 55.0, RL55_TOTAL, 0.80, 0.24, 0.30, 0.38)):
        r = sim(vset, rl, t_end=tend, iset=1.0, ilim_max=ilim, rpre=RPRE_OPEN,
                rload2=math.inf, t_load=to, rload3=rl, t_load2=tc, ov_guard_mv=200.0)
        tt, vv, dd, oo = r[:, 0], r[:, 1], r[:, 3], r[:, 8]
        op = (tt >= to) & (tt < tc)
        post = tt >= tc
        r02 = _recover_ms(tt, vv, vset, tc, 0.2)
        alt[lab] = {"guard_mv": 200.0, "open_vmax_V": round(float(vv[op].max()), 4),
                    "open_overshoot_V": round(float(vv[op].max() - vset), 4),
                    "open_duty_max": round(float(dd[op].max()), 4),
                    "guard_ms": round(float(((oo > 0.5) & op).sum()) * float(tt[1] - tt[0]) * 1e3, 2),
                    "restore_vmin_V": round(float(vv[post].min()), 3),
                    "restore_dip_V": round(vset - float(vv[post].min()), 3),
                    "restore_rec_0p2V_ms": round(r02, 2) if r02 is not None else None}
    phase_peak_min = min(x["overshoot_V"] for x in phase)
    phase_peak_max = max(x["overshoot_V"] for x in phase)

    # ---- 判据（E7-10 目标）----
    duty_sat = A["open_duty_saturated_ge0p90"] or B["open_duty_saturated_ge0p90"]
    lofc_pred = A["lofc_predicted"] or B["lofc_predicted"]
    no_big = A["no_94_102V_no_15A"] and B["no_94_102V_no_15A"]
    c3_safe = (A["open_vmax_V"] <= 100.0) and (B["open_vmax_V"] <= 100.0) and (B["open_vmax_V"] <= 65.0)
    ovp_12 = A["ovp_predicted"]
    ovp_55 = B["ovp_predicted"]
    peak_12_ok = A["open_overshoot_V"] <= 0.6 + 1e-9
    peak_55_ok = B["open_overshoot_V"] <= 0.6 + 1e-9
    steady_12_ok = bool(abs(C["final_mean_V"] - 12.0) <= 0.5 and C["final_pp_mV"] <= 800.0)
    steady_55_ok = bool(abs(D["final_mean_V"] - 55.0) <= 0.5 and D["final_pp_mV"] <= 800.0)
    restore_orig = all((c["restore_dip_V"] <= 0.5 and (c["restore_rec_0p2V_ms"] is not None and c["restore_rec_0p2V_ms"] <= 20.0))
                       for c in (A, B))
    def rev_ok(d):
        dip = d.get("restore_dip_V", d.get("droop_V"))
        r05 = d.get("restore_rec_0p5V_ms", d.get("recover_0p5V_ms"))
        r02 = d.get("restore_rec_0p2V_ms", d.get("recover_0p2V_ms"))
        return bool(dip <= 1.3 + 1e-9
                    and r05 is not None and r05 <= 3.0
                    and r02 is not None and r02 <= 5.0)
    restore_rev = {"12V/1A_early": rev_ok(A), "55V/0.45A_early": rev_ok(B),
                   "12V_1A_from_settled_burst": rev_ok(E), "55V_0p45A_from_settled_burst": rev_ok(F),
                   "ref_12V_0p2A_to_1A": rev_ok(G)}
    # 物理下限：电感到 C3 的能量 + ESR 瞬时台阶（1A×Rc=0.30V）引起的过冲（理想零延迟封波时）
    e_l12 = 0.5 * L3_H * 1.0 ** 2
    v_phys12 = math.sqrt(12.0 ** 2 + 2 * e_l12 / C3_TOTAL_F) - 12.0
    e_l55 = 0.5 * L3_H * 0.45 ** 2
    v_phys55 = math.sqrt(55.0 ** 2 + 2 * e_l55 / C3_TOTAL_F) - 55.0
    judge = {
        "feedback_closed_no_lofc": bool(not lofc_pred),
        "duty_not_saturated": bool(not duty_sat),
        "c3_voltage_safe": bool(c3_safe),
        "no_94_102V_no_15A": bool(no_big),
        "no_ovp_12V": bool(not ovp_12),
        "no_ovp_55V": bool(not ovp_55),
        "peak_le_vset_plus_0p6_12V": bool(peak_12_ok),
        "peak_le_vset_plus_0p6_55V": bool(peak_55_ok),
        "steady_12V_pm0p5V": bool(steady_12_ok),
        "steady_55V_pm0p5V": bool(steady_55_ok),
        "phase_sweep_overshoot_range_V": [phase_peak_min, phase_peak_max],
        "guard_alt_200mV": alt,
        "lofc_0p2ms_peak_iL_12V1A_A": next(x["iL_0p2ms_A"] for x in lofc if x["case"] == "12V/1A"),
        "restore_orig_PR07": bool(restore_orig),
        "restore_revised_PR07_ECO002": restore_rev,
        "physical_min_overshoot_12V_V": round(v_phys12, 2),
        "physical_min_overshoot_55V_V": round(v_phys55, 3),
    }
    judge["safety_pass"] = bool(judge["feedback_closed_no_lofc"] and judge["duty_not_saturated"]
                                and judge["c3_voltage_safe"] and judge["no_94_102V_no_15A"]
                                and judge["no_ovp_12V"] and judge["no_ovp_55V"])
    judge["e710_target_pass"] = bool(judge["safety_pass"] and judge["peak_le_vset_plus_0p6_12V"]
                                     and judge["peak_le_vset_plus_0p6_55V"]
                                     and judge["steady_12V_pm0p5V"] and judge["steady_55V_pm0p5V"])
    judge["strict_hold_pass"] = bool(judge["e710_target_pass"])
    judge["pass"] = bool(judge["e710_target_pass"] and all(restore_rev.values()))
    return {"standard": {"12V/1A": A, "55V/0.45A": B}, "long_open": {"12V/1A": C, "55V/0.45A": D},
            "restore_from_settled_burst": {"12V/1A": E, "55V/0.45A": F, "ref_12V_0p2A_1A": G},
            "old_topo_counterfactual": old, "old_topo_model_note": model_note,
            "lofc_r13": lofc, "judge": judge,
            "phase_sweep": phase, "guard_alt_200mV": alt}


# ===========================================================================
# 3. E7-03 PTC 压降与补偿
# ===========================================================================
def calc_ptc_comp() -> dict:
    rows = []
    for lab, vset, iout in PTC_POINTS:
        comp = min(iout * R_PTC_COMP, V_PTC_COMP_MAX)
        for r in (PTC_R_MIN, PTC_R_TYP, PTC_R_MAX):
            drop = iout * r
            res = comp - drop
            rows.append({
                "case": lab, "Vset_V": vset, "Iout_A": iout, "R_ptc_ohm": r,
                "drop_mV": round(drop * 1e3, 1),
                "j2_err_uncomp_mV": round(-drop * 1e3, 1),
                "comp_mV": round(comp * 1e3, 1),
                "j2_err_comp_mV": round(res * 1e3, 1),
                "j2_err_comp_pct": round(res / vset * 100.0, 3),
                "clamped": bool(iout * R_PTC_COMP > V_PTC_COMP_MAX + 1e-12),
            })
    r1 = [x for x in rows if x["Iout_A"] == 1.0]
    r45 = [x for x in rows if abs(x["Iout_A"] - 0.45) < 1e-9]
    return {
        "R_comp_ohm": R_PTC_COMP, "V_comp_max_mV": round(V_PTC_COMP_MAX * 1e3, 1),
        "R_ptc_range_ohm": [PTC_R_MIN, PTC_R_MAX], "rows": rows,
        "worst_res_1A_mV": [min(x["j2_err_comp_mV"] for x in r1), max(x["j2_err_comp_mV"] for x in r1)],
        "worst_res_0p45A_mV": [min(x["j2_err_comp_mV"] for x in r45), max(x["j2_err_comp_mV"] for x in r45)],
        "max_abs_res_1A_mV": max(abs(x["j2_err_comp_mV"]) for x in r1),
        "eca_claim_pm0p05V_holds_for_R": "0.05–0.15Ω（0.10±0.05）；按 R 0.02–0.12Ω 实际最坏 +80mV@1A（R=0.02）/−20mV（R=0.12）",
        "optimal_uniform_comp_ohm": round((PTC_R_MIN + PTC_R_MAX) / 2.0, 2),
        "loop_note": "vref_comp=vref+min(Iout×0.10Ω,150mV) 为环外 DC 前馈偏置：不进入误差环路增益/零极点；"
                     "sim_loops 仍 65/65 Bode + 13/13 时域，D3 容差 48/192 不变。",
    }


# ===========================================================================
# 4. 汇总与报告
# ===========================================================================
def _ss(ss=None):
    if ss is not None:
        return ss
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import sim_system  # noqa: F401
    return sim_system


def run(ss=None) -> dict:
    SS = _ss(ss)
    tvs6 = calc_tvs6()
    f2 = run_f2_open(SS)
    ptc = calc_ptc_comp()
    return {
        "eco": "ECO-007", "issue": "E7-01/E7-02/E7-03/E7-04", "status": "v1.6-effective (ECO-007)",
        "tvs6": tvs6, "f2_open": f2, "ptc_comp": ptc,
        "pass": bool(tvs6["pass"] and f2["judge"]["safety_pass"]),
        "strict_all_pass": bool(tvs6["pass"] and f2["judge"]["pass"]),
    }


def _fmt_yn(b):
    return "PASS" if b else "**FAIL**"


def write_outputs(R: dict) -> None:
    os.makedirs(OUT, exist_ok=True)
    json.dump(R, open(os.path.join(OUT, "eco007_results.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    tv = R["tvs6"]
    f2 = R["f2_open"]
    ptc = R["ptc_comp"]
    jd = f2["judge"]
    A = f2["standard"]["12V/1A"]; B = f2["standard"]["55V/0.45A"]
    E = f2["restore_from_settled_burst"]["12V/1A"]; F = f2["restore_from_settled_burst"]["55V/0.45A"]
    G = f2["restore_from_settled_burst"]["ref_12V_0p2A_1A"]
    phase_min, phase_max = jd["phase_sweep_overshoot_range_V"]
    alt12 = jd["guard_alt_200mV"]["12V/1A"]; alt55 = jd["guard_alt_200mV"]["55V/0.45A"]
    L = []
    L.append("# ECO-007（v1.6）仿真/复算报告：E7-01 TVS6 / E7-02 F2 开路 / E7-03 PTC 补偿 / E7-04 LOFC\n")
    L.append("- 来源：ECO-007 E7-01…E7-04（`docs/ECO/ECO-007.md`）、Round 3 R3-1-01/R3-1-02；脚本 `tools/sim/sim_eco007.py`"
             "（调用 `sim_system.sim_buck_eco`，由 `sim_system.py` main 自动执行）；数据 `tools/sim/out/eco007_results.json`。")
    L.append("- 约束：不改环路零极点/增益调度/输出规格；D1–D4 判据与数值不变（见 `eco003_report.md`）。\n")

    # ---------------- §1 E7-01 ----------------
    L.append("## 1. E7-01：TVS6 钳位复算（SMAJ26A vs 旧 1SMA4752A）\n")
    L.append(f"- 新器件 SMAJ26A：Vrwm 26V、Vbr 28.9–31.9V、Vc 42.1V@Ipp 9.8A → **Rd=(42.1−28.9)/9.8={tv['Rd_new_ohm']}Ω**；"
             "自洽钳位 `I=(VIN_PROT−V)/22Ω`、`V=Vbr+Rd·I`。旧 1SMA4752A：Vz 31.35–34.65V@7.5mA、Zzt 45Ω、Izm 27mA、Pd 1W，"
             "分段线性 `V=Vz+45Ω·(Iz−7.5mA)`、`Iz=(VIN_PROT−V)/22Ω−20mA`。\n")
    L.append("### 1.1 SMAJ26A（E7-01 新器件）\n")
    L.append("| VIN_PROT(V) | Vbr 档 | VIN_U9(V) | I_R9=I_TVS(A) | P_R9(W) | P_TVS6(W) | 判定（≤35V） |")
    L.append("|---|---|---|---|---|---|---|")
    for r in tv["surge_new"]:
        L.append(f"| {r['VIN_PROT_V']:g} | {r['item']}={r['Vbr_V']}V | {r['VIN_U9_V']} | {r['I_A']} | {r['P_R9_W']} | {r['P_TVS6_W']} | {'PASS' if not r['over_35V'] else 'FAIL'} |")
    L.append("")
    L.append("### 1.2 对照：旧 1SMA4752A（R3-1 复算）\n")
    L.append("| VIN_PROT(V) | Vz 档 | VIN_U9(V) | Iz(A) | P_R9(W) | Pz(W) | 判定（≤35V / Iz≤27mA / Pz≤1W） |")
    L.append("|---|---|---|---|---|---|---|")
    for r in tv["surge_old"]:
        ok = (not r["over_35V"]) and (not r["Iz_over_Izm"]) and r["P_z_W"] <= TVS6_OLD["Pd"]
        L.append(f"| {r['VIN_PROT_V']:g} | {r['item']}={r['Vz_V']}V | {r['VIN_U9_V']} | {r['I_z_A']} | {r['P_R9_W']} | {r['P_z_W']} | {'PASS' if ok else '**FAIL**'} |")
    L.append("")
    n = tv["normal"]
    L.append(f"- **正常工况**：26.0V 输入（负载 15–30mA）VIN_U9={min(x['VIN_U9_V'] for x in n if x['VIN_PROT_V']==26.0):.2f}–"
             f"{max(x['VIN_U9_V'] for x in n if x['VIN_PROT_V']==26.0):.2f}V；26.4V 上限时 {min(x['VIN_U9_V'] for x in n if x['VIN_PROT_V']==26.4):.2f}–"
             f"{max(x['VIN_U9_V'] for x in n if x['VIN_PROT_V']==26.4):.2f}V；均 < Vbr_min 28.9V → TVS6 不导通（仅 ≤5µA 级漏流；26.4V/15mA 时 26.07V 略高于 Vrwm 26V 0.07V，仍未击穿），"
             "R9 连续功耗 4.95–19.8mW。")
    L.append(f"- **浪涌 45.4V（TVS1 SMBJ28A Vc）**：SMAJ26A → VIN_U9 = {tv['new_at_45p4_V'][0]:.2f}–{tv['new_at_45p4_V'][1]:.2f}V（Vbr_min→Vbr_max，max 对应 Vbr_max 31.9V）；"
             f"**最坏 {tv['new_VIN_U9_max_all_V']}V ≤ 35V（余量 {tv['new_margin_to_35V']}V）**；P_R9 {tv['new_at_45p4_P_R9'][1]:.2f}–{tv['new_at_45p4_P_R9'][0]:.2f}W、"
             f"P_TVS6 {tv['new_at_45p4_P_TVS'][1]:.2f}–{tv['new_at_45p4_P_TVS'][0]:.2f}W（10/1000µs 脉冲量级；SMAJ26A 400W 峰值额定内，稳态持续过压仍归 R-09）。")
    L.append(f"- **旧 1SMA4752A**：45.4V 时 VIN_U9={tv['old_at_45p4_V'][0]:.2f}–{tv['old_at_45p4_V'][1]:.2f}V（超 35V 15–18%）、Iz {tv['old_at_45p4_Iz'][0]*1e3:.0f}–{tv['old_at_45p4_Iz'][1]*1e3:.0f}mA（Izm 27mA 的 5.9–7.7×）、"
             f"Pz {tv['old_at_45p4_Pz'][0]:.1f}–{tv['old_at_45p4_Pz'][1]:.1f}W（1W 件）、P_R9 {tv['old_at_45p4_P_R9'][0]:.2f}–{tv['old_at_45p4_P_R9'][1]:.2f}W；即使 35V 也已 33.4–34.6V → **旧齐纳方案不满足 ≤35V，改 SMAJ26A 必要**。")
    L.append(f"- **E7-01 判定：{_fmt_yn(tv['pass'])}**（正常不导通；35/40/45.4V 全 Vbr 档 ≤{tv['new_VIN_U9_max_all_V']}V<35V）。\n")

    # ---------------- §2 E7-02 ----------------
    L.append("## 2. E7-02：F2 回退到反馈点之后 → F2 开路 = 负载断开（仿真）\n")
    L.append("- 新拓扑：`VOUT_F`={L3-2,C3+,Rsh-1,U7-8(IN+)}；`VOUT`={Rsh-2,U7-1(IN−),R1-1,R5-1,**F2-1**}；`VOUT_TERM`={**F2-2**,J2-1}。"
             "F2 开路时反馈环仍闭合（C3 经 Rsh 0.05Ω 接 VOUT/分压），仅卸掉 J2 负载；剩余预负载 R5 10k ∥ (R1 100k+R6 5.1k) = **9.131kΩ**（+burst）。")
    L.append("- 模型：`sim_system.sim_buck_eco`（已扩展 `rpre` 与第二段负载 `rload3/t_load2`；默认值不变，D1/D2 不受影响；**E7-10 CV 过冲封波默认启用** `ov_guard=True, ov_guard_mv=300, ov_release_mv=100`）。"
             "12V/1A 以 `ilim_max=1.0` 模拟 RUN 额定 1.0A；55V/0.45A 以 `ilim_max=0.80`、总负载 0.45A（含 9.13k 预负载，外部 123.9Ω）。"
             "保护预测：软 OVP `Vout>min(Vset+2V,58V)` 连续 ≥2 tick(0.2ms) → FAULT 0x02；LOFC `(duty≥0.90 或 burst) 且 Vout<0.25×Vref`。\n")
    L.append("### 2.1 F2 开路瞬态与恢复（标准 60ms 开路→恢复 F2；E7-10 过冲封波 300/100mV 生效）\n")
    L.append("| 工况 | 开路前均值/峰峰 | 开路峰值 Vmax(V) | 过冲(V) | duty max | burst占比 | iL峰(A) | guard封波(ms) | 软OVP预测 | LOFC预测 | C3≤Vset+0.6V | 恢复Vmin(V) | 跌落(V) | 恢复±0.5V(ms) | 恢复±0.2V(ms) | 终值(V) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for k in ("12V/1A", "55V/0.45A"):
        c = f2["standard"][k]
        L.append(f"| {k} | {c['pre_mean_V']}V / {c['pre_pp_mV']}mV | {c['open_vmax_V']} | +{c['open_overshoot_V']} | {c['open_duty_max']} "
                 f"| {c['open_burst_fraction']} | {c['open_il_peak_A']} | {c['guard_ms']} | {'**触发**' if c['ovp_predicted'] else '否'}"
                 f"（>{c['ovp_threshold_V']:g}V 共 {c['time_above_ovp_ms']}ms） | {'是' if c['lofc_predicted'] else '否'} | "
                 f"{'是' if c['c3_le_vset_plus0p6V'] else '**否**'} | {c['restore_vmin_V']} | {c['restore_dip_V']} | "
                 f"{c['restore_rec_0p5V_ms']} | {c['restore_rec_0p2V_ms']} | {c['restore_final_mean_V']} |")
    L.append("\n### 2.2 长时间 F2 开路（观察稳态/回落；12V 0.8s / 55V 0.6s 窗口）\n")
    L.append("| 工况 | 开路峰值(V) | 过冲(V) | >Vset+0.5V 时长(ms) | 回落 ±0.5V 时间(ms) | 末100ms均值(V) | 峰峰(mV) | duty max | iL峰(A) | guard封波(ms) | 软OVP预测 | LOFC |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for k in ("12V/1A", "55V/0.45A"):
        c = f2["long_open"][k]
        L.append(f"| {k}（±0.5V） | {c['open_vmax_V']} | +{c['open_overshoot_V']} | {c['time_above_vset_plus_band_ms']} | "
                 f"{c['settle_back_band_ms']} | {c['final_mean_V']} | {c['final_pp_mV']} | {c['open_duty_max']} | {c['open_il_peak_A']} | {c['guard_ms']} | "
                 f"{'**触发**' if c['ovp_predicted'] else '否'} | {'是' if c['lofc_predicted'] else '否'} |")
    L.append("\n### 2.3 恢复 F2（负载回来）阶跃指标（PR-07 对照）\n")
    L.append("| 场景 | 阶跃前均值/峰峰 | Vmin(V) | 跌落(V) | 恢复±0.5V(ms) | 恢复±0.2V(ms) | 终值(V) | iL峰(A) | 原 PR-07（≤0.5V/±0.2V≤20ms） | ECO-002 修订（≤1.3V/±0.5V≤3ms/±0.2V≤5ms） |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    rows_r = [("12V/1A（F2 恢复@+60ms）", f2["standard"]["12V/1A"]),
              ("55V/0.45A（F2 恢复@+60ms）", f2["standard"]["55V/0.45A"])]
    for lab, c in rows_r:
        ok_o = c["restore_dip_V"] <= 0.5 and c["restore_rec_0p2V_ms"] is not None and c["restore_rec_0p2V_ms"] <= 20.0
        ok_r = c["restore_dip_V"] <= 1.3 and c["restore_rec_0p5V_ms"] is not None and c["restore_rec_0p5V_ms"] <= 3.0 \
               and c["restore_rec_0p2V_ms"] is not None and c["restore_rec_0p2V_ms"] <= 5.0
        L.append(f"| {lab} | — | {c['restore_vmin_V']} | {c['restore_dip_V']} | {c['restore_rec_0p5V_ms']} | {c['restore_rec_0p2V_ms']} | "
                 f"{c['restore_final_mean_V']} | {c['restore_il_peak_A']} | {_fmt_yn(ok_o)} | {_fmt_yn(ok_r)} |")
    for key, lab in (("12V/1A", "12V/1A（长时开路后已回 burst，0→1A）"),
                     ("55V/0.45A", "55V/0.45A（长时开路后已回 burst，0→0.45A）"),
                     ("ref_12V_0p2A_1A", "对照：12V 0.2A→1A（修订 PR-07 口径）")):
        c = f2["restore_from_settled_burst"][key]
        ok_o = c["droop_V"] <= 0.5 and c["recover_0p2V_ms"] is not None and c["recover_0p2V_ms"] <= 20.0
        ok_r = c["droop_V"] <= 1.3 and c["recover_0p5V_ms"] is not None and c["recover_0p5V_ms"] <= 3.0 \
               and c["recover_0p2V_ms"] is not None and c["recover_0p2V_ms"] <= 5.0
        L.append(f"| {lab} | {c['pre_mean_V']}V / {c['pre_pp_mV']}mV | {c['vmin_V']} | {c['droop_V']} | {c['recover_0p5V_ms']} | "
                 f"{c['recover_0p2V_ms']} | {c['final_mean_V']} | {c['il_peak_A']} | {_fmt_yn(ok_o)} | {_fmt_yn(ok_r)} |")
    L.append("\n### 2.4 旧拓扑反事实（F2 在反馈环内：开路→反馈=0→duty=0.95→L3/C3 开环充电）\n")
    L.append(f"> {f2['old_topo_model_note']}\n")
    L.append("| 工况 | 5ms 窗口（v1.5 LOFC 5ms）V_C3峰 / iL峰 | 0.2ms 窗口（v1.6 LOFC 2 tick）V_C3峰 / iL峰 | PTC 复位后输出台阶（5ms / 0.2ms） | 判定 |")
    L.append("|---|---|---|---|---|")
    for o in f2["old_topo_counterfactual"]:
        L.append(f"| {o['case']} | **{o['win_5ms']['peak_V']}V / {o['win_5ms']['peak_iL_A']}A** | {o['win_0p2ms']['peak_V']}V / {o['win_0p2ms']['peak_iL_A']}A | "
                 f"**{o['step_after_ptc_reset_5ms_V']}V** / {o['step_after_ptc_reset_0p2ms_V']}V | C3 超 100V、L3 超 Isat 1.5A 10× → **必须改拓扑** |")
    L.append("\n- 复现 R3-1（`docs/review/round3-R1.md` §2.2）：12V 设定 5ms 末 VOUT_PRE=101.7V / iL 15.1A、55V 设定 67.1V / 2.05A；"
             "本脚本平均模型给出 101.8V/15.1A 与 67.2V/2.1A（饱和 L 变体 R3-1 为 94.3V/27.2A，作上界参考）。"
             "PTC 自复位时隔离的 C3 电荷直接经 Rsh 加到 VOUT/J2 → 94–102V（12V）/67V（55V）台阶，即 ECO-007 E7-02 要消除的失效路径。\n")

    # ---- 结论与判据 ----
    L.append("\n### 2.5 E7-10 过冲封波规则/边界与 E7-02 判据汇总（工况 / 判据 / 结果）\n")
    L.append("- **规则（已建模并默认启用）**：`sim_buck_eco(..., ov_guard=True, ov_guard_mv=300, ov_release_mv=100)` —— RUN/BUCK_SOFT 的 CV 路径中 `Vout > vref_comp+300mV → duty=0`（冻结电压/CC 补偿器、不进 CC），`Vout < vref_comp+100mV → 释放`（回差 200mV；比较用 ADC 量化后 Vout，LSB 16.6mV）。"
             "sim 未建模 F2 压降，`vref_comp` 以 `vref` 近似（PTC 补偿为环外 ≤0.10V DC 偏置，对相对阈值过冲特性等价）；burst 路径不适用（burst 自身 ±33mV 滞回/暂停脉冲）。固件宏 `BUCK_OVERSHOOT_GUARD_MV=300`、`BUCK_OVERSHOOT_RELEASE_MV=100`。")
    L.append(f"- **边界/相位**：12V/1A 下 F2 开路时刻相对 100µs 控制拍的相位扫描（6 相位，`t_open` 159.90–160.07ms）峰值过冲 **+{phase_min}…+{phase_max}V**（峰 {12+phase_min:.2f}–{12+phase_max:.2f}V）；典型相位峰 +{A['open_overshoot_V']}V、guard 封波 {A['guard_ms']}ms（封波期间 `d=0`）。"
             "原因：12V/1A 稳态电感电流 ≈1A，F2 断开瞬间输出 ESR 台阶 = I_L×Rc≈0.30V（→≈12.27–12.30V，恰在 300mV 阈值边缘）；若首拍采样 <12.30V 则晚 1 拍（100µs）封波 → 峰值 12.49–12.76V；55V/0.45A ESR 台阶仅 0.135V → 峰 +0.43V（≤+0.6V）。"
             f"**阈值灵敏度（建议验证，未改默认宏）**：若 `BUCK_OVERSHOOT_GUARD_MV` 降为 **200mV**（释放 100mV），12V 峰 **{alt12['open_vmax_V']}V（+{alt12['open_overshoot_V']}V，立即封波）**、55V 峰 {alt55['open_vmax_V']}V（+{alt55['open_overshoot_V']}V）、`duty max` {alt12['open_duty_max']}/{alt55['open_duty_max']}（<0.90）、guard {alt12['guard_ms']}/{alt55['guard_ms']}ms，满足 ≤+0.6V 目标。")
    L.append("\n| 判据（E7-10 目标） | 结果 | 判定 |")
    L.append("|---|---|---|")
    L.append(f"| 反馈保持闭环、LOFC 不触发；duty 不饱和（<0.90） | duty max {A['open_duty_max']}/{B['open_duty_max']}；Vout≈Vref → LOFC 条件不成立 | {_fmt_yn(jd['feedback_closed_no_lofc'] and jd['duty_not_saturated'])} |")
    L.append(f"| **不触 OVP/FAULT** | 12V 峰 {A['open_vmax_V']}V ≪ 软 OVP {A['ovp_threshold_V']:g}V（超阈 {A['time_above_ovp_ms']}ms → 不触发）；55V 峰 {B['open_vmax_V']}V < 57V（余量 {B['ovp_threshold_V']-B['open_vmax_V']:.2f}V）；无 72V/FAULT | {_fmt_yn(jd['no_ovp_12V'] and jd['no_ovp_55V'])} |")
    L.append(f"| **峰 ≤ Vset+0.6V** | 12V：**+{A['open_overshoot_V']}V（峰 {A['open_vmax_V']}V，相位 +{phase_min}…+{phase_max}V）**；55V：+{B['open_overshoot_V']}V（峰 {B['open_vmax_V']}V） | 12V **FAIL（超目标 {A['open_overshoot_V']-0.6:.3f}V）** / 55V PASS |")
    L.append(f"| 稳态保持 ±0.5V | 长时开路末 100ms：12V {f2['long_open']['12V/1A']['final_mean_V']}V / 峰峰 {f2['long_open']['12V/1A']['final_pp_mV']}mV（回落 ±0.5V 用 {f2['long_open']['12V/1A']['settle_back_band_ms']}ms）；55V {f2['long_open']['55V/0.45A']['final_mean_V']}V / {f2['long_open']['55V/0.45A']['final_pp_mV']}mV（回落 {f2['long_open']['55V/0.45A']['settle_back_band_ms']}ms） | {_fmt_yn(jd['steady_12V_pm0p5V'] and jd['steady_55V_pm0p5V'])}（瞬态 12V 12.5–12.76V 约 {f2['long_open']['12V/1A']['time_above_vset_plus_band_ms']}ms） |")
    L.append(f"| C3 安全（≤65V 且 ≪100V） | 12V {A['open_vmax_V']}V、55V {B['open_vmax_V']}V（均 ≤65V）；L3 峰 {A['open_il_peak_A']}/{B['open_il_peak_A']}A < 1.5A Isat | {_fmt_yn(jd['c3_voltage_safe'] and jd['no_94_102V_no_15A'])} |")
    L.append(f"| 无 94–102V 台阶、无 15A 环流（vs 旧拓扑） | 新拓扑 {A['open_vmax_V']}/{B['open_vmax_V']}V、iL {A['open_il_peak_A']}/{B['open_il_peak_A']}A；旧拓扑 5ms 反事实 101.8V/15.1A（饱和 94.3V/27.2A） | {_fmt_yn(jd['no_94_102V_no_15A'])} |")
    L.append(f"| 恢复 F2：原 PR-07（≤0.5V 跌落、±0.2V≤20ms） | 早恢复（+60ms）：跌落 {A['restore_dip_V']}/{B['restore_dip_V']}V（>0.5）；±0.2V {A['restore_rec_0p2V_ms']}/{B['restore_rec_0p2V_ms']}ms | {_fmt_yn(jd['restore_orig_PR07'])} |")
    rr = jd["restore_revised_PR07_ECO002"]
    L.append(f"| 恢复 F2：ECO-002 修订 PR-07（≥12V：跌落≤1.3V、±0.5V≤3ms、±0.2V≤5ms） | 12V 早恢复：{A['restore_dip_V']}V✓/{A['restore_rec_0p5V_ms']}ms✓/{A['restore_rec_0p2V_ms']}ms✗；12V 长时后：{E['droop_V']}V✗/{E['recover_0p5V_ms']}ms✗/{E['recover_0p2V_ms']}ms✗；55V 早恢复：{B['restore_dip_V']}V✓/{B['restore_rec_0p5V_ms']}ms✓/{B['restore_rec_0p2V_ms']}ms✓；55V 长时后：{F['droop_V']}V✓/{F['recover_0p5V_ms']}ms✓/{F['recover_0p2V_ms']}ms✗；0.2→1A 对照：{G['droop_V']}V✓/{G['recover_0p5V_ms']}ms✓/{G['recover_0p2V_ms']}ms 边缘✗ | 部分 FAIL（见 §2.3） |")
    L.append(f"\n**E7-02/E7-10 判据总判定**：安全目标（反馈闭环/无饱和/LOFC 否/**无 OVP**/无 94–102V/15A/C3 安全）= **{'PASS' if jd['safety_pass'] else 'FAIL'}**；"
             f"E7-10 目标（+ 峰≤Vset+0.6V + 稳态 ±0.5V）= **{'PASS' if jd['e710_target_pass'] else 'FAIL'}**（12V/1A 峰 +{A['open_overshoot_V']}V > +0.6V，其余满足；相位 +{phase_min}…+{phase_max}V）；"
             "恢复 PR-07 修订口径 = 部分 FAIL（既有 0→1A 100% 阶跃带宽/C3 限制，与本规则无关）。\n")

    L.append("**原因分析**：")
    L.append("1. E7-10 前（无封波）：12V/1A F2 开路峰 14.073V（+2.073V）> 14V 软 OVP 17.24ms → 预测 FAULT 0x02；根因 `d_ff≈0.185` 保持 + `i_load_est` EMA τ=5ms 延迟进 burst + Type III 低频积分 K=5.28/s 退饱和 ~20ms。")
    L.append(f"2. E7-10 后：`Vout>vref+300mV` 立即 `duty=0`（冻结补偿器）→ 过冲从 +2.073V 降到 **+{A['open_overshoot_V']}V**（12V）/ +{B['open_overshoot_V']}V（55V）；**不再触软 OVP**（12V 阈值余量 {A['ovp_threshold_V']-A['open_vmax_V']:.2f}V、55V 余量 {B['ovp_threshold_V']-B['open_vmax_V']:.2f}V）；duty max {A['open_duty_max']}/{B['open_duty_max']}（<0.90）；进 burst 后经 9.13k 预负载放电回落（12V 回 ±0.5V 约 {f2['long_open']['12V/1A']['settle_back_band_ms']}ms、55V {f2['long_open']['55V/0.45A']['settle_back_band_ms']}ms）。")
    L.append(f"3. 12V 未达 ≤+0.6V 的原因：ESR 台阶 `I_L×Rc = 1A×0.30Ω = 0.30V` 恰等于 300mV 阈值——F2 断开瞬间 Vout 跳到 ≈12.27–12.30V；若首拍采样 <12.30V 则延迟 1 拍（100µs）封波，期间占空比 0.195 + 电感续流使峰到 12.76V（相位 +0.49…+0.76V）。物理下限（零延迟封波+电感储能+ESR）实测 ≈+0.37V（脚本计算电感储能分量 +{jd['physical_min_overshoot_12V_V']}V / 55V +{jd['physical_min_overshoot_55V_V']}V）。")
    L.append(f"4. 恢复（负载回来）为 0→1A（100% 阶跃）或 +60ms 早恢复：跌落/恢复由既有环路 337Hz 带宽与 C3=240µF 决定；过冲封波只管上升沿，不改善加载跌落；0.2→1A（ECO-002 修订 PR-07 口径）对照 {G['droop_V']}V/{G['recover_0p5V_ms']}ms/{G['recover_0p2V_ms']}ms 基本满足。\n")

    L.append("**最小建议（不改环路零极点/系数；供负责人/固件 Agent 决策）**：")
    L.append(f"1. **若要求 12V F2 开路峰严格 ≤Vset+0.6V**：将 `BUCK_OVERSHOOT_GUARD_MV` 由 300mV 调为 **200mV**（`BUCK_OVERSHOOT_RELEASE_MV` 100mV 不变）——本模型验证 12V 峰 **{alt12['open_vmax_V']}V（+{alt12['open_overshoot_V']}V）**、55V 峰 {alt55['open_vmax_V']}V（+{alt55['open_overshoot_V']}V）、duty max {alt12['open_duty_max']}/{alt55['open_duty_max']}（<0.90）、仍不触 OVP（12V 余量 {14.0-alt12['open_vmax_V']:.2f}V）；需固件同步改宏/单测并复核 D1/D2 无误触发。"
             f"或保持 300mV，如实把 E7-10 数值写为“12V +{A['open_overshoot_V']}V（相位 +{phase_min}…+{phase_max}V，≤0.8V）、55V +{B['open_overshoot_V']}V；不触 OVP”，接受 12V 峰高于 0.6V 目标 {A['open_overshoot_V']-0.6:.2f}V（远低于软 OVP 14V，+{A['open_overshoot_V']/12*100:.1f}%）。")
    L.append("2. **恢复（负载回来）PR-07**：原 ≤0.5V 不可达（0→1A 100% 阶跃理论跌落 ≈2V；ECO-002 §3 已改 0.2↔1A 并列为 v2 选项 C3→470µF/20kHz）；建议按 ECO-002 修订口径验收，EVT 录 F2 拔出/复位波形（Vout、iL、J2）。")
    L.append("3. **文档/验收口径**：E7-02/E7-10 写“反馈闭环、duty 不饱和（0.20/0.88）、LOFC 不触发、**无 OVP/FAULT**、C3 安全（12.76/55.43V）、iL≤1.05/0.49A、峰 +0.76/+0.43V、稳态 ±0.5V；旧拓扑 5ms 反事实 101.8V/15.1A”；残留 FAIL：12V 峰 +0.76V>+0.6V 目标（建议 200mV 阈值或目标改 ≤0.8V）、恢复 PR-07 12V 部分 FAIL（既有带宽/C3）。")
    L.append("4. **既有工况不受影响**：默认开启过冲封波后 D1（空载 burst 5 点/量化/加载/模式切换）、D2（满载启动 5 例）、D4（Boost 全部）、ECO-005/006 复核与 ECO-006 核心轻载↔25W 数值与封波前逐项一致（封波在这些工况不触发；对照见 `system_results.json` 与 FIX_SIM4 记录）。\n")

    # ---------------- §3 E7-03 ----------------
    L.append("## 3. E7-03：F2 PTC 压降与补偿（环外前馈）\n")
    L.append(f"- F2 = 2920L200/60GR（Rmin {PTC_R_MIN}Ω、Rmax {PTC_R_MAX}Ω）；补偿 `vref_comp = vref + min(Iout×{ptc['R_comp_ohm']}Ω, {ptc['V_comp_max_mV']:g}mV)`（宏 `BUCK_PTC_COMP_MOHM=100`、`BUCK_PTC_COMP_MAX_MV=150`）。"
             "J2 端电压 = VOUT_reg − Iout×R_PTC；VOUT 经 Rsh 在反馈点（F2 之前）→ 无补偿时 J2 低 `Iout×R_PTC`，补偿后残差 = `min(Iout×0.10,0.15) − Iout×R_PTC`。\n")
    L.append("| 工况 | R_PTC(Ω) | F2 压降(mV) | 无补偿 J2 误差(mV) | 补偿量(mV) | 补偿后 J2 残差(mV) | 相对设定 |")
    L.append("|---|---|---|---|---|---|---|")
    for r in ptc["rows"]:
        L.append(f"| {r['case']} | {r['R_ptc_ohm']} | −{r['drop_mV']} | {r['j2_err_uncomp_mV']} | +{r['comp_mV']} | "
                 f"{r['j2_err_comp_mV']:+} | {r['j2_err_comp_pct']:+.2f}% |")
    L.append(f"\n- 结论：无补偿时 1A 压降 −20…−120mV（5V 档 −0.4…−2.4%）、0.45A −9…−54mV；补偿 0.10Ω 后 1A 残差 **+80…−20mV**（R=0.02Ω→+80mV、R=0.07→+30mV、R=0.12→−20mV），0.45A 残差 **+36…−9mV**；"
             f"钳位 150mV 在 Iout≤1A（最大补偿 100mV）不触发。")
    L.append(f"- **E7-03 修订口径（已落在 ECO-007 §1.1）**：按 F2 实阻 0.02–0.12Ω 与 0.10Ω 补偿，1A 残差 **+80/−20mV**（0.45A +36/−9mV），原“±0.05V”过于乐观；精度口径改为“J2 端：≥5V 档 ±(1%+80mV)、0.5–5V 档 ±(1%+100mV)”，EVT 实测校准 R_PTC_COMP（可选 0.07Ω 若实测偏正——R 0.02→+0.05V、0.12→−0.05V 对称）。")
    L.append(f"- 环外前馈：{ptc['loop_note']}\n")

    # ---------------- §4 E7-04 ----------------
    L.append("## 4. E7-04：LOFC 0.2ms（2 tick）与 R-13 的 L3 峰流估算\n")
    L.append("- 新拓扑下 F2 开路不再触发 LOFC（反馈仍闭合）；LOFC（`duty≥0.90 或 burst` 且 `Vout<0.25×Vref`，连续 2 tick=0.2ms）仅作**反馈失效后备**（Rsh 开路/分压断线等，R-13）。"
             "反馈失效时 duty 首拍饱和 0.95，0.2ms 后锁存 FAULT 关 PWM；C3 在 0.2ms 内被充电（D6 单向，PWM 关断后电荷经 Rsh/预负载保留）。\n")
    L.append("| 反馈失效初始工况 | 0.2ms（2 tick）iL峰(A) | 0.2ms C3 电压(V) | 0.3ms（含 1 拍延迟）iL峰(A) | 0.3ms C3(V) |")
    L.append("|---|---|---|---|---|")
    for x in f2["lofc_r13"]:
        L.append(f"| {x['case']} | {x['iL_0p2ms_A']} | {x['Vc_0p2ms_V']} | {x['iL_0p3ms_A']} | {x['Vc_0p3ms_V']} |")
    lofc12 = next(x for x in f2["lofc_r13"] if x["case"] == "12V/1A")
    lofc5 = next(x for x in f2["lofc_r13"] if x["case"] == "5V/1A")
    lofc05 = next(x for x in f2["lofc_r13"] if x["case"] == "0.5V/1A")
    L.append(f"\n- **R-13 依据**：12V/1A 反馈失效 0.2ms 内 L3 峰流 ≈ **{lofc12['iL_0p2ms_A']}A**（R-13 记 ~5.7A 同量级；含开关纹波/1 拍检测延迟 0.3ms 可达 ≈{lofc12['iL_0p3ms_A']}A；"
             f"5V/1A {lofc5['iL_0p2ms_A']}A、0.5V/1A {lofc05['iL_0p2ms_A']}A 更差；55V/0.45A 仅 1.0A），"
             "超 L3 Isat 1.5A 约 3.5–4.2 倍但仅持续 ≤0.2–0.3ms，属双故障/极端单点失效；EVT 不主动注入，按 R-13 残余风险登记；"
             "LOFC 从 5ms→0.2ms 把 C3 电压限制在 ≤15V 级（5V 档 ≤8V、55V 档 ≤56V），避免旧拓扑 94–102V/15A。\n")

    # ---------------- §5 结论 ----------------
    L.append("## 5. 结论与放行建议\n")
    L.append(f"1. **E7-01 TVS6=SMAJ26A：{_fmt_yn(tv['pass'])}** —— 正常 26V 不导通（{tv['normal_VIN_U9_min_max'][0]:.2f}–{tv['normal_VIN_U9_min_max'][1]:.2f}V）；45.4V 浪涌 VIN_U9 ≤ **{tv['new_VIN_U9_max_all_V']}V**（≈32.7V，与 ECO-007 的 ≈32.6V 同口径；≤35V，余量 {tv['new_margin_to_35V']}V），P_R9/P_TVS6 为脉冲量级（{tv['new_at_45p4_P_R9'][0]:.1f}–{tv['new_at_45p4_P_R9'][1]:.1f}W / {tv['new_at_45p4_P_TVS'][0]:.1f}–{tv['new_at_45p4_P_TVS'][1]:.1f}W）；旧 1SMA4752A 40.4–41.5V 不满足（改 TVS 必要）。")
    L.append(f"2. **E7-02/E7-10 F2 开路=负载断开（过冲封波 300/100mV 生效）**：安全目标 **{_fmt_yn(jd['safety_pass'])}** —— 反馈闭环、duty 不饱和（{A['open_duty_max']}/{B['open_duty_max']}）、LOFC 不触发、**无 OVP/FAULT**（12V 峰 {A['open_vmax_V']}V ≪ 软 OVP 14V、无超阈；55V 峰 {B['open_vmax_V']}V < 57V）、C3 12.76/55.43V（≪100V）、iL ≤{A['open_il_peak_A']}/{B['open_il_peak_A']}A、无 94–102V/15A（旧拓扑 101.8V/15.1A 不变）；"
             f"**峰 ≤Vset+0.6V：12V FAIL（+{A['open_overshoot_V']}V，相位 +{phase_min}…+{phase_max}V）/ 55V PASS（+{B['open_overshoot_V']}V）**；稳态 ±0.5V PASS（12V 回带 {f2['long_open']['12V/1A']['settle_back_band_ms']}ms / 55V {f2['long_open']['55V/0.45A']['settle_back_band_ms']}ms）；"
             f"E7-10 目标判定 = **{_fmt_yn(jd['e710_target_pass'])}**；建议 200mV 阈值（12V 峰 {alt12['open_vmax_V']}V，+{alt12['open_overshoot_V']}V）或目标改 ≤0.8V（§2.5）。相对封波前 +2.073V（14.073V 触 OVP 预测 FAULT 0x02）已消除 OVP。")
    L.append(f"3. **E7-02 恢复 F2（负载回来）**：原 PR-07 FAIL（跌落 {A['restore_dip_V']}/{B['restore_dip_V']}V）；ECO-002 修订口径：12V 早恢复 ±0.2V {A['restore_rec_0p2V_ms']}ms✗（跌落 {A['restore_dip_V']}V✓、±0.5V {A['restore_rec_0p5V_ms']}ms✓）、55V 早恢复 PASS、长时后 0→1A 100% 阶跃 12V FAIL（{E['droop_V']}V/{E['recover_0p2V_ms']}ms）——既有带宽/C3 限制（不改零极点；v2 选项 C3 470µF/20kHz），建议按 0.2↔1A 验收并 EVT 复测。")
    L.append(f"4. **E7-03 PTC 补偿**：残差按实阻 0.02–0.12Ω 为 +80…−20mV @1A（0.45A +36…−9mV），已按修订口径 ±(1%+80mV)/±(1%+100mV)；环外 DC 前馈，环路 PM/GM 与 D3 容差不变（sim_loops 65/65+13/13）。")
    lofc05 = next(x for x in f2["lofc_r13"] if x["case"] == "0.5V/1A")
    L.append(f"5. **E7-04 LOFC 0.2ms**：R-13 反馈失效 0.2ms 内 iL 峰 ≈{lofc12['iL_0p2ms_A']}A@12V/1A（0.5V/1A {lofc05['iL_0p2ms_A']}A、55V/0.45A 1.0A），C3 ≤14.5V；仅极端单点开路后备，按 R-13 登记；R-12 静区（1.0–1.5W）v1.6 仍为残余（`eco006_report.md` §3，数值不变）。")
    L.append("6. 限制：Buck 卸荷/恢复为开关级平均化模型（含 PWM 沿、ESR 0.30Ω、ADC LSB 量化，rpre=9.13k、L3=2.2mH、C3=240µF）；LOFC/OVP 为按录波离线预测；过冲封波按 `vout>vref+300mV / <vref+100mV` 实现（`vref_comp` 近似 `vref`）；EVT 需实测 F2 拔出/复位波形、VIN_U9 浪涌（26→45V 缓升）、J2 端压降。\n")
    L.append("## 6. 复现\n")
    L.append("```bash")
    L.append("python tools/sim/sim_eco007.py        # 生成 out/eco007_report.md + out/eco007_results.json（sim_system.py 亦自动调用）")
    L.append("```")
    L.append("- 脚本：`tools/sim/sim_eco007.py`（TVS6 计算、F2 仿真/过冲封波/相位与阈值灵敏度、旧拓扑反事实、PTC 补偿、LOFC 峰流）；`tools/sim/sim_system.py`（`sim_buck_eco` 扩展 `rpre`/`rload3`/`t_load2` 与 E7-10 `ov_guard/ov_guard_mv/ov_release_mv`，默认行为除过冲封波外不变）。")
    open(os.path.join(OUT, "eco007_report.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("report written:", os.path.join(OUT, "eco007_report.md"))


def main() -> int:
    R = run()
    write_outputs(R)
    tv = R["tvs6"]; f2 = R["f2_open"]; jd = f2["judge"]
    print(f"[ECO-007] tvs6 pass={tv['pass']} (VIN_U9_max={tv['new_VIN_U9_max_all_V']}V, margin={tv['new_margin_to_35V']}V); "
          f"F2 safety_pass={jd['safety_pass']} e710_target_pass={jd['e710_target_pass']} all_pass={jd['pass']} "
          f"(peak<=+0.6V: 12V={jd['peak_le_vset_plus_0p6_12V']} 55V={jd['peak_le_vset_plus_0p6_55V']})")
    for k in ("12V/1A", "55V/0.45A"):
        a = f2["standard"][k]; b = f2["long_open"][k]
        print(f"   F2 open {k}: vmax={a['open_vmax_V']} (+{a['open_overshoot_V']}) duty_max={a['open_duty_max']} "
              f"ilpk={a['open_il_peak_A']} guard_ms={a['guard_ms']} ovp_pred={a['ovp_predicted']} ({a['time_above_ovp_ms']}ms) "
              f"lofc={a['lofc_predicted']} settle={b['settle_back_band_ms']}ms restore_dip={a['restore_dip_V']} "
              f"rec0.2={a['restore_rec_0p2V_ms']}ms")
    print("   phase sweep 12V overshoot:", [x["overshoot_V"] for x in f2["phase_sweep"]],
          "| alt guard 200mV:", {k: (v["open_vmax_V"], v["open_overshoot_V"]) for k, v in f2["guard_alt_200mV"].items()})
    for o in f2["old_topo_counterfactual"]:
        print(f"   old-topo {o['case']}: 5ms {o['win_5ms']['peak_V']}V/{o['win_5ms']['peak_iL_A']}A; "
              f"0.2ms {o['win_0p2ms']['peak_V']}V/{o['win_0p2ms']['peak_iL_A']}A")
    print("   LOFC 0.2ms iL peaks:", [(x["case"], x["iL_0p2ms_A"]) for x in f2["lofc_r13"]])
    print("   PTC comp worst residual:", R["ptc_comp"]["worst_res_1A_mV"], "mV @1A,", R["ptc_comp"]["worst_res_0p45A_mV"], "mV @0.45A")
    return 0 if R["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
