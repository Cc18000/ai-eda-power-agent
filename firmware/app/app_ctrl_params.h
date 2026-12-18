/**
 * @file app_ctrl_params.h
 * @brief 电源控制参数（由 tools/sim/gen_fw_params.py 自动生成，请勿手改）
 * @details 基线 v1.2：ECO-001 + ECO-002。
 *          - 电压环：10kHz 数字 Type III（双线性离散，Ts=100us，含 1 拍延迟整定）。
 *          - 系数 b/a 为单位增益离散系数（Q31）；实际增益 = K_eff × 误差，先乘再入环。
 *          - ECO-003 草案（轻载/空载 DCM、容差、软启策略）未生效，相关阈值标注 PENDING。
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
#define POUT_MAX_MW             25000u    /**< 25W 包络 */
#define VBOOST_SET_MIN_MV       30000u    /**< 30V */
#define VBOOST_SET_MAX_MV       65000u    /**< 65V */
#define VBOOST_DEFAULT_MV       65000u
#define VBOOST_INTERLOCK_MV     3000u     /**< Vboost_set >= Vout_set + 3V */
#define OCP_HW_THRESHOLD_MA     1160u     /**< 0.05Ω×50×2.9V = 1.16A（LM393→BKIN） */
#define OCP_SW_TRIP_MA          1250u     /**< 软件异常兜底 1.25A 持续 5ms */
#define VOUT_OVP_MARGIN_MV      2000u     /**< Vout > min(Vset+2V, 58V)，连续 2 次 */
#define VOUT_OVP_ABS_MV         58000u
#define VBOOST_OVP_ABS_MV       72000u    /**< 连续 3 次 */
#define VBOOST_OVP_MARGIN_MV    3000u
#define VBUS_UVLO_MV            17500u    /**< 连续 10 次（1ms） */
#define VBUS_OVP_MV             27500u
#define IN_FLT_MS               1u        /**< Vbus UVLO/OVP 滤波 10 次×100us */

/* ---------- 预充 / 软启动（ECO-001 E11；ECO-003 PENDING） ---------- */
#define PRECHARGE_TARGET_MV     18000u    /**< Vbus≥18V */
#define PRECHARGE_STABLE_MS     20u
#define PRECHARGE_TIMEOUT_MS    300u
#define BYPASS_SETTLE_MS        20u
#define BOOST_SOFT_RAMP_MV_PER_MS   400u  /**< 0.4V/ms，约 109ms 到 65V */
#define BUCK_SOFT_RAMP_MV_PER_MS    1000u /**< 1V/ms */
#define BUCK_SET_RAMP_MV_PER_MS     500u  /**< RUN 内设定斜坡 0.5V/ms */
#define VBOOST_SET_RAMP_MV_PER_MS   100u  /**< RUN 内 VB 斜坡 0.1V/ms */
#define BUCK_SOFT_ILIM_MA       300u      /**< PENDING(ECO-003): 满载启动需提高或先空载启动 */
#define BUCK_SOFT_TIMEOUT_MS    500u
#define BOOST_SOFT_TIMEOUT_MS   400u

/* ---------- 增益调度（Q16，整数运算） ---------- */
/* Buck: K_eff = K_nom * (65V / Vboost_meas) */
/* Boost: K_eff = K_nom * (Vbus_meas / 21.5V) * (65V / Vboost_ref)^2 */
#define BUCK_K_NOM_Q16          180877u
#define BOOST_K_NOM_Q16         89616u
#define VBUCK_K_SCHED_REF_MV    65000u
#define VBUS_K_SCHED_REF_MV     21500u

/* ---------- Type III 离散系数（单位增益 K=1；Q31，b0..b3 / a1..a3，a0=1） ---------- */
/* 复用方式：err_scaled = K_eff * (Vref - Vout)  [Q16 V] -> biquad_step_q31 -> duty 修正 [Q16] */
/* BUCK: fz1=48.13Hz fz2=77.78Hz fp1=2499.6Hz fp2=4669.0Hz */
static const int32_t APP_BUCK_B_Q31[4] = { 79044538, -72918896, -78932202, 73031231 };
static const int32_t APP_BUCK_A_Q31[4] = { 2147483647, -1999377080, -196982737, 48876169 };
/* BOOST: fz1=83.92Hz fz2=105.21Hz fp1=2791.9Hz fp2=4792.6Hz */
static const int32_t APP_BOOST_B_Q31[4] = { 36681476, -32449661, -36560883, 32570254 };
static const int32_t APP_BOOST_A_Q31[4] = { 2147483647, -1854738653, -321119831, 28374835 };

/* ---------- 占空比限幅 / 变化率（docs/15 §4.3） ---------- */
#define BUCK_DUTY_MAX_Q16       62259      /* 0.95 */
#define BOOST_DUTY_MAX_Q16      57672      /* 0.88 */
#define BUCK_DUTY_SLEW_Q16      1311       /* 0.02 / 100us */
#define BOOST_DUTY_SLEW_Q16     328        /* 0.005 / 100us */
#define BUCK_MIN_PULSE_NS       100u

#endif /* APP_CTRL_PARAMS_H */
