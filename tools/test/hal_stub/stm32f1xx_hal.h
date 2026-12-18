/* 语法检查/主机链接用最小 HAL 桩（非真实 STM32CubeF1 HAL，仅用于语法与纯逻辑主机测试）
 * 字段/签名按 STM32F1 HAL 近似，不能替代真实 HAL 编译与上板验证（见 firmware/README.md） */
#ifndef STUB_STM32F1XX_HAL_H
#define STUB_STM32F1XX_HAL_H
#include <stdint.h>
#include <stddef.h>

typedef enum { HAL_OK = 0, HAL_ERROR = 1 } HAL_StatusTypeDef;
typedef enum { DISABLE = 0, ENABLE = 1 } FunctionalState;

typedef struct { volatile uint32_t CRL, CRH, IDR, ODR, BSRR, BRR, LCKR; } GPIO_TypeDef;
typedef struct { volatile uint32_t CR1, CR2, SMCR, DIER, SR, EGR, CCMR1, CCMR2, CCER, CNT, PSC, ARR, RCR, CCR1, CCR2, CCR3, CCR4, BDTR, DCR, DMAR; } TIM_TypeDef;
typedef struct { volatile uint32_t SR, CR1, CR2, SMPR1, SMPR2, JOFR1, JOFR2, JOFR3, JOFR4, HTR, LTR, SQR1, SQR2, SQR3, JSQR, JDR1, JDR2, JDR3, JDR4, DR; } ADC_TypeDef;
typedef struct { volatile uint32_t CCR, CNDTR, CPAR, CMAR; } DMA_Channel_TypeDef;
typedef struct { volatile uint32_t SR, DR, BRR, CR1, CR2, CR3, GTPR; } USART_TypeDef;
typedef struct { volatile uint32_t CR1, CR2, OAR1, OAR2, DR, SR1, SR2, CCR, TRISE; } I2C_TypeDef;
typedef struct { volatile uint32_t KR, PR, RLR, SR; } IWDG_TypeDef;

extern GPIO_TypeDef *GPIOA, *GPIOB, *GPIOC;
extern TIM_TypeDef *TIM1, *TIM2;
extern ADC_TypeDef *ADC1;
extern DMA_Channel_TypeDef *DMA1_Channel1;
extern USART_TypeDef *USART2;
extern I2C_TypeDef *I2C1;
extern IWDG_TypeDef *IWDG;

#define GPIO_PIN_0 ((uint16_t)0x0001)
#define GPIO_PIN_1 ((uint16_t)0x0002)
#define GPIO_PIN_2 ((uint16_t)0x0004)
#define GPIO_PIN_3 ((uint16_t)0x0008)
#define GPIO_PIN_4 ((uint16_t)0x0010)
#define GPIO_PIN_5 ((uint16_t)0x0020)
#define GPIO_PIN_6 ((uint16_t)0x0040)
#define GPIO_PIN_7 ((uint16_t)0x0080)
#define GPIO_PIN_8 ((uint16_t)0x0100)
#define GPIO_PIN_9 ((uint16_t)0x0200)
#define GPIO_PIN_10 ((uint16_t)0x0400)
#define GPIO_PIN_11 ((uint16_t)0x0800)
#define GPIO_PIN_12 ((uint16_t)0x1000)
#define GPIO_PIN_13 ((uint16_t)0x2000)
#define GPIO_PIN_14 ((uint16_t)0x4000)
#define GPIO_PIN_15 ((uint16_t)0x8000)
#define GPIO_PIN_SET 1
#define GPIO_PIN_RESET 0
#define GPIO_MODE_INPUT 0u
#define GPIO_MODE_OUTPUT_PP 1u
#define GPIO_MODE_AF_PP 2u
#define GPIO_MODE_AF_OD 3u
#define GPIO_MODE_ANALOG 4u
#define GPIO_NOPULL 0u
#define GPIO_PULLUP 1u
#define GPIO_SPEED_FREQ_LOW 0u
#define GPIO_SPEED_FREQ_HIGH 2u

typedef struct { uint32_t Pin, Mode, Pull, Speed; } GPIO_InitTypeDef;

/* TIM */
#define TIM_CR1_CEN 0x0001u
#define TIM_CR1_ARPE 0x0080u
#define TIM_CR1_CMS_0 0x0020u
#define TIM_CR1_CMS_1 0x0040u
#define TIM_SR_BIF 0x0080u
#define TIM_EGR_UG 0x0001u
#define TIM_BDTR_MOE 0x8000u
#define TIM_BDTR_BKE 0x1000u
#define TIM_COUNTERMODE_UP 0u
#define TIM_CLOCKDIVISION_DIV1 0u
#define TIM_AUTORELOAD_PRELOAD_ENABLE 0x0001u
typedef struct { uint32_t Prescaler, CounterMode, Period, ClockDivision, RepetitionCounter, AutoReloadPreload; } TIM_Base_InitTypeDef;
typedef struct { TIM_TypeDef *Instance; TIM_Base_InitTypeDef Init; } TIM_HandleTypeDef;

/* ADC / DMA */
#define ADC_SCAN_ENABLE 1u
#define ADC_EXTERNALTRIGCONV_T1_CC1 0u
#define ADC_DATAALIGN_RIGHT 0u
#define ADC_CHANNEL_0 0u
#define ADC_CHANNEL_1 1u
#define ADC_CHANNEL_4 4u
#define ADC_CHANNEL_5 5u
#define ADC_REGULAR_RANK_1 1u
#define ADC_REGULAR_RANK_2 2u
#define ADC_REGULAR_RANK_3 3u
#define ADC_REGULAR_RANK_4 4u
#define ADC_SAMPLETIME_7CYCLES_5 0u
typedef struct { uint32_t ScanConvMode, ContinuousConvMode, DiscontinuousConvMode, NbrOfDiscConversion, ExternalTrigConv, DataAlign; } ADC_InitTypeDef;
struct DMA_HandleTypeDef;
typedef struct { ADC_TypeDef *Instance; ADC_InitTypeDef Init; struct DMA_HandleTypeDef *DMA_Handle; } ADC_HandleTypeDef;
#define DMA_PERIPH_TO_MEMORY 0u
#define DMA_PINC_DISABLE 0u
#define DMA_MINC_ENABLE 1u
#define DMA_PDATAALIGN_HALFWORD 0u
#define DMA_MDATAALIGN_HALFWORD 0u
#define DMA_CIRCULAR 1u
#define DMA_PRIORITY_HIGH 2u
typedef struct { uint32_t Direction, PeriphInc, MemInc, PeriphDataAlignment, MemDataAlignment, Mode, Priority; } DMA_InitTypeDef;
typedef struct DMA_HandleTypeDef { DMA_Channel_TypeDef *Instance; DMA_InitTypeDef Init; } DMA_HandleTypeDef;

/* UART */
#define UART_WORDLENGTH_8B 0u
#define UART_STOPBITS_1 0u
#define UART_PARITY_NONE 0u
#define UART_MODE_TX_RX 0u
#define UART_HWCONTROL_NONE 0u
#define UART_OVERSAMPLING_16 0u
typedef struct { uint32_t BaudRate, WordLength, StopBits, Parity, Mode, HwFlowCtl, OverSampling; } UART_InitTypeDef;
typedef struct { USART_TypeDef *Instance; UART_InitTypeDef Init; } UART_HandleTypeDef;

/* I2C */
#define I2C_DUTYCYCLE_2 0u
#define I2C_ADDRESSINGMODE_7BIT 0u
#define I2C_DUALADDRESS_DISABLE 0u
#define I2C_GENERALCALL_DISABLE 0u
#define I2C_NOSTRETCH_DISABLE 0u
#define I2C_MEMADD_SIZE_8BIT 1u
typedef struct { uint32_t ClockSpeed, DutyCycle, OwnAddress1, AddressingMode, DualAddressMode, OwnAddress2, GeneralCallMode, NoStretchMode; } I2C_InitTypeDef;
typedef struct { I2C_TypeDef *Instance; I2C_InitTypeDef Init; } I2C_HandleTypeDef;

/* IWDG */
#define IWDG_PRESCALER_4 1u
typedef struct { uint32_t Prescaler, Reload; } IWDG_InitTypeDef;
typedef struct { IWDG_TypeDef *Instance; IWDG_InitTypeDef Init; } IWDG_HandleTypeDef;

/* RCC */
#define RCC_OSCILLATORTYPE_HSE 1u
#define RCC_HSE_ON 1u
#define RCC_HSE_PREDIV_DIV1 0u
#define RCC_HSI_ON 1u
#define RCC_PLL_ON 1u
#define RCC_PLLSOURCE_HSE 1u
#define RCC_PLL_MUL9 9u
#define RCC_CLOCKTYPE_HCLK 1u
#define RCC_CLOCKTYPE_SYSCLK 2u
#define RCC_CLOCKTYPE_PCLK1 4u
#define RCC_CLOCKTYPE_PCLK2 8u
#define RCC_SYSCLKSOURCE_PLLCLK 2u
#define RCC_SYSCLK_DIV1 0u
#define RCC_HCLK_DIV2 1u
#define RCC_HCLK_DIV1 0u
#define FLASH_LATENCY_2 2u
#define RCC_ADCPCLK2_DIV6 2u
typedef struct { uint32_t PLLState, PLLSource, PLLMUL; } RCC_PLLInitTypeDef;
typedef struct { uint32_t OscillatorType, HSEState, HSEPredivValue, HSIState; RCC_PLLInitTypeDef PLL; } RCC_OscInitTypeDef;
typedef struct { uint32_t ClockType, SYSCLKSource, AHBCLKDivider, APB1CLKDivider, APB2CLKDivider; } RCC_ClkInitTypeDef;

/* NVIC */
#define NVIC_PRIORITYGROUP_4 3u
typedef enum { TIM2_IRQn = 28, USART2_IRQn = 38, DMA1_Channel1_IRQn = 11 } IRQn_Type;
/* 真实 STM32F1 HAL：把 DMA 句柄链接进外设句柄（ADC 的 DMA_Handle 成员） */
#define __HAL_LINKDMA(__HANDLE__, __DMAHANDLE__, __DMA__) \
    do { (__HANDLE__)->__DMAHANDLE__ = &(__DMA__); } while (0)
#define __HAL_RCC_GPIOA_CLK_ENABLE() do{}while(0)
#define __HAL_RCC_GPIOB_CLK_ENABLE() do{}while(0)
#define __HAL_RCC_GPIOC_CLK_ENABLE() do{}while(0)
#define __HAL_RCC_AFIO_CLK_ENABLE() do{}while(0)
#define __HAL_RCC_PWR_CLK_ENABLE() do{}while(0)
#define __HAL_RCC_TIM1_CLK_ENABLE() do{}while(0)
#define __HAL_RCC_TIM2_CLK_ENABLE() do{}while(0)
#define __HAL_RCC_ADC1_CLK_ENABLE() do{}while(0)
#define __HAL_RCC_DMA1_CLK_ENABLE() do{}while(0)
#define __HAL_RCC_USART2_CLK_ENABLE() do{}while(0)
#define __HAL_RCC_I2C1_CLK_ENABLE() do{}while(0)
#define __HAL_RCC_ADC_CONFIG(x) do{}while(0)
#define __disable_irq() do{}while(0)

HAL_StatusTypeDef HAL_Init(void);
uint32_t HAL_GetTick(void);
void HAL_IncTick(void);
void HAL_NVIC_SetPriorityGrouping(uint32_t g);
void HAL_NVIC_SetPriority(IRQn_Type irq, uint32_t p, uint32_t s);
void HAL_NVIC_EnableIRQ(IRQn_Type irq);
HAL_StatusTypeDef HAL_RCC_OscConfig(RCC_OscInitTypeDef *o);
HAL_StatusTypeDef HAL_RCC_ClockConfig(RCC_ClkInitTypeDef *c, uint32_t lat);
void HAL_GPIO_Init(GPIO_TypeDef *port, GPIO_InitTypeDef *init);
void HAL_GPIO_WritePin(GPIO_TypeDef *port, uint16_t pin, int state);
int HAL_GPIO_ReadPin(GPIO_TypeDef *port, uint16_t pin);
HAL_StatusTypeDef HAL_TIM_Base_Init(TIM_HandleTypeDef *h);
HAL_StatusTypeDef HAL_TIM_Base_Start_IT(TIM_HandleTypeDef *h);
void HAL_TIM_IRQHandler(TIM_HandleTypeDef *h);
HAL_StatusTypeDef HAL_ADC_Init(ADC_HandleTypeDef *h);
HAL_StatusTypeDef HAL_ADC_Start_DMA(ADC_HandleTypeDef *h, uint32_t *p, uint32_t len);
HAL_StatusTypeDef HAL_ADCEx_Calibration_Start(ADC_HandleTypeDef *h);
void ADC_RegularChannelConfig(ADC_HandleTypeDef *h, uint32_t ch, uint32_t rank, uint32_t st);
HAL_StatusTypeDef HAL_DMA_Init(DMA_HandleTypeDef *h);
void HAL_DMA_IRQHandler(DMA_HandleTypeDef *h);
HAL_StatusTypeDef HAL_UART_Init(UART_HandleTypeDef *h);
HAL_StatusTypeDef HAL_UART_Transmit(UART_HandleTypeDef *h, uint8_t *d, uint16_t n, uint32_t t);
HAL_StatusTypeDef HAL_UART_Receive_IT(UART_HandleTypeDef *h, uint8_t *d, uint16_t n);
void HAL_UART_IRQHandler(UART_HandleTypeDef *h);
void HAL_UART_RxCpltCallback(UART_HandleTypeDef *h);
void HAL_UART_ErrorCallback(UART_HandleTypeDef *h);
HAL_StatusTypeDef HAL_I2C_Init(I2C_HandleTypeDef *h);
HAL_StatusTypeDef HAL_I2C_Mem_Write(I2C_HandleTypeDef *h, uint16_t addr, uint16_t mem, uint16_t msize, uint8_t *d, uint16_t n, uint32_t t);
HAL_StatusTypeDef HAL_IWDG_Init(IWDG_HandleTypeDef *h);
HAL_StatusTypeDef HAL_IWDG_Refresh(IWDG_HandleTypeDef *h);
void HAL_TIM_PeriodElapsedCallback(TIM_HandleTypeDef *h);
#endif
