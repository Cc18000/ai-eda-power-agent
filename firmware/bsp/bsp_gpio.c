/**
 * @file bsp_gpio.c
 * @brief GPIO 板级实现（STM32F103 HAL 库：HAL_GPIO_Init / HAL_GPIO_WritePin）
 * @details 上电安全顺序：PB14 先写 0 再配置为推挽输出，保证预充旁路 MOS 断开；
 *          PC13 先置"灭"电平再配置输出。PB0/PB1/PB13 为上拉输入。
 * @note 未在 ARM 工具链下编译验证（本机无 arm-none-eabi-gcc / HAL 包），详见 firmware/README.md。
 */
#include "stm32f1xx_hal.h"
#include "bsp_gpio.h"
#include <string.h>

/** @brief PC13 运行灯低电平点亮（Blue Pill）；其他板卡用 -DBSP_LED_ACTIVE_LOW=0 覆盖 */
#ifndef BSP_LED_ACTIVE_LOW
#define BSP_LED_ACTIVE_LOW 1
#endif

#define BSP_LED_PORT GPIOC
#define BSP_LED_PIN GPIO_PIN_13
#define BSP_KEY1_PIN GPIO_PIN_0   /**< PB0 */
#define BSP_KEY2_PIN GPIO_PIN_1   /**< PB1 */
#define BSP_FLTIN_PIN GPIO_PIN_13 /**< PB13 */

void bsp_gpio_init(void)
{
    GPIO_InitTypeDef g;

    __HAL_RCC_GPIOB_CLK_ENABLE();
    __HAL_RCC_GPIOC_CLK_ENABLE();

    /* 1) 旁路引脚 PB14：先写安全电平 0，再设为推挽输出 */
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_14, GPIO_PIN_RESET);
    memset(&g, 0, sizeof(g));
    g.Pin = GPIO_PIN_14;
    g.Mode = GPIO_MODE_OUTPUT_PP;
    g.Pull = GPIO_NOPULL;
    g.Speed = GPIO_SPEED_FREQ_LOW;
    HAL_GPIO_Init(GPIOB, &g);

    /* 2) 运行灯 PC13：先置灭，再设推挽输出 */
    HAL_GPIO_WritePin(BSP_LED_PORT, BSP_LED_PIN,
                      (BSP_LED_ACTIVE_LOW != 0) ? GPIO_PIN_SET : GPIO_PIN_RESET);
    memset(&g, 0, sizeof(g));
    g.Pin = BSP_LED_PIN;
    g.Mode = GPIO_MODE_OUTPUT_PP;
    g.Pull = GPIO_NOPULL;
    g.Speed = GPIO_SPEED_FREQ_LOW;
    HAL_GPIO_Init(BSP_LED_PORT, &g);

    /* 3) 按键 PB0/PB1 与故障输入 PB13：上拉输入 */
    memset(&g, 0, sizeof(g));
    g.Pin = BSP_KEY1_PIN | BSP_KEY2_PIN | BSP_FLTIN_PIN;
    g.Mode = GPIO_MODE_INPUT;
    g.Pull = GPIO_PULLUP;
    HAL_GPIO_Init(GPIOB, &g);
}

void bsp_gpio_set_bypass(uint8_t on)
{
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_14, (on != 0u) ? GPIO_PIN_SET : GPIO_PIN_RESET);
}

void bsp_gpio_set_run_led(uint8_t on)
{
#if BSP_LED_ACTIVE_LOW
    HAL_GPIO_WritePin(BSP_LED_PORT, BSP_LED_PIN, (on != 0u) ? GPIO_PIN_RESET : GPIO_PIN_SET);
#else
    HAL_GPIO_WritePin(BSP_LED_PORT, BSP_LED_PIN, (on != 0u) ? GPIO_PIN_SET : GPIO_PIN_RESET);
#endif
}

uint8_t bsp_gpio_fault_in(void)
{
    return (HAL_GPIO_ReadPin(GPIOB, BSP_FLTIN_PIN) == GPIO_PIN_RESET) ? 1u : 0u;
}

uint8_t bsp_gpio_key1_pressed(void)
{
    return (HAL_GPIO_ReadPin(GPIOB, BSP_KEY1_PIN) == GPIO_PIN_RESET) ? 1u : 0u;
}

uint8_t bsp_gpio_key2_pressed(void)
{
    return (HAL_GPIO_ReadPin(GPIOB, BSP_KEY2_PIN) == GPIO_PIN_RESET) ? 1u : 0u;
}
