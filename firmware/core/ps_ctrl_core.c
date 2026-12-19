/**
 * @file ps_ctrl_core.c
 * @brief 电源控制核心实现（整数运算，HAL 无关）
 */
#include "ps_ctrl_core.h"
#include "app_ctrl_params.h"

static int32_t sat32(int64_t v)
{
    if (v > 2147483647LL) return 2147483647;
    if (v < -2147483647LL) return -2147483647;
    return (int32_t)v;
}

void ps_biquad_init(ps_biquad_t *f, const int32_t *b, const int32_t *a)
{
    if (!f || !b || !a) return;
    for (int i = 0; i < 4; i++) {
        f->b[i] = b[i];
        f->a[i] = a[i];
    }
    ps_biquad_reset(f);
}

void ps_biquad_reset(ps_biquad_t *f)
{
    if (!f) return;
    f->e1 = f->e2 = f->e3 = 0;
    f->y1 = f->y2 = f->y3 = 0;
}

int32_t ps_biquad_step_q31(ps_biquad_t *f, int32_t e_q16)
{
    if (!f) return 0;
    /* y[n] = b0 e[n] + b1 e[n-1] ... - a1 y[n-1] ...；系数 Q31，e/y 为 Q16 */
    int64_t acc = (int64_t)f->b[0] * (int64_t)e_q16
                + (int64_t)f->b[1] * (int64_t)f->e1
                + (int64_t)f->b[2] * (int64_t)f->e2
                + (int64_t)f->b[3] * (int64_t)f->e3
                - (int64_t)f->a[1] * (int64_t)f->y1
                - (int64_t)f->a[2] * (int64_t)f->y2
                - (int64_t)f->a[3] * (int64_t)f->y3;
    int32_t y = sat32(acc >> 31);
    f->e3 = f->e2; f->e2 = f->e1; f->e1 = e_q16;
    f->y3 = f->y2; f->y2 = f->y1; f->y1 = y;
    return y;
}

uint16_t ps_ilimit_ma(uint32_t vout_set_mv, uint16_t iset_ma)
{
    uint32_t v = vout_set_mv;
    if (v < VOUT_MIN_MV) v = VOUT_MIN_MV;
    uint32_t p_lim = (uint32_t)POUT_MAX_MW * 1000u / v; /* POUT_MAX_MW[mW]*1000 / Vout[mV] → mA；ECO-014: 16W→16V 以上按 16W/V 限流 */
    uint32_t lim = iset_ma;
    if (lim > ISET_MAX_MA) lim = ISET_MAX_MA;
    if (lim > p_lim) lim = p_lim;
    return (uint16_t)lim;
}

uint32_t ps_buck_k_q16(uint32_t vboost_meas_mv)
{
    uint32_t v = vboost_meas_mv;
    if (v < 1000u) v = 1000u;
    uint64_t num = (uint64_t)BUCK_K_NOM_Q16 * (uint64_t)VBUCK_K_SCHED_REF_MV;
    return (uint32_t)((num + v / 2u) / v);
}

uint32_t ps_boost_k_q16(uint32_t vbus_meas_mv, uint32_t vboost_ref_mv)
{
    uint32_t vb = vbus_meas_mv;
    uint32_t vr = vboost_ref_mv;
    if (vb < 1000u) vb = 1000u;
    if (vr < 2000u) vr = 2000u;
    /* 分步整数乘除以避免 64 位溢出 */
    uint64_t k = (uint64_t)BOOST_K_NOM_Q16 * (uint64_t)vb / (uint64_t)VBUS_K_SCHED_REF_MV;
    k = k * (uint64_t)VBUCK_K_SCHED_REF_MV / (uint64_t)vr;
    k = k * (uint64_t)VBUCK_K_SCHED_REF_MV / (uint64_t)vr;
    return (uint32_t)k;
}

uint32_t ps_protect_mask(uint32_t vout_mv, uint32_t vboost_mv, uint32_t vbus_mv,
                         uint32_t vout_set_mv, uint32_t vboost_set_mv, uint32_t iout_ma)
{
    uint32_t m = PS_FLT_NONE;
    uint32_t vout_lim = vout_set_mv + VOUT_OVP_MARGIN_MV;
    if (vout_lim > VOUT_OVP_ABS_MV) vout_lim = VOUT_OVP_ABS_MV;
    if (vout_mv > vout_lim) m |= PS_FLT_VOUT_OVP;

    uint32_t vb_lim = vboost_set_mv + VBOOST_OVP_MARGIN_MV;
    if (vb_lim > VBOOST_OVP_ABS_MV) vb_lim = VBOOST_OVP_ABS_MV;
    if (vboost_mv > vb_lim) m |= PS_FLT_VBOOST_OVP;

    if (vbus_mv < VBUS_UVLO_MV) m |= PS_FLT_VBUS_UVLO;
    if (vbus_mv > VBUS_OVP_MV) m |= PS_FLT_VBUS_OVP;
    if (iout_ma > OCP_SW_TRIP_MA) m |= PS_FLT_OCP_SW;
    return m;
}
