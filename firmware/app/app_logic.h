/**
 * @file app_logic.h
 * @brief 电源控制纯 C 逻辑：状态机、软启、保护计数与 Buck/Boost 运行策略（HAL 无关，主机可测）
 * @details 对应 docs/15 §3/§4/§5 与 ECO-003 决策 D1–D4（轻载 burst、满载软启、软启增益与
 *          OVP 守卫）。本模块只做整数定点运算（无浮点、无动态内存、无 printf），
 *          可在 PC 上用 gcc 直接单元测试（tools/test/test_app_logic.c）。
 *
 *          执行模型：每 100us（10kHz tick）调用一次 app_logic_step()。输入为换算后的
 *          采样值/设定值/命令脉冲；输出为 PWM 占空比（Q16）、各使能、PB14 旁路与状态；
 *          同时通过 app_logic_hal_t 回调在"变化时"立即写硬件（故障时立即全关）。
 *
 *          状态迁移（docs/15 §3）：
 *            INIT(自检 Vbus<3V 且 Vout<0.2V，持续 50ms)
 *              -> INV_START(逆变 50%，Vbus 18..25.5V 连续 20ms；超时 300ms -> BOOT_INV_FAIL)
 *              -> BYPASS(PB14=1，20ms 后复核 Vbus)
 *              -> BOOST_SOFT(CH4，参考 0.4V/ms；增益 ps_boost_k_q16(vbus, 65V) 冻结参考 ×18；
 *                            |Vboost−Vset|<300mV 连续 10ms 切回调度 K 仍在 BOOST_SOFT；
 *                            Vboost≥Vset−1.5V 稳定 10ms 后进 BUCK_SOFT；超时 400ms)
 *              -> BUCK_SOFT(CH3，参考 0.5V/ms，限流 min(Iset,1.0A,14W/V)/≤BUCK_SOFT_ILIM_MA，|Vout-Vset|<=0.15V 20ms；超时 500ms)
 *              -> RUN <-> STANDBY（OUT OFF 进 STANDBY；OUT ON 由 STANDBY 回 INV_START 重走全流程）
 *            任意状态：BKIN/保护/超时 -> FAULT（锁存，输出全关、PB14=0；RESET 且 Vbus<3V、Vout<0.2V 才回 INIT）
 *
 * @note 所有自动生成宏（app_ctrl_params.h）缺失时，本文件给出 #ifndef 默认值（见下），
 *       Agent A 更新 app_ctrl_params.h 后自动采用真实值。
 * @note 保护/环路的连续计数与抗饱和假设有符号右移为算术右移（ARMCC/GCC 均满足）。
 */
#ifndef APP_LOGIC_H
#define APP_LOGIC_H

#include <stdint.h>
#include <stddef.h>
#include "app_ctrl_params.h"
#include "ps_ctrl_core.h"

#ifdef __cplusplus
extern "C" {
#endif

/* ====================================================================== */
/* 1. 状态与故障码（docs/15 §3/§5；app_control.h 复用本定义）              */
/* ====================================================================== */

/** @brief 系统状态枚举 */
typedef enum {
    APP_ST_INIT = 0,     /**< 上电自检：Vbus<3V 且 Vout<0.2V 持续 50ms，PB14=0，输出全关 */
    APP_ST_INV_START,    /**< 逆变 50% 固定方波，NTC 预充；Vbus 18..25.5V 连续 20ms（超时 300ms） */
    APP_ST_BYPASS,       /**< PB14=1 旁路 NTC，延时 20ms 后复核 Vbus */
    APP_ST_BOOST_SOFT,   /**< CH4 使能，Vboost 参考 0.4V/ms 升至 VBset；软启增益 K(65V 冻结)×18，交接后回调度 K；超时 400ms */
    APP_ST_BUCK_SOFT,    /**< CH3 使能，Vout 参考 0.5V/ms 升至 Vset，限流 min(Iset,1A,14W/V, BUCK_SOFT_ILIM_MA)；超时 500ms */
    APP_ST_RUN,          /**< CV/CC 运行；设定斜坡 Vset 0.5V/ms、VBset 0.1V/ms；轻载 burst */
    APP_ST_STANDBY,      /**< 关 Buck/Boost/逆变，PB14=0；保留采样/OLED；OUT ON 回 INV_START */
    APP_ST_FAULT         /**< 锁存故障，封全部 PWM，PB14=0；需 RESET（且已放电）回 INIT */
} app_state_t;

/** @brief 故障码（docs/15 §5 + ECO-006 E6-02：0x0C LOOP_OPEN） */
typedef enum {
    APP_FLT_NONE = 0x00,        /**< 无故障 */
    APP_FLT_HW_OCP = 0x01,      /**< TIM1 BKIN 硬件过流触发（硬件已封波） */
    APP_FLT_VOUT_OVP = 0x02,    /**< Vout 过压（连续 2 次） */
    APP_FLT_VBOOST_OVP = 0x03,  /**< Vboost 过压（连续 3 次） */
    APP_FLT_VBUS_UVLO = 0x04,   /**< Vbus 欠压（连续 10 次） */
    APP_FLT_VBUS_OVP = 0x05,    /**< Vbus 过压（连续 10 次） */
    APP_FLT_BOOT_INV_FAIL = 0x06, /**< 逆变预充/旁路复核失败或超时 */
    APP_FLT_BOOST_FAIL = 0x07,  /**< Boost 软启超时 400ms */
    APP_FLT_BUCK_FAIL = 0x08,   /**< Buck 软启超时 500ms */
    APP_FLT_OCP_SW_ABN = 0x0B,  /**< Iout>1.25A 持续 5ms（硬件 OCP 未触发，属异常） */
    APP_FLT_LOOP_OPEN = 0x0C,   /**< E6-02/E7-04 LOFC：Buck 占空比饱和(≥0.90)或 burst 且 Vout<0.25×Vref 连续 2 tick（0.2ms，反馈开路） */
    APP_FLT_HW_OVP = 0x0D       /**< E7-05 硬件 Vout OVP（U8-7）与 OCP 线与 BKIN；BKIN 时 Vout>56V → HW_OVP，否则 HW_OCP */
} app_fault_t;

/* ====================================================================== */
/* 2. 策略阈值（app_ctrl_params.h 未定义时给默认值；ECO-003 D1–D4）        */
/* ====================================================================== */

/* ---- 软启/时序：优先使用 app_ctrl_params.h 的宏 ---- */
#ifndef ISET_MIN_MA
#define ISET_MIN_MA 50u                      /**< 电流设定下限 0.05A（app_ctrl_params.h 无此宏时默认） */
#endif
#ifndef ISET_STEP_MA
#define ISET_STEP_MA 10u                     /**< 电流设定步进 10mA（app_control_set_iset 校验） */
#endif
#ifndef VBOOST_SET_STEP_MV
#define VBOOST_SET_STEP_MV 500u              /**< Vboost 设定步进 0.5V（app_control_set_vbset 校验） */
#endif
#ifndef PRECHARGE_TARGET_MV
#define PRECHARGE_TARGET_MV 18000u           /**< Vbus 预充目标（mV） */
#endif
#ifndef PRECHARGE_STABLE_MS
#define PRECHARGE_STABLE_MS 20u              /**< Vbus 稳定确认时间（ms） */
#endif
#ifndef PRECHARGE_TIMEOUT_MS
#define PRECHARGE_TIMEOUT_MS 300u            /**< 逆变预充超时（ms） */
#endif
#ifndef BYPASS_SETTLE_MS
#define BYPASS_SETTLE_MS 20u                 /**< 旁路吸合后稳定时间（ms） */
#endif
#ifndef BOOST_SOFT_RAMP_MV_PER_MS
#define BOOST_SOFT_RAMP_MV_PER_MS 400u       /**< Boost 软启参考斜率 0.4V/ms */
#endif
#ifndef BUCK_SOFT_RAMP_MV_PER_MS
#define BUCK_SOFT_RAMP_MV_PER_MS 250u        /**< Buck 软启参考斜率（ECO-021：0.25V/ms；原 ECO-003 D2 0.5V/ms） */
#endif
#ifndef BUCK_SET_RAMP_MV_PER_MS
#define BUCK_SET_RAMP_MV_PER_MS 500u         /**< RUN 内 Vset 斜坡 0.5V/ms */
#endif
#ifndef VBOOST_SET_RAMP_MV_PER_MS
#define VBOOST_SET_RAMP_MV_PER_MS 100u       /**< RUN 内 VBset 斜坡 0.1V/ms */
#endif
#ifndef BUCK_SOFT_ILIM_MA
#define BUCK_SOFT_ILIM_MA 1000u              /**< D2 + ECO-017：软启限流上限 1.0A（app_ctrl_params.h 生成值 1000u；原 0.8A） */
#endif
#ifndef BUCK_SOFT_TIMEOUT_MS
#define BUCK_SOFT_TIMEOUT_MS 500u            /**< Buck 软启超时（ms） */
#endif
#ifndef BOOST_SOFT_TIMEOUT_MS
#define BOOST_SOFT_TIMEOUT_MS 400u           /**< Boost 软启超时（ms） */
#endif
#ifndef BUCK_DUTY_MAX_Q16
#define BUCK_DUTY_MAX_Q16 62259u             /**< 0.95 */
#endif
#ifndef BOOST_DUTY_MAX_Q16
#define BOOST_DUTY_MAX_Q16 57672u            /**< 0.88 */
#endif
#ifndef BUCK_DUTY_SLEW_Q16
#define BUCK_DUTY_SLEW_Q16 1311u             /**< 0.02 / 100us（仅 BUCK_SOFT 软启期生效；RUN 直接跟随，E6-03） */
#endif
#ifndef BOOST_DUTY_SLEW_Q16
#define BOOST_DUTY_SLEW_Q16 328u             /**< 0.005 / 100us（仅 BOOST_SOFT 交接前软启期生效；RUN/交接后直接跟随，E6-03，与 sim `if not soft` 一致） */
#endif

/* ---- 固定策略参数（ECO-003 D1/D2/D4；均可在编译命令行 -D 覆盖） ---- */
#ifndef APP_INIT_DELAY_MS
#define APP_INIT_DELAY_MS 50u                /**< INIT 自检通过保持时间（ms） */
#endif
#ifndef APP_INIT_VBUS_MAX_MV
#define APP_INIT_VBUS_MAX_MV 3000u           /**< 自检/复位要求 Vbus < 3V */
#endif
#ifndef APP_INIT_VOUT_MAX_MV
#define APP_INIT_VOUT_MAX_MV 200u            /**< 自检/复位要求 Vout < 0.2V */
#endif
#ifndef APP_PRECHARGE_VBUS_MIN_MV
#define APP_PRECHARGE_VBUS_MIN_MV PRECHARGE_TARGET_MV /**< INV_START/BYPASS 的 Vbus 下限 */
#endif
#ifndef APP_PRECHARGE_VBUS_MAX_MV
#define APP_PRECHARGE_VBUS_MAX_MV 25500u     /**< 预充阶段 Vbus 上限（超限视为异常，不计稳定） */
#endif

#ifndef APP_BOOST_SOFT_K_MULT
#define APP_BOOST_SOFT_K_MULT 18u            /**< D4：Boost 软启临时增益倍数（K_eff = 调度 K(冻结 65V) × 18） */
#endif
#ifndef APP_BOOST_K_SCHED_MIN_MV
#define APP_BOOST_K_SCHED_MIN_MV 30000u      /**< 增益调度中 Vboost_ref 下限（与 tools/sim 的 max(vk,30V) 一致） */
#endif
#ifndef BOOST_HANDOFF_BAND_MV
#define BOOST_HANDOFF_BAND_MV 300u           /**< E5-30：|Vboost−Vset| < 300mV 交接带 */
#endif
#ifndef BOOST_HANDOFF_TIME_MS
#define BOOST_HANDOFF_TIME_MS 10u            /**< E5-30：交接带内连续 10ms → 切回调度 K_nom（仍在 BOOST_SOFT） */
#endif
#ifndef APP_BOOST_READY_MARGIN_MV
#define APP_BOOST_READY_MARGIN_MV 1500u      /**< 旧宏名（generated header 中为 handoff band=300，固件已改用 APP_BOOST_SOFT_TO_BUCK_MARGIN_MV 判就绪） */
#endif
#ifndef APP_BOOST_SOFT_TO_BUCK_MARGIN_MV
#define APP_BOOST_SOFT_TO_BUCK_MARGIN_MV 1500u /**< BOOST_SOFT→BUCK_SOFT：Vboost ≥ Vset − 1.5V（与 ±300mV 交接带解耦，E5-30） */
#endif
#ifndef APP_BOOST_READY_HYST_MV
#define APP_BOOST_READY_HYST_MV 300u         /**< 交接回差：Vboost 跌破 VBset−1.5V−0.3V 才清就绪计数 */
#endif
#ifndef APP_BOOST_READY_STABLE_MS
#define APP_BOOST_READY_STABLE_MS 10u        /**< Boost 就绪（进入 BUCK_SOFT 前）连续确认时间 10ms */
#endif
#ifndef APP_BOOST_OVP_GUARD_MV
#define APP_BOOST_OVP_GUARD_MV 1500u         /**< D4：Vboost > 基准 + 1.5V 立即封 Boost 脉冲（基准=max(vbref,vbset)） */
#endif
#ifndef APP_BOOST_OVP_GUARD_HYST_MV
#define APP_BOOST_OVP_GUARD_HYST_MV 200u     /**< 守卫解除回差：回落到 基准+1.3V 以下解除 */
#endif

#ifndef APP_BUCK_SOFT_READY_TOL_MV
#define APP_BUCK_SOFT_READY_TOL_MV 150u      /**< Buck 软启完成判据：|Vout − Vset| ≤ 0.15V */
#endif
#ifndef APP_BUCK_SOFT_READY_MS
#define APP_BUCK_SOFT_READY_MS 20u           /**< Buck 软启完成连续确认时间（ms） */
#endif
#ifndef APP_RUN_VBOOST_HEADROOM_MV
#define APP_RUN_VBOOST_HEADROOM_MV 1000u     /**< RUN 联锁：Vboost_meas 低于 Vref+1V 时禁止提高 Vref */
#endif
#ifndef APP_BUCK_FF_MAX_Q16
#define APP_BUCK_FF_MAX_Q16 55706u           /**< Buck 前馈上限 0.85 */
#endif
#ifndef APP_BUCK_MIN_PULSE_Q16
#define APP_BUCK_MIN_PULSE_Q16 328u          /**< 最小脉宽 100ns/20us ≈ 0.005（小于则钳 0） */
#endif

#ifndef APP_BUCK_BURST_BAND_MV
#define APP_BUCK_BURST_BAND_MV 33u           /**< D1：Buck 轻载 burst 滞回 ±33mV（app_ctrl_params.h 覆盖） */
#endif
#ifndef APP_BUCK_BURST_ENTER_MA
#define APP_BUCK_BURST_ENTER_MA 40u          /**< D1：I_load_est 低于 40mA 进入 burst 模式 */
#endif
#ifndef APP_BUCK_BURST_EXIT_MA
#define APP_BUCK_BURST_EXIT_MA 60u           /**< D1：I_load_est 高于 60mA 退出 burst 回 Type III */
#endif
#ifndef BUCK_BURST_IMIN_MA
#define BUCK_BURST_IMIN_MA 5u                /**< D1：自适应脉冲目标电流下限 5mA */
#endif
#ifndef BUCK_BURST_ITGT_MULT
#define BUCK_BURST_ITGT_MULT 2u              /**< D1：目标电流 = max(2×I_load_est, 5mA) */
#endif
#ifndef BUCK_BURST_LOAD_TAU_MS
#define BUCK_BURST_LOAD_TAU_MS 5u            /**< D1：I_load_est EMA τ=5ms */
#endif
#ifndef APP_BUCK_LOAD_EMA_ALPHA_Q16
#define APP_BUCK_LOAD_EMA_ALPHA_Q16 1298u    /**< 100µs/5ms 一阶 EMA（与 sim 子步长积分 exp(-0.02) 等价）≈0.0198×65536 */
#endif
#ifndef APP_BUCK_BURST_KC_H
#define APP_BUCK_BURST_KC_H 220u             /**< 2L/TSW = 2×2.2mH/20µs = 220Ω；dp²=220·itgt(mA)·vv/((vb−vv)·vb) */
#endif
#ifndef APP_BOOST_BURST_BAND_MV
#define APP_BOOST_BURST_BAND_MV 300u         /**< D4：Boost 轻载 DCM burst 滞回 ±300mV */
#endif
#ifndef APP_BOOST_BURST_ENTER_MW
#define APP_BOOST_BURST_ENTER_MW 1000u       /**< D4：Boost 输出功率估计 <1.0W 进入 burst */
#endif
#ifndef APP_BOOST_BURST_EXIT_MW
#define APP_BOOST_BURST_EXIT_MW 1500u        /**< D4：Boost 输出功率估计 >1.5W 退出 burst 回 Type III */
#endif
#ifndef APP_BOOST_BURST_PMIN_MW
#define APP_BOOST_BURST_PMIN_MW 350u         /**< D4：自适应脉冲功率目标下限 0.35W */
#endif
#ifndef APP_BOOST_BURST_PMAX_MW
#define APP_BOOST_BURST_PMAX_MW 2000u        /**< D4：自适应脉冲功率目标上限 2.0W */
#endif
#ifndef BOOST_BURST_ITGT_MULT
#define BOOST_BURST_ITGT_MULT 2u             /**< D4：目标功率 = 2×p_est（app_ctrl_params.h 同名宏） */
#endif
#ifndef APP_BOOST_LOAD_EMA_ALPHA_Q16
#define APP_BOOST_LOAD_EMA_ALPHA_Q16 3277u   /**< 100µs/2ms 一阶 EMA = 0.05×65536 */
#endif
#ifndef APP_BOOST_BLEED_R_OHM
#define APP_BOOST_BLEED_R_OHM 22000u         /**< R4 22k 泄放：p_inst 含 Vboost²/22k */
#endif
#ifndef APP_VBOOST_OVP_DECAY_RC_TICKS
#define APP_VBOOST_OVP_DECAY_RC_TICKS 32000u /**< Vboost 相对 OVP 阈值衰减包络 τ≈3.2s（仅下调 VBset 时生效，见 app_logic.c） */
#endif

#ifndef APP_BOOST_FEEDFORWARD_ENABLE
#define APP_BOOST_FEEDFORWARD_ENABLE 1       /**< 1=Boost 加 d_ff=1−Vbus/Vbref（与 tools/sim 一致） */
#endif
#ifndef APP_BOOST_FF_MAX_Q16
#define APP_BOOST_FF_MAX_Q16 55706u          /**< Boost 前馈上限 0.85 */
#endif

/**
 * @brief Vout OVP 相对阈值衰减包络时间常数（tick 数，10kHz）
 * @details RUN 中下调 Vset 时，Buck 不能吸收电流，输出电容只能经负载/10k 预负载泄放
 *          （docs/14：C3≈240µF、10k → τ≈2.4s）。若直接用新 Vset+2V 判定，下调设定
 *          会被误判为 Vout OVP。故相对阈值使用包络 env=max(衰减值, Vset)：
 *          衰减按 τ=3.2s（32000 tick，覆盖 C+20%/最慢合法泄放）——稳态 env=Vset，
 *          判据与 docs/15 一致；输出异常抬升/卡在旧高电压时包络约 0.2–0.3s 后超限锁存。
 *          绝对 58V 判据不受影响。
 */
#ifndef APP_VOUT_OVP_DECAY_RC_TICKS
#define APP_VOUT_OVP_DECAY_RC_TICKS 32000u
#endif

/* 保护连续计数（10kHz tick） */
#define APP_VOUT_OVP_COUNT      1u           /**< ECO-021：Vout OVP 连续 1 次（100us）——满足 PR-09 软件 OVP 动作≤200µs（含 ADC 滤波） */
#define APP_VBOOST_OVP_COUNT    3u           /**< Vboost OVP 连续 3 次（300us） */
#define APP_VBUS_FLT_COUNT      10u          /**< Vbus UVLO/OVP 连续 10 次（1ms） */
#define APP_OCP_SW_COUNT        50u          /**< 软件 OCP >1.25A 连续 50 次（5ms） */

/* ---- E6-02/E7-04 LOFC（反馈开路：Rsh/反馈分压断线）保护参数 ---- */
#ifndef APP_LOOP_OPEN_DUTY_Q16
#define APP_LOOP_OPEN_DUTY_Q16  58982u       /**< 占空比饱和阈值 0.90×65536（62259=0.95 上限） */
#endif
#ifndef APP_LOOP_OPEN_COUNT
#define APP_LOOP_OPEN_COUNT     2u           /**< E7-04：连续 2 tick（0.2ms）→ FAULT(0x0C LOOP_OPEN) */
#endif
#ifndef APP_LOOP_OPEN_SOFT_VREF_PCT
#define APP_LOOP_OPEN_SOFT_VREF_PCT 90u      /**< BUCK_SOFT 仅在 Vref≥90%×Vset（软启后段）才判 LOFC */
#endif
#ifndef APP_LOOP_OPEN_VOUT_DIV
#define APP_LOOP_OPEN_VOUT_DIV  4u           /**< E7-04：Vout < 1/4 × Vref（0.25×）才计 LOFC */
#endif

/* ---- E7-03 Buck PTC（F2 环外）压降补偿 ---- */
#ifndef BUCK_PTC_COMP_MOHM
#define BUCK_PTC_COMP_MOHM      100u         /**< 补偿电阻 0.10Ω（100mΩ）：vref_comp = vref + min(Iout×R, 150mV) */
#endif
#ifndef BUCK_PTC_COMP_MAX_MV
#define BUCK_PTC_COMP_MAX_MV    150u         /**< 补偿上限 150mV */
#endif

/* ---- E7-05 硬件 Vout OVP 识别阈值 ---- */
#ifndef APP_HW_OVP_VOUT_MV
#define APP_HW_OVP_VOUT_MV      56000u       /**< BKIN 时 Vout>56V 判 U8-7 硬件 OVP（0x0D），否则 U8-1 OCP（0x01） */
#endif

/* ---- E7-10 Buck CV 输出过冲封波（RUN/BUCK_SOFT，CV 路径；sim_eco007 F2 开路 14.07V 过冲） ---- */
#ifndef BUCK_OVERSHOOT_GUARD_MV
#define BUCK_OVERSHOOT_GUARD_MV   300u       /**< Vout > vref_comp + 300mV → 立即 duty=0（抑制 burst），锁存 ovs_suspend */
#endif
#ifndef BUCK_OVERSHOOT_RELEASE_MV
#define BUCK_OVERSHOOT_RELEASE_MV 20u        /**< ECO-021：Vout < vref_comp + 20mV 才解除 ovs（原 100mV）；避免 ADC 滤波滞后导致卸负载时 OVS 反复触发极限环 */
#endif

/* CC 电流环 PI（增量式）：d_i += (KP_Q8·Δe + KI_Q8·e)/256，e 单位 mA，d 单位 Q16
 * 由 tools/sim/sim_system.py 的 kp_i=0.15 [duty/A]、ki_i=300 [1/s]（Ts=100us）换算：
 *   KP = 0.15*65536/1000 = 9.83 Q16/mA → Q8 = 2516
 *   KI = 0.03*65536/1000 = 1.97 Q16/mA/tick → Q8 = 503
 * ⚠ 仅按仿真取值移植，EVT 实测需复核（CC 带宽 100–200Hz） */
#ifndef APP_CC_KP_Q8
/* ECO-022: CC 进入/退出阈值（比例 1.5%×Ilim，下限 2mA；退出为 2/3 阈值）：避免负载恰为限流点时 CC/CV 抖动、CV 环被冻结导致 LC 振铃恢复慢 */
#define APP_CC_KP_Q8 503
#endif
#ifndef APP_CC_KI_Q8
#define APP_CC_KI_Q8 42
#endif

/* ====================================================================== */
/* 3. 输入 / 输出 / HAL 回调 / 上下文                                      */
/* ====================================================================== */

/** @brief 单次 10kHz tick 的输入（采样已换算为 mV/mA，设定为目标值，命令为单次脉冲） */
typedef struct {
    uint32_t vout_mv;      /**< 实测输出电压（mV） */
    uint32_t iout_ma;      /**< 实测输出电流（mA） */
    uint32_t vbus_mv;      /**< 实测整流母线 Vbus（mV） */
    uint32_t vboost_mv;    /**< 实测 Boost 母线 Vboost（mV） */
    uint32_t vset_mv;      /**< 输出电压设定（mV，0.1V 步进） */
    uint16_t iset_ma;      /**< 输出电流设定（mA，10mA 步进，50..1000） */
    uint32_t vbset_mv;     /**< Boost 设定（mV，0.5V 步进，30000..65000） */
    uint8_t bkin_flag;     /**< 1=TIM1 BKIN 触发标志（已读清，单次脉冲） */
    uint8_t reset_req;     /**< 1=RESET 请求（FAULT 且已放电 / STANDBY 且已放电 时回 INIT） */
    uint8_t out_on_req;    /**< 1=OUT ON 请求（STANDBY -> INV_START） */
    uint8_t out_off_req;   /**< 1=OUT OFF 请求（RUN -> STANDBY） */
    uint8_t standby_req;   /**< 1=进 STANDBY 请求（长按/命令，与 out_off_req 等效） */
} app_logic_in_t;

/**
 * @brief 硬件动作回调（由 BSP 实现；在 10kHz 中断上下文调用，只允许寄存器/GPIO 短写）
 * @note 任一成员可为 NULL（主机测试可只挂部分回调）。
 *       调用时机：仅在输出相对上一 tick 发生变化时；进入 FAULT 时立即按
 *       Buck→Boost→逆变→PB14→MOE 顺序全关并调用 on_fault。
 */
typedef struct {
    void (*set_buck)(uint8_t enable, uint32_t duty_q16);     /**< CH3：使能 + Q16 占空比 */
    void (*set_boost)(uint8_t enable, uint32_t duty_q16);    /**< CH4：使能 + Q16 占空比 */
    void (*set_inverter)(uint8_t enable);                    /**< CH1/CH2 50% 固定方波 */
    void (*set_bypass)(uint8_t on);                          /**< PB14 预充旁路 P-MOS（高=吸合） */
    void (*set_moe)(uint8_t enable);                         /**< TIM1 主输出使能 MOE */
    void (*set_run_led)(uint8_t on);                         /**< PC13 运行灯 */
    void (*on_fault)(uint8_t fault_code);                    /**< 故障通知（记录/OLED 标志/关输出） */
} app_logic_hal_t;

/** @brief 单次 tick 输出（全部字段每 tick 刷新） */
typedef struct {
    uint32_t buck_duty_q16;   /**< Buck（CH3）占空比 Q16，0..BUCK_DUTY_MAX_Q16 */
    uint32_t boost_duty_q16;  /**< Boost（CH4）占空比 Q16，0..BOOST_DUTY_MAX_Q16 */
    uint8_t buck_en;          /**< 1=Buck 通道使能（BUCK_SOFT/RUN） */
    uint8_t boost_en;         /**< 1=Boost 通道使能（BOOST_SOFT 起） */
    uint8_t inv_en;           /**< 1=逆变使能（INV_START..RUN） */
    uint8_t moe;              /**< 1=TIM1 MOE 主输出使能 */
    uint8_t bypass;           /**< 1=PB14 旁路吸合 */
    uint8_t run_led;          /**< 1=运行灯亮（RUN） */
    app_state_t state;        /**< 当前状态 */
    app_fault_t fault;        /**< 锁存故障码 */
    uint32_t vref_mv;         /**< 斜坡后的 Vout 参考（mV） */
    uint32_t vbref_mv;        /**< 斜坡后的 Vboost 参考（mV） */
    uint16_t ilim_ma;         /**< 当前生效的 Buck 限流（mA）：min(Iset,1A,14W/Vref)，软启再 ≤BUCK_SOFT_ILIM_MA */
    uint8_t mode_cv;          /**< 1=CV（电压环），0=CC（电流环接管、电压环冻结） */
    uint8_t buck_burst;       /**< 1=Buck 轻载 burst 模式激活 */
    uint8_t buck_suspend;     /**< 1=burst 内暂停 Buck 脉冲（Vout≥Vref+33mV，duty=0） */
    uint8_t buck_ovs_suspend; /**< 1=E7-10 输出过冲封波（Vout>Vref_comp+300mV；duty=0，抑制 burst） */
    uint8_t boost_burst;      /**< 1=Boost 轻载 DCM burst 模式激活 */
    uint8_t boost_suspend;    /**< 1=burst 内暂停 Boost 脉冲（Vboost≥max(vbref,vbset)+300mV，duty=0） */
    uint8_t boost_guard;      /**< 1=Boost OVP 守卫生效（Vboost>max(vbref,vbset)+1.5V，封脉冲） */
    uint8_t reset_blocked;    /**< 1=RESET 被拒（未放电）；仅该 tick 有效 */
    uint32_t k_buck_q16;      /**< 本 tick 使用的 Buck 增益调度 K_eff（Q16） */
    uint32_t k_boost_q16;     /**< 本 tick 使用的 Boost 有效增益（Q16，软启 ×18；交接后为调度 K） */
    uint32_t state_ms;        /**< 已进入当前状态的毫秒数 */
} app_logic_out_t;

/** @brief 逻辑上下文（含全部内部状态；测试可直接检查字段） */
typedef struct {
    app_state_t state;             /**< 当前状态 */
    app_fault_t fault;             /**< 锁存故障码 */
    app_logic_hal_t hal;           /**< 硬件回调副本 */
    uint8_t hal_present;           /**< 1=已注入回调 */

    /* 时基 */
    uint32_t state_ms;             /**< 当前状态计时（ms） */
    uint32_t uptime_ms;            /**< 上电计时（ms） */
    uint8_t tick_sub;              /**< 0..9：10 tick = 1ms */
    uint16_t stable_ms;            /**< 通用稳定/延时计数（ms） */

    /* 斜坡 */
    uint32_t vref_mv;              /**< Vout 参考（斜坡后） */
    uint32_t vbref_mv;             /**< Vboost 参考（斜坡后） */
    uint32_t ramp_acc_v;           /**< Vout 斜坡小数累加（mV×10） */
    uint32_t ramp_acc_vb;          /**< Vboost 斜坡小数累加 */

    /* 保护连续计数 */
    uint16_t cnt_vout_ovp;         /**< Vout OVP 连续计数 */
    uint16_t cnt_vboost_ovp;       /**< Vboost OVP 连续计数 */
    uint16_t cnt_vbus_uv;          /**< Vbus UVLO 连续计数 */
    uint16_t cnt_vbus_ov;          /**< Vbus OVP 连续计数 */
    uint16_t cnt_ocp;              /**< 软件 OCP 连续计数（tick） */
    uint16_t cnt_loop_open;        /**< E6-02 LOFC 连续计数（tick；条件解除清零） */
    uint32_t vout_ovp_env_mv;      /**< Vout OVP 相对阈值衰减包络（mV，≥当前 Vset） */
    uint32_t vout_ovp_env_acc;     /**< 包络衰减小数累加器 */
    uint32_t vboost_ovp_env_mv;    /**< Vboost OVP 相对阈值衰减包络（mV，≥max(vbref,vbset)） */
    uint32_t vboost_ovp_env_acc;   /**< Vboost 包络衰减小数累加器 */

    /* Buck 控制 */
    ps_biquad_t buck_v;            /**< Buck 电压环 Type III（Q31） */
    int32_t buck_y_q16;            /**< 电压环上次有效输出（Q16 占空比修正） */
    int32_t buck_bias_q16;         /**< 无扰切换偏置（Q16） */
    int32_t cc_duty_q16;           /**< CC 环当前占空比（Q16） */
    int32_t cc_e_prev_ma;          /**< CC 环上一拍误差（mA） */
    uint8_t buck_in_cc;            /**< 1=CC 接管中（电压环冻结） */
    uint16_t cc_hyst_ma;           /**< ECO-022：本 tick CC 进入门槛（1.5%×Ilim，≥2mA）；退出阈值 = 2/3 */
    uint8_t buck_burst;            /**< 1=轻载 burst 模式 */
    uint8_t buck_suspend;          /**< 1=burst 内暂停脉冲 */
    uint8_t buck_ovs_suspend;      /**< 1=E7-10 CV 输出过冲封波（RUN/BUCK_SOFT；Vout>vref_comp+300mV） */
    uint32_t buck_duty_prev_q16;   /**< 上一 tick Buck 占空比（BUCK_SOFT 斜率限制用；RUN 直接跟随） */
    int32_t buck_i_load_est_q8;    /**< D1 负载电流估计 EMA（mA×256，τ=5ms，由 iout 采样滤波） */

    /* Boost 控制 */
    ps_biquad_t boost_v;           /**< Boost 电压环 Type III（Q31） */
    uint8_t boost_burst;           /**< 1=轻载 DCM burst 模式 */
    uint8_t boost_suspend;         /**< 1=burst 内暂停脉冲 */
    uint8_t boost_guard;           /**< 1=OVP 守卫封脉冲 */
    uint32_t boost_duty_prev_q16;  /**< 上一 tick Boost 占空比（仅 BOOST_SOFT 交接前软启 slew 用） */
    int32_t boost_p_est_q8;        /**< D4 Boost 输出功率估计 EMA（mW×256，τ=2ms） */
    uint16_t boost_handoff_ms;     /**< E5-30：交接带（|Vboost−Vset|<300mV）内连续毫秒计数 */
    uint8_t boost_handoff_done;    /**< E5-30：1=已切回调度 K（soft_gain_off，状态仍 BOOST_SOFT） */

    /* 诊断/观测 */
    uint32_t k_buck_q16;           /**< 最近 Buck K_eff */
    uint32_t k_boost_q16;          /**< 最近 Boost 有效增益 */
    app_logic_out_t last_out;      /**< 上一 tick 输出（变化检测与 OLED/遥测） */
} app_logic_ctx_t;

/* ====================================================================== */
/* 4. 接口                                                                */
/* ====================================================================== */

/**
 * @brief 初始化逻辑上下文（状态=INIT、故障=NONE、全部控制器/计数器清零）
 * @param ctx 逻辑上下文
 * @param hal 硬件回调集合；可为 NULL（纯逻辑/主机测试）
 * @note 初始化时立即调用一次"全关"回调（若提供），确保上电首先进入安全态。
 */
void app_logic_init(app_logic_ctx_t *ctx, const app_logic_hal_t *hal);

/**
 * @brief 10kHz 控制 tick：时基 -> BKIN -> 保护连续计数 -> 状态机 -> 环路 -> 输出/回调
 * @param ctx 逻辑上下文
 * @param in  本 tick 输入（采样换算值/设定/命令脉冲）
 * @param out 本 tick 输出（全部字段刷新；state/fault 为 tick 结束时的值）
 * @note 仅在中断上下文调用；内部无浮点、无除零（除数均检查）、无动态内存。
 */
void app_logic_step(app_logic_ctx_t *ctx, const app_logic_in_t *in, app_logic_out_t *out);

/**
 * @brief 由应用层强制进入 FAULT（如外部故障源），锁存故障码并立即全关输出
 * @param ctx   逻辑上下文
 * @param fault 故障码（APP_FLT_NONE 无效，忽略）
 * @note 非 ISR 安全限制同 step；已被逻辑自身锁存时保持原故障码。
 */
void app_logic_fault(app_logic_ctx_t *ctx, app_fault_t fault);

/**
 * @brief E7-03 Buck PTC 压降补偿（mV）：min(iout_ma × BUCK_PTC_COMP_MOHM / 1000, BUCK_PTC_COMP_MAX_MV)
 * @param iout_ma 实测输出电流（mA，当前采样值）
 * @return 补偿电压（mV，0..150；整数截断保守）
 * @note 用于电压环参考 vref_comp = vref + 本值；保护/OVP/CC/状态判据仍用原 vref/vset。
 */
uint32_t app_logic_ptc_comp_mv(uint32_t iout_ma);

/**
 * @brief 状态名（完整英文，如 "BOOST_SOFT"）
 * @param s 状态
 * @return 静态常量字符串
 */
const char *app_logic_state_str(app_state_t s);

/**
 * @brief 故障名（短英文，适合 128x64 OLED 一行，如 "HW_OCP"、"VBOOST_OVP"）
 * @param f 故障码
 * @return 静态常量字符串
 */
const char *app_logic_fault_str(app_fault_t f);

/**
 * @brief 生成 OLED 4 行显示文本（主循环 5Hz 调用，非中断上下文）
 * @param ctx   逻辑上下文（取状态/故障/控制标志）
 * @param in    最近一次采样/设定输入（取 Vout/Iout/Vset/Iset/Vboost）
 * @param lines 输出：4 行文本，每行 ≤21 字符（6x8 字体 128 宽），缓冲区各 24 字节
 * @note 内部使用 snprintf；禁止在 10kHz 中断中调用。
 */
void app_logic_format_oled(const app_logic_ctx_t *ctx, const app_logic_in_t *in, char lines[4][24]);

#ifdef __cplusplus
}
#endif

#endif /* APP_LOGIC_H */
