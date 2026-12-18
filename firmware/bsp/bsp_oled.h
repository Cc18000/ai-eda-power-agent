/**
 * @file bsp_oled.h
 * @brief SSD1306 128×64 OLED 最小驱动（I2C1 PB6=SCL / PB7=SDA，400kHz）
 * @details 对应 docs/15 §6.1：5×7 点阵字体（每字符 6 列×1 页），每行 21 字符、共 4 行文本
 *          （显示页 0/2/4/6，行间留 1 页空白）。所有 I2C 写均带 5–10ms 超时，失败计数不阻塞。
 *          仅由主循环调用（5Hz 刷新），禁止在 10kHz 中断调用。
 */
#ifndef BSP_OLED_H
#define BSP_OLED_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @brief 初始化 I2C1 与 SSD1306（400kHz，内部电荷泵），成功后清屏
 * @note 失败（无屏/总线异常）不阻塞：置错误标志，后续刷新直接返回。
 */
void bsp_oled_init(void);

/**
 * @brief 清屏（8 页 × 128 列全 0）
 */
void bsp_oled_clear(void);

/**
 * @brief 显示 4 行文本（每行最多 21 字符，5×7 ASCII，小写自动转大写）
 * @param lines 4 行文本，每行以 '\0' 结尾（缓冲建议 24 字节/行）；不足 21 字符右侧补空格
 * @note 行 i 写到显示页 2×i；超过 21 字符截断；非 ASCII 可见字符显示为空格。
 */
void bsp_oled_show_lines(const char lines[4][24]);

/**
 * @brief 查询累计 I2C 失败次数（诊断用）
 * @return 失败次数（饱和不回绕由 16 位自然回绕）
 */
uint16_t bsp_oled_error_count(void);

#ifdef __cplusplus
}
#endif

#endif /* BSP_OLED_H */
