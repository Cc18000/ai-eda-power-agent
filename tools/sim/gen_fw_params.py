#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_fw_params.py -- 由 ECO-002 环路参数 + 保护阈值生成固件参数头文件

输入：tools/sim/out/loop_params_discrete.json
输出：firmware/app/app_ctrl_params.h
特性：确定性输出（无时间戳）、Q31 系数 + K_nom(Q16) + 全部阈值常量。
用法：python tools/sim/gen_fw_params.py
"""
from __future__ import annotations
import json, math
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DISC = REPO / "tools" / "sim" / "out" / "loop_params_discrete.json"
OUT = REPO / "firmware" / "app" / "app_ctrl_params.h"
Q31 = 1 << 31


def q31(x: float) -> int:
    v = int(round(x * Q31))
    return max(-(1 << 31), min((1 << 31) - 1, v))


def fmt_arr(name, vals, ctype="int32_t"):
    body = ", ".join(f"{v}" for v in vals)
    return f"static const {ctype} {name}[{len(vals)}] = {{ {body} }};"


def main() -> int:
    d = json.loads(DISC.read_text(encoding="utf-8"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    L = []
    L.append("/**")
    L.append(" * @file app_ctrl_params.h")
    L.append(" * @brief 电源控制参数（由 tools/sim/gen_fw_params.py 自动生成，请勿手改）")
    L.append(" * @details 基线 v1.2：ECO-001 + ECO-002。")
    L.append(" *          - 电压环：10kHz 数字 Type III（双线性离散，Ts=100us，含 1 拍延迟整定）。")
    L.append(" *          - 系数 b/a 为单位增益离散系数（Q31）；实际增益 = K_eff × 误差，先乘再入环。")
    L.append(" *          - ECO-003 草案（轻载/空载 DCM、容差、软启策略）未生效，相关阈值标注 PENDING。")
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
    L.append("#define POUT_MAX_MW             25000u    /**< 25W 包络 */")
    L.append("#define VBOOST_SET_MIN_MV       30000u    /**< 30V */")
    L.append("#define VBOOST_SET_MAX_MV       65000u    /**< 65V */")
    L.append("#define VBOOST_DEFAULT_MV       65000u")
    L.append("#define VBOOST_INTERLOCK_MV     3000u     /**< Vboost_set >= Vout_set + 3V */")
    L.append("#define OCP_HW_THRESHOLD_MA     1160u     /**< 0.05Ω×50×2.9V = 1.16A（LM393→BKIN） */")
    L.append("#define OCP_SW_TRIP_MA          1250u     /**< 软件异常兜底 1.25A 持续 5ms */")
    L.append("#define VOUT_OVP_MARGIN_MV      2000u     /**< Vout > min(Vset+2V, 58V)，连续 2 次 */")
    L.append("#define VOUT_OVP_ABS_MV         58000u")
    L.append("#define VBOOST_OVP_ABS_MV       72000u    /**< 连续 3 次 */")
    L.append("#define VBOOST_OVP_MARGIN_MV    3000u")
    L.append("#define VBUS_UVLO_MV            17500u    /**< 连续 10 次（1ms） */")
    L.append("#define VBUS_OVP_MV             27500u")
    L.append("#define IN_FLT_MS               1u        /**< Vbus UVLO/OVP 滤波 10 次×100us */")
    L.append("")
    L.append("/* ---------- 预充 / 软启动（ECO-001 E11；ECO-003 PENDING） ---------- */")
    L.append("#define PRECHARGE_TARGET_MV     18000u    /**< Vbus≥18V */")
    L.append("#define PRECHARGE_STABLE_MS     20u")
    L.append("#define PRECHARGE_TIMEOUT_MS    300u")
    L.append("#define BYPASS_SETTLE_MS        20u")
    L.append("#define BOOST_SOFT_RAMP_MV_PER_MS   400u  /**< 0.4V/ms，约 109ms 到 65V */")
    L.append("#define BUCK_SOFT_RAMP_MV_PER_MS    1000u /**< 1V/ms */")
    L.append("#define BUCK_SET_RAMP_MV_PER_MS     500u  /**< RUN 内设定斜坡 0.5V/ms */")
    L.append("#define VBOOST_SET_RAMP_MV_PER_MS   100u  /**< RUN 内 VB 斜坡 0.1V/ms */")
    L.append("#define BUCK_SOFT_ILIM_MA       300u      /**< PENDING(ECO-003): 满载启动需提高或先空载启动 */")
    L.append("#define BUCK_SOFT_TIMEOUT_MS    500u")
    L.append("#define BOOST_SOFT_TIMEOUT_MS   400u")
    L.append("")
    L.append("/* ---------- 增益调度（Q16，整数运算） ---------- */")
    L.append("/* Buck: K_eff = K_nom * (65V / Vboost_meas) */")
    L.append("/* Boost: K_eff = K_nom * (Vbus_meas / 21.5V) * (65V / Vboost_ref)^2 */")
    L.append("#define BUCK_K_NOM_Q16          " + str(int(round(d["buck"]["K_nom"] * 65536))) + "u")
    L.append("#define BOOST_K_NOM_Q16         " + str(int(round(d["boost"]["K_nom"] * 65536))) + "u")
    L.append("#define VBUCK_K_SCHED_REF_MV    65000u")
    L.append("#define VBUS_K_SCHED_REF_MV     21500u")
    L.append("")
    L.append("/* ---------- Type III 离散系数（单位增益 K=1；Q31，b0..b3 / a1..a3，a0=1） ---------- */")
    L.append("/* 复用方式：err_scaled = K_eff * (Vref - Vout)  [Q16 V] -> biquad_step_q31 -> duty 修正 [Q16] */")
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
    L.append("#endif /* APP_CTRL_PARAMS_H */")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("written", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
