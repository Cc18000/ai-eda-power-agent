/**
 * @file bsp_adc.h
 * @brief ADC1 4 通道（Vout/Iout/Vbus/Vboost）+ DMA 循环 + 5 组平均与定标换算
 * @details 对应 docs/15 §1/§2：ADC1 规则组扫描 IN0(PA0)=Vout、IN1(PA1)=Iout、IN4(PA4)=Vbus、
 *          IN5(PA5)=Vboost；DMA1_Channel1 循环搬运到 20 组×4 通道半字缓冲；
 *          每次 10kHz 控制 tick 取最近 5 组做算术平均，再按 Q16 系数线性换算为 mV/mA：
 *            value = ((int64)raw_avg × K_Q16 >> 16) + O
 *          默认 K（理论值，未校准 O=0，12bit/3.3V 参考）：
 *            Vout   : 3300mV × 20.6078 / 4095 = 16.6071 mV/LSB → K=1088368
 *            Iout   : 1320mA（0.05Ω×50×3.3V 满量程）/ 4095 = 0.322344 mA/LSB → K=21125
 *            Vbus   : 3300mV × 11.0 / 4095     = 8.8645 mV/LSB  → K=580942
 *            Vboost : 3300mV × 24.2558 / 4095  = 19.5468 mV/LSB → K=1281020
 *          （分压比见 docs/14 §2.7：Vout 100k/5.1k、Vbus 100k/10k、Vboost 100k/4.3k；
 *            Vboost 臂 R8 由 4.7k 改 4.3k 1%（ECO-005 E5-34/R1-16）：比 104.3/4.3=24.2558，
 *            ADC 满量程 80.04V；65V→2.680V、72V→2.968V，最坏 ±1% 余量约 8%）
 * @note 触发源：STM32F103 ADC1 规则组外部触发不含 TIM1_TRGO，本实现选 TIM1_CC1。
 *       TIM1 中心对齐 ARR=719（20µs/周期），CH1 CCR1=360（固定 50%）；CC1 比较事件在
 *       CNT=360 处发生，每 20µs 周期 2 次（上升/下降计数各一次）≈100kHz 触发。
 *       单轮 4 通道扫描 ≈6.7µs（ADCCLK=12MHz，采样 7.5 周期）；10kHz tick 取最近
 *       5 组平均 = 50µs 窗（覆盖约 2.5 个开关周期）。
 *       ⚠ 该触发点是固定相位，**不是**开关周期中点/纹波谷点：Buck 占空比 >0.5 时
 *       采样点可能落在导通段内，Iout 轻载（40–80mA）区存在纹波相位偏置（估算 ≤5–10mA）。
 *       该项归入 EVT 校准项（示波器核对触发点 + 串口 IOUT 与电子负载比对），见 firmware/README.md。
 * @note 未在 ARM 工具链下编译验证（本机无 arm-none-eabi-gcc / HAL 包），
 *       HAL 字段名/宏名需按实际使用的 STM32F1 HAL 版本核对，详见 firmware/README.md。
 */
#ifndef BSP_ADC_H
#define BSP_ADC_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define BSP_ADC_GROUPS      20u   /**< DMA 循环缓冲组数（4 通道×20 组，约 200µs 深度@100kHz 触发） */
#define BSP_ADC_AVG_GROUPS  5u    /**< 每 tick 平均的最近组数（5 组×10µs = 50µs 窗） */

/** @brief 5 组平均后的 12bit 原始值（4 通道） */
typedef struct {
    uint16_t vout;    /**< PA0 / ADC_IN0：Vout */
    uint16_t iout;    /**< PA1 / ADC_IN1：Iout */
    uint16_t vbus;    /**< PA4 / ADC_IN4：Vbus */
    uint16_t vboost;  /**< PA5 / ADC_IN5：Vboost */
} bsp_adc_raw_t;

/** @brief 换算后的工程量 */
typedef struct {
    uint32_t vout_mv;    /**< 输出电压（mV） */
    uint32_t iout_ma;    /**< 输出电流（mA） */
    uint32_t vbus_mv;    /**< Vbus（mV） */
    uint32_t vboost_mv;  /**< Vboost（mV） */
} bsp_adc_meas_t;

/* 默认定标系数（Q16，理论值；两点校准后可替换/加偏置） */
#define ADC_K_VOUT_Q16     1088368   /**< 16.6071 mV/LSB × 65536 */
#define ADC_K_IOUT_Q16     21125     /**< 0.322344 mA/LSB × 65536 */
#define ADC_K_VBUS_Q16     580942    /**< 8.86447 mV/LSB × 65536 */
#define ADC_K_VBOOST_Q16   1281020   /**< 19.5468 mV/LSB × 65536（R3=100k / R8=4.3k 1%） */
#define ADC_O_VOUT_MV      0         /**< 校准偏置（mV） */
#define ADC_O_IOUT_MA      0         /**< 校准偏置（mA） */
#define ADC_O_VBUS_MV      0         /**< 校准偏置（mV） */
#define ADC_O_VBOOST_MV    0         /**< 校准偏置（mV） */

/** @brief DMA 句柄（非 static，供 main.c 的 DMA1_Channel1_IRQHandler 调用 HAL_DMA_IRQHandler） */
/* 类型 DMA_HandleTypeDef 由包含 stm32f1xx_hal.h 的使用方声明；此处不引入 HAL 头以保持主机可测 */

/**
 * @brief 初始化 ADC1 + DMA1_Channel1 并启动循环采样（TIM1_CC1 触发）
 * @note 内部依次：DMA 初始化 → ADC 初始化前 __HAL_LINKDMA(&s_hadc1, DMA_Handle, s_hdma_adc1)
 *       → 使能 DMA1_Channel1_IRQn（抢占 2/子 0）→ HAL_ADC_Start_DMA。
 *       需在 bsp_pwm_init()（TIM1 计数器已运行并产生 CC1 事件）之后调用；
 *       ADC 时钟 12MHz 由 main.c 的 SystemClock_Config（PCLK2/6）保证。
 */
void bsp_adc_init(void);

/**
 * @brief 读取最近 5 组 DMA 数据并做算术平均（10kHz tick 调用）
 * @param avg 输出平均后的原始值；未启动/无数据时输出 0
 * @note 只读 DMA 缓冲与 CNDTR，无阻塞、无中断；可在 ISR 调用。
 */
void bsp_adc_read_avg(bsp_adc_raw_t *avg);

/**
 * @brief 纯计算：Q16 定标换算 ((raw × K_Q16) >> 16) + O，负值钳 0（主机可测）
 * @param raw    12bit 原始值（0..4095）
 * @param k_q16  Q16 增益（mV/LSB 或 mA/LSB × 65536）
 * @param o      偏置（mV/mA）
 * @return 换算值（≥0）
 */
uint32_t bsp_adc_scale(uint16_t raw, int32_t k_q16, int32_t o);

/**
 * @brief 原始值 → 工程量换算（Q16 系数，整数 64 位中间量）
 * @param raw 原始平均值
 * @param m   输出 mV/mA
 */
void bsp_adc_convert(const bsp_adc_raw_t *raw, bsp_adc_meas_t *m);

#ifdef __cplusplus
}
#endif

#endif /* BSP_ADC_H */
