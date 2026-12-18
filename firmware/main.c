/**
 * @file main.c
 * @brief 24V 数控电源固件入口（STM32F103C8T6，72MHz，HAL 库）
 * @details 上电顺序（docs/15 §6/§7）：
 *          1) HAL_Init + 72MHz 时钟（HSE 8MHz ×9，APB1 36MHz，APB2 72MHz，ADC 12MHz）；
 *          2) 安全态优先：bsp_gpio_init()（PB14=0）→ bsp_pwm_init()（MOE=0、全通道关闭）；
 *          3) 外设：ADC1+DMA、USART2、OLED(I2C1)、TIM2 10kHz 中断（优先级 1）；
 *          4) app_control_init() 注入逻辑与 BSP 回调（状态=INIT）；app_cmd_init()；
 *          5) 主循环（1ms 节拍，HAL_GetTick）：喂狗、串口命令行、按键、OLED 5Hz、CSV 遥测。
 *          TIM2 更新中断 → HAL_TIM_PeriodElapsedCallback → app_control_tick_10k()：
 *          读 ADC 5 组平均 → 换算 → 保护/状态机/环路 → 回调写 TIM1 CCR/MOE/PB14。
 * @note 本工程缺 STM32CubeF1 HAL 包 + 启动文件/链接脚本 + ARM 工具链，尚未实际编译验证；
 *       需在 CubeMX/Keil 工程中补入 stm32f1xx_hal_conf.h、startup_stm32f103xb.s、链接脚本与
 *       驱动源（hal.c/hal_cortex.c/hal_rcc.c/hal_gpio.c/hal_tim.c/hal_adc.c/hal_dma.c/
 *       hal_uart.c/hal_i2c.c/hal_iwdg.c/hal_cortex.c 等），详见 firmware/README.md。
 */
#include "stm32f1xx_hal.h"
#include "app_control.h"
#include "app_logic.h"
#include "app_cmd.h"
#include "bsp_pwm.h"
#include "bsp_adc.h"
#include "bsp_gpio.h"
#include "bsp_oled.h"
#include "bsp_uart.h"

static app_ctx_t g_app;                 /**< 应用单例（TIM2 中断与主循环共享） */
static TIM_HandleTypeDef s_htim2;       /**< TIM2：10kHz 控制节拍 */
static IWDG_HandleTypeDef s_hiwdg;      /**< 独立看门狗（约 200ms） */
extern DMA_HandleTypeDef s_hdma_adc1;   /**< bsp_adc.c 中的 ADC1 DMA 句柄（E5-27 DMA IRQ） */

static void SystemClock_Config(void);
static void TIM2_10kHz_Init(void);
static void IWDG_Init(void);
static void Error_Handler(void);

/**
 * @brief 系统时钟：HSE 8MHz × PLL9 = 72MHz；APB1=/2(36MHz)、APB2=/1(72MHz)、ADC=PCLK2/6(12MHz)
 * @note Flash 等待周期 2（>48MHz 必须）；ADC 12MHz ≤ 14MHz 上限。
 */
static void SystemClock_Config(void)
{
    RCC_OscInitTypeDef osc;
    RCC_ClkInitTypeDef clk;

    __HAL_RCC_AFIO_CLK_ENABLE();
    __HAL_RCC_PWR_CLK_ENABLE();

    osc.OscillatorType = RCC_OSCILLATORTYPE_HSE;
    osc.HSEState = RCC_HSE_ON;
    osc.HSEPredivValue = RCC_HSE_PREDIV_DIV1;
    osc.HSIState = RCC_HSI_ON;
    osc.PLL.PLLState = RCC_PLL_ON;
    osc.PLL.PLLSource = RCC_PLLSOURCE_HSE;
    osc.PLL.PLLMUL = RCC_PLL_MUL9;
    if (HAL_RCC_OscConfig(&osc) != HAL_OK) Error_Handler();

    clk.ClockType = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK |
                    RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;
    clk.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
    clk.AHBCLKDivider = RCC_SYSCLK_DIV1;
    clk.APB1CLKDivider = RCC_HCLK_DIV2;    /* APB1 = 36MHz（USART2 等） */
    clk.APB2CLKDivider = RCC_HCLK_DIV1;    /* APB2 = 72MHz（TIM1/ADC1） */
    if (HAL_RCC_ClockConfig(&clk, FLASH_LATENCY_2) != HAL_OK) Error_Handler();

    /* ADC 时钟 = PCLK2/6 = 12MHz（≤14MHz）；HAL_RCC_ClockConfig 会按系统时钟重算该分频，
     * 若所用 HAL 版本的 SetSysClock 未设置 ADC 分频，此处在 SystemClock_Config 末尾显式配置 */
    __HAL_RCC_ADC_CONFIG(RCC_ADCPCLK2_DIV6);
}

/**
 * @brief TIM2 10kHz 更新中断（PSC=0，ARR=7199，72MHz/7200）
 * @note 抢占优先级 1（高于 USART2=3 与 SysTick）；回调中执行 app_control_tick_10k。
 */
static void TIM2_10kHz_Init(void)
{
    __HAL_RCC_TIM2_CLK_ENABLE();

    s_htim2.Instance = TIM2;
    s_htim2.Init.Prescaler = 0u;
    s_htim2.Init.CounterMode = TIM_COUNTERMODE_UP;
    s_htim2.Init.Period = 7199u;       /* 72MHz / 7200 = 10kHz（Ts=100us） */
    s_htim2.Init.ClockDivision = TIM_CLOCKDIVISION_DIV1;
    s_htim2.Init.AutoReloadPreload = TIM_AUTORELOAD_PRELOAD_ENABLE;
    if (HAL_TIM_Base_Init(&s_htim2) != HAL_OK) Error_Handler();

    HAL_NVIC_SetPriority(TIM2_IRQn, 1u, 0u);
    HAL_NVIC_EnableIRQ(TIM2_IRQn);
    if (HAL_TIM_Base_Start_IT(&s_htim2) != HAL_OK) Error_Handler();
}

/**
 * @brief 独立看门狗：LSI 40kHz / 4 = 10kHz，重装 2000 → 约 200ms 超时
 * @note 主循环 1ms 节拍喂狗；初始化后不可关闭，调试时注意断点停留 >200ms 会复位。
 */
static void IWDG_Init(void)
{
    s_hiwdg.Instance = IWDG;
    s_hiwdg.Init.Prescaler = IWDG_PRESCALER_4;
    s_hiwdg.Init.Reload = 2000u;
    if (HAL_IWDG_Init(&s_hiwdg) != HAL_OK) Error_Handler();
}

int main(void)
{
    uint32_t last_ms;
    uint32_t oled_last_ms;
    uint8_t key1_prev = 0u;
    uint8_t key2_prev = 0u;

    HAL_Init();
    HAL_NVIC_SetPriorityGrouping(NVIC_PRIORITYGROUP_4);
    SystemClock_Config();

    /* ---- 上电安全态优先：先 GPIO（PB14=0）再 TIM1（MOE=0 全关） ---- */
    bsp_gpio_init();
    bsp_pwm_init();

    /* ---- 其余外设 ---- */
    bsp_adc_init();
    bsp_uart_init();
    bsp_oled_init();

    /* ---- 应用/命令初始化（先于 TIM2 启动，避免中断访问未初始化上下文） ----
     * 默认设定 12.0V/0.50A/65.0V，状态 INIT；app_control_init 内再次强制 PB14=0/MOE=0 */
    app_control_init(&g_app);
    app_cmd_init();
    TIM2_10kHz_Init();

    /* ---- 看门狗最后启动（此后主循环必须 200ms 内喂狗） ---- */
    IWDG_Init();

    last_ms = HAL_GetTick();
    oled_last_ms = 0u;

    while (1) {
        uint32_t now = HAL_GetTick();
        if ((uint32_t)(now - last_ms) >= 1u) {
            uint32_t loops;
            last_ms = now;
            HAL_IWDG_Refresh(&s_hiwdg);

            /* 1) 串口命令行：每 1ms 最多处理 4 行，防阻塞 */
            for (loops = 0u; loops < 4u; loops++) {
                char line[64];
                if (!bsp_uart_getline(line, (uint16_t)sizeof(line))) break;
                app_cmd_handle_line(&g_app, line);
            }

            /* 2) 按键（1ms 采样，简单边沿；未做长消抖，机械抖动 <10ms 可容忍） */
            {
                uint8_t k1 = bsp_gpio_key1_pressed();
                uint8_t k2 = bsp_gpio_key2_pressed();
                if (k1 && !key1_prev) {
                    if (g_app.state == APP_ST_STANDBY) app_control_request_out_on(&g_app);
                    else if (g_app.state == APP_ST_RUN) app_control_request_out_off(&g_app);
                }
                if (k2 && !key2_prev) {
                    app_control_reset(&g_app);
                }
                key1_prev = k1;
                key2_prev = k2;
            }

            /* 3) CSV 遥测节拍（默认关闭；"CSV ON" 后 10Hz） */
            app_cmd_task(&g_app, now);
        }

        /* 4) OLED 5Hz 刷新（I2C 失败只计数不阻塞；主循环上下文） */
        if ((uint32_t)(now - oled_last_ms) >= 200u) {
            char lines[4][24];
            oled_last_ms = now;
            app_logic_format_oled(&g_app.logic, &g_app.in, lines);
            bsp_oled_show_lines(lines);
        }
    }
}

/** @brief 致命错误：关中断并停留（等待看门狗复位） */
static void Error_Handler(void)
{
    __disable_irq();
    while (1) {
    }
}

/** @brief SysTick 中断：HAL 1ms 时基 */
void SysTick_Handler(void)
{
    HAL_IncTick();
}

/** @brief TIM2 中断：转 HAL 定时器中断处理（更新事件 → HAL_TIM_PeriodElapsedCallback） */
void TIM2_IRQHandler(void)
{
    HAL_TIM_IRQHandler(&s_htim2);
}

/** @brief USART2 中断：转 bsp_uart */
void USART2_IRQHandler(void)
{
    bsp_uart_irq_handler();
}

/** @brief DMA1_Channel1 中断：ADC1 循环采样 DMA（TC/HT/TE）转 HAL 处理（E5-27） */
void DMA1_Channel1_IRQHandler(void)
{
    HAL_DMA_IRQHandler(&s_hdma_adc1);
}

/**
 * @brief HAL 定时器周期回调：TIM2 更新 → 10kHz 控制主中断
 * @param htim HAL 定时器句柄
 * @note 该函数在 TIM2 中断上下文执行；app_control_tick_10k 内禁止浮点/printf（已满足）。
 */
void HAL_TIM_PeriodElapsedCallback(TIM_HandleTypeDef *htim)
{
    if (htim->Instance == TIM2) {
        app_control_tick_10k(&g_app);
    }
}
