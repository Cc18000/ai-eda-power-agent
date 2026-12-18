/**
 * @file hal_stub.c
 * @brief 非真实 HAL：仅用于主机链接测试（bsp_adc/bsp_uart/bsp_pwm/bsp_gpio/app_control/app_cmd）
 * @note 这些实现不模拟外设时序/中断，只提供寄存器后备存储与调用跟踪；
 *       不能替代真实 STM32CubeF1 HAL + ARM 编译 + 上板验证（见 firmware/README.md）。
 */
#include "stm32f1xx_hal.h"
#include <string.h>

static GPIO_TypeDef s_gpioa, s_gpiob, s_gpioc;
static TIM_TypeDef s_tim1, s_tim2;
static ADC_TypeDef s_adc1;
static DMA_Channel_TypeDef s_dma1_ch1;
static USART_TypeDef s_usart2;
static I2C_TypeDef s_i2c1;
static IWDG_TypeDef s_iwdg;

GPIO_TypeDef *GPIOA = &s_gpioa, *GPIOB = &s_gpiob, *GPIOC = &s_gpioc;
TIM_TypeDef *TIM1 = &s_tim1, *TIM2 = &s_tim2;
ADC_TypeDef *ADC1 = &s_adc1;
DMA_Channel_TypeDef *DMA1_Channel1 = &s_dma1_ch1;
USART_TypeDef *USART2 = &s_usart2;
I2C_TypeDef *I2C1 = &s_i2c1;
IWDG_TypeDef *IWDG = &s_iwdg;

/* 测试观察钩子（tools/test/test_bsp_logic.c 使用） */
DMA_HandleTypeDef *g_stub_dma_last = NULL;
int g_stub_adc_dma_null = 0;
int g_stub_adc_dma_mismatch = 0;
int g_stub_adc_start_calls = 0;
int g_stub_adc_start_ok = 0;
int g_stub_nvic_enabled[64];
uint32_t g_stub_nvic_prio[64];
int g_stub_dma_irq_calls = 0;
int g_stub_pb13_low = 0;
int g_stub_pb14 = 0;
int g_stub_uart_tx_len = 0;
char g_stub_uart_tx_buf[2048];
static uint32_t s_tick = 0;

HAL_StatusTypeDef HAL_Init(void) { return HAL_OK; }
uint32_t HAL_GetTick(void) { return s_tick; }
void HAL_IncTick(void) { s_tick++; }
void HAL_NVIC_SetPriorityGrouping(uint32_t g) { (void)g; }
void HAL_NVIC_SetPriority(IRQn_Type irq, uint32_t p, uint32_t s)
{
    (void)s;
    if ((int)irq >= 0 && (int)irq < 64) g_stub_nvic_prio[(int)irq] = p;
}
void HAL_NVIC_EnableIRQ(IRQn_Type irq)
{
    if ((int)irq >= 0 && (int)irq < 64) g_stub_nvic_enabled[(int)irq] = 1;
}
HAL_StatusTypeDef HAL_RCC_OscConfig(RCC_OscInitTypeDef *o) { (void)o; return HAL_OK; }
HAL_StatusTypeDef HAL_RCC_ClockConfig(RCC_ClkInitTypeDef *c, uint32_t lat) { (void)c; (void)lat; return HAL_OK; }
void HAL_GPIO_Init(GPIO_TypeDef *port, GPIO_InitTypeDef *init) { (void)port; (void)init; }
void HAL_GPIO_WritePin(GPIO_TypeDef *port, uint16_t pin, int state)
{
    if (port == GPIOB && pin == GPIO_PIN_14) g_stub_pb14 = state;
}
int HAL_GPIO_ReadPin(GPIO_TypeDef *port, uint16_t pin)
{
    if (port == GPIOB && pin == GPIO_PIN_13) return g_stub_pb13_low ? GPIO_PIN_RESET : GPIO_PIN_SET;
    return GPIO_PIN_SET;   /* 按键/故障默认高（未按下/无故障） */
}
HAL_StatusTypeDef HAL_TIM_Base_Init(TIM_HandleTypeDef *h) { (void)h; return HAL_OK; }
HAL_StatusTypeDef HAL_TIM_Base_Start_IT(TIM_HandleTypeDef *h) { (void)h; return HAL_OK; }
void HAL_TIM_IRQHandler(TIM_HandleTypeDef *h) { (void)h; }
HAL_StatusTypeDef HAL_ADC_Init(ADC_HandleTypeDef *h) { (void)h; return HAL_OK; }
HAL_StatusTypeDef HAL_ADC_Start_DMA(ADC_HandleTypeDef *h, uint32_t *p, uint32_t len)
{
    (void)p; (void)len;
    g_stub_adc_start_calls++;
    if (h == NULL || h->DMA_Handle == NULL) {
        g_stub_adc_dma_null++;
        return HAL_ERROR;
    }
    if (h->DMA_Handle != g_stub_dma_last) {
        g_stub_adc_dma_mismatch++;
        return HAL_ERROR;
    }
    g_stub_adc_start_ok++;
    return HAL_OK;
}
HAL_StatusTypeDef HAL_ADCEx_Calibration_Start(ADC_HandleTypeDef *h) { (void)h; return HAL_OK; }
void ADC_RegularChannelConfig(ADC_HandleTypeDef *h, uint32_t ch, uint32_t rank, uint32_t st)
{
    (void)h; (void)ch; (void)rank; (void)st;
}
HAL_StatusTypeDef HAL_DMA_Init(DMA_HandleTypeDef *h)
{
    if (h == NULL) return HAL_ERROR;
    g_stub_dma_last = h;
    if (h->Instance != NULL) h->Instance->CNDTR = 80u;   /* 20 组×4 通道 */
    return HAL_OK;
}
void HAL_DMA_IRQHandler(DMA_HandleTypeDef *h) { (void)h; g_stub_dma_irq_calls++; }
HAL_StatusTypeDef HAL_UART_Init(UART_HandleTypeDef *h) { (void)h; return HAL_OK; }
HAL_StatusTypeDef HAL_UART_Transmit(UART_HandleTypeDef *h, uint8_t *d, uint16_t n, uint32_t t)
{
    uint16_t i;
    (void)h; (void)t;
    if (d != NULL) {
        for (i = 0; i < n && g_stub_uart_tx_len < (int)sizeof(g_stub_uart_tx_buf) - 1; i++) {
            g_stub_uart_tx_buf[g_stub_uart_tx_len++] = (char)d[i];
        }
        g_stub_uart_tx_buf[g_stub_uart_tx_len] = '\0';
    }
    return HAL_OK;
}
HAL_StatusTypeDef HAL_UART_Receive_IT(UART_HandleTypeDef *h, uint8_t *d, uint16_t n)
{
    (void)h; (void)d; (void)n; return HAL_OK;
}
void HAL_UART_IRQHandler(UART_HandleTypeDef *h) { (void)h; }
/* HAL_UART_RxCpltCallback / HAL_UART_ErrorCallback 由 firmware/bsp/bsp_uart.c 提供 */
HAL_StatusTypeDef HAL_I2C_Init(I2C_HandleTypeDef *h) { (void)h; return HAL_OK; }
HAL_StatusTypeDef HAL_I2C_Mem_Write(I2C_HandleTypeDef *h, uint16_t addr, uint16_t mem,
                                    uint16_t msize, uint8_t *d, uint16_t n, uint32_t t)
{
    (void)h; (void)addr; (void)mem; (void)msize; (void)d; (void)n; (void)t;
    return HAL_OK;
}
HAL_StatusTypeDef HAL_IWDG_Init(IWDG_HandleTypeDef *h) { (void)h; return HAL_OK; }
HAL_StatusTypeDef HAL_IWDG_Refresh(IWDG_HandleTypeDef *h) { (void)h; return HAL_OK; }
void HAL_TIM_PeriodElapsedCallback(TIM_HandleTypeDef *h) { (void)h; }
