/**
 * @file app_logic.c
 * @brief 电源控制纯 C 逻辑实现（整数定点，HAL 无关；详见 app_logic.h 文件头说明）
 * @details 设计要点：
 *          - Buck 电压环：Type III（ps_biquad_step_q31，Q31 系数）→ 修正量 + 前馈
 *            d_ff=clamp(Vref/Vboost,0,0.85) + bumpless 偏置；输出饱和时条件冻结（抗饱和）。
 *          - CC 电流环：增量式 PI（Q8 系数，移植 tools/sim kp_i/ki_i）；d_i 超限输出小于
 *            电压环时接管（CC），电压环冻结；恢复 CV 时用偏置+d_ff 从当前占空比无扰起步。
 *          - 限流包络：ps_ilimit_ma(Vref, Iset)=min(Iset,1A,14W/Vref)（RUN；POUT_MAX_MW=14W，ECO-017）；
 *            BUCK_SOFT 再与 BUCK_SOFT_ILIM_MA（默认 1.0A，ECO-017）取小。
 *          - Boost 电压环：Type III + 前馈 1−Vbus/Vbref（与 tools/sim 一致）；BOOST_SOFT
 *            期间 K_eff = ps_boost_k_q16(Vbus_meas, 65V 冻结参考) × APP_BOOST_SOFT_K_MULT(18)；
 *            |Vboost−Vset|<300mV 连续 10ms 后切回调度 K（状态仍 BOOST_SOFT），
 *            Vboost≥Vset−1.5V 稳定 10ms 后进 BUCK_SOFT（E5-28/E5-30）；
 *            OVP 守卫基准 max(Vbref,Vbset)：Vboost>基准+1.5V 立即封脉冲（回差 0.2V）；
 *            轻载 DCM burst：p_inst=Vboost²/22k+Vout×Iout、p_est EMA τ=2ms、
 *            dp=sqrt(p_tgt/kp)、p_tgt=clamp(2×p_est,0.35W,2.0W)、±300mV 滞回（E5-29/E5-31）。
 *          - Buck 轻载 burst（D1）：i_load_est=EMA(Iout 采样,τ=5ms) <40mA 进入、>60mA 退出；
 *            ±33mV 滞回；脉冲目标 i_tgt=max(2×i_load_est,5mA)、dp=sqrt(i_tgt/kc)
 *            （kc=(Vboost−Vref)Vboost/(2L)·TSW/Vref，E5-29）。
 *          - 保护：ps_protect_mask 连续计数 + 软件 OCP（>1.25A 持续 5ms）+ E6-02/E7-04 LOFC
 *            （BUCK_SOFT 后段/RUN 占空比≥0.90 或 burst 且 Vout<0.25×Vref 连续 2 tick=0.2ms → 0x0C LOOP_OPEN）
 *            + BKIN 立即锁存（E7-05：BKIN 时 Vout>56V → 0x0D HW_OVP，否则 0x01 HW_OCP）。
 *          - E7-03：Buck 电压环参考 vref_comp = vref + min(Iout×0.10Ω, 150mV) 补偿环外 F2/PTC 压降；
 *            仅 CV 电压环（含前馈/误差）使用，保护/OVP/CC/状态判据仍用原 vref/vset。
 *          - E6-03 slew 策略：Boost 仅 BOOST_SOFT 交接前软启期限斜率；Buck 仅 BUCK_SOFT
 *            软启期限斜率；RUN 态 Boost/Buck 占空比按 tick 直接跟随（与 sim_system.py 一致）。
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

/** @brief 整数平方根 floor(sqrt(x))（逐位算法，无浮点/除法） */
static uint32_t isqrt_u64(uint64_t x)
{
    uint64_t res = 0u;
    uint64_t bit = 1ULL << 62;
    while (bit > x) bit >>= 2;
    while (bit != 0u) {
        if (x >= res + bit) {
            x -= res + bit;
            res = (res >> 1) + bit;
        } else {
            res >>= 1;
        }
        bit >>= 2;
    }
    return (uint32_t)res;
}

/**
 * @brief 一阶 EMA（Q8 状态 / Q16 系数）：est += (target−est)*alpha
 * @note 目标/状态为 Q8；除法用 64 位乘后右移 16，无除法指令。
 */
static int32_t ema_q8(int32_t est_q8, int32_t target_q8, uint32_t alpha_q16)
{
    int32_t diff = target_q8 - est_q8;
    return est_q8 + (int32_t)(((int64_t)diff * (int64_t)alpha_q16) >> 16);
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
    c->buck_ovs_suspend = 0;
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
    c->cnt_loop_open = 0;
    c->vout_ovp_env_mv = 0;
    c->vout_ovp_env_acc = 0;
    c->vboost_ovp_env_mv = 0;
    c->vboost_ovp_env_acc = 0;
    c->ramp_acc_v = 0;
    c->ramp_acc_vb = 0;
    c->k_buck_q16 = 0;
    c->k_boost_q16 = 0;
    c->buck_i_load_est_q8 = 0;
    c->boost_p_est_q8 = 0;
    c->boost_handoff_ms = 0;
    c->boost_handoff_done = 0;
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
    c->cnt_loop_open = 0;   /* E6-02：状态切换重新计 LOFC 连续时间 */
    c->buck_ovs_suspend = 0; /* E7-10：状态切换清除过冲封波 */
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
        c->boost_handoff_ms = 0;
        c->boost_handoff_done = 0;
        break;
    case APP_ST_BUCK_SOFT:
        c->vref_mv = 0;
        /* ECO-020: 交接后 Boost 在空载 DCM 下积分器已卷到负值（≈-0.5 duty），进入 BUCK_SOFT 时清零使其回到
         * CCM 前馈占空比（d_ff），避免带载软启时 Vboost 崩塌/恢复过冲误触软件 OVP（整机 LTspice 发现） */
        ps_biquad_reset(&c->boost_v);
        ps_biquad_reset(&c->buck_v);
        c->buck_y_q16 = 0;
        c->buck_bias_q16 = 0;
        c->cc_duty_q16 = 0;
        c->cc_e_prev_ma = 0;
        c->buck_in_cc = 0;
        c->buck_burst = 0;
        c->buck_suspend = 0;
        c->buck_ovs_suspend = 0;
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

    /* Vboost OVP 相对阈值：基准 max(VBref, VBset)，并用 τ≈3.2s 衰减包络兜底。
     * 上升/稳态时 env==max(Vbref,Vbset)，判据 = 基准+3V（与 docs/15 一致，连续 3 次）。
     * RUN 下调 VBset 时 Vboost 只能物理泄放（轻载 τ≈5s），若直接用新 VBset+3V 会在
     * 0.3ms 内误锁存 VBOOST_OVP；包络（τ=3.2s 快于 22k×230µF 泄放）允许其缓慢下降，
     * 真正卡高（如 Q5 击穿）仍在约 0.2–0.3s 后锁存；绝对 72V 判据不受影响（300µs）。 */
    c->vboost_ovp_env_acc += c->vboost_ovp_env_mv;
    while (c->vboost_ovp_env_acc >= APP_VBOOST_OVP_DECAY_RC_TICKS) {
        c->vboost_ovp_env_acc -= APP_VBOOST_OVP_DECAY_RC_TICKS;
        if (c->vboost_ovp_env_mv > 0u) c->vboost_ovp_env_mv--;
    }
    {
        uint32_t vb_base = (c->vbref_mv > vbset) ? c->vbref_mv : vbset;
        if (c->vboost_ovp_env_mv < vb_base) {
            c->vboost_ovp_env_mv = vb_base;
            c->vboost_ovp_env_acc = 0u;
        }
    }
    vboost_ovp_set = c->vboost_ovp_env_mv;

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

/**
 * @brief E6-02 LOFC（输出失反馈 / F2 保险开路）单 tick 条件判定
 * @details 条件：Buck 占空比命令饱和（≥0.90，Q16 58982）或处于轻载 burst（小脉冲模式无
 *          Type III 饱和占空比，反馈开路时 Vout 无法建立）且实测 Vout < 0.25×Vref；
 *          BUCK_SOFT 还要求 Vref ≥ 90%×Vset（软启后段才判，避免 vref 从 0 斜坡误触发）。
 *          RUN 使用斜坡后的 Vref：下调 Vset 时 Vref 下降而 Vout 跟随（Vout < 0.25×Vref 不成立）。
 *          12V/1A 冷启卡死 vout≈9.58V > 0.25×12V=3V → 不误触发（走 500ms BUCK_FAIL）；
 *          反馈开路（Rsh/分压断线）时 Vout≈0 < 0.25×Vref 且 duty 饱和 → 连续 2 tick（0.2ms）→ FAULT(0x0C)。
 * @param c        逻辑上下文（取 vref_mv）
 * @param in       输入（取 vout_mv）
 * @param vset     限幅后的 Vset（mV，软启后段占比判定）
 * @param duty_q16 本 tick Buck 占空比命令（Q16）
 * @param burst    1=轻载 burst 激活（不走 Type III，无“饱和占空比”；Vout<0.5×Vref 视为同条件）
 * @param soft     1=BUCK_SOFT 软启期；0=RUN
 * @return 1=本 tick 满足 LOFC 条件；0=不满足
 */
static uint8_t loop_open_cond(const app_logic_ctx_t *c, const app_logic_in_t *in,
                              uint32_t vset, uint32_t duty_q16, uint8_t burst, uint8_t soft)
{
    if (!(duty_q16 >= APP_LOOP_OPEN_DUTY_Q16 || burst != 0u)) return 0u;
    if (soft &&
        (c->vref_mv * 100u < vset * APP_LOOP_OPEN_SOFT_VREF_PCT)) return 0u;
    if ((in->vout_mv * APP_LOOP_OPEN_VOUT_DIV) >= c->vref_mv) return 0u;
    return 1u;
}

/**
 * @brief E7-03 Buck PTC 压降补偿（mV）
 * @details F2 回退至电压反馈点之后：PTC 压降在反馈环外，VOUT 反馈点需高于 J2 目标
 *          Iout×R_PTC。缺省 R=0.10Ω（100mΩ）、上限 150mV；iout 用当前实测采样值，
 *          整数截断（保守）。仅电压环参考使用，保护/OVP/CC/状态仍用原 vref/vset。
 */
uint32_t app_logic_ptc_comp_mv(uint32_t iout_ma)
{
    uint64_t comp = ((uint64_t)iout_ma * (uint64_t)BUCK_PTC_COMP_MOHM) / 1000u;
    if (comp > (uint64_t)BUCK_PTC_COMP_MAX_MV) comp = (uint64_t)BUCK_PTC_COMP_MAX_MV;
    return (uint32_t)comp;
}

/* ====================================================================== */
/* Buck 控制（电压环 Type III + CC PI + 轻载 burst）                        */
/* ====================================================================== */

/**
 * @brief Buck burst 自适应脉冲占空比（与 sim_system.py 一致，E5-29）
 * @details sim 公式：kc=(Vboost−vv)·Vboost·TSW/(2L·vv) [A/duty]，
 *          i_tgt=max(2×max(i_load_est,0),IMIN)，dp=min(dff, sqrt(i_tgt/kc))；
 *          其中 vv=max(vref,0.3V)，L=2.2mH、TSW=20µs → 2L/TSW=220Ω，
 *          dp² = 220 / 1(A/mA) × i_tgt[mA] × vv_mv / ((vb_mv−vv_mv)·vb_mv)。
 *          软启斜坡期（vref<vset）sim 取 dp=dff，本函数同样处理。
 * @param vref       斜坡后的 Vout 参考（mV）
 * @param vset       目标 Vout 设定（mV）
 * @param vboost_mv  实测 Vboost（mV）
 * @param dff        前馈占空比（Q16，已限幅）
 * @param iload_q8   i_load_est（mA×256）
 * @return dp（Q16，≤dff）
 */
static uint32_t buck_burst_dp_q16(uint32_t vref, uint32_t vset, uint32_t vboost_mv,
                                  uint32_t dff, int32_t iload_q8)
{
    uint32_t vv;
    int32_t il;
    uint32_t itgt_q8;
    uint32_t imin_q8;
    uint64_t num;
    uint64_t den;
    uint64_t ratio_q16;
    uint32_t dp;

    if (vref < vset) return dff;                     /* 软启斜坡：sim dp=dff */
    vv = (vref < 300u) ? 300u : vref;
    if (vboost_mv <= vv + 100u) return dff;          /* vb≤vv 异常（联锁下不应出现）：保守用 dff */
    il = (iload_q8 > 0) ? iload_q8 : 0;
    itgt_q8 = (uint32_t)il * BUCK_BURST_ITGT_MULT;
    imin_q8 = BUCK_BURST_IMIN_MA << 8;
    if (itgt_q8 < imin_q8) itgt_q8 = imin_q8;
    /* ratio_q16 = (220·itgt_mA·vv / ((vb−vv)·vb)) × 65536；itgt_mA=itgt_q8/256 */
    num = (uint64_t)APP_BUCK_BURST_KC_H * (uint64_t)itgt_q8 * (uint64_t)vv;
    den = (uint64_t)(vboost_mv - vv) * (uint64_t)vboost_mv;
    if (den == 0u) return dff;
    ratio_q16 = (num << 8) / den;
    if (ratio_q16 > 65536ULL) ratio_q16 = 65536ULL;
    dp = isqrt_u64(ratio_q16 << 16);
    if (dp > dff) dp = dff;
    return dp;
}

/**
 * @brief Buck 单 tick 控制：计算 CH3 占空比/模式/限流，写入 out
 * @param c           逻辑上下文
 * @param in          输入（Vout/Iout/Vboost 采样）
 * @param o           输出（本函数写 buck_duty_q16/mode_cv/buck_burst/buck_suspend/ilim_ma/k_buck_q16）
 * @param vset        限幅后的 Vout 设定（mV，用于软启斜坡期 dp=dff 判定）
 * @param ilim_ma     本 tick 限流值（mA）
 * @param allow_burst 1=允许轻载 burst（仅 RUN）；0=BUCK_SOFT
 * @note 调用前 c->vref_mv 已更新；本函数不检查故障，FAULT/STANDBY 不调用。
 *       i_load_est EMA 每 tick 都更新（含软启），进入 RUN 时已收敛。
 */
static void buck_control(app_logic_ctx_t *c, const app_logic_in_t *in, app_logic_out_t *o,
                         uint32_t vset, uint32_t ilim_ma, uint8_t allow_burst)
{
    const uint32_t vref = c->vref_mv;
    const uint32_t vref_comp = vref + app_logic_ptc_comp_mv(in->iout_ma); /* E7-03 环外 PTC 压降补偿 */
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

    /* ---- D1 负载电流估计 EMA（τ=5ms；固件用实测 Iout 采样直接滤波） ---- */
    {
        int32_t iout_q8 = (int32_t)((uint32_t)in->iout_ma << 8);
        c->buck_i_load_est_q8 = ema_q8(c->buck_i_load_est_q8, iout_q8, APP_BUCK_LOAD_EMA_ALPHA_Q16);
    }

    /* ---- 前馈 d_ff = clamp(Vref_comp / Vboost_meas, 0, 0.85)（burst 也使用） ---- */
    if (in->vboost_mv > 0u) {
        uint64_t ff = (((uint64_t)vref_comp) << 16) / (uint64_t)in->vboost_mv;
        d_ff = (ff > APP_BUCK_FF_MAX_Q16) ? APP_BUCK_FF_MAX_Q16 : (uint32_t)ff;
    }
    /* ---- ECO-021：DCM 感知前馈 d_ff_loop = min(d_ff_CCM, D_dcm(i_load_est + 软启电容电流)) ----
     * 空载/轻载下 CCM 前馈 vref/Vboost 远大于 DCM 所需占空比（空载 0.185 vs ≈0.03），软启结束
     * 积分器无法瞬间退饱和 → 输出过冲 0.3V 触发 OVS，OVS 封波期间自举电容失电死锁。
     * 与 Boost ECO-020 同法：D_dcm = sqrt(200·I_mA·Vout_mV / (Vboost_mV−Vout_mV)^2)（L=2mH, f=50kHz）。
     * 重载时 D_dcm>d_ff，自动回到 CCM 前馈；软启斜坡期间计入 C3 充电 60mA（240µF×0.25V/ms）。 */
    uint32_t d_ff_loop = d_ff;
    {
        uint32_t iload_ma = (uint32_t)((c->buck_i_load_est_q8 > 0 ? c->buck_i_load_est_q8 : 0) + 128) >> 8;
        uint32_t i_eff = iload_ma;
        if (c->state == APP_ST_BUCK_SOFT && c->vref_mv < vset) i_eff += 60u;
        if (in->vboost_mv > in->vout_mv + 1000u && i_eff > 0u) {
            uint64_t dv = (uint64_t)(in->vboost_mv - in->vout_mv);
            uint64_t num = (uint64_t)200u * (uint64_t)i_eff * (uint64_t)in->vout_mv;
            uint64_t d2q16 = (num << 16) / (dv * dv);
            if (d2q16 > 65536ULL) d2q16 = 65536ULL;
            uint32_t ddcm = (uint32_t)isqrt_u64(d2q16 << 16);
            if (ddcm < d_ff_loop) d_ff_loop = ddcm;
        }
    }

    /* ---- E7-10 输出过冲封波（仅在 CV 路径；RUN 与 BUCK_SOFT 共用 buck_control）----
     * vout > vref_comp + 300mV → 立即封波 duty=0（抑制 burst 小脉冲）并锁存 ovs_suspend；
     * vout < vref_comp + 100mV → 解除恢复 Type III（回差 200mV）。CC 模式下不生效。 */
    if (c->buck_in_cc) {
        c->buck_ovs_suspend = 0u;
    } else if ((int32_t)in->vout_mv >
               (int32_t)vref_comp + (int32_t)BUCK_OVERSHOOT_GUARD_MV) {
        c->buck_ovs_suspend = 1u;
    } else if (c->buck_ovs_suspend &&
               (int32_t)in->vout_mv <
                   (int32_t)vref_comp + (int32_t)BUCK_OVERSHOOT_RELEASE_MV) {
        c->buck_ovs_suspend = 0u;
    }

    /* ---- 轻载 burst 模式管理（D1，仅 RUN）：i_load_est 40/60mA 滞回 ---- */
    {
        int32_t enter_q8 = (int32_t)(APP_BUCK_BURST_ENTER_MA << 8);
        int32_t exit_q8 = (int32_t)(APP_BUCK_BURST_EXIT_MA << 8);
        if (allow_burst) {
            if (!c->buck_burst) {
                if (c->buck_i_load_est_q8 < enter_q8 && !c->buck_in_cc) {
                    c->buck_burst = 1;
                    c->buck_suspend = 1;        /* sim 进入 burst 时 burst_on=False：先暂停，跌到下带再发 */
                    c->buck_in_cc = 0;
                    ps_biquad_reset(&c->buck_v);
                    c->buck_bias_q16 = 0;
                    c->buck_y_q16 = 0;
                    c->cc_duty_q16 = 0;
                    c->cc_e_prev_ma = 0;
                }
            } else if (c->buck_i_load_est_q8 > exit_q8) {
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
    }

    if (c->buck_burst) {
        if (!c->buck_suspend &&
            (int32_t)in->vout_mv >= (int32_t)vref_comp + (int32_t)APP_BUCK_BURST_BAND_MV) {
            /* Vout ≥ Vref_comp+33mV：暂停 Buck 脉冲 */
            c->buck_suspend = 1;
        } else if (c->buck_suspend &&
                   (int32_t)in->vout_mv <= (int32_t)vref_comp - (int32_t)APP_BUCK_BURST_BAND_MV) {
            /* Vout ≤ Vref_comp−33mV：恢复自适应小脉冲（不发完整 Type III） */
            c->buck_suspend = 0;
        }
    }

    o->buck_burst = c->buck_burst;
    o->buck_suspend = c->buck_suspend;
    o->buck_ovs_suspend = c->buck_ovs_suspend;

    if (c->buck_ovs_suspend) {
        /* E7-10：立即封波（不经 slew，抑制 burst 脉冲）；
         * ECO-021：封波期间复位电压环积分（buck_v/bias/y），解除后从 d_ff 重新起步。
         * 原"冻结 biquad"会在轻载 0.1A 卸负载/空载启动时保留过高的积分量，解除后再次过冲 → 约 1kHz 极限环。 */
        ps_biquad_reset(&c->buck_v);
        c->buck_bias_q16 = 0u;
        c->buck_y_q16 = 0u;
        c->buck_duty_prev_q16 = 0u;
        o->buck_duty_q16 = 0u;
        o->mode_cv = 1u;
        return;
    }

    if (c->buck_burst) {
        /* ---- D1 自适应脉冲：dp=sqrt(i_tgt/kc)，不跑 Type III；封波期 duty=0 ---- */
        uint32_t dp = buck_burst_dp_q16(vref_comp, vset, in->vboost_mv, d_ff, c->buck_i_load_est_q8);
        uint32_t bduty = (c->buck_suspend != 0u) ? 0u : dp;
        c->buck_duty_prev_q16 = bduty;
        o->buck_duty_q16 = bduty;
        o->mode_cv = 1;
        return;
    }

    if (c->buck_suspend) {
        c->buck_duty_prev_q16 = 0;
        o->buck_duty_q16 = 0;
        o->mode_cv = 1;
        return;
    }

    err_mv = (int32_t)vref_comp - (int32_t)in->vout_mv;   /* E7-03：CV 误差用补偿后参考 */
    e_i = (int32_t)ilim_ma - (int32_t)in->iout_ma;

    /* ECO-022：CC 进出阈值（1.5%×Ilim，下限 2mA；退出阈值 2/3）
     * 负载恰为限流点（如 12V/1.0A、Iset=1.0A）时，若无门槛，iout 纹波会使 CC/CV 每拍切换：
     * CC 期间 CV 环被冻结，LC 谐振（Q≈4）无阻尼 -> ±0.2V 恢复 5.4ms（PR-07 目标 ≤5ms）。
     * 加 1.5% 进入门槛后，稳态仍在 Ilim（CC 环 PI 把 e_i 调回 0，PR-08 精度不变），
     * 仅抑制边界抖动；1A 阶跃恢复降到 2.6ms。 */
    {
        int32_t cc_h = (int32_t)(((uint32_t)ilim_ma * 3u) / 200u);
        if (cc_h < 2) cc_h = 2;
        c->cc_hyst_ma = (uint16_t)cc_h;   /* 供本 tick 判据使用（进入 -cc_h，退出 +2/3·cc_h） */
    }

    if (!c->buck_in_cc) {
        /* ---- 电压环：Type III；饱和时条件冻结（条件积分抗饱和） ---- */
        ps_biquad_t backup = c->buck_v;
        int32_t e_in = q16_mul((int32_t)k, mv_to_q16(err_mv));
        int32_t y = ps_biquad_step_q31(&c->buck_v, e_in);
        int64_t raw = (int64_t)d_ff_loop + (int64_t)c->buck_bias_q16 + (int64_t)y;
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
        c->buck_y_q16 = sat_i32((int64_t)d_v - (int64_t)d_ff_loop - (int64_t)c->buck_bias_q16);

        /* CC 环跟踪（bumpless）：CV 时 d_i 跟随 d_v */
        c->cc_duty_q16 = d_v;
        c->cc_e_prev_ma = e_i;

        if (e_i < -(int32_t)c->cc_hyst_ma) {
            /* 电流超过限值+门槛：进入 CC，电压环冻结 */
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
        int32_t d_v = clamp_i32(sat_i32((int64_t)d_ff_loop + (int64_t)c->buck_bias_q16 + (int64_t)c->buck_y_q16), 0, dmax);
        int32_t de = e_i - c->cc_e_prev_ma;
        int32_t delta = (int32_t)(((int64_t)APP_CC_KP_Q8 * (int64_t)de +
                                   (int64_t)APP_CC_KI_Q8 * (int64_t)e_i) / 256);
        int32_t nd = clamp_i32(sat_i32((int64_t)c->cc_duty_q16 + (int64_t)delta), 0, dmax);
        c->cc_duty_q16 = nd;
        c->cc_e_prev_ma = e_i;

        if (e_i >= (int32_t)((c->cc_hyst_ma * 2u) / 3u) && nd >= d_v) {
            /* ECO-022：退出 CC 需电流回落到限值以下 2/3 门槛（1A 时 10mA） */
            /* 电流回落且 CC 不再要求更低占空比：无扰回 CV（从当前占空比起步） */
            c->buck_in_cc = 0;
            ps_biquad_reset(&c->buck_v);
            c->buck_y_q16 = 0;
            c->buck_bias_q16 = sat_i32((int64_t)nd - (int64_t)d_ff_loop);
            d_cmd = nd;
        } else {
            d_cmd = nd;
        }
    }

    /* ---- 限幅 + 变化率限制 + 最小脉宽钳位 ----
     * E6-03：slew 仅在 BUCK_SOFT 软启期（allow_burst=0）生效；RUN 态按 tick 直接跟随
     * （与 sim_system.py Buck cv/cc 路径无 slew 一致；burst 路径此前已直接输出 dp）。 */
    target = (d_cmd > dmax) ? (uint32_t)dmax : (uint32_t)d_cmd;
    if (allow_burst) {
        duty = target;
    } else {
        duty = slew_u32(c->buck_duty_prev_q16, target, BUCK_DUTY_SLEW_Q16);
    }
    if (duty < APP_BUCK_MIN_PULSE_Q16) duty = 0u;
    c->buck_duty_prev_q16 = duty;
    o->buck_duty_q16 = duty;
    o->mode_cv = c->buck_in_cc ? 0u : 1u;
}

/* ====================================================================== */
/* Boost 控制（Type III + 前馈 + 软启增益 + OVP 守卫 + 轻载 DCM burst）     */
/* ====================================================================== */

/**
 * @brief Boost 轻载 burst 自适应脉冲占空比（与 sim_system.py 一致，E5-29）
 * @details sim 公式：vv=max(vref,30V)，kp=0.5·vv/(vv−vbus)·vbus²·TSW/L [W/duty]，
 *          p_tgt=clamp(2×p_est,0.35W,2.0W)，dp=min(dff, sqrt(p_tgt/kp))；
 *          软启斜坡期（vref<vset）sim 取 dp=dff。
 *          整数推导（v 用 mV、p 用 mW Q8）：kp=1e-8·vv·vb²/(vv−vb)；
 *          ratio_q16 = p_tgt_q8·(vv−vb)·25600000 / (vv·vb²)。
 * @param vbref     斜坡后的 Vboost 参考（mV）
 * @param vbset     Vboost 设定（mV）
 * @param vbus_mv   实测 Vbus（mV）
 * @param p_est_q8  Boost 输出功率估计（mW×256）
 * @param dff       Boost 前馈（Q16，已限幅）
 * @return dp（Q16，≤dff）
 */
static uint32_t boost_burst_dp_q16(uint32_t vbref, uint32_t vbset, uint32_t vbus_mv,
                                   int32_t p_est_q8, uint32_t dff)
{
    uint32_t vv;
    uint32_t vb;
    int32_t p2;
    uint32_t pmin_q8 = APP_BOOST_BURST_PMIN_MW << 8;
    uint32_t pmax_q8 = APP_BOOST_BURST_PMAX_MW << 8;
    uint32_t ptgt_q8;
    uint64_t num;
    uint64_t den;
    uint64_t ratio_q16;
    uint32_t dp;

    if (vbref < vbset) return dff;                   /* 软启斜坡：sim dp=dff */
    vv = (vbref < APP_BOOST_K_SCHED_MIN_MV) ? APP_BOOST_K_SCHED_MIN_MV : vbref;
    vb = (vbus_mv < 1000u) ? 1000u : vbus_mv;
    if (vv <= vb + 100u) return dff;
    p2 = (p_est_q8 > 0) ? (p_est_q8 * (int32_t)BOOST_BURST_ITGT_MULT) : 0;
    if (p2 < (int32_t)pmin_q8) ptgt_q8 = pmin_q8;
    else if ((uint32_t)p2 > pmax_q8) ptgt_q8 = pmax_q8;
    else ptgt_q8 = (uint32_t)p2;
    num = (uint64_t)ptgt_q8 * (uint64_t)(vv - vb) * 25600000ULL;
    den = (uint64_t)vv * (uint64_t)vb * (uint64_t)vb;
    if (den == 0u) return dff;
    ratio_q16 = num / den;
    if (ratio_q16 > 65536ULL) ratio_q16 = 65536ULL;
    dp = isqrt_u64(ratio_q16 << 16);
    if (dp > dff) dp = dff;
    return dp;
}

/**
 * @brief ECO-020：DCM 感知的 Boost 前馈占空比上限（min(d_ff_CCM, sqrt(p_inst/kp))）
 * @details 与 boost_burst_dp_q16 同一功率-占空比模型（kp=0.5·vv/(vv−vbus)·vbus²·TSW/L），
 *          但直接用瞬时负载功率 p_inst（含 ECO-020 Buck 损耗项），不乘 2、不做 0.35/2.0W 限幅。
 *          轻载 DCM 时给出正确的低占空比（≈0.17@空载），CCM 重载时 sqrt 项>d_ff_CCM，取 d_ff_CCM。
 */
static uint32_t boost_dcm_dff_q16(uint32_t vbref_mv, uint32_t vbus_mv, uint32_t p_inst_q8, uint32_t dff)
{
    uint32_t vv, vb;
    uint64_t num, den, ratio_q16;
    uint32_t dp;

    if (p_inst_q8 < 6553u) p_inst_q8 = 6553u;       /* 下限 0.1W，避免除零/抖动 */
    vv = (vbref_mv < APP_BOOST_K_SCHED_MIN_MV) ? APP_BOOST_K_SCHED_MIN_MV : vbref_mv;
    vb = (vbus_mv < 1000u) ? 1000u : vbus_mv;
    if (vv <= vb + 100u) return dff;
    num = (uint64_t)p_inst_q8 * (uint64_t)(vv - vb) * 25600000ULL;
    den = (uint64_t)vv * (uint64_t)vb * (uint64_t)vb;
    if (den == 0u) return dff;
    ratio_q16 = num / den;
    if (ratio_q16 > 65536ULL) ratio_q16 = 65536ULL;
    dp = isqrt_u64(ratio_q16 << 16);
    if (dp > dff) dp = dff;
    return dp;
}

/**
 * @brief Boost 单 tick 控制：计算 CH4 占空比/守卫/burst，写入 out
 * @param c           逻辑上下文
 * @param in          输入（Vbus/Vboost/Vout/Iout）
 * @param o           输出（本函数写 boost_duty_q16/boost_burst/boost_suspend/boost_guard/k_boost_q16）
 * @param vbset       限幅后的 Vboost 设定（mV）
 * @param soft_gain   1=软启增益（冻结 65V 参考的调度 K × APP_BOOST_SOFT_K_MULT）；
 *                    0=调度 K（RUN / 已交接的 BOOST_SOFT / BUCK_SOFT）
 * @param allow_burst 1=允许轻载 DCM burst（仅 RUN）；0=软启/不启用
 * @note 软启增益（E5-28）：k = ps_boost_k_q16(Vbus_meas, 65V 冻结参考) × 18；
 *       调度增益：k = ps_boost_k_q16(Vbus_meas, max(Vbref, 30V))。
 *       守卫/轻载 burst 基准统一为 max(Vbref, Vbset)（E5-31，与 sim 一致）。
 *       前馈 d_ff = clamp(1 − Vbus/Vbref, 0, 0.85)（APP_BOOST_FEEDFORWARD_ENABLE=1 时）。
 *       守卫/封脉冲时立即输出 0 并复位环路（不经变化率限制，确保"立即封波"）。
 */
static void boost_control(app_logic_ctx_t *c, const app_logic_in_t *in, app_logic_out_t *o,
                          uint32_t vbset, uint8_t soft_gain, uint8_t allow_burst)
{
    uint32_t k_eff;
    uint32_t vbbase;
    uint32_t dp_q16 = 0;
    int32_t p_inst_q8 = 0;      /* ECO-020: 瞬时负载功率估计（含 Buck 损耗），供 DCM 感知前馈用 */

    /* ---- E5-29 负载功率估计：p_inst = Vboost²/R4(22k) + Vout×Iout ----
     * sim：p_inst = vo²/rtot = vo²/rpre + vo²/rload（22k 泄放 + 负载功率）；
     * 固件用实测 Vout/Iout 构造可测量口径（Buck 效率近似 1，另见 firmware/README.md）。 */
    {
        uint64_t vb = (uint64_t)in->vboost_mv;
        uint64_t p_bleed_mw = (vb * vb) / ((uint64_t)APP_BOOST_BLEED_R_OHM * 1000ULL);
        uint64_t p_out_mw = ((uint64_t)in->vout_mv * (uint64_t)in->iout_ma) / 1000u;
        /* ECO-020: Buck 导通损耗估计（D6 续流 Vf≈0.5V + 回路 0.55Ω）。0.5V/1A 时 Buck 效率仅约 30%，
         * 原 p_inst=vout*iout 低估约 1W，Boost 误判<1.0W 留在 burst 且 p_tgt 偏低 -> Vboost 缓降 */
        uint64_t iout = (uint64_t)in->iout_ma;
        uint64_t p_loss_mw = (iout * 500ULL) / 1000ULL + (iout * iout * 550ULL) / 1000000ULL;
        /* ECO-020/021: BUCK_SOFT 斜坡期 Buck 输出电容充电功率 Vout·C3·(0.25V/ms)（C3≈240µF → 0.06A），
         * 否则 Boost 前馈/负载估计漏算该功率，高设定（55V/59V）带载软启时 Vboost 下陷并激起 L2 电流尖峰 */
        uint64_t p_cap_mw = (c->state == APP_ST_BUCK_SOFT)
                                ? (((uint64_t)in->vout_mv * 60ULL) / 1000ULL) : 0ULL;
        uint64_t p_sum = p_bleed_mw + p_out_mw + p_loss_mw + p_cap_mw;
        if (p_sum > 60000ULL) p_sum = 60000ULL;      /* 限幅防溢出（远大于 14W 量程） */
        p_inst_q8 = (int32_t)(p_sum << 8);
        c->boost_p_est_q8 = ema_q8(c->boost_p_est_q8, p_inst_q8, APP_BOOST_LOAD_EMA_ALPHA_Q16);
    }

    if (soft_gain) {
        /* E5-28：软启增益参考冻结 65V（与 sim_system.py keff=k_boost(...,65.0)*kscale 一致） */
        uint32_t k_frozen = ps_boost_k_q16(in->vbus_mv, VBUCK_K_SCHED_REF_MV);
        k_eff = k_frozen;
#if APP_BOOST_SOFT_K_MULT > 1u
        if (k_frozen > (0xFFFFFFFFu / APP_BOOST_SOFT_K_MULT)) k_eff = 0xFFFFFFFFu;
        else k_eff = k_frozen * APP_BOOST_SOFT_K_MULT;
#endif
    } else {
        uint32_t vk = (c->vbref_mv < APP_BOOST_K_SCHED_MIN_MV) ? APP_BOOST_K_SCHED_MIN_MV : c->vbref_mv;
        k_eff = ps_boost_k_q16(in->vbus_mv, vk);
    }
    c->k_boost_q16 = k_eff;
    o->k_boost_q16 = k_eff;

    /* E5-31：守卫/轻载 burst 目标基准统一 max(Vbref, Vbset) */
    vbbase = (c->vbref_mv > vbset) ? c->vbref_mv : vbset;

    /* ---- OVP 守卫（D4）：Vboost > 基准+1.5V 立即封脉冲；回落到 基准+1.3V 以下解除 ---- */
    if ((int32_t)in->vboost_mv > (int32_t)vbbase + (int32_t)APP_BOOST_OVP_GUARD_MV) {
        c->boost_guard = 1;
    } else if (c->boost_guard &&
               (int32_t)in->vboost_mv <
                   (int32_t)vbbase + (int32_t)APP_BOOST_OVP_GUARD_MV - (int32_t)APP_BOOST_OVP_GUARD_HYST_MV) {
        c->boost_guard = 0;
    }

    /* ---- 轻载 DCM burst（D4）：p_est EMA τ=2ms；1.0W 进 / 1.5W 出；±300mV 滞回；自适应脉冲 ---- */
    if (allow_burst) {
        int32_t enter_q8 = (int32_t)(APP_BOOST_BURST_ENTER_MW << 8);
        int32_t exit_q8 = (int32_t)(APP_BOOST_BURST_EXIT_MW << 8);
        if (!c->boost_burst) {
            if (c->boost_p_est_q8 < enter_q8) {
                c->boost_burst = 1;
                c->boost_suspend = 1;      /* sim：进入 burst 先 burst_d=0，跌破下带再发脉冲 */
                ps_biquad_reset(&c->boost_v);
            }
        } else if (c->boost_p_est_q8 > exit_q8) {
            c->boost_burst = 0;
            c->boost_suspend = 0;
            ps_biquad_reset(&c->boost_v);
        }
        if (c->boost_burst) {
            if (!c->boost_suspend &&
                (int32_t)in->vboost_mv >= (int32_t)vbbase + (int32_t)APP_BOOST_BURST_BAND_MV) {
                c->boost_suspend = 1;
            } else if (c->boost_suspend &&
                       (int32_t)in->vboost_mv <= (int32_t)vbbase - (int32_t)APP_BOOST_BURST_BAND_MV) {
                c->boost_suspend = 0;
            }
        }
    } else {
        c->boost_burst = 0;
        c->boost_suspend = 0;
    }

    o->boost_burst = c->boost_burst;
    o->boost_suspend = c->boost_suspend;
    o->boost_guard = c->boost_guard;

    if (c->boost_guard || (c->boost_burst && c->boost_suspend)) {
        /* 封脉冲：立即归零并复位环路，防积分饱和 */
        ps_biquad_reset(&c->boost_v);
        c->boost_duty_prev_q16 = 0;
        o->boost_duty_q16 = 0;
        return;
    }

    if (c->boost_burst) {
        /* ---- D4 自适应脉冲：dp=min(dff, sqrt(p_tgt/kp))，不跑 Type III ---- */
        uint32_t d_ff = 0;
#if APP_BOOST_FEEDFORWARD_ENABLE
        if (c->vbref_mv > in->vbus_mv) {
            uint64_t ff = (((uint64_t)(c->vbref_mv - in->vbus_mv)) << 16) / (uint64_t)c->vbref_mv;
            d_ff = (ff > APP_BOOST_FF_MAX_Q16) ? APP_BOOST_FF_MAX_Q16 : (uint32_t)ff;
        }
#endif
        dp_q16 = boost_burst_dp_q16(c->vbref_mv, vbset, in->vbus_mv, c->boost_p_est_q8, d_ff);
        c->boost_duty_prev_q16 = dp_q16;
        o->boost_duty_q16 = dp_q16;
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
        /* ECO-020: 交接后（soft_gain=0）前馈取 CCM 前馈与 DCM 功率前馈的较小值，避免空载/轻载 DCM 下
         * 前馈过大导致积分器卷负、带载时 Vboost 崩塌；重载时 sqrt 项 > d_ff，自动回到 CCM 前馈 */
        if (!soft_gain) {
            d_ff = boost_dcm_dff_q16(c->vbref_mv, in->vbus_mv, (uint32_t)(p_inst_q8 > 0 ? p_inst_q8 : 0), d_ff);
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
        /* E6-03：与 sim_system.py `if not soft: d = d_cmd else: slew(...)` 一致：
         * 仅 BOOST_SOFT 软启期（soft_gain=1，即交接完成前）限斜率；
         * 交接后 / BUCK_SOFT / RUN 均按 tick 直接跟随目标占空比（不限制）。 */
        if (soft_gain) {
            duty = slew_u32(c->boost_duty_prev_q16, target, BOOST_DUTY_SLEW_Q16);
        } else {
            duty = target;
        }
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

    /* 3) 硬件 BKIN：任意状态立即锁存 FAULT（硬件已由 BKIN 封波）
     * E7-05：BKIN 为 U8-1(OCP) / U8-7(OVP) 开漏线与；用最近 Vout 采样区分：
     *        Vout > 56V → 0x0D HW_OVP（U8-7 2IN+ 接 VOUT_ADC），否则 0x01 HW_OCP。 */
    if (in->bkin_flag && c->state != APP_ST_FAULT) {
        app_fault_t hw_fault = ((int32_t)in->vout_mv > (int32_t)APP_HW_OVP_VOUT_MV)
                                   ? APP_FLT_HW_OVP : APP_FLT_HW_OCP;
        enter_fault(c, out, hw_fault);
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

    case APP_ST_BOOST_SOFT: {
        /* CH4 软启：参考 0.4V/ms 到 VBset；增益 冻结65V调度K×18；
         * E5-30：|Vboost−Vset|<300mV 连续 10ms -> soft_gain_off（k_eff=调度K，状态仍 BOOST_SOFT）；
         * 随后 Vboost≥Vset−1.5V 稳定 10ms -> BUCK_SOFT；超时 400ms */
        uint8_t soft_gain = (c->boost_handoff_done != 0u) ? 0u : 1u;
        uint8_t just_handoff = 0u;
        o->inv_en = 1;
        o->moe = 1;
        o->bypass = 1;
        o->boost_en = 1;
        ramp_toward(&c->vbref_mv, vbset, BOOST_SOFT_RAMP_MV_PER_MS, &c->ramp_acc_vb);
        boost_control(c, in, o, vbset, soft_gain, 0u);

        if (c->boost_handoff_done == 0u) {
            if (c->vbref_mv >= vbset &&
                abs_diff_u32(in->vboost_mv, vbset) < BOOST_HANDOFF_BAND_MV) {
                if (ms_tick && c->boost_handoff_ms < 0xFFFFu) c->boost_handoff_ms++;
                if (c->boost_handoff_ms >= BOOST_HANDOFF_TIME_MS) {
                    c->boost_handoff_done = 1u;   /* soft_gain_off：k_eff 回调度 K_nom */
                    /* ECO-020: 交接瞬间同时复位 Boost 环路（切换 K×18→K_nom 且前馈切到 DCM 感知 d_ff），
                     * 否则软启段 DCM 卷下的负积分在 K 段/带载后被带入造成 Vboost 崩塌 */
                    ps_biquad_reset(&c->boost_v);
                    c->stable_ms = 0u;
                    just_handoff = 1u;
                }
            } else {
                c->boost_handoff_ms = 0u;
                c->stable_ms = 0u;                /* 交接完成前不计就绪时间 */
            }
        }
        if (c->boost_handoff_done != 0u) {
            uint32_t margin = APP_BOOST_SOFT_TO_BUCK_MARGIN_MV;
            if (c->vbref_mv >= vbset &&
                (int32_t)in->vboost_mv >= (int32_t)vbset - (int32_t)margin) {
                if (ms_tick && !just_handoff && c->stable_ms < 0xFFFFu) c->stable_ms++;
            } else if (c->vbref_mv < vbset ||
                       (int32_t)in->vboost_mv <
                           (int32_t)vbset - (int32_t)margin - (int32_t)APP_BOOST_READY_HYST_MV) {
                c->stable_ms = 0u;   /* 跌破带回差的下限才清计数 */
            }
        }
        if (c->stable_ms >= APP_BOOST_READY_STABLE_MS) {
            enter_state(c, APP_ST_BUCK_SOFT);
        } else if (c->state == APP_ST_BOOST_SOFT && c->state_ms >= BOOST_SOFT_TIMEOUT_MS) {
            enter_fault(c, out, APP_FLT_BOOST_FAIL);
            return;
        }
        break;
    }

    case APP_ST_BUCK_SOFT:
        /* CH3 软启：参考按 BUCK_SOFT_RAMP 升到 Vset；限流 min(Iset, 1.0A, 14W/Vref)（ECO-017）；
         * |Vout−Vset|≤0.15V 连续 20ms；超时 500ms */
        o->inv_en = 1;
        o->moe = 1;
        o->bypass = 1;
        o->boost_en = 1;
        o->buck_en = 1;
        /* ECO-021：BUCK_SOFT 全程 0.25V/ms（宏 BUCK_SOFT_RAMP_MV_PER_MS） */
        ramp_toward(&c->vref_mv, vset, BUCK_SOFT_RAMP_MV_PER_MS, &c->ramp_acc_v);
        ramp_toward(&c->vbref_mv, vbset, VBOOST_SET_RAMP_MV_PER_MS, &c->ramp_acc_vb);
        boost_control(c, in, o, vbset, 0u, 0u);
        {
            uint32_t ilim = (uint32_t)ps_ilimit_ma(c->vref_mv, (uint16_t)iset);
            if (ilim > BUCK_SOFT_ILIM_MA) ilim = BUCK_SOFT_ILIM_MA;
            buck_control(c, in, o, vset, ilim, 0u);
        }
        /* E6-02/E7-04 LOFC：软启后段（Vref≥90%×Vset）占空比饱和且 Vout<0.25×Vref 连续 2 tick
         * （0.2ms）→ LOOP_OPEN（优先于 500ms BUCK_FAIL；正常软启 Vout 跟随 Vref 不满足） */
        if (loop_open_cond(c, in, vset, o->buck_duty_q16, 0u, 1u)) {
            if (++c->cnt_loop_open >= APP_LOOP_OPEN_COUNT) {
                enter_fault(c, out, APP_FLT_LOOP_OPEN);
                return;
            }
        } else {
            c->cnt_loop_open = 0;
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
        buck_control(c, in, o, vset, (uint32_t)ps_ilimit_ma(c->vref_mv, (uint16_t)iset), 1u);
        /* E6-02/E7-04 LOFC：RUN 中占空比饱和（≥0.90）或 burst 且 Vout<0.25×Vref 连续 2 tick
         * （0.2ms）→ LOOP_OPEN（反馈开路后备；F2 已在反馈环外，脱扣不断环；冷启 9.58V>3V 不误触发） */
        if (loop_open_cond(c, in, vset, o->buck_duty_q16, c->buck_burst, 0u)) {
            if (++c->cnt_loop_open >= APP_LOOP_OPEN_COUNT) {
                enter_fault(c, out, APP_FLT_LOOP_OPEN);
                return;
            }
        } else {
            c->cnt_loop_open = 0;
        }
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
    case APP_FLT_LOOP_OPEN: return "LOOP_OPEN";
    case APP_FLT_HW_OVP: return "HW_OVP";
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
