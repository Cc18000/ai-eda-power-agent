/**
 * @file bsp_pwm.h
 * @brief TIM1 四路 PWM + BKIN 与预充旁路控制（STM32F103 HAL 库实现）
 * @details 定时器配置（docs/15 §1）：
 *          - TIM1 中心对齐模式 3，PSC=0，ARR=719 → 72MHz/(2×720) = 50kHz；
 *            CH1=PA8 / CH2=PA9 逆变（固定 50%，CH2 输出反相 CC2P=1 得 180° 方波），
 *            CH3=PA10 → Buck（IR2110 HIN），CH4=PA11 → Boost（TC4427）；
 *          - BKIN=PB12 低有效（BKP=0，BKE=1），AOE=0：触发后硬件清 MOE 并保持封波，
 *            需软件清 BIF 后重新置 MOE；OSSI=0/OSSR=0：MOE=0 时四路输出高阻（外部 10k 下拉定安全态）；
 *          - 死区由 IR2104/IR2110 外部提供，TIM1 DTG=0 不启用；
 *          - PB14 预充旁路（高=吸合）经 bsp_gpio_set_bypass() 控制。
 * @note 所有写寄存器函数均可在 10kHz 中断上下文调用（无阻塞、无 HAL 延时）。
 */
#ifndef BSP_PWM_H
#define BSP_PWM_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @brief 初始化 TIM1 4 路 PWM 与 BKIN（安全态：MOE=0，CCR3/CCR4=0，所有通道输出未使能）
 * @note 同时将 PB14 置低（预充旁路断开）；调用前需已调用 bsp_gpio_init()。
 */
void bsp_pwm_init(void);

/**
 * @brief 使能/禁止主输出（MOE）
 * @param enable 1=使能（先清 BIF 再置 MOE；调用方须已锁存 BKIN 故障），0=禁止（故障时硬件 BKIN 会自动清 MOE）
 */
void bsp_pwm_set_moe(uint8_t enable);

/**
 * @brief 设置逆变两路 50% 固定方波（CH1=50%，CH2 反相 180°）
 * @param enable 1=使能 CH1/CH2 输出（CCR=360），0=关闭并清零 CCR
 */
void bsp_pwm_set_inverter(uint8_t enable);

/**
 * @brief 写 Buck 占空比（CH3，PA10）
 * @param duty_q16 占空比 Q16（0..0.95×65536；0 = 关闭通道输出）
 * @note 中心对齐 PWM1 模式；CCR = duty × 720 / 65536。占空比 0 时关闭 CC3E。
 */
void bsp_pwm_set_buck(uint32_t duty_q16);

/**
 * @brief 写 Boost 占空比（CH4，PA11）
 * @param duty_q16 占空比 Q16（0..0.88×65536；0 = 关闭通道输出）
 */
void bsp_pwm_set_boost(uint32_t duty_q16);

/**
 * @brief 控制预充旁路 P-MOS（PB14，经 Q9 2N7002 反相）
 * @param on 1=旁路吸合（短接 NTC），0=断开
 */
void bsp_pwm_set_bypass(uint8_t on);

/**
 * @brief 查询并清除 TIM1 BKIN 硬件过流标志（BIF）
 * @return 1=发生过（读 TIM1->SR 的 BIF 后清除；同时硬件已清 MOE），0=无
 * @note 在 10kHz tick 中调用，用于把硬件过流锁存为 FAULT(HW_OCP)。
 */
uint8_t bsp_pwm_take_bkin_flag(void);

/**
 * @brief 紧急全关：清 MOE、关 CH1..CH4 输出使能、CCR1..4 清零（保留 CH2 反相极性位）
 * @note 故障回调/上电安全态使用；PB14 由调用方另行置 0。
 */
void bsp_pwm_safe_off(void);

#ifdef __cplusplus
}
#endif

#endif /* BSP_PWM_H */
