/**
 * @file ps_ctrl_core.h
 * @brief 电源控制核心（与 HAL 无关，可在 PC 上单元测试）
 * @details 实现：Type III 离散补偿器（Q31 系数 / Q16 输入输出）、功率包络限流、
 *          Buck/Boost 增益调度、逐样本保护判据；状态机计数/滤波在 app_protect 中。
 * @note 该模块只做整数运算，适合 STM32F103（无 FPU）；主机 gcc 单测位于
 *       tools/test/test_ps_ctrl_core.c。
 */
#ifndef PS_CTRL_CORE_H
#define PS_CTRL_CORE_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/** @brief 3 阶 IIR（Type III 离散化）状态；系数 Q31，a[0] 忽略（固定为 1.0） */
typedef struct {
    int32_t b[4];       /**< 前馈系数 b0..b3（Q31） */
    int32_t a[4];       /**< 反馈系数 a0..a3（Q31，a0=1.0） */
    int32_t e1, e2, e3; /**< 历史误差（Q16） */
    int32_t y1, y2, y3; /**< 历史输出（Q16） */
} ps_biquad_t;

/**
 * @brief 初始化补偿器系数并清空历史
 * @param f 补偿器对象
 * @param b 4 个 Q31 前馈系数
 * @param a 4 个 Q31 反馈系数（a[0] 应为 1.0 的 Q31）
 */
void ps_biquad_init(ps_biquad_t *f, const int32_t *b, const int32_t *a);

/**
 * @brief 清空历史状态（故障恢复/软启重新开始时调用）
 * @param f 补偿器对象
 */
void ps_biquad_reset(ps_biquad_t *f);

/**
 * @brief 单步计算补偿器输出
 * @param f 补偿器对象
 * @param e_q16 输入（已乘 K_eff 的电压误差，Q16 伏）
 * @return Q16 占空比修正量（未限幅；调用方叠加前馈并限幅/限斜率）
 */
int32_t ps_biquad_step_q31(ps_biquad_t *f, int32_t e_q16);

/**
 * @brief 功率包络限流：I_limit = min(Iset, 1A, POUT_MAX_MW/Vout)；ECO-014/ECO-017 起 POUT_MAX_MW=14W（≤14V 时由 1A 封顶）
 * @param vout_set_mv 目标输出电压（mV）
 * @param iset_ma 用户设定电流（mA，5..1000）
 * @return 允许的最大输出电流（mA）
 */
uint16_t ps_ilimit_ma(uint32_t vout_set_mv, uint16_t iset_ma);

/**
 * @brief Buck 电压环增益调度：K_eff = K_nom × (65V / Vboost_meas)
 * @param vboost_meas_mv 实测 Vboost（mV）
 * @return K_eff（Q16）
 */
uint32_t ps_buck_k_q16(uint32_t vboost_meas_mv);

/**
 * @brief Boost 电压环增益调度：K_eff = K_nom × (Vbus/21.5V) × (65V/Vboost_ref)^2（ECO-015：实际 Vbus 21.2V，参考 21.5V）
 * @param vbus_meas_mv 实测 Vbus（mV）
 * @param vboost_ref_mv 斜坡后的 Vboost 参考（mV）
 * @return K_eff（Q16）
 */
uint32_t ps_boost_k_q16(uint32_t vbus_meas_mv, uint32_t vboost_ref_mv);

/** @brief 逐样本保护掩码位 */
#define PS_FLT_NONE        0u
#define PS_FLT_VOUT_OVP    (1u << 0)  /**< Vout > min(Vset+2V, 58V) */
#define PS_FLT_VBOOST_OVP  (1u << 1)  /**< Vboost > min(72V, Vset+3V) */
#define PS_FLT_VBUS_UVLO   (1u << 2)  /**< Vbus < 17.5V */
#define PS_FLT_VBUS_OVP    (1u << 3)  /**< Vbus > 27.5V */
#define PS_FLT_OCP_SW      (1u << 4)  /**< Iout > 1.25A（硬件 OCP 未触发属异常） */
/* 注：ECO-006 LOFC（FAULT 0x0C LOOP_OPEN）依赖 Buck 占空比与 Vref，不在本逐样本掩码内，
 *     由 app_logic.c 状态机（BUCK_SOFT/RUN）判定。 */

/**
 * @brief 逐样本故障判据（不含连续计数滤波；连续 N 次判定由 app_protect 完成）
 * @param vout_mv 实测输出电压（mV）
 * @param vboost_mv 实测 Vboost（mV）
 * @param vbus_mv 实测 Vbus（mV）
 * @param vout_set_mv 目标输出电压（mV）
 * @param vboost_set_mv 目标 Vboost（mV）
 * @param iout_ma 实测输出电流（mA）
 * @return 故障位掩码（PS_FLT_* 按位或）
 */
uint32_t ps_protect_mask(uint32_t vout_mv, uint32_t vboost_mv, uint32_t vbus_mv,
                         uint32_t vout_set_mv, uint32_t vboost_set_mv, uint32_t iout_ma);

#ifdef __cplusplus
}
#endif

#endif /* PS_CTRL_CORE_H */
