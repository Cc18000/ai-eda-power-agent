/**
 * @file test_app_logic.c
 * @brief 主机端单元测试：app_logic（状态机/软启/保护/Buck-Boost 运行策略，ECO-003 D1–D4）
 * @details 不依赖 HAL：以回调桩（mock HAL）注入，模拟测量反馈在 10kHz tick 下闭环推进。
 * 编译运行（工程根目录）：
 *   GCC=D:/tool/soft/mingw64/mingw64/bin/gcc.exe
 *   "$GCC" -std=c99 -Wall -Wextra -Werror -Ifirmware/app -Ifirmware/core -Ifirmware/bsp \
 *       tools/test/test_app_logic.c firmware/core/ps_ctrl_core.c firmware/app/app_logic.c \
 *       -o build/test_app_logic.exe -lm
 *   ./build/test_app_logic.exe
 */
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <math.h>
#include "app_logic.h"

static int g_checks = 0;
static int g_fails = 0;

#define CHECK(cond, msg) do { \
    g_checks++; \
    if (cond) { printf("[PASS] %s\n", msg); } \
    else { g_fails++; printf("[FAIL] %s  (line %d)\n", msg, __LINE__); } \
} while (0)

/* ====================================================================== */
/* HAL 回调桩                                                              */
/* ====================================================================== */

typedef struct {
    int calls;
    uint8_t en;
    uint32_t duty;
} mock_chan_t;

static mock_chan_t g_m_buck, g_m_boost;
static int g_m_inv_calls, g_m_bypass_calls, g_m_moe_calls, g_m_led_calls, g_m_fault_calls;
static uint8_t g_m_inv, g_m_bypass, g_m_moe, g_m_led, g_m_fault_code;

static void mock_buck(uint8_t en, uint32_t duty_q16)
{
    g_m_buck.calls++;
    g_m_buck.en = en;
    g_m_buck.duty = duty_q16;
}
static void mock_boost(uint8_t en, uint32_t duty_q16)
{
    g_m_boost.calls++;
    g_m_boost.en = en;
    g_m_boost.duty = duty_q16;
}
static void mock_inv(uint8_t en) { g_m_inv_calls++; g_m_inv = en; }
static void mock_bypass(uint8_t on) { g_m_bypass_calls++; g_m_bypass = on; }
static void mock_moe(uint8_t en) { g_m_moe_calls++; g_m_moe = en; }
static void mock_led(uint8_t on) { g_m_led_calls++; g_m_led = on; }
static void mock_fault(uint8_t code) { g_m_fault_calls++; g_m_fault_code = code; }

static const app_logic_hal_t g_hal = {
    mock_buck, mock_boost, mock_inv, mock_bypass, mock_moe, mock_led, mock_fault
};

static void mock_reset(void)
{
    memset(&g_m_buck, 0, sizeof(g_m_buck));
    memset(&g_m_boost, 0, sizeof(g_m_boost));
    g_m_inv_calls = g_m_bypass_calls = g_m_moe_calls = g_m_led_calls = g_m_fault_calls = 0;
    g_m_inv = g_m_bypass = g_m_moe = g_m_led = g_m_fault_code = 0;
}

/* ====================================================================== */
/* 测试台：逻辑 + 输入 + 输出 + 状态迁移日志                               */
/* ====================================================================== */

typedef struct {
    app_logic_ctx_t c;
    app_logic_in_t in;
    app_logic_out_t out;
    uint32_t ticks;
    app_state_t log[16];
    int log_n;
} rig_t;

static void rig_step(rig_t *r)
{
    app_state_t before = r->c.state;
    app_logic_step(&r->c, &r->in, &r->out);
    r->ticks++;
    if (r->out.state != before && r->log_n < 16) {
        r->log[r->log_n++] = r->out.state;
    }
}

static void rig_steps(rig_t *r, uint32_t n)
{
    while (n--) rig_step(r);
}

/** @brief 复位测试台到上电初始态（清 mock 计数、重新 app_logic_init） */
static void rig_fresh(rig_t *r)
{
    mock_reset();
    memset(r, 0, sizeof(*r));
    r->in.vset_mv = 12000u;
    r->in.iset_ma = 1000u;
    r->in.vbset_mv = 65000u;
    app_logic_init(&r->c, &g_hal);
}

static void rig_init(rig_t *r)
{
    rig_fresh(r);
}

/**
 * @brief 复位后从零推进到 RUN：INIT(50ms) -> INV_START(20ms 稳定) -> BYPASS(20ms)
 *        -> BOOST_SOFT(Vboost 按 0.4V/ms 跟随) -> BUCK_SOFT(Vout 按 BUCK_SOFT_RAMP 跟随) -> RUN
 * @return 1=到达 RUN；0=未到达（超时/故障）
 */
static int rig_to_run(rig_t *r, uint32_t vset, uint32_t vbset, uint16_t iset)
{
    uint32_t guard;
    rig_fresh(r);
    r->in.vset_mv = vset;
    r->in.vbset_mv = vbset;
    r->in.iset_ma = iset;
    r->in.vbus_mv = 0u;
    r->in.vout_mv = 0u;
    r->in.vboost_mv = 0u;
    r->in.iout_ma = 0u;

    rig_steps(r, 500);                               /* INIT 50ms 自检 */
    if (r->out.state != APP_ST_INV_START) return 0;

    r->in.vbus_mv = 21000u;
    guard = 400u;
    while (r->out.state == APP_ST_INV_START && guard--) rig_step(r);
    if (r->out.state != APP_ST_BYPASS) return 0;

    guard = 400u;
    while (r->out.state == APP_ST_BYPASS && guard--) rig_step(r);
    if (r->out.state != APP_ST_BOOST_SOFT) return 0;

    r->in.vboost_mv = r->in.vbus_mv;
    guard = 6000u;
    while (r->out.state == APP_ST_BOOST_SOFT && guard--) {
        if (r->in.vboost_mv < vbset) {
            uint32_t nv = r->in.vboost_mv + BOOST_SOFT_RAMP_MV_PER_MS / 10u;
            r->in.vboost_mv = (nv > vbset) ? vbset : nv;
        }
        rig_step(r);
    }
    if (r->out.state != APP_ST_BUCK_SOFT) return 0;

    guard = 8000u;
    while (r->out.state == APP_ST_BUCK_SOFT && guard--) {
        if (r->in.vout_mv < vset) {
            uint32_t nv = r->in.vout_mv + BUCK_SOFT_RAMP_MV_PER_MS / 10u;
            r->in.vout_mv = (nv > vset) ? vset : nv;
        }
        rig_step(r);
    }
    return (r->out.state == APP_ST_RUN) ? 1 : 0;
}

/** @brief 到达 RUN 后带载运行一拍（设置 iout/负载估计，避免误入轻载 burst） */
static int rig_enter_run_loaded(rig_t *r, uint32_t vset, uint32_t vbset, uint16_t iset, uint32_t iout_ma)
{
    if (!rig_to_run(r, vset, vbset, iset)) return 0;
    r->in.vout_mv = vset;
    r->in.iout_ma = iout_ma;
    r->in.vboost_mv = vbset;
    r->in.vbus_mv = 21000u;
    r->c.buck_i_load_est_q8 = (int32_t)iout_ma * 256;
    rig_step(r);
    return (r->out.state == APP_ST_RUN) ? 1 : 0;
}

/** @brief 推进到 BOOST_SOFT（vbus=21000，vboost 仍为 0；测试软启增益/超时/守卫） */
static int rig_to_boost_soft(rig_t *r)
{
    rig_fresh(r);
    r->in.vset_mv = 12000u;
    r->in.vbset_mv = 65000u;
    r->in.iset_ma = 1000u;
    rig_steps(r, 500);
    if (r->out.state != APP_ST_INV_START) return 0;
    r->in.vbus_mv = 21000u;
    rig_steps(r, 200);
    if (r->out.state != APP_ST_BYPASS) return 0;
    rig_steps(r, 200);
    return (r->out.state == APP_ST_BOOST_SOFT) ? 1 : 0;
}

/** @brief 推进到 BUCK_SOFT（Boost 已完成：vboost=65000；不推进 vout） */
static int rig_to_buck_soft(rig_t *r)
{
    uint32_t guard;
    rig_fresh(r);
    if (!rig_to_boost_soft(r)) return 0;
    r->in.vboost_mv = 21000u;
    guard = 6000u;
    while (r->out.state == APP_ST_BOOST_SOFT && guard--) {
        if (r->in.vboost_mv < 65000u) {
            uint32_t nv = r->in.vboost_mv + BOOST_SOFT_RAMP_MV_PER_MS / 10u;
            r->in.vboost_mv = (nv > 65000u) ? 65000u : nv;
        }
        rig_step(r);
    }
    return (r->out.state == APP_ST_BUCK_SOFT) ? 1 : 0;
}

/* ====================================================================== */
/* 测试项                                                                  */
/* ====================================================================== */

/* 1) 正常状态迁移顺序与最小脉宽/回调 */
static void test_normal_sequence(void)
{
    rig_t r;
    rig_init(&r);

    rig_steps(&r, 40);
    CHECK(r.out.state == APP_ST_INIT, "INIT: 4ms 时仍在 INIT（自检 50ms 未到）");
    CHECK(r.out.inv_en == 0 && r.out.buck_en == 0 && r.out.boost_en == 0 &&
          r.out.moe == 0 && r.out.bypass == 0 && r.out.buck_duty_q16 == 0 && r.out.boost_duty_q16 == 0,
          "INIT: 全部输出关闭、PB14=0");

    rig_steps(&r, 459);   /* 累计 499 tick = 49.9ms */
    CHECK(r.out.state == APP_ST_INIT, "INIT: 49.9ms 仍未进入 INV_START");
    rig_step(&r);         /* 500 tick = 50.0ms */
    CHECK(r.out.state == APP_ST_INV_START, "INIT: 50ms 自检通过 -> INV_START");

    rig_step(&r);
    CHECK(r.out.inv_en == 1 && r.out.moe == 1 && r.out.bypass == 0 && g_m_inv == 1 && g_m_moe == 1,
          "INV_START: 使能逆变 50% 与 MOE，PB14=0");

    r.in.vbus_mv = 19000u;               /* 进入 18..25.5V 窗口 */
    rig_steps(&r, 198);
    CHECK(r.out.state == APP_ST_INV_START, "INV_START: Vbus 稳定 19.9ms 仍在 INV_START");
    rig_step(&r);
    CHECK(r.out.state == APP_ST_BYPASS, "INV_START: Vbus 稳定 20ms -> BYPASS");
    rig_step(&r);
    CHECK(r.out.bypass == 1 && g_m_bypass == 1 && r.out.inv_en == 1,
          "BYPASS: PB14=1 旁路吸合（逆变保持）");
    rig_steps(&r, 198);
    CHECK(r.out.state == APP_ST_BYPASS, "BYPASS: 19.9ms 仍在 BYPASS");
    rig_step(&r);
    CHECK(r.out.state == APP_ST_BOOST_SOFT, "BYPASS: 20ms 复核 Vbus 通过 -> BOOST_SOFT");

    /* 继续推进到 RUN 并检查完整迁移序列 */
    {
        uint32_t guard = 6000u;
        r.in.vboost_mv = 19000u;
        while (r.out.state == APP_ST_BOOST_SOFT && guard--) {
            if (r.in.vboost_mv < 65000u) {
                uint32_t nv = r.in.vboost_mv + BOOST_SOFT_RAMP_MV_PER_MS / 10u;
                r.in.vboost_mv = (nv > 65000u) ? 65000u : nv;
            }
            rig_step(&r);
        }
        CHECK(r.out.state == APP_ST_BUCK_SOFT, "BOOST_SOFT: 参考到位且 Vboost 就绪 10ms -> BUCK_SOFT");
        guard = 8000u;
        while (r.out.state == APP_ST_BUCK_SOFT && guard--) {
            if (r.in.vout_mv < 12000u) {
                uint32_t nv = r.in.vout_mv + BUCK_SOFT_RAMP_MV_PER_MS / 10u;
                r.in.vout_mv = (nv > 12000u) ? 12000u : nv;
            }
            rig_step(&r);
        }
        CHECK(r.out.state == APP_ST_RUN, "BUCK_SOFT: |Vout-Vset|<=0.15V 持续 20ms -> RUN");
    }
    CHECK(r.log_n == 5 && r.log[0] == APP_ST_INV_START && r.log[1] == APP_ST_BYPASS &&
          r.log[2] == APP_ST_BOOST_SOFT && r.log[3] == APP_ST_BUCK_SOFT && r.log[4] == APP_ST_RUN,
          "状态迁移顺序: INIT->INV_START->BYPASS->BOOST_SOFT->BUCK_SOFT->RUN");
    CHECK(r.out.run_led == 1 && r.out.buck_en == 1 && r.out.boost_en == 1 && r.out.inv_en == 1 &&
          r.out.moe == 1 && r.out.bypass == 1 && g_m_led == 1,
          "RUN: 逆变/Buck/Boost/MOE/PB14/运行灯全部使能");
    CHECK(g_m_fault_calls == 0, "正常启动全程无故障回调");
    CHECK(r.ticks < 5000u, "正常启动总时长 < 500ms（约 50+20+20+117+... ms）");
}

/* 2) INIT 自检不通过：等待放电，不误报故障 */
static void test_init_wait_discharge(void)
{
    rig_t r;
    rig_init(&r);
    r.in.vbus_mv = 5000u;    /* Vbus 未放完 */
    r.in.vout_mv = 0u;
    rig_steps(&r, 2000);
    CHECK(r.out.state == APP_ST_INIT && r.out.fault == APP_FLT_NONE,
          "INIT: Vbus=5V 时持续等待放电（200ms 仍 INIT、无故障），输出保持全关");
    r.in.vbus_mv = 1000u;
    r.in.vout_mv = 300u;     /* Vout 未放完 */
    rig_steps(&r, 1500);
    CHECK(r.out.state == APP_ST_INIT, "INIT: Vout=0.3V 时仍等待放电");
    r.in.vout_mv = 100u;
    rig_steps(&r, 500);
    CHECK(r.out.state == APP_ST_INV_START, "INIT: Vbus/Vout 放电完成后 50ms -> INV_START");
}

/* 3) INV_START 超时 300ms -> BOOT_INV_FAIL（Vbus 欠压保护在预充期间屏蔽） */
static void test_inv_start_timeout(void)
{
    rig_t r;
    rig_init(&r);
    r.in.vbus_mv = 1000u;
    rig_steps(&r, 500);
    CHECK(r.out.state == APP_ST_INV_START, "INV_START 超时用例: 已进入 INV_START");
    r.in.vbus_mv = 0u;       /* 预充失败：Vbus 起不来（<17.5V 也不应触发 UVLO） */
    rig_steps(&r, 2980);
    CHECK(r.out.state == APP_ST_INV_START && r.out.fault == APP_FLT_NONE,
          "INV_START: 298ms 未超时，预充期间屏蔽 Vbus UVLO");
    rig_steps(&r, 30);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_BOOT_INV_FAIL,
          "INV_START: 超时 300ms -> FAULT(BOOT_INV_FAIL)");
    CHECK(r.out.inv_en == 0 && r.out.moe == 0 && r.out.bypass == 0 &&
          g_m_fault_calls == 1 && g_m_fault_code == APP_FLT_BOOT_INV_FAIL,
          "INV_START 超时: 输出全关、PB14=0、故障回调 0x06");
}

/* 4) BYPASS 复核 Vbus 失败（短时跌落、未达 UVLO 连续 10 次）-> 复核判 BOOT_INV_FAIL */
static void test_bypass_recheck_fail(void)
{
    rig_t r;
    rig_init(&r);
    r.in.vbus_mv = 1000u;
    rig_steps(&r, 500);
    CHECK(r.out.state == APP_ST_INV_START, "BYPASS 复核用例: 已进入 INV_START");
    r.in.vbus_mv = 21000u;
    rig_steps(&r, 200);
    CHECK(r.out.state == APP_ST_BYPASS, "BYPASS 复核用例: 20ms 稳定 -> BYPASS");

    /* 在 20ms 复核点前 0.8ms 才把 Vbus 拉低：UVLO 仅累计 9 次（<10）不触发，
     * 由 BYPASS 末复核判失败 -> BOOT_INV_FAIL */
    rig_steps(&r, 191);
    r.in.vbus_mv = 17000u;
    rig_steps(&r, 8);
    CHECK(r.out.state == APP_ST_BYPASS && r.c.cnt_vbus_uv == 8 && r.out.fault == APP_FLT_NONE,
          "BYPASS: Vbus=17V 仅 0.8ms 未达 UVLO 10 次，暂不触发");
    rig_step(&r);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_BOOT_INV_FAIL,
          "BYPASS: 20ms 复核 Vbus 不在 18..25.5V -> FAULT(BOOT_INV_FAIL)");
    CHECK(r.out.inv_en == 0 && r.out.moe == 0 && r.out.bypass == 0 && g_m_bypass == 0,
          "BYPASS 复核失败: 逆变/MOE/PB14 全关");
}

/* 5) 保护：Vout OVP 连续 1 次（ECO-021，原 2 次） */
static void test_vout_ovp(void)
{
    rig_t r;
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "Vout OVP 用例: 到达 RUN");
    rig_step(&r);   /* 让 RUN 分支输出生效 */

    /* 边界：恰好 Vset+2V 不触发 */
    r.in.vout_mv = 14000u;
    rig_steps(&r, 4);
    CHECK(r.out.state == APP_ST_RUN && r.c.cnt_vout_ovp == 0, "Vout OVP: Vout==Vset+2.0V 不触发（严格大于）");

    /* ECO-021：连续 1 次越限即触发（100us 控制 tick；含 ADC 滤波仍 ≤200us） */
    r.in.vout_mv = 14001u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_VOUT_OVP,
          "Vout OVP: 1 次越限（100us）-> FAULT(VOUT_OVP)");
    CHECK(r.out.buck_en == 0 && r.out.boost_en == 0 && r.out.inv_en == 0 && r.out.moe == 0 &&
          r.out.bypass == 0 && g_m_buck.en == 0 && g_m_boost.en == 0 && g_m_inv == 0 &&
          g_m_bypass == 0 && g_m_moe == 0,
          "Vout OVP: FAULT 立即关 Buck/Boost/逆变、PB14=0（含回调）");
}

/* 6) 保护：Vboost OVP 连续 3 次 */
static void test_vboost_ovp(void)
{
    rig_t r;
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "Vboost OVP 用例: 到达 RUN");
    rig_step(&r);

    /* 边界：Vbset+3V = 68.0V 不触发（严格大于） */
    r.in.vboost_mv = 68000u;
    rig_steps(&r, 6);
    CHECK(r.out.state == APP_ST_RUN && r.c.cnt_vboost_ovp == 0, "Vboost OVP: Vboost==Vbset+3V 不触发");

    r.in.vboost_mv = 68001u;
    rig_steps(&r, 2);
    CHECK(r.out.state == APP_ST_RUN && r.c.cnt_vboost_ovp == 2, "Vboost OVP: 连续 2 次仅计数");
    rig_step(&r);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_VBOOST_OVP,
          "Vboost OVP: 连续 3 次（300us）-> FAULT(VBOOST_OVP)");
    CHECK(r.out.boost_en == 0 && r.out.moe == 0 && r.out.bypass == 0, "Vboost OVP: FAULT 全关、PB14=0");
}

/* 7) 保护：Vbus UVLO / OVP 连续 10 次 */
static void test_vbus_protect(void)
{
    rig_t r;
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "Vbus 保护用例: 到达 RUN");
    rig_step(&r);

    r.in.vbus_mv = 17500u;   /* 恰好 17.5V 不触发 */
    rig_steps(&r, 12);
    CHECK(r.out.state == APP_ST_RUN, "Vbus UVLO: Vbus==17.5V 不触发（严格小于）");
    r.in.vbus_mv = 17499u;
    rig_steps(&r, 9);
    CHECK(r.out.state == APP_ST_RUN, "Vbus UVLO: 连续 9 次（0.9ms）不触发");
    rig_step(&r);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_VBUS_UVLO,
          "Vbus UVLO: 连续 10 次（1ms）-> FAULT(VBUS_UVLO)");

    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "Vbus OVP 用例: 再次到达 RUN");
    rig_step(&r);
    r.in.vbus_mv = 27500u;
    rig_steps(&r, 12);
    CHECK(r.out.state == APP_ST_RUN, "Vbus OVP: Vbus==27.5V 不触发");
    r.in.vbus_mv = 27501u;
    rig_steps(&r, 9);
    CHECK(r.out.state == APP_ST_RUN, "Vbus OVP: 连续 9 次不触发");
    rig_step(&r);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_VBUS_OVP,
          "Vbus OVP: 连续 10 次（1ms）-> FAULT(VBUS_OVP)");
}

/* 8) 保护：软件 OCP（Iout>1.25A 持续 5ms=50 次）-> OCP_SW_ABN */
static void test_ocp_sw(void)
{
    rig_t r;
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "OCP_SW 用例: 到达 RUN");
    rig_step(&r);

    r.in.iout_ma = 1250u;   /* 恰好 1.25A 不触发 */
    rig_steps(&r, 60);
    CHECK(r.out.state == APP_ST_RUN && r.c.cnt_ocp == 0, "OCP_SW: Iout==1.25A 不触发（严格大于）");

    r.in.iout_ma = 1300u;
    rig_steps(&r, 30);
    r.in.iout_ma = 1200u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_RUN, "OCP_SW: 越限 3ms 后回落，计数清零不触发");
    r.in.iout_ma = 1300u;
    rig_steps(&r, 49);
    CHECK(r.out.state == APP_ST_RUN && r.c.cnt_ocp == 49, "OCP_SW: 连续 49 次（4.9ms）不触发");
    rig_step(&r);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_OCP_SW_ABN,
          "OCP_SW: 连续 50 次（5ms）-> FAULT(OCP_SW_ABN)");
    CHECK(r.out.buck_en == 0 && r.out.boost_en == 0 && r.out.moe == 0 && r.out.bypass == 0,
          "OCP_SW: FAULT 全关");
}

/* 9) 硬件 BKIN -> FAULT 锁存、故障回调；RESET 需放电；复位后重走全流程 */
static void test_bkin_fault_latch_reset(void)
{
    rig_t r;
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "BKIN 用例: 到达 RUN");
    rig_step(&r);

    r.in.bkin_flag = 1u;
    rig_step(&r);
    r.in.bkin_flag = 0u;
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_HW_OCP,
          "BKIN: 立即 -> FAULT(HW_OCP) 并锁存");
    CHECK(r.out.buck_en == 0 && r.out.boost_en == 0 && r.out.inv_en == 0 && r.out.moe == 0 &&
          r.out.bypass == 0 && r.out.buck_duty_q16 == 0 && r.out.boost_duty_q16 == 0,
          "BKIN: 输出全关/PB14=0（输出端口）");
    CHECK(g_m_buck.en == 0 && g_m_buck.duty == 0 && g_m_boost.en == 0 && g_m_boost.duty == 0 &&
          g_m_inv == 0 && g_m_bypass == 0 && g_m_moe == 0,
          "BKIN: 回调已按关断写硬件（Buck/Boost/逆变/PB14/MOE）");
    CHECK(g_m_fault_calls == 1 && g_m_fault_code == APP_FLT_HW_OCP, "BKIN: on_fault 回调 0x01 一次");

    /* 锁存：后续 tick 无 BKIN 仍保持 FAULT，且不重复触发 on_fault */
    rig_steps(&r, 200);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_HW_OCP && g_m_fault_calls == 1,
          "FAULT: 锁存保持（200 tick 无输入仍 FAULT）");

    /* RESET 但未放电（Vbus=21V）被拒绝 */
    r.in.reset_req = 1u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_FAULT && r.out.reset_blocked == 1,
          "RESET: Vbus=21V 未放电 -> 拒绝（reset_blocked=1，仍 FAULT）");
    r.in.reset_req = 0u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_FAULT, "FAULT: 拒绝后保持锁存");

    /* 放电完成后 RESET -> INIT，故障清除 */
    r.in.vbus_mv = 1000u;
    r.in.vout_mv = 100u;
    r.in.reset_req = 1u;
    rig_step(&r);
    r.in.reset_req = 0u;
    CHECK(r.out.state == APP_ST_INIT && r.out.fault == APP_FLT_NONE && r.out.reset_blocked == 0,
          "RESET: Vbus<3V 且 Vout<0.2V -> INIT，故障码清除");
    rig_steps(&r, 500);
    CHECK(r.out.state == APP_ST_INV_START, "RESET 后: INIT 50ms 自检 -> 重走 INV_START");
}

/* 10) STANDBY：RUN -> OUT OFF -> STANDBY 全关；OUT ON 回 INV_START；RESET 规则 */
static void test_standby(void)
{
    rig_t r;
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "STANDBY 用例: 到达 RUN");
    rig_step(&r);

    r.in.out_off_req = 1u;
    rig_step(&r);
    r.in.out_off_req = 0u;
    CHECK(r.out.state == APP_ST_STANDBY, "OUT OFF: RUN -> STANDBY");
    CHECK(r.out.buck_en == 0 && r.out.boost_en == 0 && r.out.inv_en == 0 && r.out.moe == 0 &&
          r.out.bypass == 0 && r.out.buck_duty_q16 == 0 && r.out.boost_duty_q16 == 0 &&
          g_m_buck.en == 0 && g_m_boost.en == 0 && g_m_inv == 0 && g_m_bypass == 0 && g_m_moe == 0,
          "STANDBY: Buck/Boost/逆变/MOE/PB14 全部关断（当拍生效）");

    r.in.vout_mv = 0u;
    r.in.vboost_mv = 21000u;
    rig_steps(&r, 100);
    CHECK(r.out.state == APP_ST_STANDBY && r.out.bypass == 0 && r.out.moe == 0,
          "STANDBY: 保持全关（100 tick）");

    /* STANDBY 下 RESET 且未放电：拒绝 */
    r.in.reset_req = 1u;
    rig_step(&r);
    r.in.reset_req = 0u;
    CHECK(r.out.state == APP_ST_STANDBY && r.out.reset_blocked == 1,
          "STANDBY: RESET 但 Vbus=21V 未放电 -> 拒绝");

    /* OUT ON -> INV_START 重走全流程 */
    r.in.out_on_req = 1u;
    rig_step(&r);
    r.in.out_on_req = 0u;
    CHECK(r.out.state == APP_ST_INV_START, "STANDBY: OUT ON -> INV_START（重走全流程）");
    rig_step(&r);
    CHECK(r.out.inv_en == 1 && r.out.moe == 1 && r.out.bypass == 0, "STANDBY->INV_START: 逆变使能、PB14 保持 0");
    rig_steps(&r, 200);
    CHECK(r.out.state == APP_ST_BYPASS, "STANDBY->INV_START: Vbus=21V 已满足，20ms 后进 BYPASS");

    /* STANDBY 下 RESET 且已放电 -> INIT */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "STANDBY RESET 用例: 再次到达 RUN");
    r.in.out_off_req = 1u;
    rig_step(&r);
    r.in.out_off_req = 0u;
    r.in.vbus_mv = 1000u;
    r.in.vout_mv = 100u;
    r.in.reset_req = 1u;
    rig_step(&r);
    r.in.reset_req = 0u;
    CHECK(r.out.state == APP_ST_INIT && r.out.fault == APP_FLT_NONE,
          "STANDBY: RESET 且已放电 -> INIT");
}

/* 11) 软启超时：BOOST_SOFT 400ms -> BOOST_FAIL；BUCK_SOFT 500ms -> BUCK_FAIL */
static void test_soft_timeouts(void)
{
    rig_t r;
    CHECK(rig_to_boost_soft(&r), "BOOST_SOFT 超时用例: 到达 BOOST_SOFT");
    r.in.vboost_mv = 21000u;   /* 卡住：Vboost 不上升 */
    rig_steps(&r, 3980);
    CHECK(r.out.state == APP_ST_BOOST_SOFT && r.out.fault == APP_FLT_NONE,
          "BOOST_SOFT: 398ms 未超时");
    rig_steps(&r, 40);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_BOOST_FAIL,
          "BOOST_SOFT: 超时 400ms -> FAULT(BOOST_FAIL)");
    CHECK(r.out.boost_en == 0 && r.out.inv_en == 0 && r.out.moe == 0 && r.out.bypass == 0,
          "BOOST_FAIL: 输出全关/PB14=0");

    CHECK(rig_to_buck_soft(&r), "BUCK_SOFT 超时用例: 到达 BUCK_SOFT");
    r.in.vout_mv = 6000u;      /* 卡在 0.5×Vset（不满足 LOFC 的 Vout<0.5×Vref，仅测 500ms 超时） */
    rig_steps(&r, 4980);
    CHECK(r.out.state == APP_ST_BUCK_SOFT && r.out.fault == APP_FLT_NONE,
          "BUCK_SOFT: 498ms 未超时");
    rig_steps(&r, 40);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_BUCK_FAIL,
          "BUCK_SOFT: 超时 500ms -> FAULT(BUCK_FAIL)");
    CHECK(r.out.buck_en == 0 && r.out.boost_en == 0 && r.out.inv_en == 0 && r.out.moe == 0 &&
          r.out.bypass == 0, "BUCK_FAIL: 输出全关/PB14=0");
}

/* 12) D2：Buck 软启斜坡 0.5V/ms（宏）与限流 min(Iset, 1.0A, 14W/V)（ECO-017） */
static void test_buck_soft_ramp_ilim(void)
{
    rig_t r;
    CHECK(rig_to_buck_soft(&r), "Buck 软启用例: 到达 BUCK_SOFT");
    r.in.vset_mv = 55000u;   /* 目标直接 55V（OVP 包络随 Vset 到 55V+2V，不误报） */
    r.in.vout_mv = 30000u;   /* 高于 0.5×Vref(≤27.5V)，避免 E6-02 LOFC 干扰本用例 */

    rig_steps(&r, 10);   /* 1ms */
    CHECK(r.out.vref_mv == BUCK_SOFT_RAMP_MV_PER_MS,
          "D2: BUCK_SOFT 斜坡 1ms 后 Vref == BUCK_SOFT_RAMP_MV_PER_MS（0.5V/ms 宏）");
    CHECK(BUCK_SOFT_ILIM_MA == 1000u && r.out.ilim_ma == 1000u,
          "D2: BUCK_SOFT 限流上限 == BUCK_SOFT_ILIM_MA == 1.0A（ECO-017，原 0.8A）");
    CHECK(r.out.buck_en == 1 && r.out.boost_en == 1 && r.out.inv_en == 1 && r.out.moe == 1 && r.out.bypass == 1,
          "BUCK_SOFT: 逆变/Boost/Buck/MOE/PB14 均在位");

    /* Vref 升到 55V 时，限流 = min(Iset, 1A, 14W/55V = 254mA, BUCK_SOFT_ILIM_MA=1000mA) */
    r.in.vset_mv = 55000u;
    rig_steps(&r, 3000);  /* 300ms：Vref 到 55V（0.5V/ms 需 110ms） */
    CHECK(r.out.state == APP_ST_BUCK_SOFT && r.out.vref_mv == 55000u, "D2: BUCK_SOFT 斜坡可达 55V 设定");
    {
        uint32_t exp = (uint32_t)ps_ilimit_ma(55000u, 1000u);
        if (exp > BUCK_SOFT_ILIM_MA) exp = BUCK_SOFT_ILIM_MA;
        CHECK(exp == 254u, "D2 宏检查: 14W/55V=254mA 包络（软启上限 1000mA >=254mA）");
        CHECK(r.out.ilim_ma == exp,
              "D2: Vref=55V 时限流 = min(Iset, 1A, 14W/55V=254mA, BUCK_SOFT_ILIM_MA)");
    }

    /* 低 Iset 时由 Iset 决定 */
    CHECK(rig_to_buck_soft(&r), "Buck 软启用例2: 到达 BUCK_SOFT");
    r.in.iset_ma = 200u;
    rig_step(&r);
    CHECK(r.out.ilim_ma == 200u, "D2: Iset=200mA 时软启限流 = 200mA（min 取到 Iset）");
}

/* 13) D1（E5-29）：Buck 轻载 burst 自适应脉冲/EMA/滞回 ±33mV 与 40/60mA 阈值 */
static void test_buck_burst(void)
{
    rig_t r;
    int i;
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "Buck burst 用例: 到达 RUN");
    r.in.vout_mv = 12000u;
    r.in.iout_ma = 0u;
    rig_step(&r);
    CHECK(r.out.buck_burst == 1 && r.out.buck_suspend == 1 && r.out.buck_duty_q16 == 0,
          "D1: i_load_est≈0 <40mA -> 进入 burst（进入先暂停，与 sim burst_on=False 一致）");

    /* Vout 跌破 Vref-33mV -> 恢复自适应小脉冲，而不是完整 Type III */
    r.in.vout_mv = 11950u;
    rig_step(&r);
    CHECK(r.out.buck_burst == 1 && r.out.buck_suspend == 0 && r.out.buck_duty_q16 > 0,
          "D1: Vout<Vref-33mV -> 恢复 burst 脉冲（duty>0）");
    {
        /* 与 sim_system.py 同公式：kc=(vb-vv)vb·TSW/(2L·vv)，itgt=max(2·i_load_est,5mA) */
        double vv = 12.0, vb = 65.0, L = 2.2e-3, tsw = 20e-6;
        double kc = (vb - vv) * vb * tsw / (2.0 * L * vv);
        double itgt = 5e-3; /* i_load_est≈0 -> IMIN 5mA */
        double dff = 12.0 / 65.0;
        double dp = sqrt(itgt / kc);
        uint32_t exp;
        if (dp > dff) dp = dff;
        exp = (uint32_t)(dp * 65536.0);
        CHECK(abs((int)r.out.buck_duty_q16 - (int)exp) <= 60,
              "D1: 封波后自适应脉冲 dp=min(dff,sqrt(i_tgt/kc))（i_tgt=5mA -> ≈4057 Q16）");
        CHECK(r.out.buck_duty_q16 < 12101u / 2u,
              "D1: 自适应脉冲占空比远小于前馈 dff（不是完整 Type III）");
    }

    /* 滞回：±33mV 边界 */
    r.in.vout_mv = 12032u;
    rig_step(&r);
    CHECK(r.out.buck_suspend == 0 && r.out.buck_duty_q16 > 0,
          "D1: Vout=Vref+32mV 不封波（未到 +33mV 边界）");
    r.in.vout_mv = 12033u;
    rig_step(&r);
    CHECK(r.out.buck_suspend == 1 && r.out.buck_duty_q16 == 0 && g_m_buck.duty == 0,
          "D1: Vout=Vref+33mV -> 暂停 Buck 脉冲（duty=0，回调写 0）");
    r.in.vout_mv = 11968u;
    rig_step(&r);
    CHECK(r.out.buck_suspend == 1 && r.out.buck_duty_q16 == 0,
          "D1: Vout=Vref-32mV 仍在滞回带内，保持封波");
    r.in.vout_mv = 11967u;
    rig_step(&r);
    CHECK(r.out.buck_suspend == 0 && r.out.buck_duty_q16 > 0,
          "D1: Vout=Vref-33mV -> 退出封波，恢复 burst 脉冲（duty>0）");

    /* 电流阈值边界：i_load_est 41mA 不进入；40mA 不进入（严格小于）；39mA 进入 */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "Buck burst 用例2: 到达 RUN");
    r.in.vout_mv = 12000u;
    r.c.buck_i_load_est_q8 = 41 * 256; r.in.iout_ma = 41u;
    rig_step(&r);
    CHECK(r.out.buck_burst == 0, "D1: i_load_est=41mA（>40mA 进入阈值）不进入 burst");
    r.c.buck_i_load_est_q8 = 40 * 256; r.in.iout_ma = 40u;
    rig_step(&r);
    CHECK(r.out.buck_burst == 0, "D1: i_load_est=40mA 不进入（严格小于 40mA）");
    r.c.buck_i_load_est_q8 = 39 * 256; r.in.iout_ma = 39u;
    rig_step(&r);
    CHECK(r.out.buck_burst == 1, "D1: i_load_est=39mA < 40mA -> 进入 burst");
    CHECK(r.out.buck_suspend == 1, "D1: 进入 burst 当拍先暂停（待 Vout 跌破下带）");

    /* 退出阈值：i_load_est>60mA 退出，60mA 保持（回差 20mA） */
    r.c.buck_i_load_est_q8 = 60 * 256; r.in.iout_ma = 60u;
    rig_step(&r);
    CHECK(r.out.buck_burst == 1, "D1: i_load_est=60mA 保持 burst（严格大于 60mA 才退出）");
    r.c.buck_i_load_est_q8 = 61 * 256; r.in.iout_ma = 61u;
    rig_step(&r);
    CHECK(r.out.buck_burst == 0, "D1: i_load_est=61mA > 60mA -> 退出 burst 回 Type III");

    /* EMA 收敛：τ=5ms；iout 0→100mA 阶跃 */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "Buck EMA 用例: 到达 RUN");
    r.in.vout_mv = 12000u;
    r.in.iout_ma = 100u;
    r.c.buck_i_load_est_q8 = 0;
    rig_steps(&r, 25);      /* 2.5ms = 0.5τ */
    CHECK(r.c.buck_i_load_est_q8 > 30 * 256 && r.c.buck_i_load_est_q8 < 50 * 256,
          "D1 EMA: τ=5ms，0.5τ(2.5ms) 后 i_load_est≈39mA（30..50mA）");
    rig_steps(&r, 475);     /* 累计 50ms = 10τ */
    CHECK(r.c.buck_i_load_est_q8 > 95 * 256 && r.c.buck_i_load_est_q8 <= 101 * 256,
          "D1 EMA: 50ms(10τ) 后 i_load_est 收敛到 100mA ±5%");
    (void)i;
}

/* 14) D4（E5-28）：Boost 软启增益参考冻结 65V ×18；RUN 回调度 K_nom */
static void test_boost_soft_gain(void)
{
    rig_t r;
    uint32_t expected;

    CHECK(rig_to_boost_soft(&r), "Boost 软启增益用例: 到达 BOOST_SOFT");
    r.in.vboost_mv = 21000u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_BOOST_SOFT && r.out.boost_en == 1, "BOOST_SOFT: CH4 使能");
    expected = ps_boost_k_q16(r.in.vbus_mv, 65000u) * APP_BOOST_SOFT_K_MULT;
    CHECK(r.out.k_boost_q16 == expected && r.c.k_boost_q16 == expected,
          "D4/E5-28: BOOST_SOFT 有效增益 = ps_boost_k_q16(Vbus, 65V 冻结参考) × APP_BOOST_SOFT_K_MULT(18)");
    CHECK(r.out.k_boost_q16 == expected,
          "D4/E5-28: 软启增益冻结 65V 参考，不是运行中的 Vbref");
    CHECK(r.out.k_boost_q16 !=
              ps_boost_k_q16(r.in.vbus_mv,
                             (r.out.vbref_mv < APP_BOOST_K_SCHED_MIN_MV) ? APP_BOOST_K_SCHED_MIN_MV
                                                                         : r.out.vbref_mv) * APP_BOOST_SOFT_K_MULT,
          "D4/E5-28: 与旧实现(运行 Vbref 调度×18，最高 8.2× 偏差)不同");
    CHECK(r.out.k_boost_q16 > 4u * ps_boost_k_q16(r.in.vbus_mv, 65000u),
          "D4/E5-28: 软启超调 K×18 明显高于 65V 稳态调度增益");

    /* 参考斜坡 0.4V/ms（与增益冻结独立） */
    {
        uint32_t v0 = r.out.vbref_mv;
        rig_steps(&r, 10);
        CHECK(r.out.vbref_mv >= v0 + BOOST_SOFT_RAMP_MV_PER_MS - 1u &&
              r.out.vbref_mv <= v0 + BOOST_SOFT_RAMP_MV_PER_MS + 1u,
              "Boost 软启: Vbref 斜坡 ≈ 0.4V/ms（1ms 推进 BOOST_SOFT_RAMP_MV_PER_MS）");
        CHECK(r.out.k_boost_q16 == expected,
              "D4/E5-28: Vbref 上升过程中软启增益仍为冻结 65V ×18");
    }

    /* RUN 中恢复调度 K（不含 ×18） */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "Boost 增益用例: 到达 RUN");
    rig_step(&r);
    CHECK(r.out.vbref_mv == 65000u && r.out.k_boost_q16 == ps_boost_k_q16(21000u, 65000u),
          "D4: RUN 中 Boost 增益 = 调度 K_nom（Vbus=21V, Vbref=65V），不再乘 18");
}

/* 14b) D4（E5-30）：Boost 软启交接判据 |Vboost−Vset|<300mV×10ms -> K_nom（仍 BOOST_SOFT） */
static void test_boost_handoff(void)
{
    rig_t r;
    uint32_t k_soft = ps_boost_k_q16(21000u, 65000u) * APP_BOOST_SOFT_K_MULT;
    uint32_t k_nom = ps_boost_k_q16(21000u, 65000u);
    uint32_t i, t_handoff = 0, t_buck = 0;

    CHECK(rig_to_boost_soft(&r), "Boost 交接用例: 到达 BOOST_SOFT");
    /* Vboost = Vset − 1.6V：既不在 ±300mV 交接带内，也不满足 Vset−1.5V 就绪 */
    r.in.vboost_mv = 65000u - 1600u;
    rig_steps(&r, 2500);   /* 250ms：Vbref 已到 65000，仍远未交接 */
    CHECK(r.out.state == APP_ST_BOOST_SOFT && r.c.boost_handoff_done == 0u,
          "E5-30: Vboost=Vset-1.6V 持续 250ms 不切 K_nom、不切 BUCK_SOFT（仍 BOOST_SOFT）");
    CHECK(r.out.k_boost_q16 == k_soft,
          "E5-30: Vboost=Vset-1.6V 时软启增益仍为冻结65V×18");

    /* Vboost = Vset − 290mV：进入 ±300mV 带，连续 10ms 后 soft_gain_off */
    r.in.vboost_mv = 65000u - 290u;
    for (i = 0; i < 500u; i++) {
        rig_step(&r);
        if (r.c.boost_handoff_done != 0u && r.out.k_boost_q16 == k_nom) {
            t_handoff = i + 1u;
            break;
        }
    }
    CHECK(r.c.boost_handoff_done == 1u && t_handoff >= 95u && t_handoff <= 112u,
          "E5-30: |Vboost−Vset|=290mV 连续 10ms(≈100 tick) -> soft_gain_off=1");
    CHECK(r.out.state == APP_ST_BOOST_SOFT && r.out.k_boost_q16 == k_nom,
          "E5-30: 交接后 k_eff 回调度 K_nom（Vbref=65V），状态仍 BOOST_SOFT");

    /* 随后 Vboost≥Vset−1.5V 稳定 10ms -> BUCK_SOFT */
    for (i = 0; i < 500u; i++) {
        rig_step(&r);
        if (r.out.state == APP_ST_BUCK_SOFT) { t_buck = i + 1u; break; }
    }
    CHECK(r.out.state == APP_ST_BUCK_SOFT && t_buck >= 90u && t_buck <= 112u,
          "E5-30: 交接后 Vboost≥Vset−1.5V 稳定 10ms -> BUCK_SOFT（K_nom 段约 10ms）");
}

/* 15) D4：Boost OVP 守卫（>Vset+1.5V 立即封脉冲；回差 0.2V 解除） */
static void test_boost_ovp_guard(void)
{
    rig_t r;
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "Boost 守卫用例: 到达 RUN");
    r.in.vout_mv = 12000u;
    r.in.iout_ma = 200u;          /* p_inst=192mW+2400mW=2.57W > 1.5W：退出轻载 burst */
    rig_steps(&r, 60);            /* 6ms：p_est EMA τ=2ms 收敛 >1.5W */
    CHECK(r.out.boost_burst == 0, "Boost 守卫用例: 2.4W 负载已退出轻载 burst");

    r.in.vboost_mv = 66500u;      /* 恰好 Vset+1.5V：不触发 */
    rig_step(&r);
    CHECK(r.out.boost_guard == 0, "D4 边界: Vboost==Vset+1.5V 不触发守卫");

    r.in.vboost_mv = 66501u;      /* > Vset+1.5V：触发 */
    rig_step(&r);
    CHECK(r.out.boost_guard == 1 && r.out.boost_duty_q16 == 0 && g_m_boost.duty == 0,
          "D4: Vboost=Vset+1.5V+1mV -> 守卫置位，Boost 脉冲立即封 0");
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE,
          "D4: 守卫封波不触发 FAULT（未到 Vboost OVP 连续 3 次阈值）");

    r.in.vboost_mv = 66300u;      /* = Vset+1.3V：仍在守卫（回差带内） */
    rig_step(&r);
    CHECK(r.out.boost_guard == 1 && r.out.boost_duty_q16 == 0,
          "D4: Vboost 回落到 Vset+1.3V 仍保持守卫（回差 0.2V）");

    r.in.vboost_mv = 66299u;      /* < Vset+1.3V：解除守卫 */
    rig_step(&r);
    CHECK(r.out.boost_guard == 0, "D4: Vboost 跌破 Vset+1.3V -> 守卫解除");

    r.in.vboost_mv = 64500u;      /* 低于目标 0.5V，环路应重新发脉冲 */
    rig_step(&r);
    CHECK(r.out.boost_guard == 0 && r.out.boost_suspend == 0 && r.out.boost_duty_q16 > 0,
          "D4: 守卫解除后 Vboost 偏低 -> 恢复 Boost 脉冲（duty>0）");

    /* 软启阶段守卫同样生效 */
    CHECK(rig_to_boost_soft(&r), "Boost 守卫用例2: 到达 BOOST_SOFT");
    r.in.vboost_mv = 66501u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_BOOST_SOFT && r.out.boost_guard == 1 && r.out.boost_duty_q16 == 0,
          "D4: BOOST_SOFT 期间 Vboost>Vset+1.5V 同样立即封脉冲");
}

/* 自适应 burst 脉冲参考值（与 firmware/app_logic.c 的 boost_burst_dp_q16 同公式，sim 口径） */
static double boost_dp_ref_q16(uint32_t vbref_mv, uint32_t vbus_mv, uint32_t p_est_mw)
{
    double vv = (vbref_mv < 30000u) ? 30.0 : (double)vbref_mv / 1000.0;
    double vb = (double)vbus_mv / 1000.0;
    double kp, p_tgt, dp, dff;

    if (vb < 1.0) vb = 1.0;
    kp = 0.5 * vv / (vv - vb) * vb * vb * 20e-6 / 1e-3;
    p_tgt = 2.0 * ((double)p_est_mw / 1000.0);
    if (p_tgt < 0.35) p_tgt = 0.35;
    if (p_tgt > 2.0) p_tgt = 2.0;
    dp = sqrt(p_tgt / kp);
    dff = (vv > vb) ? (1.0 - vb / vv) : 0.0;
    if (dp > dff) dp = dff;
    return dp * 65536.0;
}

static uint32_t boost_pinst_mw(const rig_t *r)
{
    uint64_t vb = r->in.vboost_mv;
    uint64_t io = r->in.iout_ma;
    return (uint32_t)((vb * vb) / 22000000ULL +
                      ((uint64_t)r->in.vout_mv * io) / 1000ULL +
                      (io * 500ULL) / 1000ULL + (io * io * 550ULL) / 1000000ULL);  /* ECO-020 Buck loss */
}

/* 16) D4（E5-29）：Boost 轻载 DCM burst EMA/自适应脉冲/±300mV/1.0W-1.5W */
static void test_boost_burst(void)
{
    rig_t r;
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "Boost burst 用例: 到达 RUN");
    r.in.vout_mv = 12000u;
    r.in.iout_ma = 0u;
    rig_steps(&r, 150);   /* 15ms：等 p_est EMA 退出 BUCK_SOFT 电容充电功率后收敛到 0.19W */
    rig_step(&r);
    CHECK(r.out.boost_burst == 1 && r.out.boost_suspend == 1,
          "D4: p_est≈0.19W（Vboost²/22k）<1.0W -> 进入 Boost 轻载 DCM burst（先暂停）");

    /* 跌到下带 -300mV：恢复自适应脉冲（不是完整 Type III）；与 sim 公式一致 */
    r.in.vboost_mv = 64700u;
    rig_step(&r);
    CHECK(r.out.boost_suspend == 0 && r.out.boost_duty_q16 > 0,
          "D4: Vboost=Vset-300mV -> 恢复 burst 自适应脉冲（duty>0）");
    {
        uint32_t p_est_mw = (uint32_t)(r.c.boost_p_est_q8 >> 8);
        double exp = boost_dp_ref_q16(65000u, 21000u, p_est_mw);
        CHECK(fabs((double)r.out.boost_duty_q16 - exp) <= 120.0,
              "D4: burst 脉冲 dp=min(dff,sqrt(p_tgt/kp))（p_tgt=clamp(2·p_est,0.35,2.0)W，与 sim 一致）");
    }

    /* 滞回边界：+299/300mV、-299/-300mV */
    r.in.vboost_mv = 65299u;
    rig_step(&r);
    CHECK(r.out.boost_suspend == 0, "D4 边界: Vboost=Vset+299mV 不封波");
    CHECK(r.out.boost_guard == 0, "D4: Vset+299mV 不触发 OVP 守卫");
    r.in.vboost_mv = 65300u;
    rig_step(&r);
    CHECK(r.out.boost_suspend == 1 && r.out.boost_duty_q16 == 0 && g_m_boost.duty == 0,
          "D4: Vboost=Vset+300mV -> 暂停 Boost 脉冲（duty=0，回调写0）");
    r.in.vboost_mv = 64701u;
    rig_step(&r);
    CHECK(r.out.boost_suspend == 1 && r.out.boost_duty_q16 == 0,
          "D4: Vboost=Vset-299mV 仍在滞回带内，保持封波");
    r.in.vboost_mv = 64700u;
    rig_step(&r);
    CHECK(r.out.boost_suspend == 0 && r.out.boost_duty_q16 > 0,
          "D4: Vboost=Vset-300mV -> 恢复 burst 脉冲（duty>0）");

    /* 退出阈值（ECO-020 含 Buck 损耗）：p_inst=0.192+12V×105mA+105×(0.5+0.55×0.105)=1.511W >1.5W -> 退出回 Type III */
    r.in.vboost_mv = 65000u; r.in.vout_mv = 12000u; r.in.iout_ma = 105u;
    r.c.boost_burst = 1; r.c.boost_suspend = 0;
    r.c.boost_p_est_q8 = (int32_t)(boost_pinst_mw(&r) << 8);
    rig_step(&r);
    CHECK(r.out.boost_burst == 0 && r.out.boost_suspend == 0,
          "D4: p_est=1.511W（含 22k 泄放+Buck 损耗）> 1.5W -> 退出 Boost burst 回 Type III");

    /* 边界：p_est≈1.498W 保持（严格大于 1.5W 才退出） */
    r.in.iout_ma = 104u;
    r.c.boost_burst = 1; r.c.boost_suspend = 0;
    r.c.boost_p_est_q8 = (int32_t)(boost_pinst_mw(&r) << 8);
    rig_step(&r);
    CHECK(r.out.boost_burst == 1, "D4 边界: p_est≈1.498W 保持 burst（严格大于 1.5W 才退出）");

    /* 进入边界：p_est≈1.007W 不进入；0.994W 进入 */
    r.in.iout_ma = 65u;   /* 0.192+0.780+0.035=1.007W */
    r.c.boost_burst = 0; r.c.boost_suspend = 0;
    r.c.boost_p_est_q8 = (int32_t)(boost_pinst_mw(&r) << 8);
    rig_step(&r);
    CHECK(r.out.boost_burst == 0, "D4 边界: p_est≈1.007W 不进入 burst（严格小于 1.0W）");
    r.in.iout_ma = 64u;   /* 0.192+0.768+0.034=0.994W */
    r.c.boost_burst = 0; r.c.boost_suspend = 0;
    r.c.boost_p_est_q8 = (int32_t)(boost_pinst_mw(&r) << 8);
    rig_step(&r);
    CHECK(r.out.boost_burst == 1, "D4: p_est≈0.994W < 1.0W -> 进入 Boost burst");
}

/* 16b) D4（E5-29）：Boost p_est EMA τ=2ms 收敛与 p_tgt clamp(0.35,2.0W) 自适应脉冲 */
static void test_boost_burst_ema_and_target(void)
{
    rig_t r;
    int32_t mid, fin;
    double exp;

    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "Boost EMA 用例: 到达 RUN");
    r.in.vout_mv = 12000u;
    r.in.iout_ma = 100u;    /* p_inst = 0.192 + 1.200 + 0.056 = 1.448W（ECO-020 含 Buck 损耗） */
    r.in.vboost_mv = 65000u;
    r.c.boost_p_est_q8 = 0;
    rig_steps(&r, 10);      /* 1ms = 0.5τ */
    mid = r.c.boost_p_est_q8 >> 8;
    CHECK(mid > 450 && mid < 650,
          "D4 EMA: τ=2ms，1ms(0.5τ) 后 p_est≈549mW（450..650mW）");
    rig_steps(&r, 190);     /* 累计 20ms = 10τ */
    fin = r.c.boost_p_est_q8 >> 8;
    CHECK(fin >= 1433 && fin <= 1463,
          "D4 EMA: 20ms(10τ) 后 p_est 收敛到 1.448W ±1%");

    /* p_tgt 下限 clamp 0.35W：p_est≈0（一 tick 后≈9.6mW） */
    r.in.vout_mv = 12000u; r.in.iout_ma = 0u; r.in.vboost_mv = 65000u;
    r.c.boost_burst = 1; r.c.boost_suspend = 0; r.c.boost_p_est_q8 = 0;
    rig_step(&r);
    exp = boost_dp_ref_q16(65000u, 21000u, 0u);
    CHECK(r.out.boost_burst == 1 && fabs((double)r.out.boost_duty_q16 - exp) <= 120.0,
          "D4 脉冲: p_est≈0 -> p_tgt clamp 下限 0.35W，dp=sqrt(0.35/kp)");

    /* p_tgt 上限 clamp 2.0W：p_est=1.2W（2×=2.4W -> clamp 2.0W），仍在 burst（<1.5W） */
    r.in.vout_mv = 12000u; r.in.iout_ma = 84u; r.in.vboost_mv = 65000u; /* 0.192+1.008+0.046=1.246W */
    r.c.boost_burst = 1; r.c.boost_suspend = 0;
    r.c.boost_p_est_q8 = (int32_t)(boost_pinst_mw(&r) << 8);
    rig_step(&r);
    exp = boost_dp_ref_q16(65000u, 21000u, boost_pinst_mw(&r));
    CHECK(r.out.boost_burst == 1 && r.out.boost_suspend == 0 &&
          fabs((double)r.out.boost_duty_q16 - exp) <= 150.0,
          "D4 脉冲: p_est=1.2W -> p_tgt clamp 上限 2.0W，dp=sqrt(2.0/kp)");
}

/* 17) CC 电流环：接管、冻结电压环、抗饱和、无扰回 CV；功率包络 */
static void test_cc_and_envelope(void)
{
    rig_t r;
    uint32_t duty_at_entry;
    uint32_t duty_before;
    ps_biquad_t sv;
    int i;

    /* --- 功率包络：RUN 中 Ilim = min(Iset, 1A, 14W/Vref)（ECO-017） --- */
    CHECK(rig_to_run(&r, 30000u, 65000u, 1000u), "包络用例: 30V 到达 RUN");
    rig_step(&r);
    CHECK(r.out.ilim_ma == 466u && r.out.ilim_ma == ps_ilimit_ma(30000u, 1000u),
          "包络: Vref=30V, Iset=1A -> Ilim=466mA（14W/30V）");

    /* --- CC 接管 --- */
    CHECK(rig_to_run(&r, 12000u, 65000u, 300u), "CC 用例: 12V/0.3A 到达 RUN");
    r.in.vout_mv = 12000u;
    r.c.buck_i_load_est_q8 = 600 * 256;   /* 先置负载估计 >60mA，避免进入轻载 burst */
    r.in.iout_ma = 600u;                  /* 实测 0.6A > 限流 0.3A */
    rig_step(&r);
    CHECK(r.out.buck_burst == 0, "CC 用例: i_load_est=600mA 不进入 burst");
    CHECK(r.out.mode_cv == 0 && r.c.buck_in_cc == 1, "CC: Iout>Ilim -> 电流环接管（mode_cv=0）");
    duty_at_entry = r.out.buck_duty_q16;
    sv = r.c.buck_v;       /* CC 期间电压环应冻结 */

    /* ECO-021: CC 增益降为 Kp=0.03 / Ki=25/s（原 0.15/300/s 在整机 6–32Ω 负载下相位裕度为负），
     * 需 ~25ms 把占空比从 d_v≈0.185 调到 0；等待 45ms（450 tick）再判下限钳位 */
    for (i = 0; i < 450; i++) rig_step(&r);
    CHECK(memcmp(&sv, &r.c.buck_v, sizeof(sv)) == 0,
          "CC: 期间电压环 biquad 状态完全冻结（防积分饱和）");
    CHECK(r.out.buck_duty_q16 < duty_at_entry,
          "CC: 持续过流时 CC PI 下调占空比");
    CHECK(r.out.mode_cv == 0 && r.c.cc_duty_q16 == 0 && r.out.buck_duty_q16 == 0,
          "CC: 持续过流最终占空比下限钳位 0（无下溢回绕）");

    /* 恢复：电流回落到限流以下，CC 积分回升 -> 无扰回 CV */
    r.in.iout_ma = 100u;
    {
        int guard = 1500;   /* ECO-021: 低增益下 0.1A 误差需 ~370 tick 回到 d_v，留裕量 */
        int switched = 0;
        duty_before = r.out.buck_duty_q16;
        while (guard-- > 0) {
            duty_before = r.out.buck_duty_q16;
            rig_step(&r);
            if (r.out.mode_cv == 1) { switched = 1; break; }
        }
        CHECK(switched == 1, "CC: Iout<Ilim 后 CC 环回升并退出 CC");
        CHECK(r.out.buck_duty_q16 > 0 && r.out.buck_duty_q16 >= duty_before,
              "CC->CV: 无扰切换（占空比连续不下降；RUN 态不限制 slew，E6-03）");
        CHECK(r.c.buck_in_cc == 0 && r.out.mode_cv == 1, "CC->CV: 回到 CV 模式");
    }

    /* --- 电压环抗饱和：大误差持续，占空比饱和在上限且 biquad 冻结 --- */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "抗饱和用例: 到达 RUN");
    r.in.vout_mv = 6500u;                 /* >0.5×Vref(6V)，不触发 LOFC；误差仍足够使环饱和 */
    r.in.iout_ma = 200u;                  /* 200mA < Ilim=1A：不进 CC；同时保持 >60mA 禁 burst */
    r.c.buck_i_load_est_q8 = 200 * 256;
    rig_step(&r);
    CHECK(r.out.buck_burst == 0, "抗饱和用例: 未进入 burst（i_load_est 高）");
    r.in.vout_mv = 6500u;
    rig_step(&r);
    sv = r.c.buck_v;
    rig_steps(&r, 80);
    CHECK(memcmp(&sv, &r.c.buck_v, sizeof(sv)) == 0,
          "电压环抗饱和: 输出饱和（Vout=6.5V 大误差）时条件冻结 biquad 状态");
    CHECK(r.out.buck_duty_q16 == BUCK_DUTY_MAX_Q16,
          "电压环抗饱和: 占空比饱和在上限 BUCK_DUTY_MAX_Q16 且不越界");
    CHECK(r.out.mode_cv == 1, "抗饱和用例: 未误入 CC 模式");
}

/* 18) RUN 设定斜坡（Vset 0.5V/ms、VBset 0.1V/ms）与 Vboost 余量联锁 */
static void test_run_ramps_interlock(void)
{
    rig_t r;
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "RUN 斜坡用例: 到达 RUN");
    rig_step(&r);
    CHECK(r.out.vref_mv == 12000u && r.out.vbref_mv == 65000u, "RUN: 初始 Vref=12V、Vbref=65V");

    /* Vset 12V -> 14V：0.5V/ms -> 1ms 走 BUCK_SET_RAMP 电压 */
    r.in.vset_mv = 14000u;
    rig_steps(&r, 10);
    CHECK(r.out.vref_mv == 12000u + BUCK_SET_RAMP_MV_PER_MS,
          "RUN: Vset 提高后 Vref 按 BUCK_SET_RAMP_MV_PER_MS（0.5V/ms）斜坡");
    rig_steps(&r, 30);
    CHECK(r.out.vref_mv == 14000u, "RUN: Vref 4ms 后到达 14V 设定");

    /* VBset 65V -> 60V：0.1V/ms 向下斜坡（硬件上 Vboost 随泄放/环路很快跟随，
     * 测试台同步把测量值设为 60V，避免 65V 相对 60V 设定误触 Vboost OVP） */
    r.in.vbset_mv = 60000u;
    r.in.vboost_mv = 60000u;
    rig_steps(&r, 10);
    CHECK(r.out.state == APP_ST_RUN &&
          r.out.vbref_mv == 65000u - VBOOST_SET_RAMP_MV_PER_MS,
          "RUN: VBset 降低后 Vbref 按 VBOOST_SET_RAMP_MV_PER_MS（0.1V/ms）斜坡");
    rig_steps(&r, 490);   /* 再 49ms 后 Vbref 降到 60V（共 50ms） */
    CHECK(r.out.state == APP_ST_RUN && r.out.vbref_mv == 60000u,
          "RUN: VBset 降到 60V 时 Vbref 按 0.1V/ms 经 50ms 到 60V");
    r.in.vbset_mv = 65000u;   /* 恢复并等 Vbref 回到 65V（0.1V/ms 需 50ms） */
    r.in.vboost_mv = 65000u;
    rig_steps(&r, 520);
    CHECK(r.out.state == APP_ST_RUN && r.out.vbref_mv == 65000u && r.out.vref_mv == 14000u,
          "RUN: VBset 恢复 65V 并完成斜坡（Vref 保持 14V）");

    /* 余量联锁：Vboost_meas=13V 时 allow=12V < 当前 Vref=14V -> 禁止继续提高 Vref */
    r.in.vboost_mv = 13000u;
    r.in.vset_mv = 16000u;
    rig_steps(&r, 50);
    CHECK(r.out.vref_mv == 14000u, "RUN 联锁: Vboost_meas < Vref+1V 时禁止提高 Vref（保持 14V）");

    /* Vboost 恢复正常后继续斜坡 */
    r.in.vboost_mv = 65000u;
    rig_steps(&r, 10);
    CHECK(r.out.vref_mv == 14000u + BUCK_SET_RAMP_MV_PER_MS,
          "RUN 联锁: Vboost 恢复余量后 Vref 继续按斜坡上升");
}

/* 18b) RUN 中下调设定：输出电容缓慢泄放不误触相对 OVP；卡高后由衰减包络兜底 */
static void test_downward_setpoint_ovp(void)
{
    rig_t r;
    int i;

    CHECK(rig_to_run(&r, 24000u, 65000u, 1000u), "下调设定用例: 24V 到达 RUN");
    rig_step(&r);
    /* 下调 Vset 24V -> 12V；空载（10k 预负载 τ≈2.4s）输出仍 ≈24V */
    r.in.vset_mv = 12000u;
    rig_steps(&r, 500);   /* 50ms：Vref 0.5V/ms 用 24ms 到 12V，输出仅经 10k 泄放 */
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE &&
          r.in.vout_mv == 24000u,
          "下调 Vset 24V->12V（空载输出仍 24V）50ms 不误触 Vout OVP（衰减包络）");
    CHECK(r.out.vref_mv == 12000u, "下调设定: Vref 按 0.5V/ms 斜坡到 12V");

    /* 输出真的卡在 24V（异常不泄放）：包络 τ≈3.2s 衰减，约 0.3s 后超 (env+2V) -> VOUT_OVP */
    rig_steps(&r, 5500);  /* 再 0.55s，累计 0.6s */
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_VOUT_OVP,
          "下调后输出卡在 24V 不泄放: 包络衰减约 0.3s 后超限 -> FAULT(VOUT_OVP)");

    /* RUN 中下调 VBset 65V -> 60V：Vboost 实测跟随 Vbref（0.1V/ms 斜坡），不按新 VBset+3V 误触 */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "下调 VBset 用例: 到达 RUN");
    rig_step(&r);
    r.in.vbset_mv = 60000u;
    for (i = 0; i < 100; i++) {
        r.in.vboost_mv = r.out.vbref_mv - 100u;   /* 环路跟随：Vboost 略低于 Vbref */
        rig_step(&r);
    }
    CHECK(r.out.state == APP_ST_RUN && r.out.vbref_mv < 65000u,
          "下调 VBset 65V->60V（Vboost 跟随 Vbref 斜坡）: 不误触 Vboost OVP");
    for (i = 0; i < 450; i++) {
        r.in.vboost_mv = r.out.vbref_mv - 100u;
        rig_step(&r);
    }
    CHECK(r.out.state == APP_ST_RUN && r.out.vbref_mv == 60000u && r.in.vboost_mv == 59900u,
          "下调 VBset: 50ms 后 Vbref=60V，Vboost 跟随，全程无 Vboost OVP");
}

/* 18c) E5-31：guard/burst 基准统一 max(vbref,vbset)；下调 VBset 后 Vboost 物理泄放（不跟随） */
static void test_downward_vbset_physical_bleed(void)
{
    rig_t r;
    int i;

    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "下调VBset物理泄放用例: 到达 RUN");
    r.in.vout_mv = 12000u;
    r.in.iout_ma = 0u;
    r.in.vboost_mv = 65000u;
    rig_steps(&r, 40);    /* 4ms：等 p_est 退出 BUCK_SOFT 电容充电功率后 <1.0W */
    CHECK(r.out.boost_burst == 1, "下调VBset物理泄放用例: 空载已进入 Boost burst");

    /* 下调 VBset 65→60V；Vboost 仅按 22k×230µF（τ≈5s）物理泄放，不跟随 0.1V/ms 斜坡 */
    r.in.vbset_mv = 60000u;
    for (i = 0; i < 100; i++) {   /* 10ms：Vbref≈64V > Vbset=60V，基准 max(vbref,vbset)=64V */
        r.in.vboost_mv -= r.in.vboost_mv / 50000u;
        rig_step(&r);
    }
    CHECK(r.out.vbref_mv > 63000u && r.out.boost_guard == 0,
          "E5-31: 下调初期基准=max(vbref,vbset)（仍≈64V），守卫不按新 VBset=60V 提前触发");
    for (i = 0; i < 400; i++) {   /* 累计 50ms：Vbref 已到 60V，Vboost 仍 ≈64.5V */
        r.in.vboost_mv -= r.in.vboost_mv / 50000u;
        rig_step(&r);
    }
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE && r.out.vbref_mv == 60000u,
          "E5-31: 下调 VBset 50ms 后 Vbref=60V，状态仍 RUN、无故障（基准 max(vbref,vbset)）");
    CHECK(r.out.boost_guard == 1 && r.out.boost_duty_q16 == 0,
          "E5-31: Vboost 仍 ≈64.5V > 60V+1.5V -> OVP 守卫封波（duty=0）");
    CHECK(r.out.boost_burst == 1 && r.out.boost_suspend == 1,
          "E5-31: burst 基准 max(vbref,vbset)=60V，Vboost 超上带 300mV -> burst 暂停");
    CHECK(r.in.vboost_mv > 63000u,
          "E5-31: Vboost 按物理泄放仍 > 新 VBset+3V（不跟随斜坡）");

    /* 继续物理泄放至 0.6s：守卫解除、burst 恢复小脉冲，全程无 OVP 误锁存 */
    for (i = 0; i < 5500; i++) {
        r.in.vboost_mv -= r.in.vboost_mv / 50000u;
        rig_step(&r);
    }
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE,
          "E5-31: Vboost 物理泄放全程状态保持 RUN、无 VOUT_OVP/VBOOST_OVP（衰减包络）");
    CHECK(r.out.boost_guard == 0 && r.out.boost_suspend == 0 && r.out.boost_duty_q16 > 0,
          "E5-31: Vboost 泄放到 <Vbset+1.3V 后守卫解除、burst 恢复自适应小脉冲");
    CHECK(r.in.vboost_mv < 60000u,
          "E5-31: 期望行为：Vboost 已物理泄放到新 VBset 以下（界面短时高于设定/不跟随斜坡）");
}

/* 18d) E6-02/E7-04 LOFC：占空比饱和≥0.90（或 burst）且 Vout<0.25×Vref 连续 2 tick（0.2ms）-> 0x0C
 * 语义：Rsh/反馈分压开路（Vout≈0）后备；F2 已回退至电压反馈点之后，脱扣不断反馈环、不触发 LOFC。 */
static void test_lofc_run_12v_1a(void)
{
    rig_t r;
    char lines[4][24];

    CHECK(rig_enter_run_loaded(&r, 12000u, 65000u, 1000u, 1000u),
          "E7-04 LOFC 12V/1A: 到达 RUN 带载 1A");
    r.in.vout_mv = 12000u; r.in.iout_ma = 1000u;
    rig_steps(&r, 20);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE && r.c.cnt_loop_open == 0,
          "E7-04: 12V/1A 稳态无 LOFC（Vout=12V ≥0.25×Vref）");

    /* 模拟 Rsh/反馈开路：Vout=0、Iout=0；RUN 占空比直接饱和到 0.95；第 1 tick 仅计数 */
    r.in.vout_mv = 0u; r.in.iout_ma = 0u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE && r.c.cnt_loop_open == 1 &&
          r.out.buck_duty_q16 == BUCK_DUTY_MAX_Q16,
          "E7-04: Vout=0 且 duty 饱和 -> 第 1 tick（0.1ms）仅计数，不触发");

    /* 条件解除：计数清零 */
    r.in.vout_mv = 12000u; r.in.iout_ma = 1000u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE && r.c.cnt_loop_open == 0,
          "E7-04: 中途条件解除 -> cnt_loop_open 清零");

    /* 0.25×Vref 边界：vout=3000mV(=0.25×12V) 不触发（严格小于） */
    r.in.vout_mv = 3000u; r.in.iout_ma = 1000u;
    rig_steps(&r, 5);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE &&
          r.c.cnt_loop_open == 0 && r.out.buck_duty_q16 == BUCK_DUTY_MAX_Q16,
          "E7-04 边界: Vout=0.25×Vref(=3000mV) 且 duty 饱和连续 5 tick 不触发 LOFC");

    /* vout=2999mV（<0.25×Vref）：第 1 tick 不触发，第 2 tick 触发 */
    r.in.vout_mv = 2999u; r.in.iout_ma = 0u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE && r.c.cnt_loop_open == 1,
          "E7-04: Vout=2999mV(<0.25×Vref) 第 1 tick（0.1ms）仅计数，不触发");
    rig_step(&r);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_LOOP_OPEN &&
          r.c.cnt_loop_open == 0,
          "E7-04: 第 2 tick（0.2ms）-> FAULT(0x0C LOOP_OPEN) 锁存");
    CHECK(r.out.buck_en == 0 && r.out.boost_en == 0 && r.out.inv_en == 0 &&
          r.out.moe == 0 && r.out.bypass == 0 && r.out.buck_duty_q16 == 0 &&
          r.out.boost_duty_q16 == 0,
          "LOOP_OPEN: 全关 Buck/Boost/逆变/PB14/MOE、占空比 0（输出端口）");
    CHECK(g_m_buck.en == 0 && g_m_buck.duty == 0 && g_m_boost.en == 0 && g_m_boost.duty == 0 &&
          g_m_inv == 0 && g_m_bypass == 0 && g_m_moe == 0 && g_m_fault_calls == 1 &&
          g_m_fault_code == APP_FLT_LOOP_OPEN,
          "LOOP_OPEN: 回调全关（含 PB14=0）且 on_fault 0x0C 一次");

    /* 故障字符串 / OLED 行宽 */
    CHECK(strcmp(app_logic_fault_str(APP_FLT_LOOP_OPEN), "LOOP_OPEN") == 0,
          "故障字符串 APP_FLT_LOOP_OPEN -> LOOP_OPEN");
    app_logic_format_oled(&r.c, &r.in, lines);
    CHECK(strcmp(lines[3], "FAULT 0C LOOP_OPEN") == 0,
          "OLED 故障行 'FAULT 0C LOOP_OPEN'");
    CHECK(strlen(lines[0]) <= 21 && strlen(lines[1]) <= 21 &&
          strlen(lines[2]) <= 21 && strlen(lines[3]) <= 21,
          "OLED 4 行均 ≤21 字符（含 LOOP_OPEN 故障行）");

    /* 锁存保持 */
    rig_steps(&r, 200);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_LOOP_OPEN &&
          g_m_fault_calls == 1,
          "FAULT(0x0C) 锁存保持（无输入 200 tick 不重复 on_fault）");

    /* RESET：未放电拒绝；放电后回 INIT */
    r.in.reset_req = 1u; r.in.vbus_mv = 21000u; r.in.vout_mv = 0u;
    rig_step(&r);
    r.in.reset_req = 0u;
    CHECK(r.out.state == APP_ST_FAULT && r.out.reset_blocked == 1,
          "RESET 但 Vbus=21V 未放电 -> 拒绝（reset_blocked=1）");
    r.in.vbus_mv = 1000u; r.in.vout_mv = 100u; r.in.reset_req = 1u;
    rig_step(&r);
    r.in.reset_req = 0u;
    CHECK(r.out.state == APP_ST_INIT && r.out.fault == APP_FLT_NONE,
          "RESET 且已放电 -> INIT，0x0C 故障清除");
    rig_steps(&r, 500);
    CHECK(r.out.state == APP_ST_INV_START, "RESET 后 50ms 自检 -> 重走 INV_START");
}

static void test_lofc_other_cases(void)
{
    rig_t r;

    /* ② 55V/0.25A 稳态后 Rsh/反馈开路（Vout=0）-> 2 tick LOOP_OPEN
       注：ECO-017 14W 包络下 55V 上限 254mA；55V/0.25A（13.75W）为 CV 稳态用例
       （原 55V/0.29A=15.95W 超 14W 包络、55V/0.45A=24.75W 更早进入 CC，均不再构成 CV 稳态用例） */
    CHECK(rig_enter_run_loaded(&r, 55000u, 65000u, 250u, 250u),
          "E7-04 LOFC 55V/0.25A: 到达 RUN");
    r.in.vout_mv = 55000u; r.in.iout_ma = 250u;
    rig_steps(&r, 10);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE && r.out.mode_cv == 1,
          "E7-04: 55V/0.25A 稳态正常（CV，无 LOFC/OVP）");
    r.in.vout_mv = 0u; r.in.iout_ma = 0u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE,
          "E7-04: 55V/0.25A 反馈开路 Vout=0 第 1 tick 不触发");
    rig_step(&r);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_LOOP_OPEN &&
          r.out.bypass == 0 && r.out.moe == 0,
          "E7-04: 55V/0.25A 反馈开路 Vout=0 第 2 tick -> FAULT(LOOP_OPEN)");

    /* ③ BUCK_SOFT 末段 Vout=0 -> LOOP_OPEN（优先于 500ms BUCK_FAIL） */
    {
        uint32_t ticks = 0;
        CHECK(rig_to_buck_soft(&r), "E7-04 LOFC BUCK_SOFT: 到达 BUCK_SOFT");
        r.in.vout_mv = 0u; r.in.iout_ma = 0u;
        while (r.out.state == APP_ST_BUCK_SOFT && ticks < 1000u) {
            rig_step(&r);
            ticks++;
        }
        CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_LOOP_OPEN &&
              ticks < 1000u && ticks > 50u,
              "E7-04: BUCK_SOFT 末段（Vref≥90%×Vset）Vout=0 -> LOOP_OPEN（0.2ms 确认），早于 500ms BUCK_FAIL");
        CHECK(r.out.buck_en == 0 && r.out.boost_en == 0 && r.out.inv_en == 0 &&
              r.out.moe == 0 && r.out.bypass == 0,
              "BUCK_SOFT 触发 LOOP_OPEN 后全关/旁路断开");
    }

    /* ④-a 12V 设定、重载 CC 平台 9.58V（1.0A×9.58Ω，>0.25×12V=3V）不误触发，走 500ms BUCK_FAIL
       注：ECO-017 起 BUCK_SOFT_ILIM_MA=1.0A，12V/1A 冷启可达设定（R-03 关闭，见 ④-b）；
       本用例保留“软启卡在高于 0.25×Vref 但低于 Vset”路径的 LOFC 不误报 / BUCK_FAIL 超时覆盖 */
    CHECK(rig_to_buck_soft(&r), "E7-04 软启卡死用例: 到达 BUCK_SOFT");
    r.in.vout_mv = 9580u; r.in.iout_ma = 1000u;   /* 1.0A 限流带 9.58Ω 重载：CC 平台 9.58V */
    rig_steps(&r, 3000);   /* 300ms */
    CHECK(r.out.state == APP_ST_BUCK_SOFT && r.out.fault == APP_FLT_NONE &&
          r.c.cnt_loop_open == 0,
          "E7-04: BUCK_SOFT 重载 CC 平台 Vout=9.58V（>3V）300ms 不误触发 LOOP_OPEN");
    rig_steps(&r, 2100);   /* 累计 510ms */
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_BUCK_FAIL,
          "E7-04: 软启卡死最终走 500ms 超时 FAULT(BUCK_FAIL)，非 LOOP_OPEN");

    /* ④-b 正常 12V/1A 软启（软启限流 1.0A，ECO-017）不误触发 */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E7-04 正常软启用例: 到达 RUN");
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE && r.c.cnt_loop_open == 0,
          "E7-04: 正常 12V/1A 软启（限流 1.0A）全程不误触发 LOOP_OPEN");

    /* ④-b2 RUN 加载（轻载 -> 1A 阶跃，Vout 保持 12V）不误触发 */
    r.in.vout_mv = 12000u; r.in.iout_ma = 1000u;
    rig_steps(&r, 300);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE && r.c.cnt_loop_open == 0 &&
          r.out.buck_burst == 0,
          "E7-04: RUN 轻载->1A 加载阶跃（burst 退出）不误触发 LOOP_OPEN");

    /* ④-c RUN 下调设定（24V->12V，Vout 缓慢泄放不跟随）不误触发 */
    CHECK(rig_enter_run_loaded(&r, 24000u, 65000u, 500u, 100u),
          "E7-04 下调设定用例: 24V 到达 RUN");
    r.in.vout_mv = 24000u; r.in.iout_ma = 100u;
    r.in.vset_mv = 12000u;
    rig_steps(&r, 500);    /* 50ms：Vref 0.5V/ms 降到 12V，Vout 仍 24V */
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE &&
          r.out.vref_mv == 12000u && r.c.cnt_loop_open == 0,
          "E7-04: RUN 下调设定 24V->12V 不误触发 LOOP_OPEN");

    /* ④-d CC 限流不误触发（Vout=9.58V > 0.25×12V=3V；CC 接管 mode_cv=0） */
    CHECK(rig_enter_run_loaded(&r, 12000u, 65000u, 300u, 600u),
          "E7-04 CC 限流用例: 到达 RUN");
    r.in.vout_mv = 9580u; r.in.iout_ma = 600u;
    r.c.buck_i_load_est_q8 = 600 * 256;
    rig_steps(&r, 200);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE &&
          r.out.mode_cv == 0 && r.c.cnt_loop_open == 0,
          "E7-04: CC 限流（Ilim=300mA, Iout=600mA）运行 20ms 不误触发 LOOP_OPEN");

    /* ④-e 空载 burst 模式下反馈开路（Vout=0）：第 1 tick 不触发，第 2 tick 触发 */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E7-04 空载 burst LOFC 用例: 到达 RUN");
    r.in.vout_mv = 12000u; r.in.iout_ma = 0u;
    rig_step(&r);
    CHECK(r.out.buck_burst == 1, "E7-04: 空载 RUN 进入 Buck burst");
    r.in.vout_mv = 0u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE && r.c.cnt_loop_open == 1,
          "E7-04: burst 模式 Vout=0 第 1 tick 不触发");
    rig_step(&r);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_LOOP_OPEN,
          "E7-04: burst 模式 Vout=0 第 2 tick -> FAULT(LOOP_OPEN)（空载反馈开路场景）");
}

/* 18e) E6-03 slew 仅在软启期生效；RUN 态 Boost/Buck 占空比相邻 tick 直接跟随 */
static void test_slew_soft_only(void)
{
    rig_t r;
    uint32_t d0, d1;

    /* Boost RUN：大误差一步到上限 0.88，不被 0.005/tick slew 拖延 */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E6-03 slew用例: 到达 RUN");
    r.in.vout_mv = 12000u; r.in.iout_ma = 200u;
    rig_steps(&r, 60);   /* p_est 收敛 >1.5W 退出轻载 burst */
    CHECK(r.out.boost_burst == 0 && r.out.state == APP_ST_RUN,
          "E6-03: 2.4W 负载已退出 Boost burst");
    d0 = r.out.boost_duty_q16;
    r.in.vboost_mv = 30000u;    /* 误差 +35V：Type III 目标饱和 0.88 */
    rig_step(&r);
    d1 = r.out.boost_duty_q16;
    CHECK(r.out.state == APP_ST_RUN && d1 == BOOST_DUTY_MAX_Q16 &&
          d1 > d0 + 10u * BOOST_DUTY_SLEW_Q16,
          "E6-03: RUN 态 Boost 占空比相邻 tick 直接跟随到 0.88（不受 slew 限制）");
    r.in.vboost_mv = 65000u;    /* 误差回零：直接回前馈量级（下降也不受 slew 限制） */
    rig_step(&r);
    CHECK(r.out.state == APP_ST_RUN &&
          r.out.boost_duty_q16 + 10u * BOOST_DUTY_SLEW_Q16 < d1,
          "E6-03: RUN 态 Boost 占空比回落同样直接跟随（非 0.005/tick）");

    /* BOOST_SOFT 软启期（交接前）：仍受 BOOST_DUTY_SLEW_Q16 限制 */
    CHECK(rig_to_boost_soft(&r), "E6-03 BOOST_SOFT slew用例: 到达 BOOST_SOFT");
    r.in.vboost_mv = 0u;        /* 大误差：目标饱和 0.88 */
    rig_step(&r);
    CHECK(r.out.state == APP_ST_BOOST_SOFT &&
          r.out.boost_duty_q16 == BOOST_DUTY_SLEW_Q16,
          "E6-03: BOOST_SOFT 软启期首拍占空比受 slew 限为 0.005（328 Q16）");
    rig_step(&r);
    CHECK(r.out.state == APP_ST_BOOST_SOFT &&
          r.out.boost_duty_q16 == 2u * BOOST_DUTY_SLEW_Q16,
          "E6-03: BOOST_SOFT 第二拍仍按 BOOST_DUTY_SLEW_Q16 递增");

    /* Buck RUN：相邻 tick 直接跟随到 0.95 上限 */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E6-03 Buck RUN slew用例: 到达 RUN");
    r.in.vout_mv = 12000u; r.in.iout_ma = 200u;
    r.c.buck_i_load_est_q8 = 200 * 256;
    rig_steps(&r, 5);
    d0 = r.out.buck_duty_q16;
    r.in.vout_mv = 6500u;       /* >0.5×Vref(6V)：不触发 LOFC */
    rig_step(&r);
    d1 = r.out.buck_duty_q16;
    CHECK(r.out.state == APP_ST_RUN && d1 == BUCK_DUTY_MAX_Q16 &&
          d1 > d0 + 10u * BUCK_DUTY_SLEW_Q16,
          "E6-03: RUN 态 Buck 占空比相邻 tick 直接跟随到 0.95（不受 slew 限制）");

    /* BUCK_SOFT 软启期：仍受 BUCK_DUTY_SLEW_Q16 限制 */
    CHECK(rig_to_buck_soft(&r), "E6-03 BUCK_SOFT slew用例: 到达 BUCK_SOFT");
    r.c.vref_mv = 12000u;      /* 固定 Vref=12V，Vout=0 大误差使目标饱和 */
    r.in.vout_mv = 0u; r.in.iout_ma = 0u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_BUCK_SOFT &&
          r.out.buck_duty_q16 == BUCK_DUTY_SLEW_Q16,
          "E6-03: BUCK_SOFT 软启期占空比受 slew 限为 0.02（1311 Q16）");
    rig_step(&r);
    CHECK(r.out.state == APP_ST_BUCK_SOFT &&
          r.out.buck_duty_q16 == 2u * BUCK_DUTY_SLEW_Q16,
          "E6-03: BUCK_SOFT 第二拍仍按 BUCK_DUTY_SLEW_Q16 递增");
}

/* 18f) E7-03 Buck PTC 压降补偿（F2 回退至电压反馈点之后，环外 0.10Ω/150mV 上限） */
static void test_ptc_comp(void)
{
    rig_t r;
    static const uint32_t iouts[3] = { 0u, 500u, 1000u };
    static const uint32_t comps[3] = { 0u, 50u, 100u };
    static const char *msgs[3] = {
        "E7-03 PTC: 12V/Iout=0mA -> comp=0，CV 占空比按 Vref=12.00V 前馈",
        "E7-03 PTC: 12V/0.5A -> comp=+50mV，CV 占空比按 Vref=12.05V 前馈",
        "E7-03 PTC: 12V/1A -> comp=+100mV，CV 占空比按 Vref=12.10V 前馈"
    };
    uint32_t k;

    CHECK(app_logic_ptc_comp_mv(0u) == 0u, "E7-03 PTC comp: Iout=0mA -> 0mV");
    CHECK(app_logic_ptc_comp_mv(500u) == 50u, "E7-03 PTC comp: Iout=0.5A -> +50mV");
    CHECK(app_logic_ptc_comp_mv(1000u) == 100u, "E7-03 PTC comp: Iout=1A -> +100mV");
    CHECK(app_logic_ptc_comp_mv(1500u) == 150u, "E7-03 PTC comp: Iout=1.5A -> +150mV");
    CHECK(app_logic_ptc_comp_mv(2000u) == 150u, "E7-03 PTC comp: Iout=2A -> 钳 150mV");
    CHECK(app_logic_ptc_comp_mv(5000u) == 150u, "E7-03 PTC comp: Iout=5A -> 钳 150mV");

    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E7-03 PTC 行为用例: 到达 RUN");
    r.in.vboost_mv = 65000u; r.in.vbus_mv = 21000u;
    for (k = 0u; k < 3u; k++) {
        uint32_t comp = app_logic_ptc_comp_mv(iouts[k]);
        uint32_t exp_dff;
        r.in.iout_ma = iouts[k];
        r.in.vout_mv = 12000u + comps[k];       /* 电压环目标 = Vref + comp */
        r.c.buck_i_load_est_q8 = 200 * 256;     /* >60mA：保持非 burst */
        r.c.buck_burst = 0; r.c.buck_suspend = 0; r.c.buck_in_cc = 0;
        ps_biquad_reset(&r.c.buck_v);
        r.c.buck_bias_q16 = 0; r.c.buck_y_q16 = 0;
        r.c.cc_duty_q16 = 0; r.c.cc_e_prev_ma = 0;
        r.c.buck_duty_prev_q16 = 0;
        rig_step(&r);
        exp_dff = (uint32_t)((((uint64_t)(12000u + comps[k])) << 16) / 65000u);
        if (exp_dff > APP_BUCK_FF_MAX_Q16) exp_dff = APP_BUCK_FF_MAX_Q16;
        CHECK(comp == comps[k] && r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE &&
              r.out.buck_duty_q16 == exp_dff,
              msgs[k]);
    }

    /* vout=0（短路/启动）：comp 仍按 iout 计算（1A -> +100mV），duty 饱和，LOFC 仅计第 1 tick */
    r.in.iout_ma = 1000u;
    r.in.vout_mv = 0u;
    r.c.buck_i_load_est_q8 = 1000 * 256;
    r.c.buck_burst = 0; r.c.buck_suspend = 0; r.c.buck_in_cc = 0;
    ps_biquad_reset(&r.c.buck_v);
    r.c.buck_bias_q16 = 0; r.c.buck_y_q16 = 0; r.c.cc_duty_q16 = 0; r.c.cc_e_prev_ma = 0;
    r.c.buck_duty_prev_q16 = 0;
    r.c.cnt_loop_open = 0;
    rig_step(&r);
    CHECK(app_logic_ptc_comp_mv(r.in.iout_ma) == 100u &&
          r.out.state == APP_ST_RUN && r.c.cnt_loop_open == 1 &&
          r.out.buck_duty_q16 == BUCK_DUTY_MAX_Q16,
          "E7-03: Vout=0（短路/启动）时 comp=min(Iout×0.10Ω,150mV)=100mV 仍按 Iout 计算（duty 饱和，LOFC 第 1 tick 未触发）");
}

/* 18g) E7-05 硬件 Vout OVP 与 OCP 线与 BKIN 识别 */
static void test_hw_ovp_bkin(void)
{
    rig_t r;
    char lines[4][24];

    CHECK(APP_FLT_HW_OVP == 0x0D, "E7-05: 故障码 APP_FLT_HW_OVP == 0x0D");
    CHECK(strcmp(app_logic_fault_str(APP_FLT_HW_OVP), "HW_OVP") == 0,
          "E7-05: 故障字符串 HW_OVP");
    CHECK(strcmp(app_logic_fault_str(APP_FLT_HW_OCP), "HW_OCP") == 0,
          "E7-05: OCP 故障字符串 HW_OCP");

    /* vout=57000mV (>56V) + BKIN -> HW_OVP(0x0D) */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E7-05 HW_OVP 用例: 到达 RUN");
    r.in.vout_mv = 57000u; r.in.bkin_flag = 1u;
    rig_step(&r); r.in.bkin_flag = 0u;
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_HW_OVP &&
          g_m_fault_calls == 1 && g_m_fault_code == APP_FLT_HW_OVP,
          "E7-05: BKIN + Vout=57V -> FAULT(0x0D HW_OVP) 并锁存/回调");
    CHECK(r.out.buck_en == 0 && r.out.boost_en == 0 && r.out.inv_en == 0 &&
          r.out.moe == 0 && r.out.bypass == 0 && r.out.buck_duty_q16 == 0 &&
          g_m_buck.en == 0 && g_m_boost.en == 0 && g_m_inv == 0 && g_m_bypass == 0 && g_m_moe == 0,
          "E7-05: HW_OVP 全关 Buck/Boost/逆变/PB14/MOE（含回调）");
    app_logic_format_oled(&r.c, &r.in, lines);
    CHECK(strcmp(lines[3], "FAULT 0D HW_OVP") == 0,
          "E7-05: OLED 故障行 'FAULT 0D HW_OVP'");
    CHECK(strlen(lines[0]) <= 21 && strlen(lines[1]) <= 21 &&
          strlen(lines[2]) <= 21 && strlen(lines[3]) <= 21,
          "E7-05: OLED 4 行均 ≤21 字符（含 HW_OVP 行）");
    rig_steps(&r, 10);
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_HW_OVP && g_m_fault_calls == 1,
          "E7-05: HW_OVP FAULT 锁存保持");
    r.in.reset_req = 1u; r.in.vbus_mv = 1000u; r.in.vout_mv = 100u;
    rig_step(&r); r.in.reset_req = 0u;
    CHECK(r.out.state == APP_ST_INIT && r.out.fault == APP_FLT_NONE,
          "E7-05: HW_OVP RESET（已放电）-> INIT 清除");

    /* vout=12000mV + BKIN -> HW_OCP(0x01) */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E7-05 HW_OCP 用例: 到达 RUN");
    r.in.vout_mv = 12000u; r.in.bkin_flag = 1u;
    rig_step(&r); r.in.bkin_flag = 0u;
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_HW_OCP &&
          g_m_fault_code == APP_FLT_HW_OCP,
          "E7-05: BKIN + Vout=12V -> 仍为 FAULT(0x01 HW_OCP)");

    /* 阈值边界：vout=56000mV 不大于 56V -> HW_OCP */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E7-05 阈值边界用例: 到达 RUN");
    r.in.vout_mv = 56000u; r.in.bkin_flag = 1u;
    rig_step(&r); r.in.bkin_flag = 0u;
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_HW_OCP,
          "E7-05 边界: BKIN + Vout=56000mV（不大于 56V）-> HW_OCP");
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E7-05 阈值边界用例2: 到达 RUN");
    r.in.vout_mv = 56001u; r.in.bkin_flag = 1u;
    rig_step(&r); r.in.bkin_flag = 0u;
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_HW_OVP,
          "E7-05 边界: BKIN + Vout=56001mV（>56V）-> HW_OVP");

    /* 跨 tick（ECO-021 后软件 Vout OVP 计数=1）：前 1 tick 用 56.5V（<57V 阈值，不触发）；BKIN tick 用最新 Vout 分类 */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E7-05 跨 tick 用例: 到达 RUN");
    r.in.vout_mv = 12000u; r.in.bkin_flag = 0u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_RUN && r.c.cnt_vout_ovp == 0,
          "E7-05: 前 1 tick Vout=12V 无 BKIN -> 不触发软件 Vout OVP（计数=1）");
    r.in.vout_mv = 57000u; r.in.bkin_flag = 1u;
    rig_step(&r); r.in.bkin_flag = 0u;
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_HW_OVP &&
          r.c.cnt_vout_ovp == 0,
          "E7-05: BKIN tick 最近 Vout=57V -> HW_OVP(0x0D)（优先于软件 Vout OVP）");

    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E7-05 跨 tick 用例2: 到达 RUN");
    r.in.vout_mv = 12000u; r.in.bkin_flag = 0u;
    rig_step(&r);
    r.in.vout_mv = 12000u; r.in.bkin_flag = 1u;
    rig_step(&r); r.in.bkin_flag = 0u;
    CHECK(r.out.state == APP_ST_FAULT && r.out.fault == APP_FLT_HW_OCP,
          "E7-05: BKIN tick 最新 Vout=12V -> HW_OCP(0x01)（用最近 tick 采样，不复用旧高值）");
}

/* 18h) E7-10 Buck CV 输出过冲封波：vout>vref_comp+300mV -> duty=0；<+100mV 解除 */
static void test_overshoot_guard(void)
{
    rig_t r;
    uint32_t k;

    /* 12V/1A 稳态（iout=1000mA → comp=100mV → vref_comp=12100mV）不封波 */
    CHECK(rig_enter_run_loaded(&r, 12000u, 65000u, 1000u, 1000u),
          "E7-10 过冲封波用例: 12V/1A 到达 RUN");
    r.in.vout_mv = 12000u; r.in.iout_ma = 1000u;
    rig_steps(&r, 20);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE &&
          r.out.buck_ovs_suspend == 0 && r.out.buck_duty_q16 > 0,
          "E7-10: 12V/1A 稳态不封波（Vout=12.00V ≤ Vref_comp+300mV=12.40V）");

    /* +300mV 边界：Vout=12400 (=12100+300) 不封波；12401 立即封波 */
    r.in.vout_mv = 12400u; r.in.iout_ma = 1000u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_RUN && r.out.buck_ovs_suspend == 0,
          "E7-10 边界: Vout=Vref_comp+300mV(12400) 不封波（严格大于才封）");
    r.in.vout_mv = 12401u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_RUN && r.out.buck_ovs_suspend == 1 &&
          r.c.buck_ovs_suspend == 1 && r.out.buck_duty_q16 == 0 && g_m_buck.duty == 0,
          "E7-10: Vout=12401mV(>Vref_comp+300mV) -> 立即封波 duty=0（含回调），锁存 ovs_suspend");

    /* 回差：降到释放阈值之上保持封波 */
    r.in.vout_mv = 12201u;
    rig_step(&r);
    CHECK(r.out.buck_ovs_suspend == 1 && r.out.buck_duty_q16 == 0,
          "E7-10: Vout=12201mV(> +100mV 释放阈值) 回差带内保持封波");
    /* +100mV 释放边界：12200 (=12100+100) 不满足 <，仍保持 */
    r.in.vout_mv = 12200u;
    rig_step(&r);
    CHECK(r.out.buck_ovs_suspend == 1 && r.out.buck_duty_q16 == 0,
          "E7-10 边界: Vout=Vref_comp+100mV(12200) 不解除（严格小于才解除）");
    /* 12199 < +100 → 解除并恢复 Type III */
    r.in.vout_mv = 12199u;
    rig_step(&r);
    CHECK(r.out.buck_ovs_suspend == 0 && r.out.state == APP_ST_RUN,
          "E7-10: Vout=12199mV(<Vref_comp+100mV) -> 解除过冲封波");
    r.in.vout_mv = 12050u;
    rig_step(&r);
    CHECK(r.out.buck_ovs_suspend == 0 && r.out.buck_duty_q16 > 0 &&
          r.out.state == APP_ST_RUN,
          "E7-10: 解除后恢复 Type III 发脉冲（duty>0）");

    /* F2 开路=负载断开（12V 设定，1A→仅 9.1kΩ 分压预负载）：Vout 突升 12.5V → duty=0 且无 OVP FAULT */
    CHECK(rig_enter_run_loaded(&r, 12000u, 65000u, 1000u, 1000u),
          "E7-10 F2 开路/负载突卸用例: 12V/1A 到达 RUN");
    r.in.vout_mv = 12000u; r.in.iout_ma = 1000u;
    rig_steps(&r, 10);
    CHECK(r.out.buck_ovs_suspend == 0, "E7-10: 负载突卸前稳态无封波");
    r.in.vout_mv = 12500u; r.in.iout_ma = 0u;   /* iout 1A→0：comp 100→0；Vout 过冲 12.5V */
    rig_step(&r);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE &&
          r.out.buck_ovs_suspend == 1 && r.out.buck_duty_q16 == 0 && g_m_buck.duty == 0,
          "E7-10 F2 开路/负载突卸: Vout 突升 12500mV -> 立即 duty=0 封波（不触发 FAULT）");
    rig_steps(&r, 60);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE &&
          r.out.buck_ovs_suspend == 1 && r.out.buck_duty_q16 == 0,
          "E7-10: 仅 9.1k 预负载过冲 12.5V 保持 6ms 封波，不误触 Vout OVP(14V)/FAULT（过冲限制）");
    r.in.vout_mv = 12150u;                      /* iout=0：释放阈值 12000+100=12100 */
    rig_step(&r);
    CHECK(r.out.buck_ovs_suspend == 1 && r.out.buck_duty_q16 == 0,
          "E7-10: Vout=12150mV（>12000+100mV）仍保持封波");
    r.in.vout_mv = 12099u;
    rig_step(&r);
    CHECK(r.out.buck_ovs_suspend == 0 && r.out.state == APP_ST_RUN,
          "E7-10: 过冲泄放到 12099mV（<12000+100mV）-> 解除封波恢复 RUN");

    /* 轻载 burst 模式：过冲封波同样抑制 burst 小脉冲（duty=0） */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E7-10 burst 过冲用例: 到达 RUN");
    r.in.vout_mv = 12000u; r.in.iout_ma = 0u;
    rig_step(&r);
    CHECK(r.out.buck_burst == 1, "E7-10: 空载 RUN 进入 burst");
    r.in.vout_mv = 12500u;
    rig_step(&r);
    CHECK(r.out.buck_ovs_suspend == 1 && r.out.buck_duty_q16 == 0,
          "E7-10: burst 模式下 Vout=12500mV 过冲 -> 抑制 burst 脉冲（duty=0）");

    /* BUCK_SOFT 同样生效（Vref 刚起 50mV，Vout=400mV > Vref_comp+300mV） */
    CHECK(rig_to_buck_soft(&r), "E7-10 BUCK_SOFT 过冲用例: 到达 BUCK_SOFT");
    r.in.vout_mv = 400u; r.in.iout_ma = 0u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_BUCK_SOFT && r.out.buck_ovs_suspend == 1 &&
          r.out.buck_duty_q16 == 0,
          "E7-10: BUCK_SOFT 中 Vout=400mV > Vref_comp(50mV)+300mV -> 立即封波 duty=0");
    r.in.vout_mv = 100u;    /* 下一 tick Vref=100mV；100 < 100+100 → 解除 */
    rig_step(&r);
    CHECK(r.out.state == APP_ST_BUCK_SOFT && r.out.buck_ovs_suspend == 0,
          "E7-10: BUCK_SOFT 过冲回落（Vout=100mV < Vref_comp+100mV）-> 解除封波");

    /* 55V/0.25A 稳态不误触发（13.75W，14W 包络内；250mA×0.10Ω=25mV） */
    CHECK(rig_enter_run_loaded(&r, 55000u, 65000u, 250u, 250u),
          "E7-10 55V 稳态用例: 到达 RUN");
    r.in.vout_mv = 55000u; r.in.iout_ma = 250u;
    rig_steps(&r, 20);
    CHECK(r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE && r.out.mode_cv == 1 &&
          r.out.buck_ovs_suspend == 0,
          "E7-10: 55V/0.25A 稳态（CV）不误触发过冲封波（Vref_comp=55.025V）");

    /* RUN 加载（0→1A，Vout 保持 12V）不误触发 */
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "E7-10 加载用例: 到达 RUN");
    r.in.vout_mv = 12000u;
    for (k = 0u; k <= 100u; k++) {
        r.in.iout_ma = k * 10u;
        rig_step(&r);
        if (r.out.buck_ovs_suspend) break;
    }
    CHECK(k == 101u && r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE &&
          r.out.buck_ovs_suspend == 0,
          "E7-10: RUN 加载 0→1A（Vout=12V）全程不误触发过冲封波");

    /* RUN 下调设定（Vout 跟随 Vref_comp）不误触发 */
    CHECK(rig_enter_run_loaded(&r, 12000u, 65000u, 500u, 500u),
          "E7-10 下调设定用例: 到达 RUN");
    r.in.vout_mv = 12050u; r.in.iout_ma = 500u;
    rig_steps(&r, 5);
    r.in.vset_mv = 11000u;
    for (k = 0u; k < 200u; k++) {
        r.in.vout_mv = r.out.vref_mv + app_logic_ptc_comp_mv(500u);
        rig_step(&r);
        if (r.out.buck_ovs_suspend) break;
    }
    CHECK(k == 200u && r.out.state == APP_ST_RUN && r.out.fault == APP_FLT_NONE &&
          r.out.vref_mv == 11000u && r.out.buck_ovs_suspend == 0,
          "E7-10: RUN 下调设定 12V→11V（Vout 跟随 Vref_comp）不误触发过冲封波");

    /* CC 路径不生效：CC 模式下 Vout=12500mV 不置 ovs_suspend */
    CHECK(rig_enter_run_loaded(&r, 12000u, 65000u, 300u, 600u),
          "E7-10 CC 路径用例: 到达 RUN");
    r.in.vout_mv = 12000u; r.in.iout_ma = 600u;
    r.c.buck_i_load_est_q8 = 600 * 256;
    rig_step(&r);
    CHECK(r.out.mode_cv == 0 && r.c.buck_in_cc == 1, "E7-10 CC 路径用例: 进入 CC");
    r.in.vout_mv = 12500u;
    rig_step(&r);
    CHECK(r.out.state == APP_ST_RUN && r.out.mode_cv == 0 &&
          r.out.buck_ovs_suspend == 0,
          "E7-10: CC 路径（mode_cv=0）不过冲封波（仅 CV 路径生效）");
}

/* 19) OLED 文本格式化 */
static void test_oled_format(void)
{
    rig_t r;
    char lines[4][24];
    int ok;

    CHECK(rig_to_run(&r, 12000u, 65000u, 500u), "OLED 用例: 到达 RUN");
    r.in.iout_ma = 0u;
    r.in.vout_mv = 12000u;
    rig_step(&r);
    app_logic_format_oled(&r.c, &r.in, lines);
    CHECK(strcmp(lines[0], "V=12.00 I=0.000A") == 0, "OLED: 行0 实测电压/电流格式");
    CHECK(strcmp(lines[1], "SET 12.0V 0.50A") == 0, "OLED: 行1 设定值格式");
    CHECK(strcmp(lines[2], "VB=65.0 RUN CV") == 0, "OLED: 行2 Vboost/状态/CV 格式");
    CHECK(strlen(lines[3]) <= 21, "OLED: 行3 不超过 21 字符（128px/6px）");

    /* 故障文本 */
    r.in.bkin_flag = 1u;
    rig_step(&r);
    r.in.bkin_flag = 0u;
    app_logic_format_oled(&r.c, &r.in, lines);
    CHECK(strcmp(lines[3], "FAULT 01 HW_OCP") == 0, "OLED: 故障行 'FAULT 01 HW_OCP'");
    ok = (strlen(lines[0]) <= 21 && strlen(lines[1]) <= 21 && strlen(lines[2]) <= 21 && strlen(lines[3]) <= 21);
    CHECK(ok, "OLED: 全部 4 行均 ≤21 字符");
    CHECK(strcmp(app_logic_state_str(APP_ST_RUN), "RUN") == 0 &&
          strcmp(app_logic_fault_str(APP_FLT_VBOOST_OVP), "VBOOST_OVP") == 0,
          "名称: 状态/故障字符串表");
}

/* 20) 外部强制故障接口 app_logic_fault */
static void test_force_fault(void)
{
    rig_t r;
    CHECK(rig_to_run(&r, 12000u, 65000u, 1000u), "强制故障用例: 到达 RUN");
    rig_step(&r);
    app_logic_fault(&r.c, APP_FLT_VBUS_OVP);
    CHECK(r.c.state == APP_ST_FAULT && r.c.fault == APP_FLT_VBUS_OVP,
          "app_logic_fault: 外部置 FAULT 并锁存故障码");
    CHECK(g_m_buck.en == 0 && g_m_boost.en == 0 && g_m_inv == 0 && g_m_bypass == 0 && g_m_moe == 0,
          "app_logic_fault: 回调立即全关");
    app_logic_fault(&r.c, APP_FLT_HW_OCP);
    CHECK(r.c.fault == APP_FLT_VBUS_OVP, "app_logic_fault: 已锁存时保留原故障码");
}

int main(void)
{
    printf("== app_logic host tests (ECO-003 D1-D4 + ECO-005 E5-28..31 + ECO-006 E6-02/03 + ECO-007 E7-03/04/05/10) ==\n");
    printf("macros: BUCK_SOFT_RAMP=%umV/ms BUCK_SOFT_ILIM=%umA BOOST_SOFT_K_MULT=%u\n",
           (unsigned)BUCK_SOFT_RAMP_MV_PER_MS, (unsigned)BUCK_SOFT_ILIM_MA,
           (unsigned)APP_BOOST_SOFT_K_MULT);

    test_normal_sequence();
    test_init_wait_discharge();
    test_inv_start_timeout();
    test_bypass_recheck_fail();
    test_vout_ovp();
    test_vboost_ovp();
    test_vbus_protect();
    test_ocp_sw();
    test_bkin_fault_latch_reset();
    test_standby();
    test_soft_timeouts();
    test_buck_soft_ramp_ilim();
    test_buck_burst();
    test_boost_soft_gain();
    test_boost_handoff();
    test_boost_ovp_guard();
    test_boost_burst();
    test_boost_burst_ema_and_target();
    test_cc_and_envelope();
    test_run_ramps_interlock();
    test_downward_setpoint_ovp();
    test_downward_vbset_physical_bleed();
    test_lofc_run_12v_1a();
    test_lofc_other_cases();
    test_slew_soft_only();
    test_ptc_comp();
    test_hw_ovp_bkin();
    test_overshoot_guard();
    test_oled_format();
    test_force_fault();

    printf("== %d checks, %d failed ==\n", g_checks, g_fails);
    return g_fails ? 1 : 0;
}
