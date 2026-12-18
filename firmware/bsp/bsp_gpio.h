/**
 * @file bsp_gpio.h
 * @brief GPIO 板级接口：PB14 预充旁路、PC13 运行灯、PB0/PB1 按键、PB13 故障指示输入
 * @details 目标板：STM32F103C8T6 最小系统（Blue Pill）或同引脚兼容板；对应 docs/15 §1/§6。
 *          引脚：PB14 = 预充旁路 P-MOS（高=吸合）；PC13 = 运行 LED（Blue Pill 低有效）；
 *          PB0/PB1 = 按键（上拉输入，低有效；也可作 EC11 A/B）；PB13 = LM393 故障指示（上拉输入，低有效，可选）。
 */
#ifndef BSP_GPIO_H
#define BSP_GPIO_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @brief 初始化应用 GPIO（上电安全态：PB14=0 旁路断开、PC13 灯灭）
 * @note 必须在 bsp_pwm_init() 之前调用；本函数只配置 GPIOB/GPIOC，不依赖其他外设。
 */
void bsp_gpio_init(void);

/**
 * @brief 控制预充旁路 P-MOS（PB14，高=吸合旁路 NTC；经 2N7002 反相后驱动 P-MOS 栅极）
 * @param on 1=吸合（旁路），0=断开
 */
void bsp_gpio_set_bypass(uint8_t on);

/**
 * @brief 控制运行 LED（PC13）
 * @param on 1=点亮，0=熄灭（默认 Blue Pill PC13 低电平点亮，可用 BSP_LED_ACTIVE_LOW 覆盖）
 */
void bsp_gpio_set_run_led(uint8_t on);

/**
 * @brief 读取 PB13 故障指示输入（LM393 开漏，低=过流指示）
 * @return 1=故障指示有效（PB13 为低），0=无效
 * @note 仅供诊断/记录；BKIN 硬件封波仍由 TIM1 完成。
 */
uint8_t bsp_gpio_fault_in(void);

/**
 * @brief 读取按键 1（PB0，上拉输入，低=按下）
 * @return 1=按下，0=松开
 * @note 无软件消抖；调用方（主循环 1ms 任务）自行消抖/边沿检测。
 */
uint8_t bsp_gpio_key1_pressed(void);

/**
 * @brief 读取按键 2（PB1，上拉输入，低=按下）
 * @return 1=按下，0=松开
 */
uint8_t bsp_gpio_key2_pressed(void);

#ifdef __cplusplus
}
#endif

#endif /* BSP_GPIO_H */
