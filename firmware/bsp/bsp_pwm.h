/**
 * @file bsp_pwm.h
 * @brief TIM1 四路 PWM + BKIN 与预充旁路控制（骨架，待实现）
 * @details 定时器配置（docs/15 §1）：
 *          - TIM1 中心对齐，PSC=0，ARR=719 → 50kHz；CH1/CH2=逆变（固定 50%，CH2 反相），
 *            CH3=Buck（PA10→IR2110 HIN），CH4=Boost（PA11→TC4427）；BKIN=PB12 低有效；
 *          - 死区由 IR2104 内部 520ns 提供，TIM1 不启用死区；
 *          - MOE=0 时 4 路输出高阻，由外部 10k 下拉保证安全态。
 */
#ifndef BSP_PWM_H
#define BSP_PWM_H

#include <stdint.h>

/**
 * @brief 初始化 TIM1 4 路 PWM 与 BKIN（安全态：MOE=0，CCR3/CCR4=0）
 * @note 同时将 PB14 置低（预充旁路断开）并初始化下拉。
 */
void bsp_pwm_init(void);

/**
 * @brief 使能/禁止主输出（MOE）
 * @param enable 1=使能，0=禁止（故障时硬件 BKIN 会自动清 MOE）
 */
void bsp_pwm_set_moe(uint8_t enable);

/**
 * @brief 设置逆变两路 50% 固定方波（CH1=50%，CH2 反相）
 * @param enable 1=使能，0=关闭
 */
void bsp_pwm_set_inverter(uint8_t enable);

/**
 * @brief 写 Buck 占空比（CH3）
 * @param duty_q16 占空比 Q16（0..0.95×65536）
 */
void bsp_pwm_set_buck(uint32_t duty_q16);

/**
 * @brief 写 Boost 占空比（CH4）
 * @param duty_q16 占空比 Q16（0..0.88×65536）
 */
void bsp_pwm_set_boost(uint32_t duty_q16);

/**
 * @brief 控制预充旁路 P-MOS（PB14，经 Q9 2N7002 反相）
 * @param on 1=旁路吸合（短接 NTC），0=断开
 */
void bsp_pwm_set_bypass(uint8_t on);

/**
 * @brief 查询是否发生 BKIN 硬件过流

 * @return 1=发生过（读 TIM1 的 BRK 标志后清除），0=无
 */
uint8_t bsp_pwm_take_bkin_flag(void);

#endif /* BSP_PWM_H */
