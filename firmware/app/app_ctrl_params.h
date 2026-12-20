/**
 * @file app_ctrl_params.h
 * @brief 电源控制参数（由 tools/sim/gen_fw_params.py 自动生成，请勿手改）
 * @details ECO-015 基线 v1.6 + ECO-012：Vbus 参考 21.5V（VBUS_K_SCHED_REF_MV=21500，实际 Vbus 21.2V）、L3 2.0mH；其余环路系数/阈值沿用 ECO-003/005/006/007。
 *          - ECO-014/ECO-017（方案A 单管反激，R-23/P5）：功率包络 POUT_MAX_MW=14000（14W 连续/15W 短时），I_limit=min(Iset,1A,14W/Vout)。
 *          - 电压环：10kHz 数字 Type III（双线性离散，Ts=100us，含 1 拍延迟整定）。
 *          - 系数 b/a 为单位增益离散系数（Q31）；实际增益 = K_eff × 误差，先乘再入环。
 *          - ECO-003/ECO-017：Buck 轻载 burst/滞回、软启限流上限 1.0A（ECO-017 由 0.8A 提高）、Boost 增益×18 软启+OVP 守卫+轻载 burst。
 */
#ifndef APP_CTRL_PARAMS_H
#define APP_CTRL_PARAMS_H

#include <stdint.h>

/* ---------- 采样/控制时间基准 ---------- */
#define CTRL_TS_US              100u      /**< 控制周期 10kHz */
#define PWM_FSW_HZ              50000u    /**< TIM1 开关频率 50kHz */
#define ADC_OVERSAMPLE          5u        /**< 每 100us 平均 5 组 50kHz 采样 */

/* ---------- 规格与保护阈值 ---------- */
#define VOUT_MIN_MV             500u      /**< 0.5V（ECO-001 E2） */
#define VOUT_MAX_MV             55000u    /**< 55.0V */
#define VOUT_SET_STEP_MV        100u      /**< 设定步进 0.1V */
#define ISET_MAX_MA             1000u     /**< 1.00A */
#define POUT_MAX_MW             14000u    /**< 14W 连续包络（ECO-017：0.5–55V/1A/14W，15W 短时；P5 22V/Lm_min 峰流 2.86A=77% Isat） */
#define VBOOST_SET_MIN_MV       30000u    /**< 30V */
#define VBOOST_SET_MAX_MV       65000u    /**< 65V */
#define VBOOST_DEFAULT_MV       65000u
#define VBOOST_INTERLOCK_MV     3000u     /**< Vboost_set >= Vout_set + 3V */
#define OCP_HW_THRESHOLD_MA     1160u     /**< 0.05Ω×50×2.9V = 1.16A（LM393→BKIN） */
#define OCP_SW_TRIP_MA          1250u     /**< 软件异常兜底 1.25A 持续 5ms */
#define VOUT_OVP_MARGIN_MV      2000u     /**< Vout > min(Vset+2V, 58V)，连续 2 次 */
#define VOUT_OVP_ABS_MV         58000u
#define VBOOST_OVP_ABS_MV       72000u    /**< 绝对 72V 连续 3 次 → FAULT（ECO-003 保留） */
#define VBOOST_OVP_MARGIN_MV    3000u
#define VBUS_UVLO_MV            17500u    /**< 连续 10 次（1ms） */
#define VBUS_OVP_MV             27500u
#define IN_FLT_MS               1u        /**< Vbus UVLO/OVP 滤波 10 次×100us */

/* ---------- 预充 / 软启动（ECO-001 E11；ECO-003 修订项见下） ---------- */
#define PRECHARGE_TARGET_MV     18000u    /**< Vbus≥18V */
#define PRECHARGE_STABLE_MS     20u
#define PRECHARGE_TIMEOUT_MS    300u
#define BYPASS_SETTLE_MS        20u
#define BOOST_SOFT_RAMP_MV_PER_MS   400u  /**< 0.4V/ms，约 109ms 到 65V */
#define BUCK_SOFT_RAMP_MV_PER_MS    250u  /**< ECO-021：0.25V/ms（原 ECO-003 D2 0.5V/ms）抑制启动过冲 */
#define BUCK_SET_RAMP_MV_PER_MS     500u  /**< RUN 内设定斜坡 0.5V/ms */
#define VBOOST_SET_RAMP_MV_PER_MS   100u  /**< RUN 内 VB 斜坡 0.1V/ms */
#define BUCK_SOFT_ILIM_MA       1000u      /**< ECO-003 D2 + ECO-017：软启限流上限 1.0A（12V/5V 1A 冷启，R-03 关闭）；总限流 min(Iset, 1A, 14W/Vout) */
#define BUCK_SOFT_TIMEOUT_MS    500u
#define BOOST_SOFT_TIMEOUT_MS   400u

/* ---------- 增益调度（Q16，整数运算） ---------- */
/* Buck: K_eff = K_nom * (65V / Vboost_meas) */
/* Boost: K_eff = K_nom * (Vbus_meas / 21.5V) * (65V / Vboost_ref)^2  (ECO-015: T1 POE40Q, Vbus 21.2V) */
#define BUCK_K_NOM_Q16          346105u
#define BOOST_K_NOM_Q16         83789u
#define VBUCK_K_SCHED_REF_MV    65000u
#define VBUS_K_SCHED_REF_MV     21500u    /**< ECO-015: Boost 增益调度参考 Vbus 21.5V（实际 Vbus 21.2V，T1 POE40Q-24ED） */

/* ---------- Type III 离散系数（单位增益 K=1；Q31，b0..b3 / a1..a3，a0=1） ---------- */
/* 复用方式：err_scaled = K_eff * (Vref - Vout) [Q16 V] -> biquad_step_q31 -> duty 修正 [Q16] */
/* BUCK: fz1=100.70Hz fz2=149.95Hz fp1=25000.0Hz fp2=80000.0Hz */
static const int32_t APP_BUCK_B_Q31[4] = { 66397133, -56350664, -66030724, 56717073 };
static const int32_t APP_BUCK_A_Q31[4] = { 2147483647, 1498042889, -2110358664, -1535167873 };
/* BOOST: fz1=51.73Hz fz2=206.46Hz fp1=7912.9Hz fp2=22077.0Hz */
static const int32_t APP_BOOST_B_Q31[4] = { 68708243, -58140656, -68440552, 58408348 };
static const int32_t APP_BOOST_A_Q31[4] = { 2147483647, 374169243, -1836964112, -684688779 };

/* ---------- 占空比限幅 / 变化率（docs/15 §4.3） ---------- */
#define BUCK_DUTY_MAX_Q16       62259      /* 0.95 */
#define BOOST_DUTY_MAX_Q16      57672      /* 0.88 */
#define BUCK_DUTY_SLEW_Q16      1311       /* 0.02 / 100us */
#define BOOST_DUTY_SLEW_Q16     328        /* 0.005 / 100us */
#define BUCK_MIN_PULSE_NS       100u

/* ==========================================================================
 * ECO-003（v1.6 生效沿用；ECO-005/ECO-006/ECO-007 未改参数）策略参数 —— 与 tools/sim/out/eco003_params.json 一致
 * 参数/阈值以 ECO-003 生效文本为准（ECO-005/006/007 复核 v1.6 有效）；本块供固件实现与评审使用。
 * ========================================================================== */
/* ---- D1 Buck 轻载/空载纯固件 burst ---- */
#define BUCK_BURST_HYS_MV       33u      /**< ±33mV=2.0LSB → 有效带回恒 5LSB=83.0mV（±40 量化后达 99.6–100.9mV 超限，折中取 33） */
#define BUCK_BURST_ENTER_MA     40u      /**< 轻载估计电流<40mA 进 burst */
#define BUCK_BURST_EXIT_MA      60u      /**< >60mA 切回 Type III（回差 20mA） */
#define BUCK_BURST_IMIN_MA      5u       /**< 自适应小脉冲目标下限 5mA */
#define BUCK_BURST_ITGT_MULT    2u        /**< 目标电流 = max(N×Iload_est, IMIN) */
#define BUCK_BURST_LOAD_TAU_MS  5u        /**< 负载电流估计 EMA τ（与 C·dV/dt 补偿同 τ） */
/* D2 Buck 满载启动 / CC 抗饱和 */
#define BUCK_CC_KP_Q16          9830     /**< CC PI Kp=0.15 */
#define BUCK_CC_KI_TS_Q16       1966     /**< CC PI Ki·Ts=0.03（增量式：d += Kp·Δe + KiTs·e） */
/* 软启：Vref 0.5V/ms、超时 500ms；Ilim=min(Iset,1.0A,14W/Vout)（ECO-017）。CC 期间冻结电压环；退出时 ctrl 清零并置 u_off=d_i-d_ff 无扰交接 */
/* ---- D4 Boost 软启/守卫/轻载 burst ---- */
#define BOOST_SOFT_KSCALE_X     18u       /**< 软启期间增益 ×18（参考冻结 65V），|Vboost−Vset|<0.3V 连续10ms 切回 */
#define BOOST_SOFT_KSCALE_Q16   (18*65536)  /**< 同值 Q16（如需定点乘法） */
#define BOOST_HANDOFF_BAND_MV   300u     /**< 软启切回 K_nom 的 |Vboost−Vset| 带 */
#define BOOST_HANDOFF_TIME_MS   10u      /**< 连续满足时间 */
#define BOOST_GUARD_MARGIN_MV   1500u     /**< Vboost > Vset+1.5V 立即封 Boost 脉冲（不锁存；绝对72V 由 VBOOST_OVP_ABS_MV 锁存 FAULT） */
#define BOOST_LIGHT_BURST_HYS_MV 300u    /**< 轻载 DCM burst 带 ±0.3V */
#define BOOST_BURST_ENTER_W     1.0f       /**< 输出功率估计 <1.0W 进 burst */
#define BOOST_BURST_EXIT_W      1.5f       /**< >1.5W 回 Type III（回差 0.5W） */
#define BOOST_BURST_ENTER_MW    1000u     /**< 同 1.0W（mW 整数） */
#define BOOST_BURST_EXIT_MW     1500u     /**< 同 1.5W（mW 整数） */
#define BOOST_BURST_PMIN_W      0.35f      /**< 自适应 burst 脉冲功率目标 clamp(2×P_est, 0.35, 2.0) */
#define BOOST_BURST_PMAX_W      2.0f
#define BOOST_BURST_ITGT_MULT   2u        /**< 目标功率 = max(N×P_est, PMIN) */
#define BOOST_LOAD_POWER_TAU_MS 2u        /**< 负载功率估计 EMA τ */
/* 模式切换：进/出 burst 复位补偿器状态；负载功率可由 Buck 输出 Vout×Iout/η 估算 + 22k 泄放 */

/* ---- 兼容 app_logic.h 的宏名（覆盖其 #ifndef 回退值，保持与仿真一致） ---- */
#define APP_BUCK_BURST_BAND_MV   33u
#define APP_BUCK_BURST_ENTER_MA  40u
#define APP_BUCK_BURST_EXIT_MA   60u
#define APP_BOOST_BURST_BAND_MV  300u
#define APP_BOOST_BURST_ENTER_MW 1000u
#define APP_BOOST_BURST_EXIT_MW  1500u
#define APP_BOOST_SOFT_K_MULT    18u
#define APP_BOOST_OVP_GUARD_MV   1500u
#define APP_BOOST_READY_MARGIN_MV 300u

/* ---------- ECO-007 E7-03：F2 PTC 压降补偿（v1.6：F2 位于电压反馈点之后，压降在环外） ---------- */
/* 固件 Buck 电压基准：vref_comp = vref + min(Iout×R_PTC_COMP, BUCK_PTC_COMP_MAX_MV)；仅 DC 前馈补偿，不改环路零极点/系数 */
#define BUCK_PTC_COMP_MOHM      100u     /**< 补偿电阻 100mΩ=0.10Ω（F2 2920L200 实阻 0.02–0.12Ω；实际残差见 tools/sim/out/eco007_report.md §3） */
#define BUCK_PTC_COMP_MAX_MV    150u     /**< 补偿上限 150mV（1A×0.10Ω=100mV 不触发；仅极端过流时钳位） */

/* ---------- ECO-007 E7-10：Buck 输出过冲封波（v1.6；RUN/BUCK_SOFT 的 CV 路径，burst 不适用） ---------- */
/* vout > vref_comp+BUCK_OVERSHOOT_GUARD_MV → duty=0（冻结补偿器）；vout < vref_comp+BUCK_OVERSHOOT_RELEASE_MV → 释放 */
#define BUCK_OVERSHOOT_GUARD_MV    300u     /**< 封波阈值 +300mV（E7-10；vref_comp=vref+min(Iout×0.10Ω,150mV)） */
#define BUCK_OVERSHOOT_RELEASE_MV  100u     /**< 释放阈值 +100mV（回差 200mV） */
#endif /* APP_CTRL_PARAMS_H */
