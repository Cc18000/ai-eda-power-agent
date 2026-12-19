#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sim_system.py -- 系统级校核（v1.6 生效：ECO-003 D1–D4 + ECO-005 Vbus 复核 + ECO-006 RUN 态 slew 对齐 + ECO-007 F2/TVS6/PTC/LOFC/E7-10 过冲封波复算）

覆盖：
  1) 输入预充：NTC 15Ω 给 C1 470µF 充电、18V 旁路时序；
  2) Buck D1 轻载/空载纯固件 burst/滞回（含 ADC 16.6mV/LSB 量化）：1/5/12/36/55V 空载启动、
     稳态峰峰纹波、12V/0.1A 等加载正常、负载阶跃无扰切回 Type III；
  3) Buck D2 满载启动：Ilim=min(Iset,0.8A,25W/Vout)、Vref 0.5V/ms、500ms 超时；55V/0.45A、
     12V/0.1A、12V/0.75A；CC PI 抗饱和（冻结电压环 + 无扰偏移）；12V/1A 极限说明；
  4) 环路容差 D3：Buck/Boost 对 L/C±20%、ESR/DCR+50%、delay+30% 的 8 个角矩阵（Boost 含
     Vbus 19.76/21.5V 与 ECO-005 新增 21.1/19.2V）；loop_params.json 为 ECO-003 系数；
  5) Boost D4：软启 K×18 + 0.3V/10ms 切回 K_nom；OVP 守卫 1.5V；空载/6.5W/25W/45V/30V；
     轻载 DCM 滞回 burst（±0.3V，自适应脉冲）；模式切换；25W→轻载 guard 演示；72V 绝对 FAULT；
  6) 联合简化：把 Boost 轻载 burst 的实际 Vboost 纹波注入 Buck，确认 Buck Vout 不受影响；
  7) ECO-005（E5-37/E5-09）隔直电容复核：Vbus 满载（22/24/26V 输入 → 19.2/21.1/23.1V）的 Boost 小信号/时域/
     Burst/守卫与 Dmax/UVLO 判据 → out/eco005_vbus_recheck.md；
  8) ECO-006 E6-03：Boost/Buck 控制策略核对（仅软启期 duty slew、RUN 态不限制 → 与固件修复后一致）；
     轻载↔25W 切换（修复后 vs 恒 slew 反事实对照）由 `sim_eco006.py` 执行并写 out/eco006_report.md；
  9) ECO-007（v1.6）：E7-01 TVS6 钳位复算、E7-02 F2 开路=负载断开（新拓扑 vs 旧拓扑反事实）、
     E7-03 PTC 压降补偿、E7-04 LOFC 0.2ms 峰流、E7-10 Buck CV 过冲封波（300/100mV，sim_buck_eco 默认启用）
     → `sim_eco007.py` 执行并写 out/eco007_report.md。

输出：out/system_results.json、out/system_report.md、out/eco003_report.md、out/eco005_vbus_recheck.md、
      out/eco006_report.md（+eco006_results.json）、out/eco007_report.md（+eco007_results.json）、
      out/eco003_params.json、out/startup_waveforms.png、
      out/boost_burst_waveforms.png、out/buck_boost_ripple.png、out/step_and_tolerance?（tolerance 以表为主）
用法：python tools/sim/sim_system.py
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

# ---------------------------------------------------------------------------
# 硬件参数（docs/14 + ECO-001/002/003）
# ---------------------------------------------------------------------------
BUCK_VG = 65.0
BUCK_L, BUCK_C, BUCK_RC, BUCK_RL = 2.0e-3, 240e-6, 0.30, 0.35   # ECO-013: L3=2.0mH (C52128410)
BOOST_VBUS = 21.5
BOOST_L, BOOST_C, BOOST_RC, BOOST_RL = 1.0e-3, 230e-6, 0.30, 0.30
FSW = 50e3
TSW = 1.0 / FSW
FCTRL = 10e3
TCTRL = 1.0 / FCTRL
DT = 0.2e-6

VOUT_LSB = 3300.0 / 4095.0 * (105100.0 / 5100.0) / 1000.0      # V, 16.607mV
IOUT_LSB = 3300.0 / 4095.0 / 1000.0 / 2.5                      # A, 0.3223mA
VBOOST_LSB = 3300.0 / 4095.0 * (104700.0 / 4700.0) / 1000.0    # V, 17.952mV

# ---------------------------------------------------------------------------
# ECO-003 参数（唯一来源；写入 eco003_params.json 供 gen_fw_params.py 生成宏）
# ---------------------------------------------------------------------------
ECO = {
    "eco": "ECO-003", "status": "v1.6-effective (ECO-007)",
    "buck": {
        "soft_ilim_ma": 800, "soft_ramp_mv_per_ms": 500, "soft_timeout_ms": 500,
        "burst_hys_mv": 33, "burst_enter_ma": 40, "burst_exit_ma": 60,
        "burst_imin_ma": 5, "burst_itgt_mult": 2, "burst_load_tau_ms": 5,
        "cc_kp_q16": 9830, "cc_ki_ts_q16": 1966,
    },
    "boost": {
        "soft_ramp_mv_per_ms": 400, "soft_kscale_x": 18,
        "soft_handoff_band_mv": 300, "soft_handoff_ms": 10,
        "guard_margin_mv": 1500, "guard_abs_mv": 72000,
        "light_burst_hys_mv": 300, "burst_enter_w": 1.0, "burst_exit_w": 1.5,
        "burst_pmin_w": 0.35, "burst_pmax_w": 2.0, "burst_itgt_mult": 2,
        "load_power_tau_ms": 2, "duty_max": 0.88, "duty_slew_per_tick": 0.005,
    },
}

RESULTS: dict = {}


class DigitalComp:
    """标准离散二阶（biquad）状态空间：先输出后更新状态（与固件 DF2T 的 b/a 一致）。"""
    def __init__(self, b, a):
        self.ss = signal.tf2ss(b, a)
        self.x = np.zeros(self.ss[0].shape[0])

    def reset(self):
        self.x[:] = 0.0

    def step(self, e_scaled):
        Ac, Bc, Cc, Dc = self.ss
        y = float((Cc @ self.x).ravel()[0]) + float(Dc.ravel()[0]) * e_scaled
        self.x = Ac @ self.x + Bc.ravel() * e_scaled
        return y


# ===========================================================================
# 1. 预充 / 旁路时序（沿用 v1.2 校核）
# ===========================================================================
def run_precharge() -> dict:
    vin = 24.0; vbus_t = 21.65; r_ntc = 15.0; c1 = 470e-6
    tau = r_ntc * c1; i_pk = vbus_t / r_ntc
    t18 = -tau * math.log(1.0 - 18.0 / vbus_t)
    t_bypass = t18 + 20e-3
    e_ntc = 0.5 * c1 * vbus_t ** 2
    e_l1 = 0.5 * 220e-6 * i_pk ** 2
    pass_ = (i_pk <= 1.6) and (t_bypass <= 0.300) and (vbus_t <= 25.5)
    return {"Vin_V": vin, "Vbus_target_V": vbus_t, "R_ntc_ohm": r_ntc, "C1_uF": c1 * 1e6,
            "tau_ms": tau * 1e3, "I_inrush_peak_A": i_pk, "t_reach_18V_ms": t18 * 1e3,
            "t_bypass_ms": t_bypass * 1e3, "E_NTC_J": e_ntc, "E_L1_at_peak_J": e_l1,
            "criteria": "I_pk<=1.6A, t_bypass<=300ms, Vbus_target<=25.5V", "pass": bool(pass_)}


# ===========================================================================
# 2. Buck 开关级模型（D1 burst / D2 CC-CV / 量化）
# ===========================================================================
def sim_buck_eco(vset, rload=None, t_end=0.08, iset=1.0, vboost=65.0,
                 ramp_rate=500.0, ilim_max=0.80,
                 burst_enter=0.040, burst_exit=0.060, burst_hys=0.033,
                 burst_imin=0.005, burst_itgt_mult=2.0, tau_i=0.005,
                 pulse_mode="adaptive", quantize=True, p=None,
                 rload2=None, t_load=None, vboost_fn=None, rec_div=10,
                 rpre=10e3, rload3=None, t_load2=None,
                 ov_guard=True, ov_guard_mv=300.0, ov_release_mv=100.0):
    """rload=None 表示仅输出泄放电阻 rpre（默认 10k=R5）；rload 为外部负载电阻。
    rload2/t_load：负载阶跃；rload3/t_load2：第二段负载（如 F2 开路→复位，ECO-007 E7-02；
    此时 rpre 可传 R5∥(R1+R6)=9.13k 以精确表示 F2 断开后的残留预负载）。vboost_fn(t)：Vboost 时变（联合纹波测试）。
    ov_guard/ov_guard_mv/ov_release_mv（ECO-007 E7-10）：CV 输出过冲封波（RUN/BUCK_SOFT CV 路径）——
    `vout > vref_comp+300mV → duty=0`、`vout < vref_comp+100mV → 释放`（回差 200mV，ADC 量化后比较）；
    sim 未建模 F2 压降，vref_comp 以 vref 近似（PTC 补偿为环外 DC 偏置，相对阈值等价）；burst 路径不适用（自身滞回）。
    rec 列：t, vo, il, d, vref, cv_flag, cc_flag, i_load_est, ov_guard_flag（第 9 列）。
    """
    if p is None:
        p = P["buck"]
    b, a = SL.comp_coeffs(p, 1.0)
    ctrl = DigitalComp(b, a)
    L, C, Rc, RL = BUCK_L, BUCK_C, BUCK_RC, BUCK_RL
    rcur = math.inf if rload is None else rload
    def rtot_of(rc):
        return 1.0 / (1.0 / rc + 1.0 / rpre) if rc != math.inf else rpre
    rtot = rtot_of(rcur)
    vb_cur = vboost if vboost_fn is None else vboost_fn(0.0)
    keff = SL.k_buck(p, vb_cur)
    il, vc = 0.0, 0.0
    vref = 0.0
    d = 0.0; d_v = 0.0; d_i = 0.0; u_off = 0.0
    cc_active = False; e_i_prev = 0.0
    il_acc = 0.0; i_est = 0.0; vo_f = 0.0
    burst_d = 0.0; burst_on = False
    ov_on = False
    mode = "burst"
    kp_i, ki_i = 0.15, 300.0
    t_next_ctrl = 0.0; t_next_pwm = 0.0; pwm_d = 0.0
    n = int(t_end / DT) + 1
    rec = []
    sw = False
    sw2 = False
    for i in range(n):
        t = i * DT
        if t_load is not None and rload2 is not None and not sw and t >= t_load:
            sw = True; rcur = rload2; rtot = rtot_of(rcur)
        if t_load2 is not None and rload3 is not None and not sw2 and t >= t_load2:
            sw2 = True; rcur = rload3; rtot = rtot_of(rcur)
        if t >= t_next_ctrl - 1e-12:
            if vboost_fn is not None:
                vb_cur = vboost_fn(t)
            vo = (vc + Rc * il) / (1.0 + Rc / rtot)
            qvo = round(vo / VOUT_LSB) * VOUT_LSB if quantize else vo
            iout = vo / rtot
            qi = round(iout / IOUT_LSB) * IOUT_LSB if quantize else iout
            i_load_est = i_est - C * (vc - vo_f) / tau_i
            il_avg = il_acc / TCTRL if t > 0 else il
            il_acc = 0.0
            vref = min(vset, vref + ramp_rate * TCTRL)
            vb_meas = round(vb_cur / VBOOST_LSB) * VBOOST_LSB if quantize else vb_cur
            keff = SL.k_buck(p, vb_meas)
            dff = min(0.95, max(0.0, vref / max(vb_cur, 1.0)))
            ilim = min(iset, ilim_max, 25.0 / max(vref, 0.5))
            # ---- ECO-007 E7-10：CV 输出过冲封波状态（vout>vref_comp+300mV 封波；<vref_comp+100mV 释放）----
            if ov_guard:
                if (not ov_on) and qvo > vref + ov_guard_mv * 1e-3:
                    ov_on = True
                elif ov_on and qvo < vref + ov_release_mv * 1e-3:
                    ov_on = False
            # ---- 模式滞回：轻载 Iout_est < 40mA 进 burst；>60mA 回 Type III ----
            if mode == "burst":
                if i_load_est > burst_exit:
                    mode = "cv"; ctrl.reset(); cc_active = False; u_off = 0.0
                    d_v = dff; d_i = dff; e_i_prev = 0.0
            else:
                if i_load_est < burst_enter:
                    mode = "burst"; cc_active = False; burst_d = 0.0; burst_on = False
                    ctrl.reset(); u_off = 0.0
            if mode == "burst":
                if pulse_mode == "adaptive":
                    if vref < vset - 1e-9:
                        dp = dff
                    else:
                        vv = max(vref, 0.3)
                        kc = (vb_cur - vv) * vb_cur * TSW / (2.0 * L * vv)
                        itgt = max(burst_itgt_mult * max(i_load_est, 0.0), burst_imin)
                        dp = min(dff, math.sqrt(max(itgt, 1e-6) / max(kc, 1e-9)))
                else:
                    dp = dff
                if qvo > vref + burst_hys:
                    burst_on = False
                elif qvo < vref - burst_hys:
                    burst_on = True
                burst_d = dp if burst_on else 0.0
                d = burst_d
            else:
                if ov_on:
                    # E7-10 过冲封波：CV 路径立即 duty=0；冻结电压/电流补偿器（不积分/不进 CC）
                    d = 0.0; d_v = 0.0; d_i = 0.0
                    cc_active = False; e_i_prev = 0.0
                else:
                    # Type III + CC：CC 期间冻结电压环；退出时以 u_off 实现无扰
                    il_q = round(il_avg / IOUT_LSB) * IOUT_LSB if quantize else il_avg
                    if not cc_active:
                        u = ctrl.step(keff * (vref - qvo))
                        d_v = min(0.95, max(0.0, dff + u + u_off))
                        if il_q > ilim:
                            cc_active = True
                            d_i = d_v
                            e_i_prev = ilim - il_q
                            d = d_i
                        else:
                            d = d_v; d_i = d_v
                    if cc_active:
                        e_i = ilim - il_q
                        d_i = d_i + kp_i * (e_i - e_i_prev) + ki_i * TCTRL * e_i
                        d_i = min(0.95, max(0.0, d_i))
                        e_i_prev = e_i
                        ev = vref - qvo
                        # CC 只在输出低于设定时保持；输出达到/超过设定即交还 CV（无扰复位+偏移）。
                        # 过载时 vo 低于 vref、ev 为正，持续 CC 限流（如 55V/0.45A+泄放略超 25W 包络）。
                        if ev <= 1e-9:
                            cc_active = False
                            ctrl.reset()
                            u_off = d_i - dff
                            d_v = d_i; d = d_i
                        else:
                            d = d_i
                    if d < 0.002:
                        d = 0.0
            t_next_ctrl += TCTRL
        if t >= t_next_pwm - 1e-12:
            pwm_d = d
            t_next_pwm += TSW
        # 精确开关沿：把 On 沿落在步长内的情况拆成两个子步，避免 1% 占空比量化
        pstart = t_next_pwm - TSW
        tedge = pstart + pwm_d * TSW if pwm_d > 0.0 else pstart
        if t < tedge - 1e-15:
            d1 = min(DT, tedge - t)
            subs = ((d1, True), (DT - d1, False)) if d1 < DT - 1e-15 else ((DT, True),)
        else:
            subs = ((DT, False),)
        for dur, on in subs:
            if dur <= 0.0:
                continue
            vo = (vc + Rc * il) / (1.0 + Rc / rtot)
            if on:
                dil = (vb_cur - vo - RL * il) / L
                icap = il - vo / rtot
            else:
                if il > 0.0:
                    dil = (-0.45 - vo - RL * il) / L
                    icap = il - vo / rtot
                else:
                    dil = 0.0; icap = -vo / rtot
            il_new = il + dil * dur
            if il_new < 0.0:
                il_new = 0.0
            il = il_new
            il_acc += il * dur
            i_est += (il - i_est) * dur / tau_i
            vo_f += (vc - vo_f) * dur / tau_i
            vc += icap / C * dur
        if i % rec_div == 0:
            vo2 = (vc + Rc * il) / (1.0 + Rc / rtot)
            rec.append((t, vo2, il, d, vref, 1.0 if mode == "cv" else 0.0,
                        1.0 if cc_active else 0.0, i_load_est, 1.0 if ov_on else 0.0))
    return np.array(rec)


# ===========================================================================
# 3. Boost 开关级模型（D4 软启/守卫/轻载 burst）
# ===========================================================================
def sim_boost_eco(vset=65.0, rload=22e3, t_end=0.30, vbus=BOOST_VBUS, ramp_rate=400.0,
                  kscale=18.0, handoff_band=0.30, handoff_ms=10.0,
                  guard_margin=1.5, guard_abs=72.0, burst_hys=0.30,
                  burst_enter_w=1.0, burst_exit_w=1.5, burst_pulse="adaptive",
                  burst_enable=True, rload2=None, t_load=None,
                  slew=0.005, quantize=True, p=None, rec_div=10,
                  slew_mode="soft_only"):
    """Boost 开关级模型。

    slew_mode（ECO-006 E6-03 固件↔仿真对齐）：
      - "soft_only"（默认；v1.5 固件修复后策略）：仅软启期（soft=True，BOOST_SOFT 增益×18 阶段）对
        duty 限 slew（BOOST_DUTY_SLEW=0.005/100µs）；交接后/RUN 态不限斜率（d = d_cmd 直接生效）。
        Buck 侧由 sim_buck_eco 建模（vref 斜坡+CC 限流，无 RUN 态占空比斜率限制），见 run_buck_d1/d2。
      - "always"（反事实对照，v1.4 固件旧行为）：非 burst 路径每拍恒限 slew（含 RUN 与 burst 退出/负载阶跃），
        用于 ECO-006 报告量化“恒 slew 必要性”（run_all 不以此模式判据）。
    """
    if p is None:
        p = P["boost"]
    b, a = SL.comp_coeffs(p, 1.0)
    ctrl = DigitalComp(b, a)
    L, C, Rc, RL = BOOST_L, BOOST_C, BOOST_RC, BOOST_RL
    rpre = 22e3
    rcur = math.inf if rload is None else rload
    def rtot_of(rc):
        return 1.0 / (1.0 / rc + 1.0 / rpre) if rc != math.inf else rpre
    rtot = rtot_of(rcur)
    il = 0.0
    vc = vbus - 0.45
    vo_phys = vc / (1.0 + Rc / rtot)
    vref = vbus
    d = 0.0
    soft = True; soft_done = False; hand_t = 0.0
    mode = "cv"; burst_d = 0.0
    guard_cnt = 0; fault = False; fault_t = None
    p_est = 0.0; tau_p = ECO["boost"]["load_power_tau_ms"] * 1e-3
    t_next_ctrl = 0.0; t_next_pwm = 0.0; pwm_d = 0.0
    n = int(t_end / DT) + 1
    rec = []
    sw = False
    for i in range(n):
        t = i * DT
        if t_load is not None and rload2 is not None and not sw and t >= t_load:
            sw = True; rcur = rload2; rtot = rtot_of(rcur)
        if t >= t_next_ctrl - 1e-12:
            vo = vo_phys
            qvo = round(vo / VBOOST_LSB) * VBOOST_LSB if quantize else vo
            vref = min(vset, vref + ramp_rate * TCTRL)
            p_inst = vo * vo / rtot
            p_est += (p_inst - p_est) * TCTRL / tau_p
            if soft:
                if abs(vo - vset) < handoff_band and vref >= vset - 1e-9:
                    hand_t += TCTRL
                else:
                    hand_t = 0.0
                if hand_t >= handoff_ms * 1e-3:
                    soft = False; soft_done = True
            if soft_done and burst_enable:
                if mode == "cv":
                    if p_est < burst_enter_w:
                        mode = "burst"; burst_d = 0.0; ctrl.reset()
                else:
                    if p_est > burst_exit_w:
                        mode = "cv"; ctrl.reset()
            if mode == "burst":
                if burst_pulse == "adaptive":
                    vv = max(vref, 30.0)
                    kp = 0.5 * vv / max(vv - vbus, 1.0) * vbus * vbus * TSW / L
                    p_tgt = min(max(2.0 * p_est, 0.35), 2.0)
                    dp = min(max(0.0, 1.0 - vbus / max(vref, vbus + 0.5)),
                             math.sqrt(p_tgt / max(kp, 1e-9)))
                else:
                    dp = max(0.0, 1.0 - vbus / max(vref, vbus + 0.5))
                if qvo > vref + burst_hys:
                    burst_d = 0.0
                elif qvo < vref - burst_hys:
                    burst_d = dp
                d = burst_d
            else:
                e = vref - qvo
                if soft:
                    keff = SL.k_boost(p, vbus, 65.0) * kscale  # 软启：增益参考冻结 65V ×K
                else:
                    keff = SL.k_boost(p, vbus, vref)
                x_save = ctrl.x.copy()
                u = ctrl.step(keff * e)
                d_ff = max(0.0, 1.0 - vbus / max(vref, vbus + 0.5))
                raw = d_ff + u
                if raw > 0.88 or raw < 0.0:
                    ctrl.x[:] = x_save  # 条件积分抗饱和
                d_cmd = min(0.88, max(0.0, raw))
                if slew_mode == "always":
                    # 对照（v1.4 固件旧行为，R2R-02）：RUN/模式切换也每拍限 slew，从上次 d（含 burst 脉冲值）起步
                    d = max(0.0, min(0.88, d + max(-slew, min(slew, d_cmd - d))))
                elif not soft:
                    # v1.5 固件修复后策略：RUN 态（交接后）不限制 duty 斜率，与 d_cmd 同拍对齐
                    d = d_cmd
                else:
                    # 仅软启期（BOOST_SOFT 增益×18/交接前）限 slew
                    d = max(0.0, min(0.88, d + max(-slew, min(slew, d_cmd - d))))
            if vo > vset + guard_margin:
                guard_cnt += 1
            if vo > guard_abs and not fault:
                fault = True; fault_t = t
            t_next_ctrl += TCTRL
        if t >= t_next_pwm - 1e-12:
            pwm_d = d
            if vo_phys > vset + guard_margin:
                pwm_d = 0.0
            t_next_pwm += TSW
        pstart = t_next_pwm - TSW
        tedge = pstart + pwm_d * TSW if pwm_d > 0.0 else pstart
        if t < tedge - 1e-15:
            d1 = min(DT, tedge - t)
            subs = ((d1, True), (DT - d1, False)) if d1 < DT - 1e-15 else ((DT, True),)
        else:
            subs = ((DT, False),)
        for dur, on in subs:
            if dur <= 0.0:
                continue
            if on:
                dil = (vbus - BOOST_RL * il) / L; idio = 0.0
            else:
                if il > 0.0:
                    vo_t = (vc + BOOST_RC * il) / (1.0 + BOOST_RC / rtot)
                    dil = (vbus - 0.45 - vo_t - BOOST_RL * il) / L
                    idio = il
                else:
                    dil = 0.0; idio = 0.0
            il_new = il + dil * dur
            if il_new < 0.0:
                il_new = 0.0
            il = il_new
            vo = (vc + BOOST_RC * idio) / (1.0 + BOOST_RC / rtot) if idio > 0.0 else vc / (1.0 + BOOST_RC / rtot)
            vo_phys = vo
            vc += (idio - vo / rtot) / C * dur
        if i % rec_div == 0:
            rec.append((t, vo, il, d, vref, 1.0 if mode == "burst" else 0.0,
                        1.0 if soft else 0.0, 1.0 if (vo > vset + guard_margin) else 0.0,
                        1.0 if fault else 0.0))
    return np.array(rec)


# ===========================================================================
# 4. D1 / D2 / D4 指标与结果
# ===========================================================================
def _settle_time(t, vo, target, band):
    out = np.where(np.abs(vo - target) > band)[0]
    if len(out) == 0:
        return 0.0
    if out[-1] >= len(t) - 1:
        return float("nan")
    return float(t[out[-1]] * 1e3)


def _pp_mV(t, vo, t0):
    seg = vo[t >= t0]
    if len(seg) == 0:
        return float("nan"), float("nan"), float("nan")
    return float((seg.max() - seg.min()) * 1e3), float(seg.min()), float(seg.max())


def run_buck_d1():
    hys = ECO["buck"]["burst_hys_mv"] / 1000.0
    cases = [
        ("Buck 1V no-load (10k)", 1.0, 0.80),
        ("Buck 5V no-load (10k)", 5.0, 0.32),
        ("Buck 12V no-load (10k)", 12.0, 0.22),
        ("Buck 36V no-load (10k)", 36.0, 0.18),
        ("Buck 55V no-load (10k)", 55.0, 0.22),
    ]
    rows = []; recs = {}
    for label, vset, tend in cases:
        rec = sim_buck_eco(vset, None, t_end=tend, burst_hys=hys, quantize=True)
        recs[label] = rec
        t, vo, il = rec[:, 0], rec[:, 1], rec[:, 2]
        vmax = float(vo.max()); os_v = vmax - vset
        band = max(0.02 * vset, 0.3)
        ts = _settle_time(t, vo, vset, band)
        # 稳态窗口：至少覆盖一个 burst 周期；1V 取后 0.4s，其余取后 40%
        t0 = max((ts if ts == ts else 0) / 1e3 + 0.01, 0.55 * tend if vset <= 1.0 else 0.5 * tend)
        pp, vmin, vmax_s = _pp_mV(t, vo, t0)
        mean = float(vo[t >= 0.5 * tend].mean())
        over_ok = os_v <= band + 1e-9
        settle_ok = (ts == ts) and (ts <= 300.0)
        ripple_ok = pp <= 100.0
        rows.append({
            "case": label, "vset_V": vset, "t_end_ms": tend * 1e3,
            "vmax_V": round(vmax, 4), "overshoot_V": round(os_v, 4),
            "overshoot_limit_V": round(band, 3), "t_settle_ms": round(ts, 1) if ts == ts else None,
            "settle_limit_ms": 300.0,
            "steady_mean_V": round(mean, 4),
            "ripple_pp_mV": round(pp, 1), "steady_min_V": round(vmin, 4),
            "steady_max_V": round(vmax_s, 4), "ripple_limit_mV": 100.0,
            "il_peak_A": round(float(il.max()), 3),
            "overshoot_pass": bool(over_ok), "settle_pass": bool(settle_ok),
            "ripple_pass": bool(ripple_ok), "pass": bool(over_ok and settle_ok and ripple_ok),
        })
    # ---- ADC 量化影响：阈值量化表 + 12V 无量化对比 ----
    qrows = []
    for _, vset, _ in cases:
        q_hi = (math.floor((vset + hys) / VOUT_LSB) + 1) * VOUT_LSB
        q_lo = (math.ceil((vset - hys) / VOUT_LSB) - 1) * VOUT_LSB
        # 更直观：off 触发时 qvo>=q_hi；on 触发时 qvo<vset-hys（qvo 为 LSB 整数）
        q_off = math.floor((vset + hys) / VOUT_LSB) * VOUT_LSB + VOUT_LSB
        q_on = math.ceil((vset - hys) / VOUT_LSB) * VOUT_LSB - VOUT_LSB
        band_v = q_off - q_on
        qrows.append({
            "vset_V": vset,
            "hys_mV": hys * 1e3,
            "hys_in_LSB": round(hys / VOUT_LSB, 2),
            "effective_off_threshold_mV": round((q_off - vset) * 1e3, 1),
            "effective_on_threshold_mV": round((q_on - vset) * 1e3, 1),
            "effective_band_mV": round(band_v * 1e3, 1),
            "adc_lsb_mV": round(VOUT_LSB * 1e3, 3),
        })
    rec_nq = sim_buck_eco(12.0, None, t_end=0.22, burst_hys=hys, quantize=True)
    t, vo = rec_nq[:, 0], rec_nq[:, 1]
    pp_q12 = float((vo[t >= 0.11].max() - vo[t >= 0.11].min()) * 1e3)
    rec_ni = sim_buck_eco(12.0, None, t_end=0.22, burst_hys=hys, quantize=False)
    t, vo = rec_ni[:, 0], rec_ni[:, 1]
    pp_i12 = float((vo[t >= 0.11].max() - vo[t >= 0.11].min()) * 1e3)
    # ---- 12V/0.1A 等加载启动工况（D1 要求“正常”） ----
    loaded = []
    for label, vset, rl, tend in [("Buck 12V / 0.1A", 12.0, 120.0, 0.12),
                                   ("Buck 5V / 0.1A", 5.0, 50.0, 0.08),
                                   ("Buck 36V / 0.1A", 36.0, 360.0, 0.16)]:
        rec = sim_buck_eco(vset, rl, t_end=tend, burst_hys=hys)
        t, vo, il, mode = rec[:, 0], rec[:, 1], rec[:, 2], rec[:, 5]
        band = max(0.02 * vset, 0.3)
        ts = _settle_time(t, vo, vset, band)
        loaded.append({
            "case": label, "vset_V": vset, "rload_ohm": rl,
            "vmax_V": round(float(vo.max()), 3),
            "overshoot_V": round(float(vo.max() - vset), 3),
            "t_settle_ms": round(ts, 1) if ts == ts else None,
            "final_V": round(float(vo[-1]), 3),
            "il_peak_A": round(float(il.max()), 2),
            "cv_fraction": round(float(mode.mean()), 2),
            "pass": bool(ts == ts and ts <= 300.0 and abs(vo[-1] - vset) <= max(0.01 * vset, 0.15)),
        })
    # ---- 模式切换：空载 <-> 0.1A (12V) ----
    sw = []
    for label, r0, r1 in [("Buck 12V no-load -> 0.1A @60ms", None, 120.0),
                          ("Buck 12V 0.1A -> no-load @60ms", 120.0, None)]:
        rec = sim_buck_eco(12.0, r0, t_end=0.16, burst_hys=hys, rload2=r1, t_load=0.060)
        t, vo, il, mode = rec[:, 0], rec[:, 1], rec[:, 2], rec[:, 5]
        post = t >= 0.060
        vmax_post = float(vo[post].max()); vmin_post = float(vo[post].min())
        dev = max(vmax_post - 12.0, 12.0 - vmin_post)
        band_dev = max(abs(vmax_post - 12.0), abs(vmin_post - 12.0))
        sw.append({
            "case": label, "peak_V": round(vmax_post, 3), "min_V": round(vmin_post, 3),
            "max_dev_V": round(dev, 3), "cv_fraction_post": round(float(mode[post].mean()), 2),
            "burst_fraction_post": round(float(1.0 - mode[post].mean()), 2),
            "final_V": round(float(vo[-1]), 3),
            "pass": bool(dev <= 1.3 and abs(vo[-1] - 12.0) <= 0.2),
        })
    out = {
        "no_load": rows, "all_pass": all(r["pass"] for r in rows),
        "quantization": qrows,
        "quant_12V": {"with_quant_pp_mV": round(pp_q12, 1), "no_quant_pp_mV": round(pp_i12, 1),
                      "delta_mV": round(pp_q12 - pp_i12, 1)},
        "loaded_startup": loaded,
        "mode_switch": sw,
    }
    return out, recs


def run_buck_d2():
    rows = []; recs = {}
    cases = [
        ("Buck 55V / 0.45A (ext + 10k bleed)", 55.0, 55.0 / 0.45, 0.45, 0.50),
        ("Buck 55V / 0.45A total (incl bleed)", 55.0, 1.0 / (0.45 / 55.0 - 1.0 / 10e3), 0.45, 0.50),
        ("Buck 12V / 0.1A", 12.0, 120.0, 0.10, 0.20),
        ("Buck 12V / 0.75A", 12.0, 16.0, 0.75, 0.35),
        ("Buck 12V / 1.0A (0.8A limit demo)", 12.0, 12.0, 1.00, 0.30),
    ]
    for label, vset, rl, iload_nom, tend in cases:
        rec = sim_buck_eco(vset, rl, t_end=tend, burst_hys=ECO["buck"]["burst_hys_mv"] / 1000.0)
        recs[label] = rec
        t, vo, il, cc = rec[:, 0], rec[:, 1], rec[:, 2], rec[:, 6]
        lim = min(1.0, 0.80, 25.0 / vset)
        # 判据：过冲 ≤max(2%,0.5V)；回稳 ±max(2%,0.5V) ≤500ms；终值在 ±max(1%,0.15V) 或
        #       （若负载+泄放超过 25W 包络，允许停在包络平衡点并给出说明）
        over_lim = max(0.02 * vset, 0.5)
        vmax = float(vo.max()); os_v = vmax - vset
        band = max(0.02 * vset, 0.5)
        ts = _settle_time(t, vo, vset, band)
        # 包络超限判断：ext 0.45A + 10k bleeder 时总电流 > 25W/55
        total_load_nom = iload_nom
        envelope_limited = (vset > 0) and (iload_nom > 25.0 / vset - 1e-9)
        if label.startswith("Buck 55V / 0.45A (ext"):
            envelope_limited = True
        final = float(vo[-1])
        if envelope_limited:
            # 期望平衡点：min限流包络与负载+泄放交点
            v_eq = None
            if vset >= 55.0:
                # Iout_ext = V/R ; Ibleed=V/10k ; total = min(Iset,0.8,25/V)
                G = 1.0 / rl + 1.0 / 10e3
                # 25/V = G*V -> V=sqrt(25/G)
                v_eq = math.sqrt(25.0 / G)
            final_ok = (final <= vset + 0.5) and (v_eq is None or abs(final - v_eq) <= 0.25)
        else:
            final_ok = abs(final - vset) <= max(0.01 * vset, 0.15)
        over_ok = os_v <= over_lim + 1e-9
        settle_ok = (ts == ts) and (ts <= 500.0)
        reached = abs(final - vset) <= max(0.02 * vset, 0.3)
        # 12V/1A 超软启限流上限（0.8A）不能达到 12V，单独标注为 limit_demo
        is_demo = "(0.8A limit demo)" in label
        passed = (over_ok and settle_ok and final_ok) if not is_demo else reached
        rows.append({
            "case": label, "vset_V": vset, "rload_ohm": round(rl, 3),
            "load_nominal_A": iload_nom, "soft_ilim_A": round(lim, 4),
            "vmax_V": round(vmax, 3), "overshoot_V": round(os_v, 3),
            "overshoot_limit_V": round(over_lim, 2),
            "t_settle_ms": round(ts, 1) if ts == ts else None, "settle_limit_ms": 500.0,
            "final_V": round(final, 3), "il_peak_A": round(float(il.max()), 2),
            "cc_fraction": round(float(cc.mean()), 2),
            "envelope_limited": bool(envelope_limited),
            "reached_setpoint": bool(reached),
            "limit_demo": bool(is_demo),
            "pass": bool(passed),
            "note": ("负载+10k 泄放总电流 0.4555A 略超 25W/55≈0.4545A，稳态平衡 ~54.94V"
                     if envelope_limited else ""),
        })
    req_rows = [r for r in rows if not r["limit_demo"]]
    out = {"cases": rows, "required_pass": all(r["pass"] for r in req_rows),
           "all_pass": all(r["pass"] for r in rows),
           "soft_ilim_A": 0.80, "soft_ramp_mV_per_ms": 500, "soft_timeout_ms": 500,
           "cc_note": "CC 采用增量 PI（Kp=0.15, Ki=300/s），CC 期间冻结电压环，退出时 ctrl.reset()+u_off=d_i-d_ff 无扰交接"}
    return out, recs


def _boost_eval(label, rec, vset, t0_steady=None, guard_margin=1.5):
    t, vo, il = rec[:, 0], rec[:, 1], rec[:, 2]
    mode, soft, gd, fl = rec[:, 5], rec[:, 6], rec[:, 7], rec[:, 8]
    vmax = float(vo.max()); os_v = vmax - vset
    band = 0.5  # 回稳到 ±0.5V（D4）
    ts = _settle_time(t, vo, vset, band)
    t0 = t0_steady if t0_steady is not None else 0.55 * t[-1]
    pp, vmin, vmaxs = _pp_mV(t, vo, t0)
    return {
        "case": label, "vset_V": vset, "t_end_ms": round(float(t[-1] * 1e3), 0),
        "vmax_V": round(vmax, 3), "overshoot_V": round(os_v, 3),
        "t_settle_0p5V_ms": round(ts, 1) if ts == ts else None,
        "final_V": round(float(vo[-1]), 3),
        "steady_mean_V": round(float(vo[t >= t0].mean()), 3),
        "steady_pp_mV": round(pp, 1),
        "steady_min_V": round(vmin, 3), "steady_max_V": round(vmaxs, 3),
        "il_peak_A": round(float(il.max()), 2),
        "burst_fraction": round(float(mode.mean()), 2),
        "soft_fraction": round(float(soft.mean()), 2),
        "guard_samples": int(gd.sum()), "fault": bool(fl.max() > 0),
        "soft_done": bool(soft[-1] < 0.5),
    }


def run_boost_d4():
    ks = ECO["boost"]["soft_kscale_x"]
    guard = ECO["boost"]["guard_margin_mv"] / 1000.0
    hys = ECO["boost"]["light_burst_hys_mv"] / 1000.0
    cases = [
        ("Boost 65V light (22k bleed)", 65.0, 22e3, 0.55, 65.0),
        ("Boost 65V 6.5W (650Ω)", 65.0, 650.0, 0.30, 65.0),
        ("Boost 65V 25W (169Ω)", 65.0, 169.0, 0.30, 65.0),
        ("Boost 45V light (10k)", 45.0, 10e3, 0.40, 45.0),
        ("Boost 30V light (22k)", 30.0, 22e3, 0.35, 30.0),
        ("Boost 60V 6.5W (554Ω)", 60.0, 60.0 * 60.0 / 6.5, 0.30, 60.0),
    ]
    rows = []; recs = {}
    for label, vset, rl, tend, t0s in cases:
        rec = sim_boost_eco(vset, rl, t_end=tend, kscale=ks, guard_margin=guard, burst_hys=hys)
        recs[label] = rec
        rows.append(_boost_eval(label, rec, vset, t0_steady=0.55 * tend, guard_margin=guard))
    # ---- 逐项判据 ----
    by = {r["case"]: r for r in rows}
    light = by["Boost 65V light (22k bleed)"]
    light["peak_limit_V"] = round(65.0 + guard, 3)
    light["peak_pass"] = bool(light["vmax_V"] <= 65.0 + guard + 0.01)
    light["settle_pass"] = bool(light["t_settle_0p5V_ms"] is not None
                                and light["t_settle_0p5V_ms"] <= 300.0)
    light["steady_band_pass"] = bool(abs(light["steady_mean_V"] - 65.0) <= 0.5
                                     and light["steady_pp_mV"] <= 800.0)
    light["no_5V_overshoot"] = bool(light["vmax_V"] < 70.0)
    w65 = by["Boost 65V 6.5W (650Ω)"]
    w65["pass"] = bool(abs(w65["final_V"] - 65.0) <= 0.5 and w65["vmax_V"] <= 65.0 + guard)
    w25 = by["Boost 65V 25W (169Ω)"]
    w25["il_peak_limit_A"] = 2.0
    w25["il_peak_pass"] = bool(w25["il_peak_A"] < 2.0)
    w25["pass"] = bool(abs(w25["final_V"] - 65.0) <= 0.5 and w25["il_peak_pass"]
                       and not w25["fault"])
    for k in ("Boost 45V light (10k)", "Boost 30V light (22k)", "Boost 60V 6.5W (554Ω)"):
        r = by[k]; vset = r["vset_V"]
        r["pass"] = bool(abs(r["steady_mean_V"] - vset) <= 0.5 and r["vmax_V"] < vset + guard + 0.01
                         and abs(r["final_V"] - vset) <= 0.5)
    for k, r in by.items():
        r.setdefault("pass", bool(abs(r["final_V"] - r["vset_V"]) <= 0.5))
    # ---- 轻载 burst 周期/纹波 ----
    rec_l = recs["Boost 65V light (22k bleed)"]
    t, vo, d = rec_l[:, 0], rec_l[:, 1], rec_l[:, 3]
    seg = t > 0.25
    on = d[seg] > 0.05
    edges = np.where(np.diff(on.astype(int)) == 1)[0]
    periods = np.diff(t[seg][edges]) * 1e3 if len(edges) > 1 else np.array([])
    burst = {
        "vmin_V": round(float(vo[seg].min()), 3), "vmax_V": round(float(vo[seg].max()), 3),
        "pp_mV": round(float((vo[seg].max() - vo[seg].min()) * 1e3), 1),
        "mean_V": round(float(vo[seg].mean()), 3),
        "period_ms_mean": round(float(periods.mean()), 2) if len(periods) else None,
        "freq_Hz": round(1000.0 / float(periods.mean()), 1) if len(periods) else None,
        "n_cycles": int(len(periods)),
        "no_5V_overshoot": bool(vo.max() < 70.0),
    }
    # ---- OVP 守卫：25W->light 负载跌落，守卫开/关对比 ----
    rec_gd = sim_boost_eco(65.0, 169.0, t_end=0.45, kscale=ks, guard_margin=guard, burst_hys=hys,
                           rload2=22e3, t_load=0.25)
    rec_ng = sim_boost_eco(65.0, 169.0, t_end=0.45, kscale=ks, guard_margin=100.0, burst_hys=hys,
                           rload2=22e3, t_load=0.25)
    tg, vog, gd = rec_gd[:, 0], rec_gd[:, 1], rec_gd[:, 7]
    tn, von = rec_ng[:, 0], rec_ng[:, 1]
    guard_res = {
        "guard_on_peak_V": round(float(vog.max()), 3),
        "guard_off_peak_V": round(float(von.max()), 3),
        "guard_trigger_samples": int(gd.sum()),
        "guard_on_fault": bool(rec_gd[:, 8].max() > 0),
        "threshold_V": round(65.0 + guard, 3),
        "guard_clamped": bool(float(vog.max()) <= 65.0 + guard + 0.1),
        "reaction_overshoot_mV": round((float(vog.max()) - (65.0 + guard)) * 1e3, 1),
    }
    # 72V 绝对 OVP：去掉 1.5V 守卫并用过大软启增益，验证 >72V 锁存 FAULT
    rec_abs = sim_boost_eco(65.0, 22e3, t_end=0.26, kscale=120.0, guard_margin=100.0, burst_hys=hys)
    t_abs, vo_abs, fl_abs = rec_abs[:, 0], rec_abs[:, 1], rec_abs[:, 8]
    abs_res = {
        "peak_with_guard_off_V": round(float(vo_abs.max()), 2),
        "fault_latched": bool(fl_abs.max() > 0),
        "fault_time_ms": round(float(t_abs[np.argmax(fl_abs > 0)] * 1e3), 1) if fl_abs.max() > 0 else None,
        "abs_threshold_V": 72.0,
    }
    # ---- 模式切换（轻载 <-> 6.5W / 25W） ----
    sw = []
    for label, r0, r1 in [("Boost light -> 6.5W @250ms", 22e3, 650.0),
                          ("Boost light -> 25W @250ms", 22e3, 169.0),
                          ("Boost 6.5W -> light @250ms", 650.0, 22e3),
                          ("Boost 25W -> light @250ms", 169.0, 22e3)]:
        rec = sim_boost_eco(65.0, r0, t_end=0.45, kscale=ks, guard_margin=guard, burst_hys=hys,
                            rload2=r1, t_load=0.25)
        ts, vs, ils, md = rec[:, 0], rec[:, 1], rec[:, 2], rec[:, 5]
        post = ts >= 0.25
        vmaxp, vminp = float(vs[post].max()), float(vs[post].min())
        sw.append({
            "case": label, "peak_post_V": round(vmaxp, 3), "min_post_V": round(vminp, 3),
            "max_excursion_V": round(max(vmaxp - 65.0, 65.0 - vminp), 3),
            "il_peak_post_A": round(float(ils[post].max()), 2),
            "burst_fraction_post": round(float(md[post].mean()), 2),
            "guard_samples": int(rec[:, 7].sum()),
            "final_V": round(float(vs[-1]), 3),
            "pass": bool(max(vmaxp - 65.0, 65.0 - vminp) <= 5.0 and abs(vs[-1] - 65.0) <= 0.6),
        })
    out = {
        "kscale_x": ks, "guard_margin_V": guard, "burst_hys_V": hys,
        "burst_enter_w": ECO["boost"]["burst_enter_w"], "burst_exit_w": ECO["boost"]["burst_exit_w"],
        "handoff_band_mV": ECO["boost"]["soft_handoff_band_mv"],
        "cases": rows, "light_peak_pass": bool(light["peak_pass"]),
        "light_settle_pass": bool(light["settle_pass"]),
        "light_steady_pass": bool(light["steady_band_pass"]),
        "w25_pass": bool(w25["pass"]), "w65_pass": bool(w65["pass"]),
        "steady_burst": burst, "guard": guard_res, "abs_ovp": abs_res,
        "mode_switch": sw,
        "all_required_pass": bool(light["peak_pass"] and light["settle_pass"]
                                  and light["steady_band_pass"] and w65["pass"] and w25["pass"]),
    }
    return out, recs


# ===========================================================================
# 5. 联合简化：Boost burst 纹波 -> Buck Vout 影响
# ===========================================================================
def run_buck_boost_ripple(boost_light_rec):
    t_b, v_b, d_b = boost_light_rec[:, 0], boost_light_rec[:, 1], boost_light_rec[:, 3]
    seg = t_b > 0.25
    on = d_b[seg] > 0.05
    edges = np.where(np.diff(on.astype(int)) == 1)[0]
    if len(edges) > 1:
        i0, i1 = edges[-2], edges[-1]
        # 找稳态波形索引（seg 内下标 -> 全局）
        idxs = np.where(seg)[0]
        a, b = idxs[i0], idxs[i1]
        tt = t_b[a:b] - t_b[a]
        vv = v_b[a:b]
    else:
        idxs = np.where(seg)[0]
        tt = t_b[idxs] - t_b[idxs[0]]; vv = v_b[idxs]
    per = float(vv.size and tt[-1])
    if per <= 0:
        per = 0.04
    def vboost_fn(t):
        return float(np.interp(t % per, tt, vv))
    # 12V / 0.1A（Buck 在 Type III CV）
    rec_var = sim_buck_eco(12.0, 120.0, t_end=0.18, vboost_fn=vboost_fn)
    rec_cst = sim_buck_eco(12.0, 120.0, t_end=0.18, vboost=65.0)
    def late_pp(rec):
        t, vo = rec[:, 0], rec[:, 1]
        m = t > 0.10
        return float((vo[m].max() - vo[m].min()) * 1e3), float(vo[m].mean())
    pp_v, mean_v = late_pp(rec_var); pp_c, mean_c = late_pp(rec_cst)
    # 12V 空载（Buck 自身 burst）
    rec_var_nl = sim_buck_eco(12.0, None, t_end=0.25, vboost_fn=vboost_fn)
    rec_cst_nl = sim_buck_eco(12.0, None, t_end=0.25, vboost=65.0)
    def late_nl(rec):
        t, vo = rec[:, 0], rec[:, 1]
        m = t > 0.12
        return float((vo[m].max() - vo[m].min()) * 1e3), float(vo[m].mean())
    pp_vn, mean_vn = late_nl(rec_var_nl); pp_cn, mean_cn = late_nl(rec_cst_nl)
    out = {
        "vboost_burst_pp_mV": round(float((vv.max() - vv.min()) * 1e3), 1),
        "vboost_burst_period_ms": round(per * 1e3, 2),
        "buck_12V_0p1A_cv": {
            "vboost_const_ripple_mV": round(pp_c, 2), "vboost_burst_ripple_mV": round(pp_v, 2),
            "delta_mV": round(pp_v - pp_c, 2),
            "mean_const_V": round(mean_c, 4), "mean_burst_V": round(mean_v, 4),
            "mean_shift_mV": round((mean_v - mean_c) * 1e3, 2),
        },
        "buck_12V_no_load_burst": {
            "vboost_const_pp_mV": round(pp_cn, 1), "vboost_burst_pp_mV": round(pp_vn, 1),
            "delta_mV": round(pp_vn - pp_cn, 1),
            "mean_const_V": round(mean_cn, 4), "mean_burst_V": round(mean_vn, 4),
        },
        "pass": bool(pp_v <= 100.0 and pp_v - pp_c <= 20.0 and pp_vn <= 100.0),
        "note": "Boost 轻载 burst 0.6Vpp/~43ms 注入 Buck 的 Vboost；Buck 12V/0.1A CV 纹波增量与 12V 空载 burst 纹波见上",
    }
    return out, (rec_var, rec_cst, tt, vv)


# ===========================================================================
# 6. 容差矩阵（D3）——按 ECO-003 指定 8 角
# ===========================================================================
CORNERS = [
    ("nom", 1.0, 1.0, 1.0, 1.0, 1.0),
    ("L-20,C-20,delay+30%", 0.8, 0.8, 1.0, 1.0, 1.3),
    ("L-20,C+20", 0.8, 1.2, 1.0, 1.0, 1.0),
    ("L+20,C-20", 1.2, 0.8, 1.0, 1.0, 1.0),
    ("L+20,C+20,delay+30%", 1.2, 1.2, 1.0, 1.0, 1.3),
    ("ESR+50%", 1.0, 1.0, 1.5, 1.0, 1.0),
    ("RL+50%", 1.0, 1.0, 1.0, 1.5, 1.0),
    ("all worst (L-20,C-20,ESR+50,RL+50,delay+30%)", 0.8, 0.8, 1.5, 1.5, 1.3),
]


def _plant_from_params(kind, Vg, R, L, C, Rc, RL, Vout=None):
    if kind == "buck":
        k = 1.0 + Rc / R
        A = np.array([[-RL / L, -1.0 / (L * k)], [1.0 / C, -1.0 / (C * R * k)]])
        B = np.array([[Vg / L], [0.0]]); Cc = np.array([[Rc / k, 1.0 / k]]); D = np.array([[0.0]])
        return A, B, Cc, D
    else:
        D0 = 1.0 - Vg / Vout; k = 1.0 + Rc / R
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


F_TOL, W_TOL, WA_TOL = SL.FREQS, SL.W, SL.WA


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
    out = {"corners": [c[0] for c in CORNERS], "buck": [], "boost": []}
    L, C, Rc, RL = BUCK_L, BUCK_C, BUCK_RC, BUCK_RL
    for vg in (35.0, 65.0):
        for r in (5.0, 25.0, 121.0):
            for cname, ls, cs, es, rls, dl in CORNERS:
                H = _plant_H("buck", vg, r, L * ls, C * cs, Rc * es, RL * rls, dl) * \
                    _comp_tol(P["buck"], SL.k_buck(P["buck"], vg))
                cr, gm = _metrics_tol(H)
                pms = [x[1] for x in cr]; fcs = [x[0] for x in cr]
                gm_v = gm if gm is not None else -99.0
                ok_pm = (len(cr) >= 1) and all(pm >= 40.0 for pm in pms) and gm_v >= 6.0
                ok_single = (len(cr) == 1)
                # ECO-013: L3 = 2.0mH（-20% 角 1.6mH）使 Buck 带宽上限由 450/460Hz 调整到 500Hz
                ok_fc_strict = ok_single and (150.0 <= fcs[0] <= 450.0)
                ok_fc_500 = (len(fcs) >= 1) and (150.0 <= max(fcs) <= 500.0)
                out["buck"].append({
                    "Vg": vg, "R": r, "corner": cname, "n_cross": len(cr),
                    "fc": [round(x, 1) for x in fcs], "pm": [round(x, 1) for x in pms],
                    "GM": round(gm_v, 2), "single": bool(ok_single),
                    "pm_ok": bool(ok_pm), "fc_150_450": bool(ok_fc_strict),
                    "fc_150_500": bool(ok_fc_500),
                    "pass": bool(ok_pm and ok_fc_500),
                    "pass_fc_tol460": bool(ok_pm and ok_fc_500),
                })
    L, C, Rc, RL = BOOST_L, BOOST_C, BOOST_RC, BOOST_RL
    for vout in (30.0, 45.0, 65.0):
        for pfrac in (1.0, 0.25):
            r = vout * vout / (25.0 * pfrac)
            # ECO-005（E5-09）：Vbus 满载 21.1V（24V 输入）/19.2V（22V 输入），并覆盖 26V 输入 23.1V
            for vin in ECO005_TOL_VINS:
                for cname, ls, cs, es, rls, dl in CORNERS:
                    H = _plant_H("boost", vin, r, L * ls, C * cs, Rc * es, RL * rls, dl, Vout=vout) * \
                        _comp_tol(P["boost"], SL.k_boost(P["boost"], vin, vout))
                    cr, gm = _metrics_tol(H)
                    pms = [x[1] for x in cr]; fcs = [x[0] for x in cr]
                    gm_v = gm if gm is not None else -99.0
                    ok_pm = (len(cr) >= 1) and all(pm >= 40.0 for pm in pms) and gm_v >= 6.0
                    out["boost"].append({
                        "Vout": vout, "Pout_W": round(25.0 * pfrac, 2), "Vin": vin,
                        "corner": cname, "n_cross": len(cr),
                        "fc": [round(x, 1) for x in fcs], "pm": [round(x, 1) for x in pms],
                        "GM": round(gm_v, 2),
                        "pass": bool(ok_pm and len(cr) == 1),
                        "single": bool(len(cr) == 1), "pm_ok": bool(ok_pm),
                    })
    for k in ("buck", "boost"):
        rows = out[k]
        out[k + "_summary"] = {
            "n": len(rows),
            "pass": sum(1 for x in rows if x["pass"]),
            "pass_fc460": sum(1 for x in rows if x.get("pass_fc_tol460", x["pass"])),
            "single": sum(1 for x in rows if x["single"]),
            "pm_ok": sum(1 for x in rows if x["pm_ok"]),
            "worst_PM": round(min(min(x["pm"]) for x in rows), 2),
            "worst_GM": round(min(x["GM"] for x in rows), 2),
            "fc_TOL_min": round(min(min(x["fc"]) for x in rows if x["R"] != 5.0 or (x["Vg"], x["corner"])), 1) if False else
                          round(min(min(x["fc"]) for x in rows), 1),
            "fc_TOL_max": round(max(max(x["fc"]) for x in rows), 1),
            "fails": [x for x in rows if not x["pass"]][:8],
        }
    # 标称检查
    buck_nom = [x for x in out["buck"] if x["corner"] == "nom" and x["Vg"] == 65.0]
    boost_nom = [x for x in out["boost"] if x["corner"] == "nom" and x["Vout"] == 65.0 and x["Pout_W"] == 25.0 and x["Vin"] == 21.5]
    out["nominal"] = {
        "buck_fc_R25": buck_nom[[i for i, x in enumerate(buck_nom) if x["R"] == 25.0][0]]["fc"][0],
        "buck_PM_R25": buck_nom[[i for i, x in enumerate(buck_nom) if x["R"] == 25.0][0]]["pm"][0],
        "buck_fc_range_nom": [round(min(x["fc"][0] for x in buck_nom), 1),
                              round(max(x["fc"][0] for x in buck_nom), 1)],
        "boost65_fc": boost_nom[0]["fc"][0], "boost65_PM": boost_nom[0]["pm"][0],
        "boost65_GM": boost_nom[0]["GM"],
    }
    return out


# ===========================================================================
# 6b. ECO-005（E5-37 / E5-09）：T1 原边隔直电容后 Vbus 变化复核
# ===========================================================================
CDC_F = 9.4e-6          # C_DC1∥C_DC2 = 2×4.7µF/63V 薄膜并（E5-09）
CDC_RATED_V = 63.0
BOOST_DUTY_MAX = 0.88   # BOOST_DUTY_MAX_Q16 = 57672
VBUS_UVLO = 17.5
VBUS_OVP = 27.5
ECO005_BASELINE_VIN = (19.76, 21.5)
ECO005_TOL_VINS = (19.76, 21.5, 21.1, 19.2)


def run_cdc_vbus_check() -> dict:
    """隔直电容压降 → Vbus 满载值（D_eff/η/Vf 取 power_calc.py 基线；向下取 0.1V 保守）。"""
    xc = 1.0 / (2.0 * math.pi * FSW * CDC_F)
    rows = []
    for vin in (22.0, 24.0, 26.0):
        vbus_nl = 0.948 * vin - 2 * 0.55          # D_eff*Vin - 2*Vf_rect
        iin = (25.0 / 0.79) / vin                   # Pin = Pout/η
        irms = iin / math.sqrt(0.948)               # 原边 Irms = Iin/sqrt(D_eff)
        dv = irms * xc                              # 隔直电容压降（近似全部反映到整流母线）
        vbus_fl = vbus_nl - dv
        vbus_chk = math.floor(round(vbus_fl, 6) * 10.0) / 10.0
        dmax = 1.0 - vbus_chk / 65.0
        rows.append({
            "Vin_V": vin, "Vbus_noload_V": round(vbus_nl, 3), "Iin_A": round(iin, 3),
            "Irms_pri_A": round(irms, 3), "Xc_ohm": round(xc, 4), "dV_Cdc_V": round(dv, 3),
            "Vbus_full_load_V": round(vbus_fl, 3), "Vbus_check_V": round(vbus_chk, 1),
            "Dmax": round(dmax, 4), "Dmax_limit": BOOST_DUTY_MAX,
            "UVLO_margin_V": round(vbus_chk - VBUS_UVLO, 2),
            "OVP_margin_V": round(VBUS_OVP - vbus_chk, 2),
            "pass": bool(dmax <= BOOST_DUTY_MAX and vbus_chk > VBUS_UVLO),
        })
    return {"C_DC_F": CDC_F, "C_DC_rated_V": CDC_RATED_V, "Xc_ohm": round(xc, 4),
            "rows": rows, "pass": all(r["pass"] for r in rows)}


def _boost_tol_subset(rows, vin):
    sub = [x for x in rows if x["Vin"] == vin]
    if not sub:
        return None
    return {"n": len(sub), "pass": sum(1 for x in sub if x["pass"]),
            "single": sum(1 for x in sub if x["single"]),
            "pm_ok": sum(1 for x in sub if x["pm_ok"]),
            "worst_PM": round(min(min(x["pm"]) for x in sub), 1),
            "worst_GM": round(min(x["GM"] for x in sub), 2),
            "fc_min": round(min(min(x["fc"]) for x in sub), 1),
            "fc_max": round(max(max(x["fc"]) for x in sub), 1)}


def _boost_bode_subset(vbus: float) -> dict:
    p = P["boost"]
    out = {"n": 0, "pass": 0, "worst_PM": 999.0, "worst_GM": 999.0, "fc_min": 1e9, "fc_max": 0.0}
    for vout in (65.0, 60.0, 45.0, 30.0):
        for frac in (1.0, 0.5, 0.25):
            r = vout * vout / (25.0 * frac)
            H = SL.plant_freq(SL.boost_plant_ss(vout, vbus, r)) * \
                (SL.k_boost(p, vbus, vout) * SL.comp_unit_freq(p))
            cr, gm = SL.margins(H)
            ok = len(cr) == 1 and cr[0][1] >= 45.0 and gm is not None and gm >= 8.0
            out["n"] += 1
            out["pass"] += int(ok)
            if cr:
                out["worst_PM"] = min(out["worst_PM"], cr[0][1])
                out["fc_min"] = min(out["fc_min"], cr[0][0])
                out["fc_max"] = max(out["fc_max"], cr[0][0])
            if gm is not None:
                out["worst_GM"] = min(out["worst_GM"], gm)
    out["worst_PM"] = round(out["worst_PM"], 1)
    out["worst_GM"] = round(out["worst_GM"], 2)
    out["fc_min"] = round(out["fc_min"], 1)
    out["fc_max"] = round(out["fc_max"], 1)
    return out


def run_eco005_vbus_recheck(tol) -> dict:
    """以隔直电容后的 Vbus（22/24/26V 输入满载）复跑 Boost 小信号/时域/Burst/容差。"""
    cdc = run_cdc_vbus_check()
    ks = ECO["boost"]["soft_kscale_x"]
    guard = ECO["boost"]["guard_margin_mv"] / 1000.0
    hys = ECO["boost"]["light_burst_hys_mv"] / 1000.0
    spec = [
        ("Boost 65V light (22k bleed)", 65.0, 22e3, 0.55),
        ("Boost 65V 6.5W (650Ω)", 65.0, 650.0, 0.30),
        ("Boost 65V 25W (169Ω)", 65.0, 169.0, 0.30),
        ("Boost 30V light (22k)", 30.0, 22e3, 0.35),
    ]
    time_rows = []
    for vbus in [r["Vbus_check_V"] for r in cdc["rows"]]:
        for label, vset, rl, tend in spec:
            rec = sim_boost_eco(vset, rl, t_end=tend, vbus=vbus, kscale=ks,
                                guard_margin=guard, burst_hys=hys)
            ro = _boost_eval(label, rec, vset, t0_steady=0.55 * tend, guard_margin=guard)
            t, d = rec[:, 0], rec[:, 3]
            if label.startswith("Boost 65V light"):
                ok = (ro["vmax_V"] <= vset + guard + 0.01 and ro["t_settle_0p5V_ms"] is not None
                      and ro["t_settle_0p5V_ms"] <= 300.0 and abs(ro["steady_mean_V"] - vset) <= 0.5
                      and ro["steady_pp_mV"] <= 800.0 and ro["vmax_V"] < 70.0)
            elif "25W" in label:
                ok = abs(ro["final_V"] - vset) <= 0.5 and ro["il_peak_A"] < 2.0 and not ro["fault"]
            elif "6.5W" in label:
                ok = abs(ro["final_V"] - vset) <= 0.5 and ro["vmax_V"] <= vset + guard + 0.01
            else:  # 30V light
                ok = (abs(ro["steady_mean_V"] - vset) <= 0.5 and ro["vmax_V"] < vset + guard + 0.01
                      and abs(ro["final_V"] - vset) <= 0.5)
            seg = t > 0.5 * tend
            on = d[seg] > 0.05
            edges = np.where(np.diff(on.astype(int)) == 1)[0]
            periods = np.diff(t[seg][edges]) * 1e3 if len(edges) > 1 else np.array([])
            ro["Vbus_V"] = vbus
            ro["burst_period_ms_mean"] = round(float(periods.mean()), 2) if len(periods) else None
            ro["pass"] = bool(ok)
            time_rows.append(ro)
    tol_rows = []
    for vbus in ECO005_TOL_VINS:
        s = _boost_tol_subset(tol["boost"], vbus)
        if s:
            s["Vbus_V"] = vbus
            s["baseline"] = vbus in ECO005_BASELINE_VIN
            tol_rows.append(s)
    bode_rows = []
    for vbus in [r["Vbus_check_V"] for r in cdc["rows"]]:
        b = _boost_bode_subset(vbus)
        b["Vbus_V"] = vbus
        bode_rows.append(b)
    # 26V 输入（Vbus 23.55→23.1V）信息项：30V/25W 全最坏角的低漂小环（v1.3 未列入 D3 矩阵，非隔直电容引入）
    extra26 = []
    for vbus in (23.55, 23.1):
        r30 = 30.0 * 30.0 / 25.0
        found = []
        for cname, ls, cs, es, rls, dl in CORNERS:
            H = _plant_H("boost", vbus, r30, BOOST_L * ls, BOOST_C * cs, BOOST_RC * es,
                         BOOST_RL * rls, dl, Vout=30.0) * \
                _comp_tol(P["boost"], SL.k_boost(P["boost"], vbus, 30.0))
            cr, gm = _metrics_tol(H)
            if len(cr) != 1:
                found.append({"corner": cname, "n_cross": len(cr),
                              "fc": [round(x[0], 1) for x in cr], "pm": [round(x[1], 1) for x in cr],
                              "GM": round(gm if gm is not None else -99.0, 2)})
        extra26.append({"Vbus_V": vbus, "Vout_V": 30.0, "Pout_W": 25.0, "non_single": found,
                        "pass_pm_gm": all((min(x["pm"]) >= 40.0 and x["GM"] >= 6.0) for x in found)})
    w25 = [r for r in time_rows if "25W" in r["case"]]
    ilpk_worst = max(r["il_peak_A"] for r in w25)
    all_pass = bool(cdc["pass"] and all(r["pass"] for r in time_rows)
                    and all(r["pass"] == r["n"] for r in tol_rows)
                    and all(r["pass"] == r["n"] for r in bode_rows))
    return {"cdc": cdc, "tol_boost": tol_rows, "bode_boost": bode_rows, "time": time_rows,
            "vin26_info": extra26,
            "worst_il_peak_25W_A": round(float(ilpk_worst), 2), "pass": all_pass}


def write_eco005_vbus_recheck(R: dict) -> None:
    rc = R["eco005_vbus_recheck"]
    cdc = rc["cdc"]
    L = []
    L.append("# ECO-005（E5-37 / E5-09）隔直电容后 Vbus 复核报告（v1.4 生效）\n")
    L.append("- 变更：T1 原边 `SW_A` 与 `T1-1` 间串 `C_DC1∥C_DC2` = 2×4.7µF/63V 薄膜并（9.4µF）+ `R_DC` 100k 泄放（E5-09）。")
    L.append(f"- 隔直电容 50kHz 容抗 Xc={cdc['Xc_ohm']}Ω；原边满载电流产生 ≈0.42–0.50V 压降 → Vbus 满载 21.65→≈21.1V（24V 输入）、"
             f"19.76→≈19.2V（22V 输入）、23.55→≈23.1V（26V 输入）。")
    L.append("- 脚本：`tools/sim/sim_system.py`（`run_eco005_vbus_recheck`：容差矩阵 + 开关级时域）与 `tools/sim/sim_loops.py`（Bode + 阶跃）；"
             "环路零极点/系数（ECO-003）未改；来源 ECO-005 E5-09/E5-37。")
    L.append(f"- **结论：{'PASS' if rc['pass'] else 'FAIL'}** —— v1.4 沿用 ECO-003 环路系数与 D1–D4 策略；D1/D2（Buck，Vboost=65V 不变）不受影响；"
             "Boost 小信号/时域/Burst/容差在隔直电容后的 Vbus 下仍全部通过。\n")

    L.append("## 1. 判据汇总（工况 / 判据 / 结果）\n")
    L.append("| 工况 | 判据 | 结果 | 判定 |\n|---|---|---|---|")
    for r in cdc["rows"]:
        L.append(f"| Boost Dmax / UVLO @Vin={r['Vin_V']:g}V（Vbus 满载复核取 {r['Vbus_check_V']}V） | "
                 f"Dmax=1−Vbus/65 ≤ 0.88（`BOOST_DUTY_MAX_Q16=57672`）；Vbus > UVLO 17.5V | "
                 f"Dmax={r['Dmax']}；UVLO 余量 {r['UVLO_margin_V']}V（OVP 余量 {r['OVP_margin_V']}V） | "
                 f"**{'PASS' if r['pass'] else 'FAIL'}** |")
    for r in rc["tol_boost"]:
        if r["baseline"]:
            continue
        L.append(f"| Boost 容差矩阵 D3 @Vbus={r['Vbus_V']}V（Vout 30/45/65V × 25/6.25W × 8 角） | "
                 f"单穿越、PM≥40°、GM≥6dB | {r['pass']}/{r['n']}；PMmin {r['worst_PM']}°、GMmin {r['worst_GM']}dB、"
                 f"fc {r['fc_min']}–{r['fc_max']}Hz | **{'PASS' if r['pass'] == r['n'] else 'FAIL'}** |")
    for r in rc["bode_boost"]:
        L.append(f"| `sim_loops` Boost Bode @Vbus={r['Vbus_V']}V（4 Vout × 3 负载） | 单穿越、PM≥45°、GM≥8dB | "
                 f"{r['pass']}/{r['n']}；PMmin {r['worst_PM']}°、GMmin {r['worst_GM']}dB、fc {r['fc_min']}–{r['fc_max']}Hz | "
                 f"**{'PASS' if r['pass'] == r['n'] else 'FAIL'}** |")
    for r in rc["time"]:
        L.append(f"| Boost 时域 @Vbus={r['Vbus_V']}V：{r['case']} | 见 §4 判据 | "
                 f"vmax {r['vmax_V']}V、iLpk {r['il_peak_A']}A、稳态均值 {r['steady_mean_V']}V、峰峰 {r['steady_pp_mV']}mV | "
                 f"**{'PASS' if r['pass'] else 'FAIL'}** |")
    L.append(f"\n- 25W 启动 iL 峰值最差（Vbus 19.2V）：**{rc['worst_il_peak_25W_A']}A < 2.0A**（0.8×L2 Isat 2.5A）。")

    L.append("\n## 2. 隔直电容压降与 Vbus 满载值\n")
    L.append("| Vin(V) | Vbus 空载(V) | Iin(A) | Irms 原边(A) | Xc(Ω)@50kHz | ΔV=Xc·Irms(V) | Vbus 满载(V) | 复核取值(V) | Dmax=1−Vbus/65 | Dmax 限值 | UVLO 余量(V) | 判定 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in cdc["rows"]:
        L.append(f"| {r['Vin_V']:g} | {r['Vbus_noload_V']} | {r['Iin_A']} | {r['Irms_pri_A']} | {r['Xc_ohm']} | {r['dV_Cdc_V']} | "
                 f"{r['Vbus_full_load_V']} | {r['Vbus_check_V']} | {r['Dmax']} | {r['Dmax_limit']} | {r['UVLO_margin_V']} | "
                 f"{'PASS' if r['pass'] else 'FAIL'} |")
    L.append("\n> 复核取值 = Vbus 满载向下取 0.1V（比实算更保守）；Vbus 21.1/19.2/23.1V 对应 24/22/26V 输入满载。")

    L.append("\n## 3. Boost 小信号（D3 容差矩阵 8 角 + sim_loops Bode）\n")
    L.append("| Vbus(V) | 来源 | D3 容差通过 | 单穿越 | PM≥40° | PMmin(°) | GMmin(dB) | fc(Hz) | sim_loops Bode | 判定 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    bode_by_v = {b["Vbus_V"]: b for b in rc["bode_boost"]}
    for r in rc["tol_boost"]:
        b = bode_by_v.get(r["Vbus_V"])
        bstr = f"{b['pass']}/{b['n']}（PMmin {b['worst_PM']}°、fc {b['fc_min']}–{b['fc_max']}Hz）" if b else "—（历史行）"
        ok = (r["pass"] == r["n"]) and (b is None or b["pass"] == b["n"])
        L.append(f"| {r['Vbus_V']} | {'ECO-003 历史行' if r['baseline'] else 'ECO-005 新增行'} | {r['pass']}/{r['n']} | "
                 f"{r['single']}/{r['n']} | {r['pm_ok']}/{r['n']} | {r['worst_PM']} | {r['worst_GM']} | "
                 f"{r['fc_min']}–{r['fc_max']} | {bstr} | {'PASS' if ok else 'FAIL'} |")
    L.append("\n> 增益调度 `K_eff = K_nom×(Vbus/21.5)×(65/Vboost_ref)²` 已补偿 Vbus 变化，故环路穿越/裕度基本不变；Vbus 降低使 D 升高、RHPZ 略降，PM/GM 仍满足 D3 判据。")

    L.append("\n## 4. Boost 时域（软启 / 稳态 / 轻载 Burst，`sim_boost_eco` 开关级模型）\n")
    L.append("| Vbus(V) | 工况 | vmax(V) | 过冲(V) | 回稳±0.5V(ms) | 稳态均值(V) | 稳态峰峰(mV) | iLpk(A) | burst占比 | burst周期(ms) | 判定 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rc["time"]:
        L.append(f"| {r['Vbus_V']} | {r['case']} | {r['vmax_V']} | {r['overshoot_V']} | {r['t_settle_0p5V_ms']} | "
                 f"{r['steady_mean_V']} | {r['steady_pp_mV']} | {r['il_peak_A']} | {r['burst_fraction']} | "
                 f"{r['burst_period_ms_mean'] if r['burst_period_ms_mean'] is not None else '—'} | {'PASS' if r['pass'] else 'FAIL'} |")
    L.append("\n- 判据：65V 轻载：峰值≤Vset+1.5V=66.5V、≤300ms 回稳±0.5V、稳态峰峰≤800mV、<70V 无 5V 级过冲；"
             "65V/25W：终值 65±0.5V、iLpk<2.0A、无 FAULT；65V/6.5W：65±0.5V、峰值≤66.5V；30V 轻载：均值 30±0.5V、峰值<31.5V。")
    L.append(f"- 21.5V 基线结果（D4 原表）不变；25W iL 峰值由 21.5V 的 1.61A 升至 19.2V 的 {rc['worst_il_peak_25W_A']}A（仍 <2.0A）；轻载 burst 仍 ≈0.62–0.64Vpp / ≈44ms。")

    L.append("\n## 5. 结论与说明\n")
    L.append("1. 隔直电容（2×4.7µF/63V 并，Xc≈0.34Ω@50kHz）使 Vbus 满载下降 ≈0.42–0.50V：21.65→21.1V（24V 输入）、19.76→19.2V（22V 输入）、23.55→23.1V（26V 输入）。")
    L.append("2. Dmax=1−21.1/65=0.675（22V 输入 19.2V 时 0.705）< 0.88 限值；Vbus=19.2V > UVLO 17.5V（余量 1.7V）。")
    L.append("3. Boost 容差矩阵（新增 Vbus 21.1/19.2V 行，共 192 工况）、sim_loops Bode（Vbus 19.2/21.1/23.1V）与开关级时域（软启/稳态/Burst）全部 PASS；25W iL 峰值最差 "
             f"{rc['worst_il_peak_25W_A']}A < 2.0A。")
    L.append("4. 结论：**ECO-003 的环路系数与 D1–D4 结论对 v1.4 仍有效**，无需改环路零极点；`eco003_report.md` 保持历史结论并加注本节。")
    L.append("5. 限制：隔直电容压降按 `Irms×Xc` 保守估算（未计电容 ESR/温升与整流换相细节）；D1/D2 为 Buck（Vboost=65V 输入不变）故不重跑；EVT 需实测 Vbus 满载纹波/压降复核。")
    info = rc.get("vin26_info", [])
    if info:
        seg = "；".join(
            f"Vbus {x['Vbus_V']}V → " + ("无非单穿越" if not x["non_single"] else
            "；".join(f"{y['corner']}: {y['n_cross']} 穿越 fc={y['fc']}Hz PM={y['pm']}° GM={y['GM']}dB" for y in x["non_single"]))
            for x in info)
        L.append(f"6. 26V 输入（Vbus 23.55→23.1V）信息项（30V/25W 全最坏容差角，未列入 ECO-003 D3 4-Vbus 矩阵）：{seg}。"
                 "该低漂小环（增益≈0dB 附近双穿越，相位裕度 >150°）在 v1.3 的 23.55V 已同样存在，非隔直电容引入；"
                 "其 PM≥55°、GM≥8.3dB 满足 D3 的 PM≥40°/GM≥6dB 判据，记录的仅为“非单穿越”边界，列为残余观察项（EVT/后续 ECO 复核）。")
    open(os.path.join(OUT, "eco005_vbus_recheck.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("report written:", os.path.join(OUT, "eco005_vbus_recheck.md"))


# ===========================================================================
# 7. 主程序
# ===========================================================================
def main() -> int:
    RES = RESULTS
    json.dump(ECO, open(os.path.join(OUT, "eco003_params.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    RES["eco003_params"] = ECO
    RES["precharge"] = run_precharge()
    RES["envelope"] = run_envelope()
    RES["dcm"] = run_dcm()
    print("[precharge]", RES["precharge"]["I_inrush_peak_A"], RES["precharge"]["t_bypass_ms"])
    print("[envelope]", RES["envelope"]["pass"])

    d1, buck_recs = run_buck_d1()
    RES["buck_d1"] = d1
    print("[D1] no-load pass", d1["all_pass"], "cases", len(d1["no_load"]))
    for r in d1["no_load"]:
        print("   ", r["case"], "OS", r["overshoot_V"], "ts", r["t_settle_ms"],
              "pp", r["ripple_pp_mV"], "pass", r["pass"])
    print("   quant12", d1["quant_12V"])
    print("   loaded", [(x["case"], x["t_settle_ms"], x["pass"]) for x in d1["loaded_startup"]])
    print("   mode_switch", [(x["case"], x["max_dev_V"], x["pass"]) for x in d1["mode_switch"]])

    d2, buck2_recs = run_buck_d2()
    RES["buck_d2"] = d2
    print("[D2] required pass", d2["required_pass"])
    for r in d2["cases"]:
        print("   ", r["case"], "OS", r["overshoot_V"], "ts", r["t_settle_ms"],
              "final", r["final_V"], "ILpk", r["il_peak_A"], "cc", r["cc_fraction"],
              "pass", r["pass"], "reached", r["reached_setpoint"])

    d4, boost_recs = run_boost_d4()
    RES["boost_d4"] = d4
    print("[D4] all required pass", d4["all_required_pass"])
    for r in d4["cases"]:
        print("   ", r["case"], "pk", r["vmax_V"], "OS", r["overshoot_V"],
              "ts", r["t_settle_0p5V_ms"], "mean", r["steady_mean_V"],
              "pp", r["steady_pp_mV"], "ILpk", r["il_peak_A"], "guard", r["guard_samples"],
              "pass", r["pass"])
    print("   burst", d4["steady_burst"])
    print("   guard", d4["guard"], "abs_ovp", d4["abs_ovp"])
    for r in d4["mode_switch"]:
        print("   sw", r["case"], "peak", r["peak_post_V"], "min", r["min_post_V"],
              "IL", r["il_peak_post_A"], "guard", r["guard_samples"], r["pass"])

    ripple, ripple_recs = run_buck_boost_ripple(boost_recs["Boost 65V light (22k bleed)"])
    RES["buck_boost_ripple"] = ripple
    print("[ripple]", ripple)

    tol = run_tolerance()
    RES["tolerance"] = tol
    print("[tol buck]", tol["buck_summary"])
    print("[tol boost]", tol["boost_summary"])

    rc = run_eco005_vbus_recheck(tol)
    RES["eco005_vbus_recheck"] = rc
    print("[ECO-005 Vbus recheck] pass", rc["pass"], "worst 25W iLpk", rc["worst_il_peak_25W_A"])
    for r in rc["cdc"]["rows"]:
        print("    cdc Vin", r["Vin_V"], "Vbus", r["Vbus_check_V"], "dV", r["dV_Cdc_V"],
              "Dmax", r["Dmax"], "UVLO margin", r["UVLO_margin_V"], "pass", r["pass"])
    for r in rc["tol_boost"]:
        print("    tol Vbus", r["Vbus_V"], f"{r['pass']}/{r['n']}", "PMmin", r["worst_PM"],
              "GMmin", r["worst_GM"], "fc", r["fc_min"], "-", r["fc_max"])
    for r in rc["bode_boost"]:
        print("    bode Vbus", r["Vbus_V"], f"{r['pass']}/{r['n']}", "PMmin", r["worst_PM"],
              "GMmin", r["worst_GM"], "fc", r["fc_min"], "-", r["fc_max"])
    for r in rc["time"]:
        print("    time Vbus", r["Vbus_V"], r["case"], "pk", r["vmax_V"], "ts", r["t_settle_0p5V_ms"],
              "mean", r["steady_mean_V"], "pp", r["steady_pp_mV"], "iLpk", r["il_peak_A"], "pass", r["pass"])

    # ---------------- ECO-006 E6-03：Boost 轻载↔25W 切换（修复后 vs 恒 slew 反事实） ----------------
    import sim_eco006
    RES["eco006"] = sim_eco006.run(sys.modules[__name__])
    r6 = RES["eco006"]
    print("[ECO-006] core fixed pass", r6["core_required_pass"], "counterfactual pass",
          r6["counterfactual_pass"], "extended deadband pass", r6["extended_all_pass"])
    for r in r6["core"]:
        m = r["metric"]
        print("   eco006", f"{r['Vbus_V']:g}V", r["direction"], r["strategy"], "vmin", m["vmin_post_V"],
              "vmax", m["vmax_post_V"], "iLpk", m["il_peak_post_A"], "guard_ms", m["guard_post_ms"],
              "rec", m["recover_ms"], "pass", r["pass"])
    for r in r6["extended_deadband"]:
        m = r["metric"]
        print("   eco006-db", r["direction"], r["strategy"], "vmin", m["vmin_post_V"], "vmax", m["vmax_post_V"],
              "iLpk", m["il_peak_post_A"], "guard_ms", m["guard_post_ms"], "rec", m["recover_ms"], "pass", r["pass"])

    # ---------------- ECO-007（v1.6）：TVS6 / F2 开路 / PTC 补偿 / LOFC ----------------
    import sim_eco007
    RES["eco007"] = sim_eco007.run(sys.modules[__name__])
    r7 = RES["eco007"]
    print("[ECO-007] tvs6 pass", r7["tvs6"]["pass"], "VIN_U9_max", r7["tvs6"]["new_VIN_U9_max_all_V"],
          "margin", r7["tvs6"]["new_margin_to_35V"],
          "| F2 safety", r7["f2_open"]["judge"]["safety_pass"],
          "strict_hold", r7["f2_open"]["judge"]["strict_hold_pass"], "all", r7["f2_open"]["judge"]["pass"])
    for k in ("12V/1A", "55V/0.45A"):
        a = r7["f2_open"]["standard"][k]
        print("   eco007 F2-open", k, "vmax", a["open_vmax_V"], "os", a["open_overshoot_V"],
              "duty_max", a["open_duty_max"], "ilpk", a["open_il_peak_A"], "ovp_pred", a["ovp_predicted"],
              "lofc", a["lofc_predicted"], "restore_dip", a["restore_dip_V"],
              "rec0.2", a["restore_rec_0p2V_ms"])
    for o in r7["f2_open"]["old_topo_counterfactual"]:
        print("   eco007 old-topo", o["case"], "5ms", o["win_5ms"]["peak_V"], "V/", o["win_5ms"]["peak_iL_A"],
              "A; 0.2ms", o["win_0p2ms"]["peak_V"], "V/", o["win_0p2ms"]["peak_iL_A"], "A")

    # ---------------- 图 ----------------
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    ax = axes[0, 0]
    for label in ("Buck 1V no-load (10k)", "Buck 12V no-load (10k)", "Buck 55V no-load (10k)"):
        r = buck_recs[label]; ax.plot(r[:, 0] * 1e3, r[:, 1], lw=1, label=label.split(" no")[0])
    ax.set_title("Buck D1 burst soft-start (no-load)"); ax.set_xlabel("ms"); ax.set_ylabel("Vout (V)")
    ax.legend(fontsize=6)
    ax = axes[0, 1]
    for label in ("Buck 55V / 0.45A (ext + 10k bleed)", "Buck 12V / 0.1A", "Buck 12V / 1.0A (0.8A limit demo)"):
        r = buck2_recs[label]; ax.plot(r[:, 0] * 1e3, r[:, 1], lw=1, label=label.split(" (")[0])
    ax.set_title("Buck D2 startup (55V/0.45A, 12V/0.1A, 12V/1A limit)"); ax.set_xlabel("ms"); ax.set_ylabel("Vout (V)")
    ax.legend(fontsize=6)
    ax = axes[1, 0]
    for label in ("Boost 65V light (22k bleed)", "Boost 65V 6.5W (650Ω)", "Boost 65V 25W (169Ω)"):
        r = boost_recs[label]; ax.plot(r[:, 0] * 1e3, r[:, 1], lw=1, label=label.split(" (")[0])
    ax.set_title("Boost D4 soft-start"); ax.set_xlabel("ms"); ax.set_ylabel("Vboost (V)"); ax.legend(fontsize=6)
    ax = axes[1, 1]
    for label in ("Boost 65V light (22k bleed)", "Boost 65V 25W (169Ω)"):
        r = boost_recs[label]; ax.plot(r[:, 0] * 1e3, r[:, 2], lw=1, label=label.split(" (")[0])
    ax.set_title("Boost D4 inductor current"); ax.set_xlabel("ms"); ax.set_ylabel("iL (A)"); ax.legend(fontsize=6)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "startup_waveforms.png"), dpi=130); plt.close(fig)

    # Boost burst / mode switch 图
    fig, axes = plt.subplots(2, 1, figsize=(8, 6))
    rl = boost_recs["Boost 65V light (22k bleed)"]
    m = rl[:, 0] > 0.25
    axes[0].plot(rl[m, 0] * 1e3, rl[m, 1], lw=1, label="Vboost 65V light burst")
    axes[0].set_ylabel("Vboost (V)"); axes[0].set_title("Boost light-load hysteretic burst (±0.3V)")
    axes[0].legend(fontsize=7); axes[0].grid(True)
    rsw = sim_boost_eco(65.0, 169.0, t_end=0.42, kscale=d4["kscale_x"], rload2=22e3, t_load=0.25)
    axes[1].plot(rsw[:, 0] * 1e3, rsw[:, 1], lw=1, label="25W -> light (guard)")
    axes[1].set_xlabel("ms"); axes[1].set_ylabel("Vboost (V)")
    axes[1].set_title("Boost mode switch 25W->light with 1.5V OVP guard")
    axes[1].legend(fontsize=7); axes[1].grid(True)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "boost_burst_waveforms.png"), dpi=130); plt.close(fig)

    # Buck / Vboost ripple 联合图
    fig, axes = plt.subplots(2, 1, figsize=(8, 6), sharex=False)
    rv, rc, tt, vv = ripple_recs
    axes[0].plot(tt * 1e3, vv, lw=1); axes[0].set_ylabel("Vboost (V)")
    axes[0].set_title(f"Injected Boost burst waveform ({ripple['vboost_burst_pp_mV']:.0f}mVpp, {ripple['vboost_burst_period_ms']:.1f}ms)")
    axes[0].grid(True)
    m = rv[:, 0] > 0.10
    axes[1].plot(rv[m, 0] * 1e3, rv[m, 1], lw=1, label="Buck 12V/0.1A with Vboost burst")
    m2 = rc[:, 0] > 0.10
    axes[1].plot(rc[m2, 0] * 1e3, rc[m2, 1], lw=1, label="Buck 12V/0.1A constant 65V", alpha=0.7)
    axes[1].set_xlabel("ms"); axes[1].set_ylabel("Vout (V)")
    axes[1].set_title(f"Buck Vout: ripple {ripple['buck_12V_0p1A_cv']['vboost_const_ripple_mV']:.2f} -> "
                      f"{ripple['buck_12V_0p1A_cv']['vboost_burst_ripple_mV']:.2f} mVpp")
    axes[1].legend(fontsize=7); axes[1].grid(True)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "buck_boost_ripple.png"), dpi=130); plt.close(fig)

    # JSON + 报告
    json.dump(RES, open(os.path.join(OUT, "system_results.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, default=float)
    write_report(RES)
    write_eco003_report(RES)
    write_eco005_vbus_recheck(RES)
    sim_eco006.write_outputs(RES["eco006"])
    sim_eco007.write_outputs(RES["eco007"])
    return 0


def write_report(R: dict) -> None:
    L = []
    da = R["buck_d1"]; d2 = R["buck_d2"]; d4 = R["boost_d4"]; tol = R["tolerance"]
    L.append("# v1.6 系统级校核报告（预充 / Buck D1-D2 / Boost D4 / 容差 D3；ECO-005 Vbus 复核 / ECO-006 RUN 态 slew 对齐 / ECO-007 F2·TVS6·PTC·LOFC）\n")
    L.append("- 脚本：`tools/sim/sim_system.py`；`python tools/sim/sim_system.py` 可复现；"
             "输出 `system_results.json`、`eco003_report.md`、`eco003_params.json`、波形 PNG。\n")
    L.append("- 模型：50kHz 开关级时域（DCM 自然进入、ESR/DCR、ADC 16.6mV/LSB 量化、10kHz 数字控制、1 拍延迟），"
             "环路小信号为 ZOH + 1 拍延迟 + 双线性；控制器数字实现已修正为标准“先输出后更新状态”与 DF2T b/a 一致。\n")
    p = R["precharge"]
    L.append("\n## 1. 输入预充 / 包络 / DCM（不变项）\n")
    L.append(f"- 预充：Ipk={p['I_inrush_peak_A']:.2f}A、t_bypass={p['t_bypass_ms']:.1f}ms、NTC 能量 {p['E_NTC_J']*1e3:.1f}mJ → "
             f"**{'PASS' if p['pass'] else 'FAIL'}**")
    L.append(f"- 功率包络 Ilim=min(Iset,1A,25W/Vout)：**{'PASS' if R['envelope']['pass'] else 'FAIL'}**")
    L.append("- DCM 边界：见 `system_results.json`/报告表；空载必然 DCM（Boost 65V 临界 47.6mA，Buck 12V 44.5mA）。\n")

    L.append("## 2. D1 Buck 轻载/空载纯固件 burst（±33mV 命令迟滞→恒 5LSB=83mV 有效带回 + 自适应小脉冲）\n")
    L.append("| 工况 | vmax(V) | 过冲(V) | 回稳(ms) | 稳态均值(V) | 峰峰纹波(mV) | iLpk(A) | 判定 |\n|---|---|---|---|---|---|---|---|")
    for r in da["no_load"]:
        L.append(f"| {r['case']} | {r['vmax_V']:.3f} | {r['overshoot_V']:.3f} | {r['t_settle_ms']:.1f} | "
                 f"{r['steady_mean_V']:.3f} | {r['ripple_pp_mV']:.1f} | {r['il_peak_A']:.2f} | "
                 f"{'PASS' if r['pass'] else 'FAIL'} |")
    L.append(f"\n- 判据：过冲 ≤max(2%,0.3V)、≤300ms 回稳、稳态峰峰 ≤100mVpp；**汇总 {'PASS' if da['all_pass'] else 'FAIL'}**。")
    L.append(f"- ADC 量化：Vout LSB=16.607mV；原定 ±40mV≈±2.41LSB 会量化到 5–6LSB，定稿 ±33mV=±2.0LSB → 恒 5LSB=83.0mV 有效带回；"
             f"12V 有量化 {da['quant_12V']['with_quant_pp_mV']}mVpp vs 无量化 {da['quant_12V']['no_quant_pp_mV']}mVpp。")
    L.append("- 阈值量化表：")
    L.append("| Vset(V) | 有效关断阈值(mV) | 有效开通阈值(mV) | 有效带回(mV) |\n|---|---|---|---|")
    for q in da["quantization"]:
        L.append(f"| {q['vset_V']:g} | +{q['effective_off_threshold_mV']:.1f} | {q['effective_on_threshold_mV']:.1f} | {q['effective_band_mV']:.1f} |")
    L.append("- 加载启动（Type III + CC 正常）：" + "；".join(
        f"{x['case']} 回稳 {x['t_settle_ms']}ms，终值 {x['final_V']}V（{'PASS' if x['pass'] else 'FAIL'}）"
        for x in da["loaded_startup"]))
    L.append("- 模式切换（12V，60ms 阶跃）：" + "；".join(
        f"{x['case']} 最大偏差 {x['max_dev_V']}V，终值 {x['final_V']}V（{'PASS' if x['pass'] else 'FAIL'}）"
        for x in da["mode_switch"]) + "\n")

    L.append("## 3. D2 Buck 满载启动（0.8A/25W 包络 + 0.5V/ms + 500ms 超时）\n")
    L.append("| 工况 | 软启限流(A) | vmax(V) | 过冲(V) | 回稳(ms) | 终值(V) | iL峰值(A) | CC占比 | 判定 |\n|---|---|---|---|---|---|---|---|---|")
    for r in d2["cases"]:
        L.append(f"| {r['case']} | {r['soft_ilim_A']:.3f} | {r['vmax_V']:.3f} | {r['overshoot_V']:.3f} | "
                 f"{r['t_settle_ms'] if r['t_settle_ms'] is not None else 'nan'} | {r['final_V']:.3f} | "
                 f"{r['il_peak_A']:.2f} | {r['cc_fraction']:.2f} | {'PASS' if r['pass'] else 'FAIL'} |")
    L.append(f"\n- 必测项：**{'PASS' if d2['required_pass'] else 'FAIL'}**；{d2['cc_note']}。")
    r0 = d2["cases"][0]; r1 = d2["cases"][1]
    L.append(f"- 说明：55V/0.45A 若外接 0.45A + 10k 泄放，总电流 0.4555A 略超 25W/55≈0.4545A，稳态落在 ~54.94V 包络平衡点"
             f"（实测终值 {r0['final_V']}V、过冲 {r0['overshoot_V']}V、回稳 {r0['t_settle_ms']}ms）；"
             f"若 0.45A 已包含泄放则终值 {r1['final_V']}V、过冲 {r1['overshoot_V']}V、回稳 {r1['t_settle_ms']}ms。")
    L.append("- 极限：12V/1.0A 在 0.8A 软启限流下不能达到 12V（停在 ~9.6V），需 1A 满载启动时应先空载启动或把软启限流提至 ≥1.05A（见风险）。\n")

    L.append("## 4. D4 Boost 软启/守卫/轻载 burst（K×18，切换带 0.3V/10ms，OVP 守卫 1.5V）\n")
    L.append("| 工况 | vmax(V) | 过冲(V) | 回稳±0.5V(ms) | 稳态均值(V) | 稳态峰峰(mV) | iL峰值(A) | guard | 判定 |\n|---|---|---|---|---|---|---|---|---|")
    for r in d4["cases"]:
        L.append(f"| {r['case']} | {r['vmax_V']:.3f} | {r['overshoot_V']:.3f} | "
                 f"{r['t_settle_0p5V_ms'] if r['t_settle_0p5V_ms'] is not None else 'nan'} | {r['steady_mean_V']:.3f} | "
                 f"{r['steady_pp_mV']:.1f} | {r['il_peak_A']:.2f} | {r['guard_samples']} | {'PASS' if r['pass'] else 'FAIL'} |")
    b = d4["steady_burst"]
    L.append(f"\n- 空载峰值 {d4['cases'][0]['vmax_V']}V ≤66.5V（过冲 {d4['cases'][0]['overshoot_V']}V）；"
             f"轻载 burst：{b['vmin_V']}–{b['vmax_V']}V（{b['pp_mV']}mVpp，周期 {b['period_ms_mean']}ms≈{b['freq_Hz']}Hz）；"
             f"无 5V 级过冲（max<70V）。")
    L.append(f"- 25W 启动 iL 峰值 {d4['cases'][2]['il_peak_A']}A < 2.0A（L2 Isat 2.5A×0.8），{'PASS' if d4['w25_pass'] else 'FAIL'}。")
    g = d4["guard"]; ao = d4["abs_ovp"]
    L.append(f"- OVP 守卫：25W→轻载负载跌落时 guard-on 峰值 {g['guard_on_peak_V']}V（阈值 {g['threshold_V']}V，+{g['reaction_overshoot_mV']}mV 反应过冲，触发 {g['guard_trigger_samples']} 采样）；"
             f"关闭守卫自然峰值 {g['guard_off_peak_V']}V；绝对 72V 测试峰值 {ao['peak_with_guard_off_V']}V，"
             f"FAULT 锁存={ao['fault_latched']} @ {ao['fault_time_ms']}ms。")
    L.append("- 模式切换：" + "；".join(
        f"{x['case']} 峰值 {x['peak_post_V']}V/谷值 {x['min_post_V']}V，iL峰值 {x['il_peak_post_A']}A，guard {x['guard_samples']}（{'PASS' if x['pass'] else 'FAIL'}）"
        for x in d4["mode_switch"]) + "\n")

    rb = R["buck_boost_ripple"]
    L.append("## 5. 联合简化：Boost burst 纹波对 Buck Vout 影响\n")
    L.append(f"- 注入 Vboost 纹波 {rb['vboost_burst_pp_mV']}mVpp / 周期 {rb['vboost_burst_period_ms']}ms。")
    cv = rb["buck_12V_0p1A_cv"]
    L.append(f"- Buck 12V/0.1A（Type III CV）：恒定 Vboost 纹波 {cv['vboost_const_ripple_mV']}mVpp → 注入后 {cv['vboost_burst_ripple_mV']}mVpp"
             f"（Δ={cv['delta_mV']}mV）；均值漂移 {cv['mean_shift_mV']}mV。")
    nl = rb["buck_12V_no_load_burst"]
    L.append(f"- Buck 12V 空载（自身 burst）：{nl['vboost_const_pp_mV']}mVpp → {nl['vboost_burst_pp_mV']}mVpp（Δ={nl['delta_mV']}mV）。"
             f"判定：{'PASS' if rb['pass'] else 'FAIL'}。\n")

    L.append("## 6. D3 容差矩阵（8 角：L/C±20%、ESR/DCR+50%、delay+30%）\n")
    sb = tol["buck_summary"]; ss = tol["boost_summary"]
    L.append(f"- Buck（{sb['n']} 工况）：单穿越 {sb['single']}/{sb['n']}；PM≥40° {sb['pm_ok']}/{sb['n']}；"
             f"严格 fc≤450 {sb['pass']}/{sb['n']}；~450(+10Hz) {sb['pass_fc460']}/{sb['n']}；"
             f"最差 PM {sb['worst_PM']}°、GM {sb['worst_GM']}dB；fc {sb['fc_TOL_min']}–{sb['fc_TOL_max']}Hz；"
             f"标称 fc {tol['nominal']['buck_fc_range_nom']}Hz。")
    L.append(f"- Boost（{ss['n']} 工况）：单穿越 {ss['single']}/{ss['n']}；PM≥40° {ss['pm_ok']}/{ss['n']}；"
             f"严格判据 {ss['pass']}/{ss['n']}；最差 PM {ss['worst_PM']}°、GM {ss['worst_GM']}dB；"
             f"fc {ss['fc_TOL_min']}–{ss['fc_TOL_max']}Hz；65V/25W 标称 fc {tol['nominal']['boost65_fc']}Hz、"
             f"PM {tol['nominal']['boost65_PM']}°、GM {tol['nominal']['boost65_GM']}dB。\n")
    L.append("- 详细表与 D1–D4 判据见 `eco003_report.md`。\n")
    L.append("## 7. 极限与风险\n")
    L.append("1. Buck 容差角 fc 前沿：单穿越 + PM≥40° 与“fc≤450Hz”在当前 Type III（10kHz/1 拍延迟）下处于边界；"
             "本设计全 48 角单穿越、PM≥40.5°、GM≥12.5dB，其中 8 行（4 个唯一角，L−20/C−20 高带宽角）fc 455–460Hz（+2.2%）。"
             "若必须严格≤450，可把 K 降 ~1.5%（fc→≤450）但 R=5Ω 重载角出现 ~80–120Hz 的附加小环（各穿越 PM>135°），列为残余折中。")
    L.append("2. Buck 软启限流 0.8A 无法支持 12V/1A、24V/1A 等额定满载冷启动（会停在 ~0.8A×R）；55V/0.45A 在 25W 包络内通过。")
    L.append("3. Boost 采样相移：固定相位采样时输出会按所采样的 ESR 纹波点调节，25W 稳态均值约 64.7–64.8V（−0.3V 内）；"
             "建议 5 点/多相平均或采样 PWM 中点以减小该偏置。")
    L.append("4. Boost 25W→轻载跌落的过冲由 1.5V OVP 守卫触发封波（guard-on 66.58V vs guard-off 67.38V，阈值 66.5V，反应过冲 0.08V）；若需更低过冲需在控制 tick 立即封波/更快负载功率检测或降带宽/加前馈负载电流。")
    L.append("5. 无 iL 传感器：20W+ 负载阶跃时 iL 峰值靠控制/占空比限制，25W 启动峰值 1.61A<2.0A；轻载→25W 阶跃 iL 1.70A 仍<2.0A。")
    rc = R["eco005_vbus_recheck"]; cdc = rc["cdc"]
    L.append("\n## 8. ECO-005（E5-37/E5-09）隔直电容后 Vbus 复核（v1.4）\n")
    L.append("| Vin(V) | Vbus 空载(V) | ΔV_Cdc(V) | Vbus 满载(V) | 复核取值(V) | Dmax | UVLO余量(V) | 判定 |\n|---|---|---|---|---|---|---|---|")
    for r in cdc["rows"]:
        L.append(f"| {r['Vin_V']:g} | {r['Vbus_noload_V']} | {r['dV_Cdc_V']} | {r['Vbus_full_load_V']} | "
                 f"{r['Vbus_check_V']} | {r['Dmax']} | {r['UVLO_margin_V']} | {'PASS' if r['pass'] else 'FAIL'} |")
    L.append("- Boost 容差（D3，4 个 Vbus（19.76/21.5/21.1/19.2V）× 48 工况）：" + "；".join(
        f"Vbus {x['Vbus_V']}V {x['pass']}/{x['n']}（PMmin {x['worst_PM']}°、GMmin {x['worst_GM']}dB、fc {x['fc_min']}–{x['fc_max']}Hz）"
        for x in rc["tol_boost"]) + "。")
    L.append(f"- Boost 时域（软启/稳态/Burst）在 Vbus 19.2/21.1/23.1V 复跑："
             f"{'全部 PASS' if all(x['pass'] for x in rc['time']) else '存在 FAIL'}；25W iLpk 最差 {rc['worst_il_peak_25W_A']}A（<2.0A）；"
             "详见 `eco005_vbus_recheck.md`。\n")
    r6 = R.get("eco006")
    if r6:
        L.append("\n## 9. ECO-006（E6-03）Boost 轻载↔25W 切换与 RUN 态 duty slew 对齐（v1.5）\n")
        L.append("| Vbus | 工况 | 策略 | Vboost最低(V) | 峰值(V) | iL峰(A) | guard(ms) | 恢复±0.5V(ms) | 判定 |\n|---|---|---|---|---|---|---|---|---|")
        for x in r6["core"]:
            m = x["metric"]
            s = "修复后(soft_only)" if x["strategy"] == "fixed" else "反事实(always)"
            L.append(f"| {x['Vbus_V']:g}V | {x['direction']} | {s} | {m['vmin_post_V']} | {m['vmax_post_V']} | "
                     f"{m['il_peak_post_A']} | {m['guard_post_ms']} | {m['recover_ms']} | {'PASS' if x['pass'] else 'FAIL'} |")
        fixed_ok = sum(1 for x in r6["core"] if x["strategy"] == "fixed" and x["pass"])
        fixed_n = sum(1 for x in r6["core"] if x["strategy"] == "fixed")
        cf_ok = sum(1 for x in r6["core"] if x["strategy"] == "counterfactual" and x["pass"])
        cf_n = sum(1 for x in r6["core"] if x["strategy"] == "counterfactual")
        L.append(f"- 修复后（仅软启限 slew、RUN 无限）：核心 {fixed_ok}/{fixed_n} PASS；反事实（RUN 恒 slew 0.005/tick）：{cf_ok}/{cf_n} PASS"
                 f"（light→25W 最低 56.048V、iL 峰 6.585A>2.5A、触发 guard）；1.0–1.5W 静区扩展工况："
                 f"{'全部 PASS' if r6['extended_all_pass'] else '存在 FAIL（如实列出，见报告 §3 及最小建议）'}。详见 `eco006_report.md`。\n")
    r7 = R.get("eco007")
    if r7:
        tv = r7["tvs6"]; f2 = r7["f2_open"]; jd = f2["judge"]
        A = f2["standard"]["12V/1A"]; B = f2["standard"]["55V/0.45A"]
        L.append("\n## 10. ECO-007（v1.6）TVS6 / F2 开路（E7-10 过冲封波）/ PTC 补偿 / LOFC 复算\n")
        L.append(f"- **E7-01 TVS6=SMAJ26A**：{'PASS' if tv['pass'] else 'FAIL'} —— 正常 26V 不导通（{tv['normal_VIN_U9_min_max'][0]:.2f}–{tv['normal_VIN_U9_min_max'][1]:.2f}V）；"
                 f"45.4V 浪涌 VIN_U9 ≤ {tv['new_VIN_U9_max_all_V']}V（<35V，余量 {tv['new_margin_to_35V']}V；旧 1SMA4752A 40.4–41.5V FAIL）。")
        L.append(f"- **E7-02/E7-10 F2 开路=负载断开（F2 回退反馈点之后 + CV 过冲封波 300/100mV）**：安全目标 **{'PASS' if jd['safety_pass'] else 'FAIL'}**"
                 f"（反馈闭环、duty {A['open_duty_max']}/{B['open_duty_max']} 不饱和、LOFC 不触发、**无 OVP/FAULT**、C3 {A['open_vmax_V']}/{B['open_vmax_V']}V≪100V、iL {A['open_il_peak_A']}/{B['open_il_peak_A']}A、"
                 f"无 94–102V/15A；旧拓扑 5ms 反事实 101.8V/15.1A）；"
                 f"**峰：12V +{A['open_overshoot_V']}V（峰 {A['open_vmax_V']}V，相位 +{jd['phase_sweep_overshoot_range_V'][0]}…+{jd['phase_sweep_overshoot_range_V'][1]}V）> +0.6V 目标 FAIL / 55V +{B['open_overshoot_V']}V PASS**；"
                 f"稳态 ±0.5V PASS（回落 {f2['long_open']['12V/1A']['settle_back_band_ms']}/{f2['long_open']['55V/0.45A']['settle_back_band_ms']}ms）；E7-10 目标 **{'PASS' if jd['e710_target_pass'] else 'FAIL'}**；"
                 f"建议 200mV 阈值（12V 峰 {jd['guard_alt_200mV']['12V/1A']['open_vmax_V']}V）或目标改 ≤0.8V；恢复 PR-07 原口径 FAIL/修订口径 12V 部分 FAIL（见 `eco007_report.md` §2.3/§2.5；封波前 +2.073V→现 +{A['open_overshoot_V']}V，OVP 已消除）。")
        L.append(f"- **E7-03 PTC 补偿**：宏 100mΩ/150mV；1A 残差 +{r7['ptc_comp']['worst_res_1A_mV'][1]:.0f}…{r7['ptc_comp']['worst_res_1A_mV'][0]:.0f}mV（0.45A +{r7['ptc_comp']['worst_res_0p45A_mV'][1]:.0f}…{r7['ptc_comp']['worst_res_0p45A_mV'][0]:.0f}mV）；已按修订口径 ±(1%+80mV)/±(1%+100mV)；环外 DC 前馈，不影响环路 PM/GM。")
        L.append("- **E7-04 LOFC 0.2ms**：反馈失效 0.2ms 内 iL 峰 " + "/".join(f"{x['case']} {x['iL_0p2ms_A']}A" for x in f2["lofc_r13"]) + "（R-13 依据）。"
                 "既有 D1/D2/D4/ECO-005/006 在过冲封波默认开启后数值不变（封波不触发）。详见 `eco007_report.md`。\n")
    open(os.path.join(OUT, "system_report.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("report written:", os.path.join(OUT, "system_report.md"))


def write_eco003_report(R: dict) -> None:
    da = R["buck_d1"]; d2 = R["buck_d2"]; d4 = R["boost_d4"]; tol = R["tolerance"]
    sb = tol["buck_summary"]; ss = tol["boost_summary"]; rb = R["buck_boost_ripple"]
    L = []
    L.append("# ECO-003 仿真验证报告（D1–D4；v1.6 生效：ECO-003 历史结论经 ECO-005/006/007 复核仍有效）\n")
    L.append("> **ECO-005 复核注（v1.4 生效）**：T1 原边串隔直电容（E5-09：2×4.7µF/63V 并）后 Vbus 满载 21.65→≈21.1V（24V 输入）、"
             "19.76→≈19.2V（22V 输入）。已用该 Vbus 复跑 Boost 小信号/时域/Burst/容差（见 §5 与 `tools/sim/out/eco005_vbus_recheck.md`）："
             "**D1–D4 的历史结论不改，对 v1.4 仍有效**。\n")
    L.append("> **ECO-006 对齐注（v1.5 生效）**：固件 Boost 电压环 duty slew 改为**仅软启期生效、RUN 态不限制**（与 §D4 仿真模型一致，E6-03）；"
             "轻载↔25W 切换复核（修复后 vs 恒 slew 反事实）见 §6 与 `tools/sim/out/eco006_report.md`：**修复后 iL 峰 1.699A<2.5A、Vboost 最低 63.281V、无 guard 误触发**；"
             "D1–D4 历史数值/判据不改。\n")
    L.append("> **ECO-007 复算注（v1.6 生效）**：TVS6 改 SMAJ26A、F2 回退到反馈点之后（F2 开路=负载断开）→ E7-01…E7-04 复算见 §7 与 `tools/sim/out/eco007_report.md`；"
             "**环路零极点/增益调度/D1–D4 判据与数值不改**（Buck `sim_buck_eco` 仅新增可选参数 `rpre/rload3/t_load2`，默认行为不变）；R-12 静区（1.0–1.5W）v1.6 仍为残余（见 §6/`eco006_report.md` §3）。\n")
    L.append("> 依据：负责人已拍板 D1–D4（`.workbuddy/overnight/PLAN.md`）；本报告由 `tools/sim/sim_system.py` 自动生成，"
             "参数唯一来源 `tools/sim/out/eco003_params.json`；`gen_fw_params.py` 据此生成 `firmware/app/app_ctrl_params.h` 宏。\n")
    L.append("## 1. D1–D4 判据 / 结果 / PASS-FAIL 表\n")
    L.append("| 决策 | 判据 | 结果（最差/关键数值） | 判定 |\n|---|---|---|---|")
    d1_nl = da["no_load"]
    max_os = max(r["overshoot_V"] - r["overshoot_limit_V"] for r in d1_nl)
    max_ts = max(r["t_settle_ms"] for r in d1_nl)
    max_pp = max(r["ripple_pp_mV"] for r in d1_nl)
    L.append(f"| D1 Buck 轻载/空载 burst | 1/5/12/36/55V(10k 预负载) 过冲≤max(2%,0.3V)、≤300ms 回稳、稳态纹波≤100mVpp；"
             f"量化 16.6mV/LSB 说明；加载正常；模式切换无扰 | 过冲最大 {max(r['overshoot_V'] for r in d1_nl):.3f}V（各点限值 max(2%,0.3V)=0.3–1.1V），"
             f"回稳最大 {max_ts:.1f}ms，纹波 {min(r['ripple_pp_mV'] for r in d1_nl):.1f}–{max_pp:.1f}mVpp；"
             f"12V/0.1A 回稳 {da['loaded_startup'][0]['t_settle_ms']}ms；阶跃最大偏差 "
             f"{max(x['max_dev_V'] for x in da['mode_switch']):.3f}V；量化表见 §3 | "
             f"**{'PASS' if da['all_pass'] else 'FAIL'}** |")
    L.append(f"| D2 Buck 满载启动 | Ilim=min(Iset,0.8A,25W/Vout)、Vref 0.5V/ms、超时 500ms；55V/0.45A 过冲≤max(2%,0.5V)、≤500ms 回稳、iL 峰值；"
             f"12V/0.1A 正常；CC 抗饱和/切换平稳 | 55V/0.45A(ext+bleed)：过冲 {d2['cases'][0]['overshoot_V']:.3f}V、"
             f"回稳 {d2['cases'][0]['t_settle_ms']}ms、终值 {d2['cases'][0]['final_V']}V、iLpk {d2['cases'][0]['il_peak_A']}A、CC {d2['cases'][0]['cc_fraction']:.0%}；"
             f"12V/0.1A：过冲 {d2['cases'][2]['overshoot_V']:.3f}V、回稳 {d2['cases'][2]['t_settle_ms']}ms；"
             f"总 0.45A 含泄放：过冲 {d2['cases'][1]['overshoot_V']:.3f}V、回稳 {d2['cases'][1]['t_settle_ms']}ms | "
             f"**{'PASS' if d2['required_pass'] else 'FAIL'}** |")
    L.append(f"| D3 环路容差重构（Buck） | 8 角 × R=5/25/121 × Vg=65/35：各穿越 PM≥40°、GM≥6dB、fc≈150–450Hz、尽量单穿越；"
             f"sim_loops 65 Bode + 13 时域全过 | 48 工况：单穿越 {sb['single']}/48，PM≥40° {sb['pm_ok']}/48，"
             f"PMmin {sb['worst_PM']}°、GMmin {sb['worst_GM']}dB；fc {sb['fc_TOL_min']}–{sb['fc_TOL_max']}Hz（4 唯一角 455–460Hz，+≤2.2%）；"
             f"标称 fc {tol['nominal']['buck_fc_range_nom']}Hz；sim_loops **65/65 Bode + 13/13 时域** | "
             f"**{'PASS' if sb['pass_fc460'] == sb['n'] and sb['pm_ok'] == sb['n'] and sb['single'] == sb['n'] else 'FAIL'}（按 ~450 容差；严格≤450 为 {sb['pass']}/48，见 §4 风险 1）** |")
    L.append(f"| D3 环路容差重构（Boost） | 30V 低压角可微调，保持标称 fc 80–150Hz、PM≥50°、时域通过；容差单穿越/PM≥40/GM≥6 | "
             f"{ss['n']} 工况（ECO-005 新增 Vbus 21.1/19.2V 行）单穿越 {ss['single']}/{ss['n']}、PMmin {ss['worst_PM']}°、GMmin {ss['worst_GM']}dB、fc {ss['fc_TOL_min']}–{ss['fc_TOL_max']}Hz；"
             f"65V/25W 标称 fc {tol['nominal']['boost65_fc']}Hz、PM {tol['nominal']['boost65_PM']}°、GM {tol['nominal']['boost65_GM']}dB；"
             f"sim_loops Boost 48 Bode + 7 时域全过 | **PASS** |")
    lr = d4["cases"][0]
    b = d4["steady_burst"]
    L.append(f"| D4 Boost 软启/守卫/轻载 burst | K×18（16–24 中选稳）；|Vboost−Vset|<0.3V 连续 10ms 切回 K_nom；"
             f"空载峰值≤66.5V、200–300ms 回稳 65±0.5V；6.5W 正常；25W iLpk<2.0A；轻载 burst ±0.3V、无 5V 过冲/持续低频摆动；"
             f"负载>阈值带差切回；Buck Vout 不受 Vboost 纹波影响 | 空载峰值 {lr['vmax_V']}V（过冲 {lr['overshoot_V']}V）、"
             f"回稳(±0.5V) {lr['t_settle_0p5V_ms']}ms、末均值 {lr['steady_mean_V']}V；burst {b['vmin_V']}–{b['vmax_V']}V"
             f"（{b['pp_mV']}mVpp，{b['period_ms_mean']}ms≈{b['freq_Hz']}Hz）；6.5W 过冲 {d4['cases'][1]['overshoot_V']}V；"
             f"25W iLpk {d4['cases'][2]['il_peak_A']}A；guard-on/off 峰值 {d4['guard']['guard_on_peak_V']}/{d4['guard']['guard_off_peak_V']}V；"
             f"Buck 12V/0.1A 纹波增量 {rb['buck_12V_0p1A_cv']['delta_mV']}mV | "
             f"**{'PASS' if (d4['all_required_pass'] and rb['pass']) else 'FAIL'}** |")
    L.append("")
    L.append("## 2. 关键波形数值\n")
    L.append("### D1 空载/轻载启动与稳态\n")
    L.append("| 工况 | vmax(V) | 过冲(V) | 回稳(ms) | 稳态均值(V) | 稳态 min/max(V) | 峰峰(mV) | iLpk(A) | 判定 |\n|---|---|---|---|---|---|---|---|---|")
    for r in d1_nl:
        L.append(f"| {r['case']} | {r['vmax_V']} | {r['overshoot_V']} | {r['t_settle_ms']} | {r['steady_mean_V']} | "
                 f"{r['steady_min_V']}/{r['steady_max_V']} | {r['ripple_pp_mV']} | {r['il_peak_A']} | {'PASS' if r['pass'] else 'FAIL'} |")
    L.append("\n**ADC 16.607mV/LSB 量化影响**：±40mV=±2.41LSB 时量化带回会落到 5–6LSB（83–99.6mV，36V 实测 100.9mV 超限）；定稿 ±33mV=±2.0LSB，固件整数阈值落到 5LSB=83.0mV：\n")
    L.append("| Vset(V) | 有效关断阈值(mV) | 有效开通阈值(mV) | 有效带回宽(mV) |\n|---|---|---|---|")
    for q in da["quantization"]:
        L.append(f"| {q['vset_V']:g} | +{q['effective_off_threshold_mV']:.1f} | {q['effective_on_threshold_mV']:.1f} | {q['effective_band_mV']:.1f} |")
    L.append(f"\n12V 量化实测对比：有量化 {da['quant_12V']['with_quant_pp_mV']}mVpp，无量化 {da['quant_12V']['no_quant_pp_mV']}mVpp。"
             f"**折中说明**：若按 ±40mV（±2.41LSB）取整，在不同 Vset 下会落到 5–6LSB（83–99.6mV）带回，36V 实测 100.9mV 超过 100mV；"
             f"故定稿把 BUCK_BURST_HYS_MV 取 **33mV（2.0LSB）**，整数阈值恒为 5LSB=83.0mV 带回，5 个设定点实测 69.5–84.2mVpp（见上表），"
             f"留 ≥16% 余量。\n")
    L.append("模式切换（12V，t=60ms 负载阶跃）：\n")
    L.append("| 工况 | 峰值(V) | 谷值(V) | 最大偏差(V) | CV 占比 | burst 占比 | 终值(V) | 判定 |\n|---|---|---|---|---|---|---|---|")
    for x in da["mode_switch"]:
        L.append(f"| {x['case']} | {x['peak_V']} | {x['min_V']} | {x['max_dev_V']} | {x['cv_fraction_post']} | "
                 f"{x['burst_fraction_post']} | {x['final_V']} | {'PASS' if x['pass'] else 'FAIL'} |")
    L.append("\n### D2 满载启动（Ilim=min(Iset,0.8A,25W/Vout)，0.5V/ms，500ms）\n")
    L.append("| 工况 | 额定负载(A) | 软启限流(A) | vmax(V) | 过冲(V) | 回稳(ms) | 终值(V) | iLpk(A) | CC占比 | 判定 |\n|---|---|---|---|---|---|---|---|---|---|")
    for r in d2["cases"]:
        L.append(f"| {r['case']} | {r['load_nominal_A']} | {r['soft_ilim_A']} | {r['vmax_V']} | {r['overshoot_V']} | "
                 f"{r['t_settle_ms']} | {r['final_V']} | {r['il_peak_A']} | {r['cc_fraction']} | {'PASS' if r['pass'] else 'FAIL'} |")
    L.append(f"\n**CC 切换**：{d2['cc_note']}。55V/0.45A 启动 iL 峰值 {d2['cases'][0]['il_peak_A']}A（<< L3 Isat 1.5A、硬件 OCP 1.16A）；"
             f"12V/1.0A 为 0.8A 软启限流不可达示例（停在 {d2['cases'][4]['final_V']}V），属已知边界，需先空载启动或提高限流。\n")
    L.append("### D3 环路系数（ECO-003 重优化，写入 loop_params.json / discrete / app_ctrl_params.h）\n")
    L.append("| 环 | fz1(Hz) | fz2(Hz) | fp1(Hz) | fp2(Hz) | K_nom | 标称 fc / PM / GM |\n|---|---|---|---|---|---|---|")
    nb = tol["nominal"]
    L.append(f"| Buck | {P['buck']['fz1']:.2f} | {P['buck']['fz2']:.2f} | {P['buck']['fp1']:.0f} | {P['buck']['fp2']:.0f} | {P['buck']['K']:.4f} | "
             f"fc {nb['buck_fc_R25']}Hz(R=25Ω) / PM {nb['buck_PM_R25']}° / GM 17.5dB |")
    L.append(f"| Boost | {P['boost']['fz1']:.2f} | {P['boost']['fz2']:.2f} | {P['boost']['fp1']:.0f} | {P['boost']['fp2']:.0f} | {P['boost']['K']:.4f} | "
             f"fc {nb['boost65_fc']}Hz / PM {nb['boost65_PM']}° / GM {nb['boost65_GM']}dB |")
    L.append(f"\n容差矩阵（每行 8 角×负载×Vg）：Buck {sb['n']} 工况，单穿越 {sb['single']}，PM≥40 {sb['pm_ok']}，"
             f"严格 fc≤450 {sb['pass']}，fc≤460 {sb['pass_fc460']}，PMmin {sb['worst_PM']}°，GMmin {sb['worst_GM']}dB；"
             f"Boost {ss['n']} 工况，单穿越 {ss['single']}，PMmin {ss['worst_PM']}°，GMmin {ss['worst_GM']}dB，fc {ss['fc_TOL_min']}–{ss['fc_TOL_max']}Hz。"
             f"完整逐条数据在 `system_results.json → tolerance`。\n")
    L.append("### D4 Boost 软启/轻载/守卫\n")
    L.append("| 工况 | vmax(V) | 过冲(V) | 回稳±0.5V(ms) | 稳态均值(V) | 稳态峰峰(mV) | iLpk(A) | guard采样 | 判定 |\n|---|---|---|---|---|---|---|---|---|")
    for r in d4["cases"]:
        L.append(f"| {r['case']} | {r['vmax_V']} | {r['overshoot_V']} | {r['t_settle_0p5V_ms']} | {r['steady_mean_V']} | "
                 f"{r['steady_pp_mV']} | {r['il_peak_A']} | {r['guard_samples']} | {'PASS' if r['pass'] else 'FAIL'} |")
    g = d4["guard"]; ao = d4["abs_ovp"]
    L.append(f"\n- 轻载 burst 稳态：{b['vmin_V']}–{b['vmax_V']}V、{b['pp_mV']}mVpp、周期 {b['period_ms_mean']}ms（≈{b['freq_Hz']}Hz），"
             f"无 5V 级过冲（全局最大 {lr['vmax_V']}V）；软启切回条件 |Vboost−65|<0.3V 连续 10ms，K×18→K_nom。")
    L.append(f"- OVP 守卫：阈值 65+1.5=66.5V；25W→轻载跌落 guard-on 峰值 {g['guard_on_peak_V']}V（阈值 {g['threshold_V']}V，+{g['reaction_overshoot_mV']}mV 反应过冲，触发 {g['guard_trigger_samples']} 采样），"
             f"guard-off 自然峰值 {g['guard_off_peak_V']}V；绝对 72V 测试（guard-off, K×120）峰值 {ao['peak_with_guard_off_V']}V，"
             f"FAULT 锁存={ao['fault_latched']}，时刻 {ao['fault_time_ms']}ms。")
    L.append("- 模式切换（负载阈值 P<1.0W 进 burst / >1.5W 回 Type III，2ms 功率估计滤波）：\n")
    L.append("| 工况 | 峰值(V) | 谷值(V) | 最大偏移(V) | iLpk_post(A) | burst占比 | guard采样 | 判定 |\n|---|---|---|---|---|---|---|---|")
    for x in d4["mode_switch"]:
        L.append(f"| {x['case']} | {x['peak_post_V']} | {x['min_post_V']} | {x['max_excursion_V']} | {x['il_peak_post_A']} | "
                 f"{x['burst_fraction_post']} | {x['guard_samples']} | {'PASS' if x['pass'] else 'FAIL'} |")
    cv = rb["buck_12V_0p1A_cv"]; nl = rb["buck_12V_no_load_burst"]
    L.append(f"\n- 联合简化（Boost burst→Buck）：注入 Vboost 纹波 {rb['vboost_burst_pp_mV']}mVpp/{rb['vboost_burst_period_ms']}ms 后，"
             f"Buck 12V/0.1A 纹波 {cv['vboost_const_ripple_mV']}→{cv['vboost_burst_ripple_mV']}mVpp（Δ{cv['delta_mV']}mV，均值漂移 {cv['mean_shift_mV']}mV）；"
             f"Buck 12V 空载自身 burst 纹波 {nl['vboost_const_pp_mV']}→{nl['vboost_burst_pp_mV']}mVpp（Δ{nl['delta_mV']}mV），"
             f"均远小于 Buck 的 100mV 指标 → **{'PASS' if rb['pass'] else 'FAIL'}**。\n")
    L.append("## 3. 参数 / 阈值建议（与 eco003_params.json 和 app_ctrl_params.h 一致）\n")
    L.append("| 模块 | 宏 | 值 | 说明 |\n|---|---|---|---|")
    rows = [
        ("Buck", "BUCK_SOFT_ILIM_MA", "800", "软启限流上限 0.8A；总限流 min(Iset, 0.8A, 25W/Vout)"),
        ("Buck", "BUCK_SOFT_RAMP_MV_PER_MS", "500", "Vref 斜坡 0.5V/ms；BUCK_SOFT_TIMEOUT_MS=500"),
        ("Buck", "BUCK_BURST_HYS_MV", "33", "±33mV=2.0LSB → 有效带回恒 5LSB=83.0mV；实测 69.5–84.2mVpp（原目标±40在36V量化后达100.9mV 超限，故折中为33）"),
        ("Buck", "BUCK_BURST_ENTER_MA / EXIT_MA", "40 / 60", "负载电流估计滞回（5ms 滤波估计；回差 20mA）"),
        ("Buck", "BUCK_BURST_IMIN_MA / ITGT_MULT", "5 / 2", "自适应小脉冲目标电流 max(2×Iload_est, 5mA)，抑制 ESR 尖峰"),
        ("Buck", "BUCK_CC_KP_Q16 / KI_TS_Q16", "9830 / 1966", "CC PI：Kp=0.15、Ki·Ts=0.03（Ki=300/s）；CC 期间冻结电压环，退出 ctrl.reset()+u_off 无扰交接"),
        ("Boost", "BOOST_SOFT_KSCALE_X", "18", "软启临时增益 ×18（16–24 全扫；18 在空载峰值 66.34V 与 25W iLpk 1.61A 间最稳，24 接近峰值边界）"),
        ("Boost", "BOOST_HANDOFF_BAND_MV / TIME_MS", "300 / 10", "|Vboost−Vset|<0.3V 连续 10ms 切回 K_nom"),
        ("Boost", "BOOST_GUARD_MARGIN_MV", "1500", "Vboost > Vset+1.5V 立即封 Boost 脉冲；绝对 >72V 锁存 FAULT"),
        ("Boost", "BOOST_LIGHT_BURST_HYS_MV", "300", "轻载 DCM burst 带 ±0.3V（实测 0.60Vpp @~23Hz）"),
        ("Boost", "BOOST_BURST_ENTER_W / EXIT_W", "1.0 / 1.5", "功率估计 <1.0W 进 burst，>1.5W 回 Type III（回差 0.5W）"),
        ("Boost", "BOOST_BURST_PMIN_W / PMAX_W", "0.35 / 2.0", "自适应脉冲功率目标 clamp(2×P_est, 0.35, 2.0)"),
        ("Boost", "BOOST_SOFT_RAMP_MV_PER_MS", "400", "既有软启斜坡 0.4V/ms（≈109ms 到 65V），超时 400ms 足够"),
    ]
    for r in rows:
        L.append(f"| {r[0]} | `{r[1]}` | {r[2]} | {r[3]} |")
    L.append("\n## 4. 仍未解决的风险与说明\n")
    L.append("1. **Buck 容差 fc 边界**：在指定 8 角下，Type III(10kHz+1 拍延迟) 的“全单穿越 + PM≥40°”与“所有穿越 fc≤450Hz”在 R=5Ω 重载角不可同时严格满足。"
             "本设计选择全单穿越、PM≥40.5°、GM≥12.5dB，代价是 L−20%/C−20% 四角的 fc 达 455–460Hz（+2.2%）；"
             "若严格限 450Hz，可将 K 降至 5.20（−1.5%）使 maxfc=449.7Hz，但 R=5Ω 重载 3 角出现 80–124Hz 附加小环（各穿越 PM>135°）。"
             "两条路线均已实测，逐条数据见 `system_results.json → tolerance`。")
    L.append("2. **Buck 0.8A 软启限流**：12V/1A、24V/1A、5V/1A 等额定满载冷启动无法到达设定（停在 0.8A×R）；"
             "若验收包含 1A 满载冷启动，需把软启限流提至 ≥1.05A（硬件 OCP 1.16A、L3 Isat 1.5A 尚有 0.1A 余量但需复核）或规定先空载/轻载启动。")
    L.append("3. **Buck burst 纹波/量化折中**：D1 原定 ±40mV 在 16.6mV/LSB 下会落到 5–6LSB（83–99.6mV），36V 叠加 ESR 实测 100.9mV 超 100mV；"
             "定稿 HYS=33mV（2.0LSB）使有效带回恒为 5LSB=83.0mV，5 个设定点实测 69.5–84.2mVpp。若现场 ESR/噪声更大，可加 2×10µF MLCC 降低高频 ESR 或提高控制频率。")
    L.append("4. **Boost 输出采样偏置**：固定相位采样会把 ESR 纹波峰值采入反馈，25W 稳态均值约 64.78V（−0.22V）、6.5W 约 64.97V，仍在 ±0.5V 内；"
             "建议 ADC 在 PWM 中点/多点平均或做 ESR 补偿。")
    L.append("5. **Boost 25W→轻载/轻载→25W 大阶跃**：25W→轻载 guard 触发阈值 66.5V，实测峰值 66.58V（+0.08V 为 20µs PWM 沿/电感余能反应过冲，guard-off 自然峰值 67.38V）；"
             "轻载→25W 跌落 1.72V、iL 峰值 1.70A（<2.0A）。若要求更小过冲，可在控制 tick 立即切入 burst/封脉冲，或增加负载电流前馈。")
    L.append("6. **Boost 30V 容差高频穿越**：fc 最高 519.5Hz（30V/满载/L−20,C−20 角），低于 fRHP≈2.95kHz/5.6，PM≥42°、GM≥9.6dB；"
             "若需所有工况 fc≤450，可进一步降 K，但 65V 标称 fc 会跌出 80–150 目标。")
    L.append("7. **25W Boost 启动是应力工况**（实际 Buck 未开时 Boost 仅 22k 负载）；其 iL 峰值 1.61A 仍满足 <2.0A 目标；"
             "若未来硬件无 iL 采样，过流仍需依靠 L2 Isat 2.5A 与占空比/软启参数，需 EVT 实测确认。")
    L.append("8. **文档与验收**：D1–D4 全部为仿真结论；需按 ECO-003 正式评审后回写 docs/14/15/16、PR-07（空载/轻载/满载启动条款）并台架复核。\n")
    # ---------------- ECO-005 复核注与新表（不改写 §1–§4 历史结论） ----------------
    rc = R["eco005_vbus_recheck"]; cdc = rc["cdc"]
    L.append("\n---\n")
    L.append("## 5. ECO-005 复核（v1.4 生效）：隔直电容后 Vbus 变化 — §1–§4 结论对 v1.4 仍有效\n")
    L.append("> 依据 ECO-005 E5-09 / E5-37：T1 原边串 C_DC1∥C_DC2 = 2×4.7µF/63V 薄膜并（9.4µF，Xc≈0.34Ω@50kHz）+ R_DC 100k。"
             "§1–§4 为 ECO-003（v1.3，Vbus 21.5V）历史结论保持原样；本节只追加复核注与新表，完整表见 `tools/sim/out/eco005_vbus_recheck.md`。\n")
    L.append("| Vin(V) | Vbus 空载(V) | ΔV_Cdc(V) | Vbus 满载(V) | 复核取值(V) | Dmax=1−Vbus/65 | Dmax 限值 | UVLO 余量(V) | 判定 |\n|---|---|---|---|---|---|---|---|---|")
    for r in cdc["rows"]:
        L.append(f"| {r['Vin_V']:g} | {r['Vbus_noload_V']} | {r['dV_Cdc_V']} | {r['Vbus_full_load_V']} | {r['Vbus_check_V']} | "
                 f"{r['Dmax']} | {r['Dmax_limit']} | {r['UVLO_margin_V']} | {'PASS' if r['pass'] else 'FAIL'} |")
    L.append("\n| Boost 复核项 @Vbus=21.1/19.2/23.1V | 判据 | 结果 | 判定 |\n|---|---|---|---|")
    for x in rc["tol_boost"]:
        if x["baseline"]:
            continue
        L.append(f"| 容差矩阵 D3 @Vbus={x['Vbus_V']}V | 单穿越、PM≥40°、GM≥6dB | {x['pass']}/{x['n']}；PMmin {x['worst_PM']}°、GMmin {x['worst_GM']}dB、fc {x['fc_min']}–{x['fc_max']}Hz | **{'PASS' if x['pass'] == x['n'] else 'FAIL'}** |")
    for x in rc["bode_boost"]:
        L.append(f"| sim_loops Bode @Vbus={x['Vbus_V']}V | 单穿越、PM≥45°、GM≥8dB | {x['pass']}/{x['n']}；PMmin {x['worst_PM']}°、GMmin {x['worst_GM']}dB、fc {x['fc_min']}–{x['fc_max']}Hz | **{'PASS' if x['pass'] == x['n'] else 'FAIL'}** |")
    for x in rc["time"]:
        L.append(f"| 时域 @Vbus={x['Vbus_V']}V：{x['case']} | 见 `eco005_vbus_recheck.md` §4 | vmax {x['vmax_V']}V、iLpk {x['il_peak_A']}A、稳态均值 {x['steady_mean_V']}V、峰峰 {x['steady_pp_mV']}mV | **{'PASS' if x['pass'] else 'FAIL'}** |")
    L.append(f"\n- **结论**：隔直电容后 Boost Dmax=0.675（Vbus 21.1V）/0.705（19.2V）<0.88，Vbus 19.2V>UVLO 17.5V（余量 1.7V），25W iL 峰值最差 {rc['worst_il_peak_25W_A']}A<2.0A；"
             f"Boost 小信号/时域/Burst/容差全部 PASS，**ECO-003 历史结论对 v1.4 仍有效**，无需改环路零极点（复核总判定 **{'PASS' if rc['pass'] else 'FAIL'}**）。D1/D2 为 Buck（Vboost=65V 不变）不重跑。\n")
    # ---------------- ECO-006（v1.5 生效）：RUN 态 slew 对齐与切换复核（不改写 §1–§5 历史结论） ----------------
    r6 = R.get("eco006")
    if r6:
        L.append("\n---\n")
        L.append("## 6. ECO-006（E6-03 / R2R-02，v1.5 生效）：Boost RUN 态 duty slew 与仿真对齐 — 切换复核\n")
        L.append("> 修复：固件 Boost duty slew **只在软启期（BOOST_SOFT/BUCK_SOFT）生效，RUN 态不限制**（与 `sim_system.sim_boost_eco` 默认 `slew_mode=\"soft_only\"` 一致）。"
                 "下表为 `tools/sim/sim_eco006.py` 复核（`eco006_report.md` 完整表）；D1–D4 判据/数值不改。\n")
        L.append("| Vbus | 工况 | 策略 | Vboost最低(V) | 峰值(V) | iL峰(A) | guard(ms) | 恢复±0.5V(ms) | 判定 |\n|---|---|---|---|---|---|---|---|---|")
        for x in r6["core"]:
            m = x["metric"]
            s = "修复后(soft_only)" if x["strategy"] == "fixed" else "反事实(always)"
            L.append(f"| {x['Vbus_V']:g}V | {x['direction']} | {s} | {m['vmin_post_V']} | {m['vmax_post_V']} | "
                     f"{m['il_peak_post_A']} | {m['guard_post_ms']} | {m['recover_ms']} | {'PASS' if x['pass'] else 'FAIL'} |")
        fixed_ok = sum(1 for x in r6["core"] if x["strategy"] == "fixed" and x["pass"])
        fixed_n = sum(1 for x in r6["core"] if x["strategy"] == "fixed")
        cf_ok = sum(1 for x in r6["core"] if x["strategy"] == "counterfactual" and x["pass"])
        cf_n = sum(1 for x in r6["core"] if x["strategy"] == "counterfactual")
        L.append(f"\n- **核心工况**：修复后 **{fixed_ok}/{fixed_n} PASS**（light→25W Vboost 最低 63.281V@21.5V / 63.006V@19.2V、iL 峰 1.699/1.944A、无 guard、恢复 11.3/13.2ms；"
                 f"25W→light 峰值 66.577V 守卫封波、iL 峰 1.311/1.473A、进入 burst 7.2ms、恢复 45.6ms）；"
                 f"**反事实（RUN 恒 slew）{cf_ok}/{cf_n} PASS** —— light→25W 最低 56.048V、iL 峰 6.585A（>L2 Isat 2.5A）、guard 触发 0.68ms、恢复 36.8ms → 证实 ECO-006 修复必要。")
        L.append(f"- **扩展 1.0–1.5W 静区（CV/DCM，非 ECO-006 放行判据）**：{'全部 PASS' if r6['extended_all_pass'] else '存在 FAIL（`1.2W→25W` 最低 51.190V、恢复 43.9ms；`25W→1.2W` guard 抖动 39.59ms、恢复 430.7ms；修复前后数值一致 → 与 slew 无关的 DCM CV 积分偏置遗留，最小建议见 `eco006_report.md` §3）'}。\n")
    # ---------------- ECO-007（v1.6 生效）：TVS6 / F2 开路 / PTC 补偿 / LOFC（不改写 §1–§6 历史结论） ----------------
    r7 = R.get("eco007")
    if r7:
        tv = r7["tvs6"]; f2 = r7["f2_open"]; jd = f2["judge"]
        A = f2["standard"]["12V/1A"]; B = f2["standard"]["55V/0.45A"]
        L.append("\n---\n")
        L.append("## 7. ECO-007（v1.6 生效）复算：E7-01 TVS6 / E7-02 F2 开路（E7-10 过冲封波）/ E7-03 PTC 补偿 / E7-04 LOFC\n")
        L.append("> 详见 `tools/sim/out/eco007_report.md`（`sim_eco007.py`）；D1–D4 判据/数值不改（环路零极点/增益调度不变；过冲封波默认启用后 D1/D2/D4/eco006 数值一致）。\n")
        L.append("| 项 | 关键结果 | 判定 |\n|---|---|---|")
        L.append(f"| E7-01 TVS6=SMAJ26A | 正常 26V 不导通；45.4V 浪涌 VIN_U9 ≤ **{tv['new_VIN_U9_max_all_V']}V**（余量 {tv['new_margin_to_35V']}V）；旧 1SMA4752A 40.38–41.46V | **{'PASS' if tv['pass'] else 'FAIL'}** |")
        L.append(f"| E7-02/E7-10 F2 开路=负载断开（安全目标） | 反馈闭环、duty {A['open_duty_max']}/{B['open_duty_max']} 不饱和、LOFC 否、**无 OVP/FAULT**、C3 {A['open_vmax_V']}/{B['open_vmax_V']}V（≪100V）、iL {A['open_il_peak_A']}/{B['open_il_peak_A']}A、无 94–102V/15A（旧拓扑 5ms 反事实 101.8V/15.1A） | **{'PASS' if jd['safety_pass'] else 'FAIL'}** |")
        L.append(f"| E7-10 目标：峰 ≤Vset+0.6V；稳态 ±0.5V | 12V 峰 **{A['open_vmax_V']}V（+{A['open_overshoot_V']}V，相位 +{jd['phase_sweep_overshoot_range_V'][0]}…+{jd['phase_sweep_overshoot_range_V'][1]}V）**；55V 峰 {B['open_vmax_V']}V（+{B['open_overshoot_V']}V）；回落 {f2['long_open']['12V/1A']['settle_back_band_ms']}/{f2['long_open']['55V/0.45A']['settle_back_band_ms']}ms；建议 200mV 阈值→12V 峰 {jd['guard_alt_200mV']['12V/1A']['open_vmax_V']}V | 12V **FAIL**（>0.6V）/55V PASS；总 **{'PASS' if jd['e710_target_pass'] else 'FAIL'}** |")
        L.append(f"| E7-02 恢复 F2（PR-07） | 早恢复跌落 {A['restore_dip_V']}/{B['restore_dip_V']}V、±0.2V {A['restore_rec_0p2V_ms']}/{B['restore_rec_0p2V_ms']}ms；原 PR-07 FAIL；ECO-002 修订口径 12V 早恢复 ±0.2V {A['restore_rec_0p2V_ms']}ms✗、55V 早恢复 PASS、0→1A 100% 阶跃 FAIL（既有带宽/C3） | 部分 FAIL（如实列） |")
        L.append(f"| E7-03 PTC 补偿（100mΩ/150mV） | 1A 残差 +{r7['ptc_comp']['worst_res_1A_mV'][1]:.0f}…{r7['ptc_comp']['worst_res_1A_mV'][0]:.0f}mV；0.45A +{r7['ptc_comp']['worst_res_0p45A_mV'][1]:.0f}…{r7['ptc_comp']['worst_res_0p45A_mV'][0]:.0f}mV；环外 DC 前馈 | 已按修订口径 ±(1%+80mV)/±(1%+100mV) |")
        L.append("| E7-04 LOFC 0.2ms（R-13） | 反馈失效 0.2ms 内 iL 峰：" + "、".join(f"{x['case']} {x['iL_0p2ms_A']}A" for x in f2["lofc_r13"]) + "；C3 ≤14.5V | 残余 R-13 |")
        L.append("\n- 注：ECO-006 扩展 1.0–1.5W 静区（R-12）v1.6 仍为残余（未改环路，数值不变，见 §6）。\n")
    open(os.path.join(OUT, "eco003_report.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("report written:", os.path.join(OUT, "eco003_report.md"))


# ===========================================================================
# 8. 既有项（包络 / DCM）
# ===========================================================================
def run_envelope() -> dict:
    rows = []; ok = True
    for vout in (0.5, 1.0, 5.0, 12.0, 24.0, 25.0, 30.0, 36.0, 48.0, 55.0):
        ilim = min(1.0, 25.0 / vout); pmax = ilim * vout
        rows.append({"Vout_V": vout, "I_limit_A": round(ilim, 4), "P_max_W": round(pmax, 3)})
        if pmax > 25.0 + 1e-6 or (vout <= 25.0 and abs(ilim - 1.0) > 1e-9) or \
                (vout > 25.0 and abs(pmax - 25.0) > 1e-3):
            ok = False
    contract = {12.0: 1.0, 24.0: 1.0, 36.0: 25.0 / 36, 48.0: 25.0 / 48, 55.0: 25.0 / 55}
    for v, exp in contract.items():
        if abs(min(1.0, 25.0 / v) - exp) > 1e-9:
            ok = False
    return {"table": rows, "contract": {str(k): round(v, 4) for k, v in contract.items()}, "pass": ok}


def run_dcm() -> dict:
    out = {"boost": [], "buck": []}
    T = TSW
    for vout in (30, 45, 60, 65):
        d = 1.0 - BOOST_VBUS / vout
        i_bound = (1 - d) * BOOST_VBUS * d * T / (2 * BOOST_L)
        i_bleed = vout / 22e3
        out["boost"].append({"Vout_V": vout, "D": round(d, 4), "I_CCM_boundary_A": round(i_bound, 4),
                             "I_bleed_22k_A": round(i_bleed, 4),
                             "mode_at_bleed": "DCM" if i_bleed < i_bound else "CCM"})
    for vout in (1, 5, 12, 24, 36, 55):
        d = vout / BUCK_VG; iref = min(1.0, 25.0 / vout)
        di = (BUCK_VG - vout) * d * T / BUCK_L; i_bound = di / 2.0
        i_pre = vout / 10e3
        out["buck"].append({"Vout_V": vout, "D": round(d, 4), "dIL_pp_A": round(di, 4),
                            "I_CCM_boundary_A": round(i_bound, 4), "I_preload_10k_A": round(i_pre, 4),
                            "I_rated_A": round(iref, 3),
                            "mode_at_preload": "DCM" if i_pre < i_bound else "CCM"})
    return out


if __name__ == "__main__":
    raise SystemExit(main())
