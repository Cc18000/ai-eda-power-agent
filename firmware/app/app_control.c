/**
 * @file app_control.c
 * @brief 应用层控制实现：app_logic 与 BSP/HAL 回调绑定（TIM2 10kHz 中断路径）
 * @details 逻辑全部在 app_logic.c（主机可测）；本文件只做：
 *          1) 把 app_logic_hal_t 回调绑定到 bsp_pwm / bsp_gpio 的寄存器级函数（ISR 安全）；
 *          2) 10kHz tick：ADC 5 组平均 → 换算 → 采集 BKIN 标志/请求脉冲 → app_logic_step → 镜像 ctx；
 *          3) 设定写入/请求标志（主循环调用，带范围与 Vboost≥Vout+3V 联锁校验）。
 * @note 未在 ARM 工具链下编译验证（本机无 arm-none-eabi-gcc / HAL 包），详见 firmware/README.md。
 */
#include "app_control.h"
#include "bsp_pwm.h"
#include "bsp_adc.h"
#include "bsp_gpio.h"
#include <string.h>

/* ====================================================================== */
/* HAL 回调绑定（ISR 上下文：只写寄存器/GPIO，无阻塞）                       */
/* ====================================================================== */

/** @brief Buck CH3 回调：enable=0 时占空比写 0（关闭 CC3E） */
static void hal_set_buck(uint8_t enable, uint32_t duty_q16)
{
    bsp_pwm_set_buck((enable != 0u) ? duty_q16 : 0u);
}

/** @brief Boost CH4 回调：enable=0 时占空比写 0（关闭 CC4E） */
static void hal_set_boost(uint8_t enable, uint32_t duty_q16)
{
    bsp_pwm_set_boost((enable != 0u) ? duty_q16 : 0u);
}

/** @brief 逆变 CH1/CH2 50% 固定方波使能回调 */
static void hal_set_inverter(uint8_t enable)
{
    bsp_pwm_set_inverter(enable);
}

/** @brief PB14 预充旁路回调 */
static void hal_set_bypass(uint8_t on)
{
    bsp_pwm_set_bypass(on);
}

/** @brief TIM1 MOE 主输出使能回调 */
static void hal_set_moe(uint8_t enable)
{
    bsp_pwm_set_moe(enable);
}

/** @brief PC13 运行灯回调 */
static void hal_set_run_led(uint8_t on)
{
    bsp_gpio_set_run_led(on);
}

/** @brief 故障通知回调：再次强制硬件安全态（清 CCER/CCR、关 MOE、灭灯） */
static void hal_on_fault(uint8_t code)
{
    (void)code;
    bsp_pwm_safe_off();
    bsp_gpio_set_run_led(0u);
}

/** @brief 注入 app_logic 的回调表（单例常量） */
static const app_logic_hal_t s_app_hal = {
    hal_set_buck,
    hal_set_boost,
    hal_set_inverter,
    hal_set_bypass,
    hal_set_moe,
    hal_set_run_led,
    hal_on_fault
};

/* ====================================================================== */
/* 初始化                                                                  */
/* ====================================================================== */

void app_control_init(app_ctx_t *ctx)
{
    if (!ctx) return;
    memset(ctx, 0, sizeof(*ctx));

    /* 默认设定：12.0V / 0.50A / 65.0V（满足 Vboost ≥ Vout+3V） */
    ctx->vset_mv = 12000u;
    ctx->iset_ma = 500u;
    ctx->vbset_mv = 65000u;

    /* 先强制硬件安全态（PB14=0、MOE=0），再初始化逻辑（INIT 状态） */
    bsp_pwm_safe_off();
    bsp_pwm_set_bypass(0u);
    app_logic_init(&ctx->logic, &s_app_hal);

    ctx->state = ctx->logic.state;
    ctx->fault = ctx->logic.fault;
    ctx->t_state_ms = 0u;
    ctx->vref_mv = 0u;
    ctx->vbref_mv = 0u;
}

/* ====================================================================== */
/* 10kHz 控制中断                                                          */
/* ====================================================================== */

void app_control_tick_10k(app_ctx_t *ctx)
{
    bsp_adc_raw_t raw;
    bsp_adc_meas_t meas;
    app_logic_in_t in;
    app_logic_out_t out;
    uint8_t fcode;

    if (!ctx) return;

    fcode = ctx->req_fault_code;
    if (fcode != 0u) ctx->req_fault_code = 0u;

    /* 1) 采样：DMA 最近 5 组平均 + 换算（Vout/Iout/Vbus/Vboost） */
    bsp_adc_read_avg(&raw);
    bsp_adc_convert(&raw, &meas);

    /* 2) 组装逻辑输入：采样/设定/单次命令脉冲（读取后即清请求标志，避免丢新请求） */
    memset(&in, 0, sizeof(in));
    in.vout_mv = meas.vout_mv;
    in.iout_ma = meas.iout_ma;
    in.vbus_mv = meas.vbus_mv;
    in.vboost_mv = meas.vboost_mv;
    in.vset_mv = ctx->vset_mv;
    in.iset_ma = ctx->iset_ma;
    in.vbset_mv = ctx->vbset_mv;

    in.bkin_flag = (uint8_t)(bsp_pwm_take_bkin_flag() | bsp_gpio_fault_in());   /* TIM1 BIF + PB13(LM393) 故障输入 */
    in.reset_req = ctx->req_reset;
    ctx->req_reset = 0u;
    in.out_on_req = ctx->req_out_on;
    ctx->req_out_on = 0u;
    in.out_off_req = ctx->req_out_off;
    ctx->req_out_off = 0u;
    in.standby_req = in.out_off_req;           /* OUT OFF 与长按进 STANDBY 等效 */

    /* 3) 处理异步故障请求（此时已在 ISR 上下文，与 app_logic_step 同上下文） */
    if (fcode != 0u) app_logic_fault(&ctx->logic, (app_fault_t)fcode);
    /* 4) 逻辑单步：时基/保护/状态机/环路 → 回调写 PWM/GPIO */
    app_logic_step(&ctx->logic, &in, &out);

    /* 5) 镜像到 ctx（主循环 OLED/串口/复位判断读取） */
    ctx->in = in;
    ctx->out = out;
    ctx->state = out.state;
    ctx->fault = out.fault;
    ctx->t_state_ms = out.state_ms;
    ctx->vref_mv = out.vref_mv;
    ctx->vbref_mv = out.vbref_mv;
    ctx->cnt_vout_ovp = ctx->logic.cnt_vout_ovp;
    ctx->cnt_vboost_ovp = ctx->logic.cnt_vboost_ovp;
    ctx->cnt_vbus_flt = (ctx->logic.cnt_vbus_uv > ctx->logic.cnt_vbus_ov)
                            ? ctx->logic.cnt_vbus_uv : ctx->logic.cnt_vbus_ov;
}

/* ====================================================================== */
/* 故障 / 复位 / 设定 / 请求                                               */
/* ====================================================================== */

void app_control_fault(app_ctx_t *ctx, app_fault_t fault)
{
    if (!ctx || fault == APP_FLT_NONE) return;
    /* E5-32：只写请求码（单字节原子），由下一 10kHz tick 在 ISR 内调用 app_logic_fault；
     * 避免主循环直接改 ctx->logic 并与 TIM2 中断竞争写 TIM1 寄存器。 */
    if (ctx->req_fault_code == 0u) {
        ctx->req_fault_code = (uint8_t)fault;
    }
}

void app_control_reset(app_ctx_t *ctx)
{
    if (!ctx) return;
    if (ctx->state == APP_ST_FAULT || ctx->state == APP_ST_STANDBY) {
        ctx->req_reset = 1u;   /* 下一 tick 由逻辑校验已放电后转 INIT */
    }
}

uint8_t app_control_set_vset(app_ctx_t *ctx, uint32_t vset_mv)
{
    if (!ctx) return APP_SET_ERR_RANGE;
    if (vset_mv < VOUT_MIN_MV || vset_mv > VOUT_MAX_MV) return APP_SET_ERR_RANGE;
    if ((vset_mv % VOUT_SET_STEP_MV) != 0u) return APP_SET_ERR_RANGE;   /* E5-32：0.1V 步进 */
    if (vset_mv + VBOOST_INTERLOCK_MV > ctx->vbset_mv) return APP_SET_ERR_INTERLOCK;
    ctx->vset_mv = vset_mv;
    return APP_SET_OK;
}

uint8_t app_control_set_iset(app_ctx_t *ctx, uint16_t iset_ma)
{
    if (!ctx) return APP_SET_ERR_RANGE;
    if (iset_ma < ISET_MIN_MA || iset_ma > ISET_MAX_MA) return APP_SET_ERR_RANGE;
    if ((iset_ma % ISET_STEP_MA) != 0u) return APP_SET_ERR_RANGE;       /* E5-32：10mA 步进 */
    ctx->iset_ma = iset_ma;
    return APP_SET_OK;
}

uint8_t app_control_set_vbset(app_ctx_t *ctx, uint32_t vbset_mv)
{
    if (!ctx) return APP_SET_ERR_RANGE;
    if (vbset_mv < VBOOST_SET_MIN_MV || vbset_mv > VBOOST_SET_MAX_MV) return APP_SET_ERR_RANGE;
    if ((vbset_mv % VBOOST_SET_STEP_MV) != 0u) return APP_SET_ERR_RANGE; /* E5-32：0.5V 步进 */
    if (vbset_mv < ctx->vset_mv + VBOOST_INTERLOCK_MV) return APP_SET_ERR_INTERLOCK;
    ctx->vbset_mv = vbset_mv;
    return APP_SET_OK;
}

void app_control_request_out_on(app_ctx_t *ctx)
{
    if (!ctx) return;
    if (ctx->state == APP_ST_STANDBY) ctx->req_out_on = 1u;
}

void app_control_request_out_off(app_ctx_t *ctx)
{
    if (!ctx) return;
    if (ctx->state == APP_ST_RUN) ctx->req_out_off = 1u;
}
