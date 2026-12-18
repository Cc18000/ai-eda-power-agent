/**
 * @file bsp_adc.c
 * @brief ADC1 4 通道 + DMA 循环采样与换算实现（STM32F103 HAL 库）
 * @details 通道顺序（规则组 Rank1..4）：IN0=Vout、IN1=Iout、IN4=Vbus、IN5=Vboost；
 *          DMA1_Channel1 半字循环写入 s_adc_buf[组×4+通道]。
 *          触发：TIM1_CC1（CH1 CCR1=360，中心对齐 20µs 周期内 CNT=360 出现 2 次
 *          ≈100kHz 触发）。注意这是固定相位触发，**不是**周期中点/纹波谷点；
 *          10kHz tick 取最近 5 组平均 = 50µs 窗；采样相位偏置列为 EVT 校准项
 *          （Iout 轻载 40–80mA 区偏差目标 ≤5–10mA，见 firmware/README.md）。
 *          DMA 句柄在 ADC 初始化前通过 __HAL_LINKDMA 链接到 s_hadc1.DMA_Handle，
 *          并使能 DMA1_Channel1_IRQn（抢占 2/子 0）；main.c 提供 DMA1_Channel1_IRQHandler。
 * @note 未在 ARM 工具链下编译验证（本机无 arm-none-eabi-gcc / HAL 包），详见 firmware/README.md。
 */
#include "stm32f1xx_hal.h"
#include "bsp_adc.h"
#include <string.h>

static ADC_HandleTypeDef s_hadc1;                 /**< ADC1 句柄 */
DMA_HandleTypeDef s_hdma_adc1;                    /**< DMA1_Channel1 句柄（非 static：main.c DMA IRQ 使用） */
static volatile uint16_t s_adc_buf[BSP_ADC_GROUPS * 4u]; /**< [组][通道] 半字缓冲（循环） */
static uint8_t s_adc_started = 0u;                /**< 1=DMA 采样已启动 */

uint32_t bsp_adc_scale(uint16_t raw, int32_t k_q16, int32_t o)
{
    int32_t v = (int32_t)((((int64_t)raw) * (int64_t)k_q16) >> 16) + o;
    return (v < 0) ? 0u : (uint32_t)v;
}

void bsp_adc_init(void)
{
    GPIO_InitTypeDef g;

    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_ADC1_CLK_ENABLE();
    __HAL_RCC_DMA1_CLK_ENABLE();

    /* PA0/PA1/PA4/PA5 模拟输入 */
    memset(&g, 0, sizeof(g));
    g.Pin = GPIO_PIN_0 | GPIO_PIN_1 | GPIO_PIN_4 | GPIO_PIN_5;
    g.Mode = GPIO_MODE_ANALOG;
    g.Pull = GPIO_NOPULL;
    HAL_GPIO_Init(GPIOA, &g);
    memset((void *)s_adc_buf, 0, sizeof(s_adc_buf));

    /* DMA1_Channel1：ADC1_DR → 内存，半字，循环 */
    memset(&s_hdma_adc1, 0, sizeof(s_hdma_adc1));
    s_hdma_adc1.Instance = DMA1_Channel1;
    s_hdma_adc1.Init.Direction = DMA_PERIPH_TO_MEMORY;
    s_hdma_adc1.Init.PeriphInc = DMA_PINC_DISABLE;
    s_hdma_adc1.Init.MemInc = DMA_MINC_ENABLE;
    s_hdma_adc1.Init.PeriphDataAlignment = DMA_PDATAALIGN_HALFWORD;
    s_hdma_adc1.Init.MemDataAlignment = DMA_MDATAALIGN_HALFWORD;
    s_hdma_adc1.Init.Mode = DMA_CIRCULAR;
    s_hdma_adc1.Init.Priority = DMA_PRIORITY_HIGH;
    if (HAL_DMA_Init(&s_hdma_adc1) != HAL_OK) {
        s_adc_started = 0u;
        return;
    }
    /* DMA1_Channel1 中断：HAL_ADC_Start_DMA 内部走 HAL_DMA_Start_IT 会打开 TC/HT/TE */
    HAL_NVIC_SetPriority(DMA1_Channel1_IRQn, 2u, 0u);
    HAL_NVIC_EnableIRQ(DMA1_Channel1_IRQn);

    /* ADC1：扫描 4 通道，单次序列（每触发一轮），外部触发 TIM1_CC1，右对齐 */
    memset(&s_hadc1, 0, sizeof(s_hadc1));
    s_hadc1.Instance = ADC1;
    s_hadc1.Init.ScanConvMode = ADC_SCAN_ENABLE;
    s_hadc1.Init.ContinuousConvMode = DISABLE;
    s_hadc1.Init.DiscontinuousConvMode = DISABLE;
    s_hadc1.Init.NbrOfDiscConversion = 0u;
    s_hadc1.Init.ExternalTrigConv = ADC_EXTERNALTRIGCONV_T1_CC1;
    s_hadc1.Init.DataAlign = ADC_DATAALIGN_RIGHT;
    /* 关键：HAL_ADC_Start_DMA 第一步即访问 hadc->DMA_Handle，必须先链接非空句柄 */
    __HAL_LINKDMA(&s_hadc1, DMA_Handle, s_hdma_adc1);
    if (s_hadc1.DMA_Handle == NULL) {
        s_adc_started = 0u;
        return;
    }
    if (HAL_ADC_Init(&s_hadc1) != HAL_OK) {
        s_adc_started = 0u;
        return;
    }

    /* 规则组 4 个 Rank，采样时间 7.5 周期（(7.5+12.5)/12MHz = 1.67µs/通道） */
    ADC_RegularChannelConfig(&s_hadc1, ADC_CHANNEL_0, ADC_REGULAR_RANK_1, ADC_SAMPLETIME_7CYCLES_5);
    ADC_RegularChannelConfig(&s_hadc1, ADC_CHANNEL_1, ADC_REGULAR_RANK_2, ADC_SAMPLETIME_7CYCLES_5);
    ADC_RegularChannelConfig(&s_hadc1, ADC_CHANNEL_4, ADC_REGULAR_RANK_3, ADC_SAMPLETIME_7CYCLES_5);
    ADC_RegularChannelConfig(&s_hadc1, ADC_CHANNEL_5, ADC_REGULAR_RANK_4, ADC_SAMPLETIME_7CYCLES_5);

    (void)HAL_ADCEx_Calibration_Start(&s_hadc1);

    /* 启动 DMA 循环采样（长度单位：半字个数 = 4×20 = 80；uint32 指针仅为接口类型） */
    if (s_hadc1.DMA_Handle == NULL) {
        s_adc_started = 0u;
        return;
    }
    if (HAL_ADC_Start_DMA(&s_hadc1, (uint32_t *)(void *)s_adc_buf, BSP_ADC_GROUPS * 4u) == HAL_OK) {
        s_adc_started = 1u;
    }
}

void bsp_adc_read_avg(bsp_adc_raw_t *avg)
{
    uint32_t total;
    uint32_t rem;
    uint32_t wr;
    uint32_t grp;
    uint32_t sum[4] = {0u, 0u, 0u, 0u};
    uint32_t k;

    if (!avg) return;
    memset(avg, 0, sizeof(*avg));
    if (s_adc_started == 0u) return;

    total = BSP_ADC_GROUPS * 4u;
    /* CNDTR 为剩余传输个数；写指针 = total - CNDTR（循环索引） */
    rem = (uint32_t)DMA1_Channel1->CNDTR;
    if (rem > total) rem = total;
    wr = total - rem;
    grp = wr / 4u;   /* 已写完整组数（0..20，20 等价 0） */

    /* 取最近 5 个完整组（可能跨环形回绕） */
    for (k = 0u; k < BSP_ADC_AVG_GROUPS; k++) {
        uint32_t g = (grp + BSP_ADC_GROUPS - 1u - k) % BSP_ADC_GROUPS;
        const volatile uint16_t *p = &s_adc_buf[g * 4u];
        sum[0] += (uint32_t)p[0];
        sum[1] += (uint32_t)p[1];
        sum[2] += (uint32_t)p[2];
        sum[3] += (uint32_t)p[3];
    }

    avg->vout = (uint16_t)(sum[0] / BSP_ADC_AVG_GROUPS);
    avg->iout = (uint16_t)(sum[1] / BSP_ADC_AVG_GROUPS);
    avg->vbus = (uint16_t)(sum[2] / BSP_ADC_AVG_GROUPS);
    avg->vboost = (uint16_t)(sum[3] / BSP_ADC_AVG_GROUPS);
}

void bsp_adc_convert(const bsp_adc_raw_t *raw, bsp_adc_meas_t *m)
{
    if (!raw || !m) return;
    m->vout_mv = bsp_adc_scale(raw->vout, ADC_K_VOUT_Q16, ADC_O_VOUT_MV);
    m->iout_ma = bsp_adc_scale(raw->iout, ADC_K_IOUT_Q16, ADC_O_IOUT_MA);
    m->vbus_mv = bsp_adc_scale(raw->vbus, ADC_K_VBUS_Q16, ADC_O_VBUS_MV);
    m->vboost_mv = bsp_adc_scale(raw->vboost, ADC_K_VBOOST_Q16, ADC_O_VBOOST_MV);
}
