/**
 * @file app_control.h
 * @brief 应用层状态机、软启动与故障处理接口（骨架，待实现）
 * @details 依据 docs/15 §3/§5 与 ECO-001 E11；所有阈值在 app_ctrl_params.h。
 *          状态迁移：
 *          INIT -> INV_START -> BYPASS -> BOOST_SOFT -> BUCK_SOFT -> RUN <-> STANDBY
 *          任意状态故障 -> FAULT（锁存；需按键/串口 RESET 后回 INIT）
 * @note ECO-003 草案（轻载 DCM/满载启动）未生效；实现时相关分支标注 PENDING。
 */
#ifndef APP_CONTROL_H
#define APP_CONTROL_H

#include <stdint.h>

/** @brief 系统状态枚举 */
typedef enum {
    APP_ST_INIT = 0,     /**< 外设/校准/自检：Vbus<3V 且 Vout<0.2V，PB14=0，延时 50ms */
    APP_ST_INV_START,    /**< 使能 CH1/CH2 固定 50% 方波，NTC 预充；等 Vbus≥18V 连续 20ms（超时 300ms） */
    APP_ST_BYPASS,       /**< PB14=1 旁路 NTC，延 20ms，复核 Vbus */
    APP_ST_BOOST_SOFT,   /**< CH4 使能，Vboost 参考 0.4V/ms 升到 VBset；超时 400ms */
    APP_ST_BUCK_SOFT,    /**< CH3 使能，Vout 参考 1V/ms 升到 Vset，限流 min(Iset,0.3A)；超时 500ms */
    APP_ST_RUN,          /**< CV/CC 运行；设定变更斜坡 Vset 0.5V/ms、VBset 0.1V/ms */
    APP_ST_STANDBY,      /**< 关 Buck -> 关 Boost -> 停逆变；PB14=0；保留采样/OLED */
    APP_ST_FAULT         /**< 锁存故障码，封全部 PWM，PB14=0，OLED 提示；需 RESET */
} app_state_t;

/** @brief 故障码（与 docs/15 §5 一致） */
typedef enum {
    APP_FLT_NONE = 0x00,
    APP_FLT_HW_OCP = 0x01,      /**< TIM1 BKIN 触发（硬件已封波） */
    APP_FLT_VOUT_OVP = 0x02,
    APP_FLT_VBOOST_OVP = 0x03,
    APP_FLT_VBUS_UVLO = 0x04,
    APP_FLT_VBUS_OVP = 0x05,
    APP_FLT_BOOT_INV_FAIL = 0x06,
    APP_FLT_BOOST_FAIL = 0x07,
    APP_FLT_BUCK_FAIL = 0x08,
    APP_FLT_OCP_SW_ABN = 0x0B      /**< 硬件 OCP 未触发但软件检测持续 >1.25A */
} app_fault_t;

/** @brief 应用上下文（单例，中断与主循环共享） */
typedef struct {
    app_state_t state;
    app_fault_t fault;
    uint32_t t_state_ms;        /**< 进入当前状态的时间戳 */
    uint32_t vset_mv;           /**< 目标输出电压（0.1V 单位显示） */
    uint16_t iset_ma;           /**< 目标电流（0.01A 单位显示） */
    uint32_t vbset_mv;          /**< 目标 Vboost（0.5V 单位显示） */
    uint32_t vref_mv;           /**< 斜坡后的 Vout 参考 */
    uint32_t vbref_mv;          /**< 斜坡后的 Vboost 参考 */
    uint16_t cnt_vout_ovp;      /**< 连续 OVP 计数（2 次触发） */
    uint16_t cnt_vboost_ovp;    /**< 连续计数（3 次触发） */
    uint16_t cnt_vbus_flt;      /**< 连续计数（10 次触发） */
} app_ctx_t;

/**
 * @brief 初始化应用（读取参数/校准、进入 INIT）
 * @param ctx 应用上下文
 * @note 上电最先做安全态：PB14=0、TIM1 输出关闭，再初始化其余外设（docs/15 §6）
 */
void app_control_init(app_ctx_t *ctx);

/**
 * @brief 10kHz 控制中断入口（由 TIM2 更新中断调用）
 * @param ctx 应用上下文
 * @note 读取 ADC DMA 缓冲（5 组平均）→ 换算 → 保护 → 状态机 tick → 环路 → 写 CCR；
 *       目标 ISR ≤35µs @72MHz，禁止浮点与 printf。
 */
void app_control_tick_10k(app_ctx_t *ctx);

/**
 * @brief 进入故障态：立即封波、PB14=0、锁存故障码并刷新 OLED
 * @param ctx 应用上下文
 * @param fault 故障码
 */
void app_control_fault(app_ctx_t *ctx, app_fault_t fault);

/**
 * @brief 串口/按键复位：仅 FAULT/STANDBY 可调用，清除故障回 INIT（需重新走完整软启）
 * @param ctx 应用上下文
 */
void app_control_reset(app_ctx_t *ctx);

#endif /* APP_CONTROL_H */
