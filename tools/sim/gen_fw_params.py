#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_fw_params.py -- 由 ECO-003 环路参数 + 阈值生成固件参数头文件

输入：tools/sim/out/loop_params_discrete.json（由 sim_loops.py 生成）
      tools/sim/out/eco003_params.json（由 sim_system.py 生成，ECO-003 D1–D4 阈值）
输出：firmware/app/app_ctrl_params.h
特性：确定性输出（无时间戳）、Q31 系数 + K_nom(Q16) + 全部阈值常量。
      ECO-017（docs/ECO/ECO-017.md §2.2）：POUT_MAX_MW=14000（14W 连续/15W 短时）、
      BUCK_SOFT_ILIM_MA=1000（1.0A，仍受 Iset 与 14W/Vout 约束）。
用法：python tools/sim/gen_fw_params.py
"""
from __future__ import annotations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUTDIR = REPO / "tools" / "sim" / "out"
DISC = OUTDIR / "loop_params_discrete.json"
ECO_PATH = OUTDIR / "eco003_params.json"
OUT = REPO / "firmware" / "app" / "app_ctrl_params.h"
Q31 = 1 << 31

# ECO-017（docs/ECO/ECO-017.md §2.2）冻结的固件常量：
#   - 连续功率包络 16W -> 14W（15W 短时；P5：22V/Lm_min 峰流 2.86A=77% Isat）
#   - Buck 软启限流上限 0.8A -> 1.0A（12V/1A、5V/1A 冷启，R-03 关闭）
# 注：tools/sim/out/eco003_params.json 仍按 ECO-003 语义记录 "soft_ilim_ma": 800
#     （由 sim_system.py 写出）；ECO-017 已冻结提高至 1.0A，故这里用常量，不随其回退。
POUT_MAX_MW = 14000        # mW，14W 连续（ECO-017 覆盖 ECO-014 的 16000）
BUCK_SOFT_ILIM_MA = 1000   # mA，1.0A 软启限流上限（ECO-017 覆盖 ECO-003 的 800）


def q31(x: float) -> int:
    v = int(round(x * Q31))
    return max(-(1 << 31), min((1 << 31) - 1, v))


def fmt_arr(name, vals, ctype="int32_t"):
    body = ", ".join(f"{v}" for v in vals)
    return f"static const {ctype} {name}[{len(vals)}] = {{ {body} }};"


def main() -> int:
    d = json.loads(DISC.read_text(encoding="utf-8"))
    eco = json.loads(ECO_PATH.read_text(encoding="utf-8")) if ECO_PATH.exists() else {}
    eb = eco.get("buck", {})
    ebo = eco.get("boost", {})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    L = []
    L.append("/**")
    L.append(" * @file app_ctrl_params.h")
    L.append(" * @brief 电源控制参数（由 tools/sim/gen_fw_params.py 自动生成，请勿手改）")
    L.append(" * @details ECO-015 基线 v1.6 + ECO-012：Vbus 参考 21.5V（VBUS_K_SCHED_REF_MV=21500，实际 Vbus 21.2V）、L3 2.0mH；其余环路系数/阈值沿用 ECO-003/005/006/007。")
    L.append(" *          - ECO-014/ECO-017（方案A 单管反激，R-23/P5）：功率包络 POUT_MAX_MW=14000（14W 连续/15W 短时），I_limit=min(Iset,1A,14W/Vout)。")
    L.append(" *          - 电压环：10kHz 数字 Type III（双线性离散，Ts=100us，含 1 拍延迟整定）。")
    L.append(" *          - 系数 b/a 为单位增益离散系数（Q31）；实际增益 = K_eff × 误差，先乘再入环。")
    L.append(" *          - ECO-003/ECO-017：Buck 轻载 burst/滞回、软启限流上限 1.0A（ECO-017 由 0.8A 提高）、Boost 增益×18 软启+OVP 守卫+轻载 burst。")
    L.append(" */")
    L.append("#ifndef APP_CTRL_PARAMS_H")
    L.append("#define APP_CTRL_PARAMS_H")
    L.append("")
    L.append("#include <stdint.h>")
    L.append("")
    L.append("/* ---------- 采样/控制时间基准 ---------- */")
    L.append("#define CTRL_TS_US              100u      /**< 控制周期 10kHz */")
    L.append("#define PWM_FSW_HZ              50000u    /**< TIM1 开关频率 50kHz */")
    L.append("#define ADC_OVERSAMPLE          5u        /**< 每 100us 平均 5 组 50kHz 采样 */")
    L.append("")
    L.append("/* ---------- 规格与保护阈值 ---------- */")
    L.append("#define VOUT_MIN_MV             500u      /**< 0.5V（ECO-001 E2） */")
    L.append("#define VOUT_MAX_MV             55000u    /**< 55.0V */")
    L.append("#define VOUT_SET_STEP_MV        100u      /**< 设定步进 0.1V */")
    L.append("#define ISET_MAX_MA             1000u     /**< 1.00A */")
    L.append(f"#define POUT_MAX_MW             {POUT_MAX_MW}u    /**< 14W 连续包络（ECO-017：0.5–55V/1A/14W，15W 短时；P5 22V/Lm_min 峰流 2.86A=77% Isat） */")
    L.append("#define VBOOST_SET_MIN_MV       30000u    /**< 30V */")
    L.append("#define VBOOST_SET_MAX_MV       65000u    /**< 65V */")
    L.append("#define VBOOST_DEFAULT_MV       65000u")
    L.append("#define VBOOST_INTERLOCK_MV     3000u     /**< Vboost_set >= Vout_set + 3V */")
    L.append("#define OCP_HW_THRESHOLD_MA     1160u     /**< 0.05Ω×50×2.9V = 1.16A（LM393→BKIN） */")
    L.append("#define OCP_SW_TRIP_MA          1250u     /**< 软件异常兜底 1.25A 持续 5ms */")
    L.append("#define VOUT_OVP_MARGIN_MV      2000u     /**< Vout > min(Vset+2V, 58V)，连续 2 次 */")
    L.append("#define VOUT_OVP_ABS_MV         58000u")
    L.append("#define VBOOST_OVP_ABS_MV       72000u    /**< 绝对 72V 连续 3 次 → FAULT（ECO-003 保留） */")
    L.append("#define VBOOST_OVP_MARGIN_MV    3000u")
    L.append("#define VBUS_UVLO_MV            17500u    /**< 连续 10 次（1ms） */")
    L.append("#define VBUS_OVP_MV             27500u")
    L.append("#define IN_FLT_MS               1u        /**< Vbus UVLO/OVP 滤波 10 次×100us */")
    L.append("")
    L.append("/* ---------- 预充 / 软启动（ECO-001 E11；ECO-003 修订项见下） ---------- */")
    L.append("#define PRECHARGE_TARGET_MV     18000u    /**< Vbus≥18V */")
    L.append("#define PRECHARGE_STABLE_MS     20u")
    L.append("#define PRECHARGE_TIMEOUT_MS    300u")
    L.append("#define BYPASS_SETTLE_MS        20u")
    L.append("#define BOOST_SOFT_RAMP_MV_PER_MS   400u  /**< 0.4V/ms，约 109ms 到 65V */")
    L.append("#define BUCK_SOFT_RAMP_MV_PER_MS    250u  /**< ECO-021：0.25V/ms（原 ECO-003 D2 0.5V/ms）抑制启动过冲 */")
    L.append("#define BUCK_SET_RAMP_MV_PER_MS     500u  /**< RUN 内设定斜坡 0.5V/ms */")
    L.append("#define VBOOST_SET_RAMP_MV_PER_MS   100u  /**< RUN 内 VB 斜坡 0.1V/ms */")
    L.append(f"#define BUCK_SOFT_ILIM_MA       {BUCK_SOFT_ILIM_MA}u      /**< ECO-003 D2 + ECO-017：软启限流上限 1.0A（12V/5V 1A 冷启，R-03 关闭）；总限流 min(Iset, 1A, 14W/Vout) */")
    L.append(f"#define BUCK_SOFT_TIMEOUT_MS    {int(eb.get('soft_timeout_ms', 500))}u")
    L.append("#define BOOST_SOFT_TIMEOUT_MS   400u")
    L.append("")
    L.append("/* ---------- 增益调度（Q16，整数运算） ---------- */")
    L.append("/* Buck: K_eff = K_nom * (65V / Vboost_meas) */")
    L.append("/* Boost: K_eff = K_nom * (Vbus_meas / 21.5V) * (65V / Vboost_ref)^2  (ECO-015: T1 POE40Q, Vbus 21.2V) */")
    L.append("#define BUCK_K_NOM_Q16          " + str(int(round(d["buck"]["K_nom"] * 65536))) + "u")
    L.append("#define BOOST_K_NOM_Q16         " + str(int(round(d["boost"]["K_nom"] * 65536))) + "u")
    L.append("#define VBUCK_K_SCHED_REF_MV    65000u")
    L.append("#define VBUS_K_SCHED_REF_MV     21500u    /**< ECO-015: Boost 增益调度参考 Vbus 21.5V（实际 Vbus 21.2V，T1 POE40Q-24ED） */")
    L.append("")
    L.append("/* ---------- Type III 离散系数（单位增益 K=1；Q31，b0..b3 / a1..a3，a0=1） ---------- */")
    L.append("/* 复用方式：err_scaled = K_eff * (Vref - Vout) [Q16 V] -> biquad_step_q31 -> duty 修正 [Q16] */")
    for nm, key in (("BUCK", "buck"), ("BOOST", "boost")):
        p = d[key]
        b = p["b_unit_K"]; a = p["a_unit_K"]
        L.append(f"/* {nm}: fz1={p['fz1_Hz']:.2f}Hz fz2={p['fz2_Hz']:.2f}Hz fp1={p['fp1_Hz']:.1f}Hz fp2={p['fp2_Hz']:.1f}Hz */")
        L.append(fmt_arr(f"APP_{nm}_B_Q31", [q31(x) for x in b]))
        L.append(fmt_arr(f"APP_{nm}_A_Q31", [q31(x) for x in a[:4]]))
    L.append("")
    L.append("/* ---------- 占空比限幅 / 变化率（docs/15 §4.3） ---------- */")
    L.append("#define BUCK_DUTY_MAX_Q16       62259      /* 0.95 */")
    L.append("#define BOOST_DUTY_MAX_Q16      57672      /* 0.88 */")
    L.append("#define BUCK_DUTY_SLEW_Q16      1311       /* 0.02 / 100us */")
    L.append("#define BOOST_DUTY_SLEW_Q16     328        /* 0.005 / 100us */")
    L.append("#define BUCK_MIN_PULSE_NS       100u")
    L.append("")
    L.append("/* ==========================================================================")
    L.append(" * ECO-003（v1.6 生效沿用；ECO-005/ECO-006/ECO-007 未改参数）策略参数 —— 与 tools/sim/out/eco003_params.json 一致")
    L.append(" * 参数/阈值以 ECO-003 生效文本为准（ECO-005/006/007 复核 v1.6 有效）；本块供固件实现与评审使用。")
    L.append(" * ========================================================================== */")
    L.append("/* ---- D1 Buck 轻载/空载纯固件 burst ---- */")
    L.append(f"#define BUCK_BURST_HYS_MV       {int(eb.get('burst_hys_mv', 33))}u      /**< ±33mV=2.0LSB → 有效带回恒 5LSB=83.0mV（±40 量化后达 99.6–100.9mV 超限，折中取 33） */")
    L.append(f"#define BUCK_BURST_ENTER_MA     {int(eb.get('burst_enter_ma', 40))}u      /**< 轻载估计电流<40mA 进 burst */")
    L.append(f"#define BUCK_BURST_EXIT_MA      {int(eb.get('burst_exit_ma', 60))}u      /**< >60mA 切回 Type III（回差 20mA） */")
    L.append(f"#define BUCK_BURST_IMIN_MA      {int(eb.get('burst_imin_ma', 5))}u       /**< 自适应小脉冲目标下限 5mA */")
    L.append(f"#define BUCK_BURST_ITGT_MULT    {int(eb.get('burst_itgt_mult', 2))}u        /**< 目标电流 = max(N×Iload_est, IMIN) */")
    L.append(f"#define BUCK_BURST_LOAD_TAU_MS  {int(eb.get('burst_load_tau_ms', 5))}u        /**< 负载电流估计 EMA τ（与 C·dV/dt 补偿同 τ） */")
    L.append("/* D2 Buck 满载启动 / CC 抗饱和 */")
    L.append(f"#define BUCK_CC_KP_Q16          {int(eb.get('cc_kp_q16', 9830))}     /**< CC PI Kp=0.15 */")
    L.append(f"#define BUCK_CC_KI_TS_Q16       {int(eb.get('cc_ki_ts_q16', 1966))}     /**< CC PI Ki·Ts=0.03（增量式：d += Kp·Δe + KiTs·e） */")
    L.append("/* 软启：Vref 0.5V/ms、超时 500ms；Ilim=min(Iset,1.0A,14W/Vout)（ECO-017）。CC 期间冻结电压环；退出时 ctrl 清零并置 u_off=d_i-d_ff 无扰交接 */")
    L.append("/* ---- D4 Boost 软启/守卫/轻载 burst ---- */")
    L.append(f"#define BOOST_SOFT_KSCALE_X     {int(ebo.get('soft_kscale_x', 18))}u       /**< 软启期间增益 ×18（参考冻结 65V），|Vboost−Vset|<0.3V 连续10ms 切回 */")
    L.append(f"#define BOOST_SOFT_KSCALE_Q16   ({int(ebo.get('soft_kscale_x', 18))}*65536)  /**< 同值 Q16（如需定点乘法） */")
    L.append(f"#define BOOST_HANDOFF_BAND_MV   {int(ebo.get('soft_handoff_band_mv', 300))}u     /**< 软启切回 K_nom 的 |Vboost−Vset| 带 */")
    L.append(f"#define BOOST_HANDOFF_TIME_MS   {int(ebo.get('soft_handoff_ms', 10))}u      /**< 连续满足时间 */")
    L.append(f"#define BOOST_GUARD_MARGIN_MV   {int(ebo.get('guard_margin_mv', 1500))}u     /**< Vboost > Vset+1.5V 立即封 Boost 脉冲（不锁存；绝对72V 由 VBOOST_OVP_ABS_MV 锁存 FAULT） */")
    L.append(f"#define BOOST_LIGHT_BURST_HYS_MV {int(ebo.get('light_burst_hys_mv', 300))}u    /**< 轻载 DCM burst 带 ±0.3V */")
    L.append(f"#define BOOST_BURST_ENTER_W     {float(ebo.get('burst_enter_w', 1.0)):.1f}f       /**< 输出功率估计 <1.0W 进 burst */")
    L.append(f"#define BOOST_BURST_EXIT_W      {float(ebo.get('burst_exit_w', 1.5)):.1f}f       /**< >1.5W 回 Type III（回差 0.5W） */")
    L.append(f"#define BOOST_BURST_ENTER_MW    {int(round(float(ebo.get('burst_enter_w', 1.0)) * 1000))}u     /**< 同 1.0W（mW 整数） */")
    L.append(f"#define BOOST_BURST_EXIT_MW     {int(round(float(ebo.get('burst_exit_w', 1.5)) * 1000))}u     /**< 同 1.5W（mW 整数） */")
    L.append(f"#define BOOST_BURST_PMIN_W      {float(ebo.get('burst_pmin_w', 0.35)):.2f}f      /**< 自适应 burst 脉冲功率目标 clamp(2×P_est, 0.35, 2.0) */")
    L.append(f"#define BOOST_BURST_PMAX_W      {float(ebo.get('burst_pmax_w', 2.0)):.1f}f")
    L.append(f"#define BOOST_BURST_ITGT_MULT   {int(ebo.get('burst_itgt_mult', 2))}u        /**< 目标功率 = max(N×P_est, PMIN) */")
    L.append(f"#define BOOST_LOAD_POWER_TAU_MS {int(ebo.get('load_power_tau_ms', 2))}u        /**< 负载功率估计 EMA τ */")
    L.append("/* 模式切换：进/出 burst 复位补偿器状态；负载功率可由 Buck 输出 Vout×Iout/η 估算 + 22k 泄放 */")
    L.append("")
    L.append("/* ---- 兼容 app_logic.h 的宏名（覆盖其 #ifndef 回退值，保持与仿真一致） ---- */")
    L.append(f"#define APP_BUCK_BURST_BAND_MV   {int(eb.get('burst_hys_mv', 33))}u")
    L.append(f"#define APP_BUCK_BURST_ENTER_MA  {int(eb.get('burst_enter_ma', 40))}u")
    L.append(f"#define APP_BUCK_BURST_EXIT_MA   {int(eb.get('burst_exit_ma', 60))}u")
    L.append(f"#define APP_BOOST_BURST_BAND_MV  {int(ebo.get('light_burst_hys_mv', 300))}u")
    L.append(f"#define APP_BOOST_BURST_ENTER_MW {int(round(float(ebo.get('burst_enter_w', 1.0)) * 1000))}u")
    L.append(f"#define APP_BOOST_BURST_EXIT_MW  {int(round(float(ebo.get('burst_exit_w', 1.5)) * 1000))}u")
    L.append(f"#define APP_BOOST_SOFT_K_MULT    {int(ebo.get('soft_kscale_x', 18))}u")
    L.append(f"#define APP_BOOST_OVP_GUARD_MV   {int(ebo.get('guard_margin_mv', 1500))}u")
    L.append(f"#define APP_BOOST_READY_MARGIN_MV {int(ebo.get('soft_handoff_band_mv', 300))}u")
    L.append("")
    L.append("/* ---------- ECO-007 E7-03：F2 PTC 压降补偿（v1.6：F2 位于电压反馈点之后，压降在环外） ---------- */")
    L.append("/* 固件 Buck 电压基准：vref_comp = vref + min(Iout×R_PTC_COMP, BUCK_PTC_COMP_MAX_MV)；仅 DC 前馈补偿，不改环路零极点/系数 */")
    L.append("#define BUCK_PTC_COMP_MOHM      100u     /**< 补偿电阻 100mΩ=0.10Ω（F2 2920L200 实阻 0.02–0.12Ω；实际残差见 tools/sim/out/eco007_report.md §3） */")
    L.append("#define BUCK_PTC_COMP_MAX_MV    150u     /**< 补偿上限 150mV（1A×0.10Ω=100mV 不触发；仅极端过流时钳位） */")
    L.append("")
    L.append("/* ---------- ECO-007 E7-10：Buck 输出过冲封波（v1.6；RUN/BUCK_SOFT 的 CV 路径，burst 不适用） ---------- */")
    L.append("/* vout > vref_comp+BUCK_OVERSHOOT_GUARD_MV → duty=0（冻结补偿器）；vout < vref_comp+BUCK_OVERSHOOT_RELEASE_MV → 释放 */")
    L.append("#define BUCK_OVERSHOOT_GUARD_MV    300u     /**< 封波阈值 +300mV（E7-10；vref_comp=vref+min(Iout×0.10Ω,150mV)） */")
    L.append("#define BUCK_OVERSHOOT_RELEASE_MV  100u     /**< 释放阈值 +100mV（回差 200mV） */")
    L.append("#endif /* APP_CTRL_PARAMS_H */")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("written", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
