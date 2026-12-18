/**
 * @file bsp_pwm.c
 * @brief TIM1 四路 PWM + BKIN 实现（STM32F103，HAL 时钟/GPIO + RM0008 寄存器直写）
 * @details 直接写 TIM1 寄存器（CCMR/CCER/BDTR/CCRx）以便：
 *          1) 上电强制 MOE=0、所有 CCxE=0（安全态），不依赖 HAL 库内部对 MOE 的操作；
 *          2) 10kHz 中断内写 CCR/CCER 仅数条指令，满足 ≤35us ISR 预算。
 *          寄存器位定义见 RM0008 TIM1 章节与 CMSIS 头 stm32f103xb.h。
 * @note 未在 ARM 工具链下编译验证（本机无 arm-none-eabi-gcc / HAL 包），详见 firmware/README.md。
 */
#include "stm32f1xx_hal.h"
#include "bsp_pwm.h"
#include "bsp_gpio.h"

#define BSP_PWM_ARR        719u   /**< 中心对齐：72MHz/(2×720) = 50kHz */
#define BSP_PWM_HALF_CCR   360u   /**< 50% 占空比（360/720） */

/* CCER 位（RM0008 §15.4.9） */
#define BSP_CCER_CC1E      (1u << 0)
#define BSP_CCER_CC1P      (1u << 1)
#define BSP_CCER_CC2E      (1u << 4)
#define BSP_CCER_CC2P      (1u << 5)
#define BSP_CCER_CC3E      (1u << 8)
#define BSP_CCER_CC3P      (1u << 9)
#define BSP_CCER_CC4E      (1u << 12)
#define BSP_CCER_CC4P      (1u << 13)

/* CCMR1/2：OCxM=110（PWM 模式 1）+ OCxPE 预装载；CCxS=00（输出） */
#define BSP_CCMR1_PWM12    ((6u << 4) | (1u << 3) | (6u << 12) | (1u << 11))
#define BSP_CCMR2_PWM34    ((6u << 4) | (1u << 3) | (6u << 12) | (1u << 11))

/* CR1：CMS=11（中心对齐模式 3）+ ARPE（自动重载预装载）+ CEN */
#define BSP_CR1_INIT       (TIM_CR1_CMS_0 | TIM_CR1_CMS_1 | TIM_CR1_ARPE | TIM_CR1_CEN)

/** @brief 占空比 Q16 → CCR（0..ARR） */
static uint32_t duty_to_ccr(uint32_t duty_q16)
{
    uint32_t ccr;
    if (duty_q16 >= 65536u) return BSP_PWM_ARR;
    ccr = (uint32_t)(((uint64_t)duty_q16 * (uint64_t)(BSP_PWM_ARR + 1u)) >> 16);
    if (ccr > BSP_PWM_ARR) ccr = BSP_PWM_ARR;
    return ccr;
}

void bsp_pwm_init(void)
{
    GPIO_InitTypeDef g;

    __HAL_RCC_TIM1_CLK_ENABLE();
    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_GPIOB_CLK_ENABLE();

    /* PA8..PA11：TIM1 CH1..CH4 复用推挽输出（高速） */
    g.Pin = GPIO_PIN_8 | GPIO_PIN_9 | GPIO_PIN_10 | GPIO_PIN_11;
    g.Mode = GPIO_MODE_AF_PP;
    g.Pull = GPIO_NOPULL;
    g.Speed = GPIO_SPEED_FREQ_HIGH;
    HAL_GPIO_Init(GPIOA, &g);

    /* PB12：TIM1_BKIN 输入（LM393 开漏 + 外部 10k 上拉），浮空输入即可 */
    g.Pin = GPIO_PIN_12;
    g.Mode = GPIO_MODE_INPUT;
    g.Pull = GPIO_NOPULL;
    HAL_GPIO_Init(GPIOB, &g);

    /* ---- 1) 强制安全态：MOE=0、无通道使能、CCR=0 ---- */
    TIM1->BDTR = 0u;
    TIM1->CCER = 0u;
    TIM1->CCR1 = 0u;
    TIM1->CCR2 = 0u;
    TIM1->CCR3 = 0u;
    TIM1->CCR4 = 0u;

    /* ---- 2) 时基：中心对齐 50kHz ---- */
    TIM1->CR1 = 0u;                       /* 先停计数器并保持 CMS/DIR=0 再配置 */
    TIM1->PSC = 0u;
    TIM1->ARR = BSP_PWM_ARR;
    TIM1->RCR = 0u;

    /* ---- 3) 通道模式：四路 PWM1 + 预装载 ---- */
    TIM1->CCMR1 = BSP_CCMR1_PWM12;
    TIM1->CCMR2 = BSP_CCMR2_PWM34;

    /* ---- 4) 输出极性：CH2 反相（CC2P=1）得互补 180° 方波；所有 CCxE=0（由使能函数打开） ---- */
    TIM1->CCER = BSP_CCER_CC2P;

    /* ---- 5) 刹车/死区：BKE=1、BKP=0（低有效）、AOE=0（故障后保持封波）、DTG=0（外部死区）、MOE=0 ---- */
    TIM1->BDTR = TIM_BDTR_BKE;

    /* ---- 6) 载入影子寄存器并启动计数器（输出仍由 MOE=0 封锁） ---- */
    TIM1->EGR = TIM_EGR_UG;
    TIM1->SR = 0u;                        /* 清更新/刹车等标志（rc_w0 写 0 清） */
    TIM1->CR1 = BSP_CR1_INIT;

    /* 预充旁路安全态：PB14=0（断开） */
    bsp_gpio_set_bypass(0u);
}

void bsp_pwm_set_moe(uint8_t enable)
{
    if (enable != 0u) {
        /* 清 BIF（rc_w0）：BKIN 触发后 BIF 保持置位，清零后才允许重新置 MOE；
         * 调用方（app_logic）已在本拍先锁存 FAULT，复位流程后才可能走到这里 */
        TIM1->SR = (uint32_t)(~TIM_SR_BIF);
        TIM1->BDTR |= TIM_BDTR_MOE;
    } else {
        TIM1->BDTR &= (uint32_t)(~TIM_BDTR_MOE);
    }
}

void bsp_pwm_set_inverter(uint8_t enable)
{
    if (enable != 0u) {
        TIM1->CCR1 = BSP_PWM_HALF_CCR;
        TIM1->CCR2 = BSP_PWM_HALF_CCR;
        /* CH1 高有效 + CH2 反相 */
        TIM1->CCER = (TIM1->CCER & ~(BSP_CCER_CC1E | BSP_CCER_CC2E | BSP_CCER_CC1P | BSP_CCER_CC2P)) |
                     BSP_CCER_CC2P | BSP_CCER_CC1E | BSP_CCER_CC2E;
    } else {
        TIM1->CCER &= ~(BSP_CCER_CC1E | BSP_CCER_CC2E);
        TIM1->CCR1 = 0u;
        TIM1->CCR2 = 0u;
    }
}

void bsp_pwm_set_buck(uint32_t duty_q16)
{
    uint32_t ccr = duty_to_ccr(duty_q16);
    if (ccr == 0u) {
        TIM1->CCR3 = 0u;
        TIM1->CCER &= ~BSP_CCER_CC3E;     /* 关闭通道：IR2110 HIN 由 10k 下拉 -> Buck 关断 */
    } else {
        TIM1->CCR3 = ccr;
        TIM1->CCER |= BSP_CCER_CC3E;
    }
}

void bsp_pwm_set_boost(uint32_t duty_q16)
{
    uint32_t ccr = duty_to_ccr(duty_q16);
    if (ccr == 0u) {
        TIM1->CCR4 = 0u;
        TIM1->CCER &= ~BSP_CCER_CC4E;     /* 关闭通道：TC4427 输入 10k 下拉 -> Boost 关断 */
    } else {
        TIM1->CCR4 = ccr;
        TIM1->CCER |= BSP_CCER_CC4E;
    }
}

void bsp_pwm_set_bypass(uint8_t on)
{
    bsp_gpio_set_bypass((on != 0u) ? 1u : 0u);
}

uint8_t bsp_pwm_take_bkin_flag(void)
{
    uint8_t f = ((TIM1->SR & TIM_SR_BIF) != 0u) ? 1u : 0u;
    if (f != 0u) {
        TIM1->SR = (uint32_t)(~TIM_SR_BIF);   /* BIF 为 rc_w0：写 0 清标志 */
    }
    return f;
}

void bsp_pwm_safe_off(void)
{
    TIM1->BDTR &= (uint32_t)(~TIM_BDTR_MOE);
    TIM1->CCER &= ~(BSP_CCER_CC1E | BSP_CCER_CC2E | BSP_CCER_CC3E | BSP_CCER_CC4E);
    TIM1->CCR1 = 0u;
    TIM1->CCR2 = 0u;
    TIM1->CCR3 = 0u;
    TIM1->CCR4 = 0u;
}
