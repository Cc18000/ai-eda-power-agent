/**
 * @file test_ps_ctrl_core.c
 * @brief 主机端单元测试：ps_ctrl_core（Biquad Q31 对照双精度、包络、增益调度、保护）
 * 编译运行：
 *   gcc -std=c99 -Wall -Wextra -I firmware/app -I firmware/core \
 *       tools/test/test_ps_ctrl_core.c firmware/core/ps_ctrl_core.c -o build/test_ps_ctrl_core
 *   ./build/test_ps_ctrl_core
 */
#include <stdio.h>
#include <stdint.h>
#include <math.h>
#include <string.h>
#include "app_ctrl_params.h"
#include "ps_ctrl_core.h"

static int fails = 0, checks = 0;
#define CHECK(cond, msg) do { checks++; if (!(cond)) { fails++; printf("[FAIL] %s\n", msg); } else { printf("[PASS] %s\n", msg); } } while (0)
#define Q31D(x) ((double)(x) / 2147483648.0)

/* double 参考实现（同样系数） */
static double ref_biquad[8];
static void ref_init(const int32_t *b, const int32_t *a)
{
    for (int i = 0; i < 4; i++) { ref_biquad[i] = Q31D(b[i]); ref_biquad[4 + i] = Q31D(a[i]); }
    for (int i = 0; i < 8; i++) { }
    for (int i = 0; i < 8; i++) { /* e1..e3,y1..y3 stored separately below */ }
}
/* 使用独立历史数组实现（b/a 与 ref_biquad 的前 8 项无关；这里把历史放在 static 里） */
static double rh_e[3] = {0, 0, 0}, rh_y[3] = {0, 0, 0};
static void ref_reset(void) { memset(rh_e, 0, sizeof rh_e); memset(rh_y, 0, sizeof rh_y); }
static double ref_step(const int32_t *b, const int32_t *a, double e)
{
    double y = Q31D(b[0]) * e + Q31D(b[1]) * rh_e[0] + Q31D(b[2]) * rh_e[1] + Q31D(b[3]) * rh_e[2]
             - Q31D(a[1]) * rh_y[0] - Q31D(a[2]) * rh_y[1] - Q31D(a[3]) * rh_y[2];
    rh_e[2] = rh_e[1]; rh_e[1] = rh_e[0]; rh_e[0] = e;
    rh_y[2] = rh_y[1]; rh_y[1] = rh_y[0]; rh_y[0] = y;
    return y;
}

int main(void)
{
    printf("== ps_ctrl_core host tests ==\n");
    /* 1) Biquad: Q31 vs double */
    ps_biquad_t f;
    ps_biquad_init(&f, APP_BUCK_B_Q31, APP_BUCK_A_Q31);
    ref_init(APP_BUCK_B_Q31, APP_BUCK_A_Q31); ref_reset();
    double max_err = 0.0;
    for (int k = 0; k < 200; k++) {
        double ev = 0.0;
        if (k >= 5) ev = (k % 13 == 0) ? -0.2 : 0.1; /* 阶跃 + 偶尔反向 */
        int32_t e_q = (int32_t)llround(ev * 65536.0);
        int32_t yq = ps_biquad_step_q31(&f, e_q);
        double yr = ref_step(APP_BUCK_B_Q31, APP_BUCK_A_Q31, (double)e_q / 65536.0);
        double err = fabs((double)yq / 65536.0 - yr);
        if (err > max_err) max_err = err;
    }
    CHECK(max_err < 0.01, "Biquad Q31 matches double reference (Buck, 200 steps, err<0.01 duty)");
    printf("       max_err=%.6f\n", max_err);

    /* 2) Boost biquad stability/consistency */
    ps_biquad_t fb;
    ps_biquad_init(&fb, APP_BOOST_B_Q31, APP_BOOST_A_Q31);
    ref_reset();
    double max_err_b = 0.0;
    for (int k = 0; k < 200; k++) {
        double ev = (k < 10) ? 0.05 : ((k < 40) ? -0.03 : 0.01);
        int32_t e_q = (int32_t)llround(ev * 65536.0);
        int32_t yq = ps_biquad_step_q31(&fb, e_q);
        double yr = ref_step(APP_BOOST_B_Q31, APP_BOOST_A_Q31, (double)e_q / 65536.0);
        double err = fabs((double)yq / 65536.0 - yr);
        if (err > max_err_b) max_err_b = err;
    }
    CHECK(max_err_b < 0.01, "Biquad Q31 matches double reference (Boost)");
    ps_biquad_reset(&fb);
    CHECK(fb.e1 == 0 && fb.y3 == 0, "ps_biquad_reset clears history");
    printf("       max_err_boost=%.6f\n", max_err_b);

    /* 3) 功率包络 */
    CHECK(ps_ilimit_ma(12000, 1000) == 1000, "Ilimit 12V, Iset=1A -> 1000mA");
    CHECK(ps_ilimit_ma(24000, 1000) == 1000, "Ilimit 24V -> 1000mA");
    CHECK(ps_ilimit_ma(30000, 1000) == 833, "Ilimit 30V -> 833mA");
    CHECK(ps_ilimit_ma(36000, 1000) == 694, "Ilimit 36V -> 694mA");
    CHECK(ps_ilimit_ma(48000, 1000) == 520, "Ilimit 48V -> 520mA");
    CHECK(ps_ilimit_ma(55000, 1000) == 454, "Ilimit 55V -> 454mA");
    CHECK(ps_ilimit_ma(12000, 500) == 500, "Ilimit 12V, Iset=0.5A -> 500mA");
    CHECK(ps_ilimit_ma(500, 1000) == 1000, "Ilimit 0.5V -> 1000mA (capped by 1A)");

    /* 4) 增益调度 */
    uint32_t kb65 = ps_buck_k_q16(65000);
    uint32_t kb35 = ps_buck_k_q16(35000);
    CHECK(abs((int)kb65 - (int)BUCK_K_NOM_Q16) <= 2, "Buck K_eff @65V == K_nom");
    CHECK(fabs((double)kb35 / kb65 - 65000.0 / 35000.0) < 0.005, "Buck K_eff scales 65/Vboost");
    uint32_t kb_nom = ps_boost_k_q16(21500, 65000);
    CHECK(abs((int)kb_nom - (int)BOOST_K_NOM_Q16) <= 5, "Boost K_eff @21.5V/65V == K_nom");
    uint32_t kb30 = ps_boost_k_q16(21500, 30000);
    CHECK(fabs((double)kb30 / kb_nom - (65.0 / 30.0) * (65.0 / 30.0)) < 0.02, "Boost K_eff scales (65/Vref)^2");
    uint32_t kb_vbus = ps_boost_k_q16(19760, 65000);
    CHECK(fabs((double)kb_vbus / kb_nom - 19760.0 / 21500.0) < 0.01, "Boost K_eff scales Vbus/21.5");

    /* 5) 保护掩码 */
    CHECK(ps_protect_mask(25000, 65000, 21600, 25000, 65000, 500) == 0, "protect: normal -> none");
    CHECK((ps_protect_mask(27200, 65000, 21600, 25000, 65000, 500) & PS_FLT_VOUT_OVP) != 0, "protect: Vout OVP (Vset+2V)");
    CHECK((ps_protect_mask(59000, 65000, 21600, 55000, 65000, 500) & PS_FLT_VOUT_OVP) != 0, "protect: Vout OVP absolute 58V");
    CHECK((ps_protect_mask(25000, 67500, 21600, 30000, 65000, 500) & PS_FLT_VBOOST_OVP) == 0, "protect: Vboost 67.5V with 65V set ok");
    CHECK((ps_protect_mask(25000, 68500, 21600, 30000, 65000, 500) & PS_FLT_VBOOST_OVP) != 0, "protect: Vboost OVP > Vset+3V");
    CHECK((ps_protect_mask(25000, 72500, 21600, 25000, 65000, 500) & PS_FLT_VBOOST_OVP) != 0, "protect: Vboost absolute 72V");
    CHECK((ps_protect_mask(25000, 65000, 17000, 25000, 65000, 500) & PS_FLT_VBUS_UVLO) != 0, "protect: Vbus UVLO <17.5V");
    CHECK((ps_protect_mask(25000, 65000, 28000, 25000, 65000, 500) & PS_FLT_VBUS_OVP) != 0, "protect: Vbus OVP >27.5V");
    CHECK((ps_protect_mask(25000, 65000, 21600, 25000, 65000, 1300) & PS_FLT_OCP_SW) != 0, "protect: Iout >1.25A -> OCP_SW");

    printf("== %d checks, %d failed ==\n", checks, fails);
    return fails ? 1 : 0;
}
