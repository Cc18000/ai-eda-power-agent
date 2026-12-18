/**
 * @file app_logic.c
 * @brief 电源控制纯 C 逻辑实现（整数定点，HAL 无关；详见 app_logic.h 文件头说明）
 * @details 设计要点：
 *          - Buck 电压环：Type III（ps_biquad_step_q31，Q31 系数）→ 修正量 + 前馈
 *            d_ff=clamp(Vref/Vboost,0,0.85) + bumpless 偏置；输出饱和时条件冻结（抗饱和）。
 *          - CC 电流环：增量式 PI（Q8 系数，移植 tools/sim kp_i/ki_i）；d_i 超限输出小于
 *            电压环时接管（CC），电压环冻结；恢复 CV 时用偏置+d_ff 从当前占空比无扰起步。
 *          - 限流包络：ps_ilimit_ma(Vref, Iset)=min(Iset,1A,25W/Vref)（RUN）；
 *            BUCK_SOFT 再与 BUCK_SOFT_ILIM_MA（默认 0.8A）取小。
 *          - Boost 电压环：Type III + 前馈 1−Vbus/Vbref（与 tools/sim 一致）；BOOST_SOFT
 *            期间 K_eff × APP_BOOST_SOFT_K_MULT（默认 16），邻近目标切回调度 K；
 *            OVP 守卫 Vboost>Vset+1.5V 立即封脉冲（回差 0.2V）；轻载 DCM 用 ±0.3V 滞回 burst。
 *          - Buck 轻载 burst（D1）：Iout<40mA 进入、>80mA 退出；±40mV 滞回封/恢复脉冲。
 *          - 保护：ps_protect_mask 连续计数 + 软件 OCP（>1.25A 持续 5ms）+ BKIN 立即锁存。
 */
#include "app_logic.h"
#include <string.h>
#include <stdio.h>

/* ====================================================================== */
/* 内部工具                                                                */
/* ====================================================================== */

/** @brief 无符号限幅 */
static uint32_t clamp_u32(uint32_t v, uint32_t lo, uint32_t hi)
{
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

/** @brief 有符号限幅 */
static int32_t clamp_i32(int32_t v, int32_t lo, int32_t hi)
{
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

/** @brief int64 → int32 饱和 */
static int32_t sat_i32(int64_t v)
{
    if (v > 2147483647LL) return 2147483647;
    if (v < -2147483647LL) return -2147483647;
    return (int32_t)v;
}

/** @brief mV（有符号）转 Q16 伏：mv * 65536 / 1000 */
static int32_t mv_to_q16(int32_t mv)
{
    return sat_i32((((int64_t)mv) << 16) / 1000);
}

/** @brief Q16 增益 × Q16 误差 → Q16（64 位中间量，饱和到 int32） */
static int32_t q16_mul(int32_t k_q16, int32_t e_q16)
{
    return sat_i32(((int64_t)k_q16 * (int64_t)e_q16) >> 16);
}

/** @brief 无符号变化率限幅：每 tick 最多变化 max_step */
static uint32_t slew_u32(uint32_t prev, uint32_t target, uint32_t max_step)
{
    if (target > prev) {
        uint32_t d = target - prev;
        return (d > max_step) ? (prev + max_step) : target;
    } else {
        uint32_t d = prev - target;
        return (d > max_step) ? (prev - max_step) : target;
    }
}

/** @brief 无符号绝对差 */
static uint32_t abs_diff_u32(uint32_t a, uint32_t b)
{
    return (a >= b) ? (a - b) : (b - a);
}

/**
 * @brief 参考斜坡：每 100us tick 按 rate_mv_per_ms 推进（0.1ms 分辨率，累加器保留 1/10 mV）
 * @param val            被更新值（mV）
 * @param target         目标（mV）
 * @param rate_mv_per_ms 斜率（mV/ms）
 * @param acc            小数累加器（0..9）
 */
static void ramp_toward(uint32_t *val, uint32_t target, uint32_t rate_mv_per_ms, uint32_t *acc)
{
    if (*val == target) {
        *acc = 0;
        return;
    }
    *acc += rate_mv_per_ms;
    uint32_t step = *acc / 10u;
    *acc %= 10u;
    if (*val < target) {
        *val = (target - *val <= step) ? target : (*val + step);
    } else {
        *val = (*val - target <= step) ? target : (*val - step);
    }
}

/* ====================================================================== */
/* 状态/控制复位与故障处理                                                  */
/* ====================================================================== */

/** @brief 清空全部控制器/保护计数/斜坡状态（不改变 state/fault） */
static void clear_control_state(app_logic_ctx_t *c)
{
    ps_biquad_reset(&c->buck_v);
    ps_biquad_reset(&c->boost_v);
    c->buck_y_q16 = 0;
    c->buck_bias_q16 = 0;
    c->cc_duty_q16 = 0;
    c->cc_e_prev_ma = 0;
    c->buck_in_cc = 0;
    c->buck_burst = 0;
    c->buck_suspend = 0;
    c->boost_burst = 0;
    c->boost_suspend = 0;
    c->boost_guard = 0;
    c->buck_duty_prev_q16 = 0;
    c->boost_duty_prev_q16 = 0;
    c->cnt_vout_ovp = 0;
    c->cnt_vboost_ovp = 0;
    c->cnt_vbus_uv = 0;
    c->cnt_vbus_ov = 0;
    c->cnt_ocp = 0;
    c->vout_ovp_env_mv = 0;
    c->vout_ovp_env_acc = 0;
    c->ramp_acc_v = 0;
    c->ramp_acc_vb = 0;
    c->k_buck_q16 = 0;
    c->k_boost_q16 = 0;
}

/**
 * @brief 切换状态并按目标状态做进入动作（清计时/按需清控制器）
 * @param c 逻辑上下文
 * @param s 目标状态
 * @note BOOST_SOFT 的 vbref 初值依赖 Vbus 采样，由调用方在 enter_state 后设置。
 */
static void enter_state(app_logic_ctx_t *c, app_state_t s)
{
    c->state = s;
    c->state_ms = 0;
    c->stable_ms = 0;
    c->ramp_acc_v = 0;
    c->ramp_acc_vb = 0;
    switch (s) {
    case APP_ST_INIT:
        c->fault = APP_FLT_NONE;
        clear_control_state(c);
        c->vref_mv = 0;
        c->vbref_mv = 0;
        break;
    case APP_ST_BOOST_SOFT:
        /* 只重置 Boost 环路；vbref 由调用方设为 min(Vbus+1V, VBset) */
        ps_biquad_reset(&c->boost_v);
        c->boost_burst = 0;
        c->boost_suspend = 0;
        c->boost_guard = 0;
        c->boost_duty_prev_q16 = 0;
        break;
    case APP_ST_BUCK_SOFT:
        c->vref_mv = 0;
        ps_biquad_reset(&c->buck_v);
        c->buck_y_q16 = 0;
        c->buck_bias_q16 = 0;
        c->cc_duty_q16 = 0;
        c->cc_e_prev_ma = 0;
        c->buck_in_cc = 0;
        c->buck_burst = 0;
        c->buck_suspend = 0;
        c->buck_duty_prev_q16 = 0;
        break;
    case APP_ST_INV_START:
    case APP_ST_BYPASS:
    case APP_ST_RUN:
        break;
    case APP_ST_STANDBY:
    case APP_ST_FAULT:
        clear_control_state(c);
        break;
    default:
        break;
    }
}

/** @brief 故障时直接调用全部"关"回调（顺序：Buck → Boost → 逆变 → PB14 → MOE → 灯） */
static void hw_emergency_off(app_logic_ctx_t *c)
{
    if (!c->hal_present) return;
    if (c->hal.set_buck) c->hal.set_buck(0, 0);
    if (c->hal.set_boost) c->hal.set_boost(0, 0);
    if (c->hal.set_inverter) c->hal.set_inverter(0);
    if (c->hal.set_bypass) c->hal.set_bypass(0);
    if (c->hal.set_moe) c->hal.set_moe(0);
    if (c->hal.set_run_led) c->hal.set_run_led(0);
}

/**
 * @brief 进入 FAULT：锁存故障码、立即全关并通知（同步填充 out，调用方随后 return）
 * @param c 逻辑上下文
 * @param o 本 tick 输出
 * @param f 故障码
 */
static void enter_fault(app_logic_ctx_t *c, app_logic_out_t *o, app_fault_t f)
{
    c->state = APP_ST_FAULT;
    c->fault = f;
    c->state_ms = 0;
    c->stable_ms = 0;
    clear_control_state(c);
    hw_emergency_off(c);
    if (c->hal_present && c->hal.on_fault) c->hal.on_fault((uint8_t)f);

    memset(o, 0, sizeof(*o));
    o->state = APP_ST_FAULT;
    o->fault = f;
    o->mode_cv = 1;
    o->vref_mv = c->vref_mv;
    o->vbref_mv = c->vbref_mv;
    o->state_ms = 0;
    c->last_out = *o;
}

/**
 * @brief 输出变化检测并调用 HAL 回调（只在字段变化时写硬件，减少 ISR 开销）
 * @param c 逻辑上下文（含 last_out 快照）
 * @param o 本 tick 输出
 */
static void emit_outputs(app_logic_ctx_t *c, const app_logic_out_t *o)
{
    if (c->hal_present) {
        const app_logic_out_t *l = &c->last_out;
        if (c->hal.set_buck && (o->buck_en != l->buck_en || o->buck_duty_q16 != l->buck_duty_q16))
            c->hal.set_buck(o->buck_en, o->buck_duty_q16);
        if (c->hal.set_boost && (o->boost_en != l->boost_en || o->boost_duty_q16 != l->boost_duty_q16))
            c->hal.set_boost(o->boost_en, o->boost_duty_q16);
        if (c->hal.set_inverter && o->inv_en != l->inv_en)
            c->hal.set_inverter(o->inv_en);
        if (c->hal.set_bypass && o->bypass != l->bypass)
            c->hal.set_bypass(o->bypass);
        if (c->hal.set_moe && o->moe != l->moe)
            c->hal.set_moe(o->moe);
        if (c->hal.set_run_led && o->run_led != l->run_led)
            c->hal.set_run_led(o->run_led);
    }
    c->last_out = *o;
}

/**
 * @brief 保护连续计数检查（按状态使能对应保护；条件消失即清计数）
 * @param c     逻辑上下文
 * @param in    输入
 * @param vset  限幅后的 Vout 设定（mV）
 * @param vbset 限幅后的 Vboost 设定（mV）
 * @return 触发故障码；APP_FLT_NONE 表示本 tick 无新故障
 * @note 使能规则：
 *       - Vout OVP / Vboost OVP：BOOST_SOFT、BUCK_SOFT、RUN（Vout 有输出之后）
 *       - Vbus UVLO：BYPASS 起（INV_START 预充期间 Vbus 从 0 上升，必须屏蔽）
 *       - Vbus OVP：INV_START 起（过压即异常）
 *       - 软件 OCP（>1.25A 连续 50 tick=5ms）：BUCK_SOFT、RUN
 *       - INIT / STANDBY / FAULT：全部屏蔽并清计数
 */
static app_fault_t protect_check(app_logic_ctx_t *c, const app_logic_in_t *in,
                                 uint32_t vset, uint32_t vbset)
{
    uint32_t vout_ovp_set;
    uint32_t vboost_ovp_set;
    uint32_t mask;
    app_state_t st = c->state;
    uint8_t vout_en = (st == APP_ST_BOOST_SOFT || st == APP_ST_BUCK_SOFT || st == APP_ST_RUN) ? 1u : 0u;
    uint8_t vbus_uv_en = (st == APP_ST_BYPASS || st == APP_ST_BOOST_SOFT ||
                          st == APP_ST_BUCK_SOFT || st == APP_ST_RUN) ? 1u : 0u;
    uint8_t vbus_ov_en = (st == APP_ST_INV_START || st == APP_ST_BYPASS ||
                          st == APP_ST_BOOST_SOFT || st == APP_ST_BUCK_SOFT || st == APP_ST_RUN) ? 1u : 0u;
    uint8_t ocp_en = (st == APP_ST_BUCK_SOFT || st == APP_ST_RUN) ? 1u : 0u;

    /* Vout OVP 相对阈值：衰减包络 env（每 tick 按 env/32000 衰减，再不低于 Vset）。
     * 稳态 env==Vset（判据与 docs/15 一致）；RUN 下调 Vset 时允许输出经 10k 预负载
     * 缓慢泄放而不误触发（详见 app_logic.h 宏说明）。 */
    c->vout_ovp_env_acc += c->vout_ovp_env_mv;
    while (c->vout_ovp_env_acc >= APP_VOUT_OVP_DECAY_RC_TICKS) {
        c->vout_ovp_env_acc -= APP_VOUT_OVP_DECAY_RC_TICKS;
        if (c->vout_ovp_env_mv > 0u) c->vout_ovp_env_mv--;
    }
    if (c->vout_ovp_env_mv < vset) {
        c->vout_ovp_env_mv = vset;
        c->vout_ovp_env_acc = 0u;
    }
    vout_ovp_set = c->vout_ovp_env_mv;

    /* Vboost OVP 相对阈值：max(VBset, Vbref)。RUN 下调 VBset 时 Vbref 按 0.1V/ms 斜坡下降，
     * 实测 Vboost 跟随 Vbref；避免按尚未到位的新 VBset+3V 立即误触发。 */
    vboost_ovp_set = (c->vbref_mv > vbset) ? c->vbref_mv : vbset;

    mask = ps_protect_mask(in->vout_mv, in->vboost_mv, in->vbus_mv,
                           vout_ovp_set, vboost_ovp_set, in->iout_ma);

    if (vout_en && (mask & PS_FLT_VOUT_OVP)) {
        if (++c->cnt_vout_ovp >= APP_VOUT_OVP_COUNT) return APP_FLT_VOUT_OVP;
    } else {
        c->cnt_vout_ovp = 0;
    }
    if (vout_en && (mask & PS_FLT_VBOOST_OVP)) {
        if (++c->cnt_vboost_ovp >= APP_VBOOST_OVP_COUNT) return APP_FLT_VBOOST_OVP;
    } else {
        c->cnt_vboost_ovp = 0;
    }
    if (vbus_uv_en && (mask & PS_FLT_VBUS_UVLO)) {
        if (++c->cnt_vbus_uv >= APP_VBUS_FLT_COUNT) return APP_FLT_VBUS_UVLO;
    } else {
        c->cnt_vbus_uv = 0;
    }
    if (vbus_ov_en && (mask & PS_FLT_VBUS_OVP)) {
        if (++c->cnt_vbus_ov >= APP_VBUS_FLT_COUNT) return APP_FLT_VBUS_OVP;
    } else {
        c->cnt_vbus_ov = 0;
    }
    if (ocp_en && (mask & PS_FLT_OCP_SW)) {
        if (++c->cnt_ocp >= APP_OCP_SW_COUNT) return APP_FLT_OCP_SW_ABN;
    } else {
        c->cnt_ocp = 0;
    }
    return APP_FLT_NONE;
}

/* ====================================================================== */
/* Buck 控制（电压环 Type III + CC PI + 轻载 burst）                        */
/* ====================================================================== */

/**
 * @brief Buck 单 tick 控制：计算 CH3 占空比/模式/限流，写入 out
 * @param c           逻辑上下文
 * @param in          输入（Vout/Iout/Vboost 采样）
 * @param o           输出（本函数写 buck_duty_q16/mode_cv/buck_burst/buck_suspend/ilim_ma/k_buck_q16）
 * @param ilim_ma     本 tick 限流值（mA）
 * @param allow_burst 1=允许轻载 burst（仅 RUN）；0=BUCK_SOFT
 * @note 调用前 c->vref_mv 已更新；本函数不检查故障，FAULT/STANDBY 不调用。
 */
static void buck_control(app_logic_ctx_t *c, const app_logic_in_t *in, app_logic_out_t *o,
                         uint32_t ilim_ma, uint8_t allow_burst)
{
    const uint32_t vref = c->vref_mv;
    const int32_t dmax = (int32_t)BUCK_DUTY_MAX_Q16;
    const uint32_t k = ps_buck_k_q16(in->vboost_mv);
    uint32_t d_ff = 0;
    int32_t err_mv;
    int32_t e_i;
    int32_t d_cmd = 0;
    uint32_t target;
    uint32_t duty;

    c->k_buck_q16 = k;
    o->k_buck_q16 = k;
    o->ilim_ma = (uint16_t)ilim_ma;

    /* ---- 轻载 burst 模式管理（D1，仅 RUN） ---- */
    if (allow_burst) {
        if (!c->buck_burst) {
            if (in->iout_ma < APP_BUCK_BURST_ENTER_MA && !c->buck_in_cc) {
                c->buck_burst = 1;
            }
        } else if (in->iout_ma > APP_BUCK_BURST_EXIT_MA) {
            /* 负载回升：退出 burst，重起 Type III（从当前前馈占空比起步） */
            c->buck_burst = 0;
            c->buck_suspend = 0;
            c->buck_in_cc = 0;
            ps_biquad_reset(&c->buck_v);
            c->buck_bias_q16 = 0;
            c->buck_y_q16 = 0;
            c->cc_duty_q16 = 0;
            c->cc_e_prev_ma = 0;
        }
    } else {
        c->buck_burst = 0;
        c->buck_suspend = 0;
    }

    if (c->buck_burst) {
        if (!c->buck_suspend &&
            (int32_t)in->vout_mv >= (int32_t)vref + (int32_t)APP_BUCK_BURST_BAND_MV) {
            /* Vout ≥ Vref+40mV：暂停 Buck 脉冲并复位环路 */
            c->buck_suspend = 1;
            ps_biquad_reset(&c->buck_v);
            c->buck_bias_q16 = 0;
            c->buck_y_q16 = 0;
            c->buck_in_cc = 0;
            c->cc_duty_q16 = 0;
            c->cc_e_prev_ma = 0;
        } else if (c->buck_suspend &&
                   (int32_t)in->vout_mv <= (int32_t)vref - (int32_t)APP_BUCK_BURST_BAND_MV) {
            /* Vout ≤ Vref−40mV：恢复 Type III（前馈起步） */
            c->buck_suspend = 0;
            ps_biquad_reset(&c->buck_v);
            c->buck_bias_q16 = 0;
            c->buck_y_q16 = 0;
            c->buck_in_cc = 0;
            c->cc_duty_q16 = 0;
            c->cc_e_prev_ma = 0;
        }
    }

    o->buck_burst = c->buck_burst;
    o->buck_suspend = c->buck_suspend;

    if (c->buck_suspend) {
        c->buck_duty_prev_q16 = 0;
        o->buck_duty_q16 = 0;
        o->mode_cv = 1;
        return;
    }

    /* ---- 前馈 d_ff = clamp(Vref / Vboost_meas, 0, 0.85) ---- */
    if (in->vboost_mv > 0u) {
        uint64_t ff = (((uint64_t)vref) << 16) / (uint64_t)in->vboost_mv;
        d_ff = (ff > APP_BUCK_FF_MAX_Q16) ? APP_BUCK_FF_MAX_Q16 : (uint32_t)ff;
    }

    err_mv = (int32_t)vref - (int32_t)in->vout_mv;
    e_i = (int32_t)ilim_ma - (int32_t)in->iout_ma;

    if (!c->buck_in_cc) {
        /* ---- 电压环：Type III；饱和时条件冻结（条件积分抗饱和） ---- */
        ps_biquad_t backup = c->buck_v;
        int32_t e_in = q16_mul((int32_t)k, mv_to_q16(err_mv));
        int32_t y = ps_biquad_step_q31(&c->buck_v, e_in);
        int64_t raw = (int64_t)d_ff + (int64_t)c->buck_bias_q16 + (int64_t)y;
        int32_t d_v;

        if (raw > (int64_t)dmax) {
            d_v = dmax;
            if (err_mv > 0) c->buck_v = backup;   /* 误差继续推向饱和：冻结积分器 */
        } else if (raw < 0) {
            d_v = 0;
            if (err_mv < 0) c->buck_v = backup;
        } else {
            d_v = (int32_t)raw;
        }
        /* 记录有效环路输出，供 CC 冻结期间重构 d_v */
        c->buck_y_q16 = sat_i32((int64_t)d_v - (int64_t)d_ff - (int64_t)c->buck_bias_q16);

        /* CC 环跟踪（bumpless）：CV 时 d_i 跟随 d_v */
        c->cc_duty_q16 = d_v;
        c->cc_e_prev_ma = e_i;

        if (e_i < 0) {
            /* 电流超过限值：进入 CC，电压环冻结 */
            c->buck_in_cc = 1;
            int32_t delta = (int32_t)(((int64_t)APP_CC_KI_Q8 * (int64_t)e_i) / 256);
            int32_t nd = clamp_i32(sat_i32((int64_t)d_v + (int64_t)delta), 0, dmax);
            c->cc_duty_q16 = nd;
            c->cc_e_prev_ma = e_i;
            d_cmd = nd;
        } else {
            d_cmd = d_v;
        }
    } else {
        /* ---- CC 模式：电压环冻结；增量式 PI ---- */
        int32_t d_v = clamp_i32(sat_i32((int64_t)d_ff + (int64_t)c->buck_bias_q16 + (int64_t)c->buck_y_q16), 0, dmax);
        int32_t de = e_i - c->cc_e_prev_ma;
        int32_t delta = (int32_t)(((int64_t)APP_CC_KP_Q8 * (int64_t)de +
                                   (int64_t)APP_CC_KI_Q8 * (int64_t)e_i) / 256);
        int32_t nd = clamp_i32(sat_i32((int64_t)c->cc_duty_q16 + (int64_t)delta), 0, dmax);
        c->cc_duty_q16 = nd;
        c->cc_e_prev_ma = e_i;

        if (e_i >= 0 && nd >= d_v) {
            /* 电流回落且 CC 不再要求更低占空比：无扰回 CV（从当前占空比起步） */
            c->buck_in_cc = 0;
            ps_biquad_reset(&c->buck_v);
            c->buck_y_q16 = 0;
            c->buck_bias_q16 = sat_i32((int64_t)nd - (int64_t)d_ff);
            d_cmd = nd;
        } else {
            d_cmd = nd;
        }
    }

    /* ---- 限幅 + 变化率限制 + 最小脉宽钳位 ---- */
    target = (d_cmd > dmax) ? (uint32_t)dmax : (uint32_t)d_cmd;
    duty = slew_u32(c->buck_duty_prev_q16, target, BUCK_DUTY_SLEW_Q16);
    if (duty < APP_BUCK_MIN_PULSE_Q16) duty = 0u;
    c->buck_duty_prev_q16 = duty;
    o->buck_duty_q16 = duty;
    o->mode_cv = c->buck_in_cc ? 0u : 1u;
}

/* ====================================================================== */
/* Boost 控制（Type III + 前馈 + 软启增益 + OVP 守卫 + 轻载 DCM burst）     */
/* ====================================================================== */

/**
 * @brief Boost 单 tick 控制：计算 CH4 占空比/守卫/burst，写入 out
 * @param c           逻辑上下文
 * @param in          输入（Vbus/Vboost）
 * @param o           输出（本函数写 boost_duty_q16/boost_burst/boost_suspend/boost_guard/k_boost_q16）
 * @param vbset       限幅后的 Vboost 设定（mV）
 * @param soft_gain   1=软启增益（×APP_BOOST_SOFT_K_MULT，仅 BOOST_SOFT）；0=调度 K
 * @param allow_burst 1=允许轻载 DCM burst（仅 RUN）；0=软启/不启用
 * @note 调度 K = ps_boost_k_q16(Vbus_meas, max(Vbref, 30V))；软启有效增益 = K×16；
 *       前馈 d_ff = clamp(1 − Vbus/Vbref, 0, 0.85)（APP_BOOST_FEEDFORWARD_ENABLE=1 时）。
 *       守卫/封脉冲时立即输出 0 并复位环路（不经变化率限制，确保"立即封波"）。
 */
static void boost_control(app_logic_ctx_t *c, const app_logic_in_t *in, app_logic_out_t *o,
                          uint32_t vbset, uint8_t soft_gain, uint8_t allow_burst)
{
    uint32_t vk = (c->vbref_mv < APP_BOOST_K_SCHED_MIN_MV) ? APP_BOOST_K_SCHED_MIN_MV : c->vbref_mv;
    uint32_t k = ps_boost_k_q16(in->vbus_mv, vk);
    uint32_t k_eff = k;

    if (soft_gain) {
#if APP_BOOST_SOFT_K_MULT > 1u
        if (k > (0xFFFFFFFFu / APP_BOOST_SOFT_K_MULT)) k_eff = 0xFFFFFFFFu;
        else k_eff = k * APP_BOOST_SOFT_K_MULT;
#endif
    }
    c->k_boost_q16 = k_eff;
    o->k_boost_q16 = k_eff;

    /* ---- OVP 守卫（D4）：Vboost > Vset+1.5V 立即封脉冲；回落到 Vset+1.3V 以下解除 ---- */
    if ((int32_t)in->vboost_mv > (int32_t)vbset + (int32_t)APP_BOOST_OVP_GUARD_MV) {
        c->boost_guard = 1;
    } else if (c->boost_guard &&
               (int32_t)in->vboost_mv <
                   (int32_t)vbset + (int32_t)APP_BOOST_OVP_GUARD_MV - (int32_t)APP_BOOST_OVP_GUARD_HYST_MV) {
        c->boost_guard = 0;
    }

    /* ---- 轻载 DCM burst（D4）：按输出功率进入/退出，±300mV 滞回封/恢复脉冲 ---- */
    if (allow_burst) {
        uint64_t pout_mw = ((uint64_t)in->vout_mv * (uint64_t)in->iout_ma) / 1000u;
        if (!c->boost_burst) {
            if (pout_mw < APP_BOOST_BURST_ENTER_MW) c->boost_burst = 1;
        } else if (pout_mw > APP_BOOST_BURST_EXIT_MW) {
            c->boost_burst = 0;
            c->boost_suspend = 0;
            ps_biquad_reset(&c->boost_v);
        }
        if (c->boost_burst) {
            if (!c->boost_suspend &&
                (int32_t)in->vboost_mv >= (int32_t)vbset + (int32_t)APP_BOOST_BURST_BAND_MV) {
                c->boost_suspend = 1;
                ps_biquad_reset(&c->boost_v);
            } else if (c->boost_suspend &&
                       (int32_t)in->vboost_mv <= (int32_t)vbset - (int32_t)APP_BOOST_BURST_BAND_MV) {
                c->boost_suspend = 0;
                ps_biquad_reset(&c->boost_v);
            }
        }
    } else {
        c->boost_burst = 0;
        c->boost_suspend = 0;
    }

    o->boost_burst = c->boost_burst;
    o->boost_suspend = c->boost_suspend;
    o->boost_guard = c->boost_guard;

    if (c->boost_guard || c->boost_suspend) {
        /* 封脉冲：立即归零并复位环路，防积分饱和 */
        ps_biquad_reset(&c->boost_v);
        c->boost_duty_prev_q16 = 0;
        o->boost_duty_q16 = 0;
        return;
    }

    /* ---- 电压环 ---- */
    {
        uint32_t d_ff = 0;
        int32_t err_mv = (int32_t)c->vbref_mv - (int32_t)in->vboost_mv;
        int32_t e_in;
        ps_biquad_t backup = c->boost_v;
        int32_t y;
        int64_t raw;
        uint32_t target;
        uint32_t duty;

#if APP_BOOST_FEEDFORWARD_ENABLE
        if (c->vbref_mv > in->vbus_mv) {
            uint64_t ff = (((uint64_t)(c->vbref_mv - in->vbus_mv)) << 16) / (uint64_t)c->vbref_mv;
            d_ff = (ff > APP_BOOST_FF_MAX_Q16) ? APP_BOOST_FF_MAX_Q16 : (uint32_t)ff;
        }
#endif
        e_in = q16_mul((int32_t)k_eff, mv_to_q16(err_mv));
        y = ps_biquad_step_q31(&c->boost_v, e_in);
        raw = (int64_t)d_ff + (int64_t)y;

        if (raw > (int64_t)BOOST_DUTY_MAX_Q16) {
            target = BOOST_DUTY_MAX_Q16;
            if (err_mv > 0) c->boost_v = backup;   /* 条件积分抗饱和 */
        } else if (raw < 0) {
            target = 0;
            if (err_mv < 0) c->boost_v = backup;
        } else {
            target = (uint32_t)raw;
        }
        duty = slew_u32(c->boost_duty_prev_q16, target, BOOST_DUTY_SLEW_Q16);
        c->boost_duty_prev_q16 = duty;
        o->boost_duty_q16 = duty;
    }
}

/* ====================================================================== */
/* 公开接口                                                                */
/* ====================================================================== */

void app_logic_init(app_logic_ctx_t *ctx, const app_logic_hal_t *hal)
{
    if (!ctx) return;
    memset(ctx, 0, sizeof(*ctx));
    if (hal) {
        ctx->hal = *hal;
        ctx->hal_present = 1;
    }
    ctx->state = APP_ST_INIT;
    ctx->fault = APP_FLT_NONE;
    /* 装载 Type III 系数（app_ctrl_params.h：单位增益 Q31），再复位历史与状态 */
    ps_biquad_init(&ctx->buck_v, APP_BUCK_B_Q31, APP_BUCK_A_Q31);
    ps_biquad_init(&ctx->boost_v, APP_BOOST_B_Q31, APP_BOOST_A_Q31);
    enter_state(ctx, APP_ST_INIT);

    /* 上电第一动作：全部关（PB14=0、MOE=0、占空比 0） */
    if (ctx->hal_present) {
        if (ctx->hal.set_buck) ctx->hal.set_buck(0, 0);
        if (ctx->hal.set_boost) ctx->hal.set_boost(0, 0);
        if (ctx->hal.set_inverter) ctx->hal.set_inverter(0);
        if (ctx->hal.set_bypass) ctx->hal.set_bypass(0);
        if (ctx->hal.set_moe) ctx->hal.set_moe(0);
        if (ctx->hal.set_run_led) ctx->hal.set_run_led(0);
    }
    memset(&ctx->last_out, 0, sizeof(ctx->last_out));
    ctx->last_out.state = APP_ST_INIT;
    ctx->last_out.fault = APP_FLT_NONE;
    ctx->last_out.mode_cv = 1;
}

void app_logic_fault(app_logic_ctx_t *ctx, app_fault_t fault)
{
    app_logic_out_t tmp;
    if (!ctx || fault == APP_FLT_NONE) return;
    if (ctx->state == APP_ST_FAULT) return;   /* 已有锁存故障：保留原故障码 */
    enter_fault(ctx, &tmp, fault);
}

void app_logic_step(app_logic_ctx_t *ctx, const app_logic_in_t *in, app_logic_out_t *out)
{
    app_logic_ctx_t *c = ctx;
    app_logic_out_t o_local;
    app_logic_out_t *o = &o_local;
    uint8_t ms_tick = 0;
    uint8_t off_now = 0;
    uint32_t vset;
    uint32_t iset;
    uint32_t vbset;

    if (!c || !in || !out) return;

    memset(o, 0, sizeof(*o));
    o->state = c->state;
    o->fault = c->fault;
    o->mode_cv = 1;

    /* 1) 设定值防御性限幅（命令层已校验，此处再保证逻辑安全） */
    vset = clamp_u32(in->vset_mv, VOUT_MIN_MV, VOUT_MAX_MV);
    vbset = clamp_u32(in->vbset_mv, VBOOST_SET_MIN_MV, VBOOST_SET_MAX_MV);
    iset = ((uint32_t)in->iset_ma > ISET_MAX_MA) ? (uint32_t)ISET_MAX_MA : (uint32_t)in->iset_ma;

    /* 2) 时基：10 × 100us = 1ms */
    c->tick_sub = (uint8_t)(c->tick_sub + 1u);
    if (c->tick_sub >= 10u) {
        c->tick_sub = 0u;
        c->uptime_ms++;
        if (c->state != APP_ST_FAULT) c->state_ms++;
        ms_tick = 1u;
    }

    /* 3) 硬件 BKIN：任意状态立即锁存 FAULT（硬件已由 BKIN 封波） */
    if (in->bkin_flag && c->state != APP_ST_FAULT) {
        enter_fault(c, out, APP_FLT_HW_OCP);
        return;
    }

    /* 4) 软件保护：逐样本判据 + 连续计数 */
    if (c->state != APP_ST_FAULT) {
        app_fault_t f = protect_check(c, in, vset, vbset);
        if (f != APP_FLT_NONE) {
            enter_fault(c, out, f);
            return;
        }
    }

    /* 5) 状态机 */
    switch (c->state) {
    case APP_ST_INIT:
        /* 自检：Vbus<3V 且 Vout<0.2V 连续 50ms 才允许启动；否则等待放电 */
        if (in->vbus_mv < APP_INIT_VBUS_MAX_MV && in->vout_mv < APP_INIT_VOUT_MAX_MV) {
            if (ms_tick) c->stable_ms++;
            if (c->stable_ms >= APP_INIT_DELAY_MS) {
                enter_state(c, APP_ST_INV_START);
            }
        } else {
            c->stable_ms = 0;
        }
        break;

    case APP_ST_INV_START:
        /* 逆变 50% 固定方波，经 NTC 预充；等待 Vbus 18..25.5V 连续 20ms，超时 300ms */
        o->inv_en = 1;
        o->moe = 1;
        if (in->vbus_mv >= APP_PRECHARGE_VBUS_MIN_MV && in->vbus_mv <= APP_PRECHARGE_VBUS_MAX_MV) {
            if (ms_tick) c->stable_ms++;
            if (c->stable_ms >= PRECHARGE_STABLE_MS) {
                enter_state(c, APP_ST_BYPASS);
                break;
            }
        } else {
            c->stable_ms = 0;
        }
        if (c->state == APP_ST_INV_START && c->state_ms >= PRECHARGE_TIMEOUT_MS) {
            enter_fault(c, out, APP_FLT_BOOT_INV_FAIL);
            return;
        }
        break;

    case APP_ST_BYPASS:
        /* PB14=1 旁路 NTC，20ms 后复核 Vbus 窗口；失败判 BOOT_INV_FAIL */
        o->inv_en = 1;
        o->moe = 1;
        o->bypass = 1;
        if (c->state_ms >= BYPASS_SETTLE_MS) {
            if (in->vbus_mv >= APP_PRECHARGE_VBUS_MIN_MV && in->vbus_mv <= APP_PRECHARGE_VBUS_MAX_MV) {
                enter_state(c, APP_ST_BOOST_SOFT);
                c->vbref_mv = in->vbus_mv + 1000u;               /* 参考起点 Vbus+1V */
                if (c->vbref_mv > vbset) c->vbref_mv = vbset;
            } else {
                enter_fault(c, out, APP_FLT_BOOT_INV_FAIL);
                return;
            }
        }
        break;

    case APP_ST_BOOST_SOFT:
        /* CH4 软启：参考 0.4V/ms 到 VBset，临时增益 K×16；Vboost 就绪 10ms；超时 400ms */
        o->inv_en = 1;
        o->moe = 1;
        o->bypass = 1;
        o->boost_en = 1;
        ramp_toward(&c->vbref_mv, vbset, BOOST_SOFT_RAMP_MV_PER_MS, &c->ramp_acc_vb);
        boost_control(c, in, o, vbset, 1u, 0u);
        if (c->vbref_mv >= vbset &&
            (int32_t)in->vboost_mv >= (int32_t)vbset - (int32_t)APP_BOOST_READY_MARGIN_MV) {
            if (ms_tick) c->stable_ms++;
        } else if ((int32_t)in->vboost_mv <
                   (int32_t)vbset - (int32_t)APP_BOOST_READY_MARGIN_MV - (int32_t)APP_BOOST_READY_HYST_MV) {
            c->stable_ms = 0;   /* 只跌破带回差的下限才清计数（交接回差） */
        }
        if (c->stable_ms >= APP_BOOST_READY_STABLE_MS) {
            enter_state(c, APP_ST_BUCK_SOFT);
        } else if (c->state == APP_ST_BOOST_SOFT && c->state_ms >= BOOST_SOFT_TIMEOUT_MS) {
            enter_fault(c, out, APP_FLT_BOOST_FAIL);
            return;
        }
        break;

    case APP_ST_BUCK_SOFT:
        /* CH3 软启：参考按 BUCK_SOFT_RAMP 升到 Vset；限流 min(Iset, 0.8A, 25W/Vref)；
         * |Vout−Vset|≤0.15V 连续 20ms；超时 500ms */
        o->inv_en = 1;
        o->moe = 1;
        o->bypass = 1;
        o->boost_en = 1;
        o->buck_en = 1;
        ramp_toward(&c->vref_mv, vset, BUCK_SOFT_RAMP_MV_PER_MS, &c->ramp_acc_v);
        ramp_toward(&c->vbref_mv, vbset, VBOOST_SET_RAMP_MV_PER_MS, &c->ramp_acc_vb);
        boost_control(c, in, o, vbset, 0u, 0u);
        {
            uint32_t ilim = (uint32_t)ps_ilimit_ma(c->vref_mv, (uint16_t)iset);
            if (ilim > BUCK_SOFT_ILIM_MA) ilim = BUCK_SOFT_ILIM_MA;
            buck_control(c, in, o, ilim, 0u);
        }
        if (abs_diff_u32(in->vout_mv, vset) <= APP_BUCK_SOFT_READY_TOL_MV) {
            if (ms_tick) c->stable_ms++;
        } else {
            c->stable_ms = 0;
        }
        if (c->stable_ms >= APP_BUCK_SOFT_READY_MS) {
            enter_state(c, APP_ST_RUN);
        } else if (c->state == APP_ST_BUCK_SOFT && c->state_ms >= BUCK_SOFT_TIMEOUT_MS) {
            enter_fault(c, out, APP_FLT_BUCK_FAIL);
            return;
        }
        break;

    case APP_ST_RUN:
        if (in->out_off_req || in->standby_req) {
            enter_state(c, APP_ST_STANDBY);
            off_now = 1;
            break;
        }
        o->inv_en = 1;
        o->moe = 1;
        o->bypass = 1;
        o->boost_en = 1;
        o->buck_en = 1;
        /* Boost 设定斜坡 0.1V/ms（先更新，守卫/前馈用新参考） */
        ramp_toward(&c->vbref_mv, vbset, VBOOST_SET_RAMP_MV_PER_MS, &c->ramp_acc_vb);
        /* Vout 设定斜坡 0.5V/ms；提高时受 Vboost 余量联锁（测量 Vboost < Vref+1V 禁止提高） */
        {
            uint32_t old = c->vref_mv;
            ramp_toward(&c->vref_mv, vset, BUCK_SET_RAMP_MV_PER_MS, &c->ramp_acc_v);
            if (c->vref_mv > old) {
                uint32_t allow = (in->vboost_mv > APP_RUN_VBOOST_HEADROOM_MV)
                                     ? (in->vboost_mv - APP_RUN_VBOOST_HEADROOM_MV) : 0u;
                if (c->vref_mv > allow) c->vref_mv = (old > allow) ? old : allow;
            }
        }
        boost_control(c, in, o, vbset, 0u, 1u);
        buck_control(c, in, o, (uint32_t)ps_ilimit_ma(c->vref_mv, (uint16_t)iset), 1u);
        break;

    case APP_ST_STANDBY:
        /* 维持全关；OUT ON -> 回 INV_START 重走全流程；RESET（已放电）-> INIT */
        if (in->out_on_req) {
            enter_state(c, APP_ST_INV_START);
        } else if (in->reset_req) {
            if (in->vbus_mv < APP_INIT_VBUS_MAX_MV && in->vout_mv < APP_INIT_VOUT_MAX_MV) {
                enter_state(c, APP_ST_INIT);
            } else {
                o->reset_blocked = 1;
            }
        }
        off_now = 1;
        break;

    case APP_ST_FAULT:
        /* 锁存；仅 RESET 且 Vbus<3V、Vout<0.2V 才回 INIT */
        if (in->reset_req) {
            if (in->vbus_mv < APP_INIT_VBUS_MAX_MV && in->vout_mv < APP_INIT_VOUT_MAX_MV) {
                enter_state(c, APP_ST_INIT);
            } else {
                o->reset_blocked = 1;
            }
        }
        off_now = 1;
        break;

    default:
        break;
    }

    if (off_now) {
        o->inv_en = 0;
        o->buck_en = 0;
        o->boost_en = 0;
        o->moe = 0;
        o->bypass = 0;
        o->buck_duty_q16 = 0;
        o->boost_duty_q16 = 0;
        o->buck_burst = 0;
        o->buck_suspend = 0;
        o->boost_burst = 0;
        o->boost_suspend = 0;
        o->boost_guard = 0;
        o->mode_cv = 1;
        o->ilim_ma = 0;
        o->k_buck_q16 = 0;
        o->k_boost_q16 = 0;
        c->buck_duty_prev_q16 = 0;
        c->boost_duty_prev_q16 = 0;
    }

    /* 6) 输出镜像 + 回调下发 */
    o->state = c->state;
    o->fault = c->fault;
    o->run_led = (c->state == APP_ST_RUN) ? 1u : 0u;
    o->vref_mv = c->vref_mv;
    o->vbref_mv = c->vbref_mv;
    o->state_ms = c->state_ms;
    if (!off_now) {
        o->k_buck_q16 = c->k_buck_q16;
        o->k_boost_q16 = c->k_boost_q16;
    }
    emit_outputs(c, o);
    *out = *o;
}

const char *app_logic_state_str(app_state_t s)
{
    switch (s) {
    case APP_ST_INIT: return "INIT";
    case APP_ST_INV_START: return "INV_START";
    case APP_ST_BYPASS: return "BYPASS";
    case APP_ST_BOOST_SOFT: return "BOOST_SOFT";
    case APP_ST_BUCK_SOFT: return "BUCK_SOFT";
    case APP_ST_RUN: return "RUN";
    case APP_ST_STANDBY: return "STANDBY";
    case APP_ST_FAULT: return "FAULT";
    default: return "?";
    }
}

/** @brief OLED 用 5 字符状态短名 */
static const char *state_short(app_state_t s)
{
    switch (s) {
    case APP_ST_INIT: return "INIT";
    case APP_ST_INV_START: return "INV";
    case APP_ST_BYPASS: return "BYP";
    case APP_ST_BOOST_SOFT: return "BSTS";
    case APP_ST_BUCK_SOFT: return "BKS";
    case APP_ST_RUN: return "RUN";
    case APP_ST_STANDBY: return "STBY";
    case APP_ST_FAULT: return "FAULT";
    default: return "?";
    }
}

const char *app_logic_fault_str(app_fault_t f)
{
    switch (f) {
    case APP_FLT_NONE: return "NONE";
    case APP_FLT_HW_OCP: return "HW_OCP";
    case APP_FLT_VOUT_OVP: return "VOUT_OVP";
    case APP_FLT_VBOOST_OVP: return "VBOOST_OVP";
    case APP_FLT_VBUS_UVLO: return "VBUS_UVLO";
    case APP_FLT_VBUS_OVP: return "VBUS_OVP";
    case APP_FLT_BOOT_INV_FAIL: return "INV_FAIL";
    case APP_FLT_BOOST_FAIL: return "BST_FAIL";
    case APP_FLT_BUCK_FAIL: return "BUCK_FAIL";
    case APP_FLT_OCP_SW_ABN: return "OCP_SW";
    default: return "UNKNOWN";
    }
}

void app_logic_format_oled(const app_logic_ctx_t *ctx, const app_logic_in_t *in, char lines[4][24])
{
    if (!ctx || !in || !lines) return;

    uint32_t v = in->vout_mv;
    uint32_t i = in->iout_ma;
    uint32_t vs = clamp_u32(in->vset_mv, VOUT_MIN_MV, VOUT_MAX_MV);
    uint32_t is = (in->iset_ma > ISET_MAX_MA) ? ISET_MAX_MA : (uint32_t)in->iset_ma;
    uint32_t vb = in->vboost_mv;
    uint32_t vbs = clamp_u32(in->vbset_mv, VBOOST_SET_MIN_MV, VBOOST_SET_MAX_MV);
    const app_logic_out_t *o = &ctx->last_out;

    /* 行 0：实测 Vout / Iout */
    (void)snprintf(lines[0], 24, "V=%lu.%02lu I=%lu.%03luA",
                   (unsigned long)(v / 1000u), (unsigned long)((v % 1000u) / 10u),
                   (unsigned long)(i / 1000u), (unsigned long)(i % 1000u));
    /* 行 1：设定 Vset / Iset */
    (void)snprintf(lines[1], 24, "SET %lu.%luV %lu.%02luA",
                   (unsigned long)(vs / 1000u), (unsigned long)((vs % 1000u) / 100u),
                   (unsigned long)(is / 1000u), (unsigned long)((is % 1000u) / 10u));
    /* 行 2：Vboost / 状态 / CV-CC */
    (void)snprintf(lines[2], 24, "VB=%lu.%lu %s %s",
                   (unsigned long)(vb / 1000u), (unsigned long)((vb % 1000u) / 100u),
                   state_short(ctx->state), o->mode_cv ? "CV" : "CC");
    /* 行 3：故障 / 等待放电 / 限流与模式标志 */
    if (ctx->fault != APP_FLT_NONE) {
        (void)snprintf(lines[3], 24, "FAULT %02X %s",
                       (unsigned int)ctx->fault, app_logic_fault_str(ctx->fault));
    } else if (ctx->state == APP_ST_INIT) {
        (void)snprintf(lines[3], 24, "%s",
                       (in->vbus_mv >= APP_INIT_VBUS_MAX_MV || in->vout_mv >= APP_INIT_VOUT_MAX_MV)
                           ? "WAIT DISCHARGE" : "SELF CHECK");
    } else if (in->reset_req &&
               (in->vbus_mv >= APP_INIT_VBUS_MAX_MV || in->vout_mv >= APP_INIT_VOUT_MAX_MV)) {
        (void)snprintf(lines[3], 24, "WAIT DISCHARGE");
    } else if (o->boost_guard) {
        (void)snprintf(lines[3], 24, "ILIM %lu.%02luA GUARD",
                       (unsigned long)(o->ilim_ma / 1000u), (unsigned long)((o->ilim_ma % 1000u) / 10u));
    } else if (o->buck_burst || o->boost_burst) {
        (void)snprintf(lines[3], 24, "ILIM %lu.%02luA BURST",
                       (unsigned long)(o->ilim_ma / 1000u), (unsigned long)((o->ilim_ma % 1000u) / 10u));
    } else {
        (void)snprintf(lines[3], 24, "ILIM %lu.%02luA VB%lu.%lu",
                       (unsigned long)(o->ilim_ma / 1000u), (unsigned long)((o->ilim_ma % 1000u) / 10u),
                       (unsigned long)(vbs / 1000u), (unsigned long)((vbs % 1000u) / 100u));
    }
}
