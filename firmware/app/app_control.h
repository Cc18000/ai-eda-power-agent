/**
 * @file app_control.h
 * @brief 应用层控制接口：app_logic（纯 C 状态机/环路）+ HAL/BSP 绑定（10kHz 采样→控制→写 CCR）
 * @details 对应 docs/15 §6/§7 与 ECO-003（D1–D4）；状态/故障枚举与逻辑输入输出类型见 app_logic.h。
 *          执行模型：
 *            - TIM2 10kHz 更新中断：app_control_tick_10k()（读 ADC 5 组平均→换算→app_logic_step→
 *              经回调写 TIM1 CCR/CCER/MOE/PB14；禁止浮点与 printf，目标 ≤35µs @72MHz）；
 *            - 主循环：app_control_set_*()/app_control_request_*() 写设定与请求标志；
 *              app_logic_format_oled() 生成 OLED 文本；app_cmd.c 处理串口命令与 CSV。
 *          上电安全：app_control_init() 先关 PWM/PB14 再初始化逻辑（INIT 状态）。
 * @note 旧版（v1.2 骨架）的 app_ctx_t 字段保留并镜像最新逻辑状态，便于 OLED/串口读取。
 */
#ifndef APP_CONTROL_H
#define APP_CONTROL_H

#include <stdint.h>
#include "app_logic.h"

#ifdef __cplusplus
extern "C" {
#endif

/* 设定写入返回码 */
#define APP_SET_OK            0u   /**< 已接受 */
#define APP_SET_ERR_RANGE     1u   /**< 超出范围/步进 */
#define APP_SET_ERR_INTERLOCK 2u   /**< Vboost ≥ Vout+3V 联锁不满足 */

/** @brief 应用上下文（单例；中断写状态镜像，主循环读写设定/请求标志） */
typedef struct {
    app_state_t state;          /**< 当前状态（中断更新，主循环读） */
    app_fault_t fault;          /**< 锁存故障码 */
    uint32_t t_state_ms;        /**< 进入当前状态的毫秒数 */
    uint32_t vset_mv;           /**< 目标输出电压（mV，0.1V 步进，500..55000） */
    uint16_t iset_ma;           /**< 目标电流（mA，10mA 步进，50..1000） */
    uint32_t vbset_mv;          /**< 目标 Vboost（mV，0.5V 步进，30000..65000） */
    uint32_t vref_mv;           /**< 斜坡后的 Vout 参考（mV） */
    uint32_t vbref_mv;          /**< 斜坡后的 Vboost 参考（mV） */
    uint16_t cnt_vout_ovp;      /**< Vout OVP 连续计数（镜像） */
    uint16_t cnt_vboost_ovp;    /**< Vboost OVP 连续计数（镜像） */
    uint16_t cnt_vbus_flt;      /**< Vbus 保护连续计数（UVLO/OVP 取大，镜像） */

    app_logic_ctx_t logic;      /**< 内部逻辑上下文（状态机/环路/保护/回调表） */
    app_logic_in_t in;          /**< 最近一次 tick 的输入镜像（主循环 OLED/遥测/复位判断） */
    app_logic_out_t out;        /**< 最近一次 tick 的输出镜像 */

    volatile uint8_t req_reset;   /**< 主循环置 1：请求 RESET（tick 消费清零） */
    volatile uint8_t req_out_on;  /**< 主循环置 1：请求 OUT ON */
    volatile uint8_t req_out_off; /**< 主循环置 1：请求 OUT OFF/STANDBY */
    volatile uint8_t req_fault_code; /**< E5-32：主循环/外部请求的故障码（非 0 由下一 tick 写入逻辑并清零） */
} app_ctx_t;

/**
 * @brief 初始化应用：强制 PWM/PB14 安全态，装载系数，注入 BSP 回调，状态=INIT
 * @param ctx 应用上下文（静态分配，禁止动态内存）
 * @note 须在 bsp_gpio_init()/bsp_pwm_init()/bsp_adc_init() 之后调用；上电默认设定 12.0V/0.50A/65.0V。
 */
void app_control_init(app_ctx_t *ctx);

/**
 * @brief 10kHz 控制中断入口（由 TIM2 更新中断 → HAL_TIM_PeriodElapsedCallback 调用）
 * @param ctx 应用上下文
 * @details 流程：bsp_adc_read_avg() → bsp_adc_convert() → 组装 app_logic_in_t
 *          （含 bsp_pwm_take_bkin_flag() 与请求脉冲）→ app_logic_step()（经回调写 BSP）→
 *          镜像到 ctx 供主循环。目标 ISR ≤35µs @72MHz；不含浮点/printf/动态内存。
 */
void app_control_tick_10k(app_ctx_t *ctx);

/**
 * @brief 请求进入故障态（异步/主循环安全：只写请求码，由下一 10kHz tick 在 ISR 内处理）
 * @param ctx   应用上下文
 * @param fault 故障码（APP_FLT_NONE 忽略；已处于 FAULT 时保留原故障码）
 * @note E5-32：不再直接改 ctx->logic/写 TIM1 寄存器（避免与 TIM2 ISR 并发竞争）；
 *       tick 读到非 0 请求码后调用 app_logic_fault()（≤100µs 内生效，立即全关）。
 */
void app_control_fault(app_ctx_t *ctx, app_fault_t fault);

/**
 * @brief 串口/按键复位请求：仅 FAULT/STANDBY 可调用，请求清故障回 INIT（下一 tick 生效）
 * @param ctx 应用上下文
 * @note 实际回 INIT 需 app_logic 校验 Vbus<3V 且 Vout<0.2V（未放电则保持并置 reset_blocked）；
 *       非 FAULT/STANDBY 调用为无操作。
 */
void app_control_reset(app_ctx_t *ctx);

/**
 * @brief 设置输出电压设定（RUN/BUCK_SOFT 内由逻辑按 0.5V/ms 斜坡追随；RUN 内受 Vboost 余量联锁）
 * @param ctx     应用上下文
 * @param vset_mv 目标 Vout（mV，0.1V 步进，500..55000，且 ≤ vbset−3000；非 100mV 整数倍拒绝）
 * @return APP_SET_OK / APP_SET_ERR_RANGE / APP_SET_ERR_INTERLOCK
 */
uint8_t app_control_set_vset(app_ctx_t *ctx, uint32_t vset_mv);

/**
 * @brief 设置输出限流设定
 * @param ctx     应用上下文
 * @param iset_ma 目标电流（mA，10mA 步进，50..1000；实际限流再受 14W/Vout 包络约束；非 10mA 整数倍拒绝）
 * @return APP_SET_OK / APP_SET_ERR_RANGE
 */
uint8_t app_control_set_iset(app_ctx_t *ctx, uint16_t iset_ma);

/**
 * @brief 设置 Boost 设定（RUN 内由逻辑按 0.1V/ms 斜坡追随）
 * @param ctx      应用上下文
 * @param vbset_mv 目标 Vboost（mV，0.5V 步进，30000..65000，且 ≥ vset+3000；非 500mV 整数倍拒绝）
 * @return APP_SET_OK / APP_SET_ERR_RANGE / APP_SET_ERR_INTERLOCK
 */
uint8_t app_control_set_vbset(app_ctx_t *ctx, uint32_t vbset_mv);

/**
 * @brief 请求 OUT ON：仅 STANDBY 有效（下一 tick 起经 INV_START 重走全流程）
 * @param ctx 应用上下文
 */
void app_control_request_out_on(app_ctx_t *ctx);

/**
 * @brief 请求 OUT OFF：仅 RUN 有效（下一 tick 关 Buck→Boost→逆变→PB14→MOE 进 STANDBY）
 * @param ctx 应用上下文
 */
void app_control_request_out_off(app_ctx_t *ctx);

#ifdef __cplusplus
}
#endif

#endif /* APP_CONTROL_H */
