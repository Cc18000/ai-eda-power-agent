/**
 * @file bsp_uart.h
 * @brief USART2（PA2 TX / PA3 RX，115200 8N1）：RX 中断+64B 环形缓冲、行读取、协议解析、CSV 遥测
 * @details 对应 docs/15 §6.2/§6.3：
 *          - 命令（行结束 '\n'，忽略 '\r'，不区分大小写）：
 *              GET | STAT | SET V=12.0 | SET I=0.50 | SET VB=60.0 | OUT ON | OUT OFF |
 *              RESET | SAVE | CSV ON | CSV OFF | RATE=10 | HELP
 *          - 本模块只负责"收字节→行→解析为指令+数值"与发送/CSV 格式化；
 *            指令执行在 app_cmd.c（需要 app_ctx_t）。
 *          - 主循环调用 bsp_uart_getline()/bsp_uart_parse()/bsp_uart_puts()/bsp_uart_send_csv()；
 *            ISR 仅做环形缓冲入队与重新武装接收。
 * @note 未在 ARM 工具链下编译验证（本机无 arm-none-eabi-gcc / HAL 包），详见 firmware/README.md。
 */
#ifndef BSP_UART_H
#define BSP_UART_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/** @brief 解析后的指令类型 */
typedef enum {
    BSP_UART_CMD_NONE = 0,   /**< 空行/无指令 */
    BSP_UART_CMD_GET,        /**< GET：返回设定与模式 */
    BSP_UART_CMD_STAT,       /**< STAT：返回实时值 */
    BSP_UART_CMD_SET_V,      /**< SET V=<x.x>：value 单位 0.1V（50..550） */
    BSP_UART_CMD_SET_I,      /**< SET I=<x.xx>：value 单位 0.01A（5..100） */
    BSP_UART_CMD_SET_VB,     /**< SET VB=<x.0/x.5>：value 单位 0.5V（60..130） */
    BSP_UART_CMD_OUT_ON,     /**< OUT ON */
    BSP_UART_CMD_OUT_OFF,    /**< OUT OFF */
    BSP_UART_CMD_RESET,      /**< RESET：清故障回 INIT（需已放电） */
    BSP_UART_CMD_SAVE,       /**< SAVE：保存设定/校准（本版骨架未实现 Flash） */
    BSP_UART_CMD_CSV_ON,     /**< CSV ON */
    BSP_UART_CMD_CSV_OFF,    /**< CSV OFF */
    BSP_UART_CMD_RATE,       /**< RATE=<hz>：value 遥测频率 1..100Hz */
    BSP_UART_CMD_HELP,       /**< HELP */
    BSP_UART_CMD_ERR_CMD,    /**< 未知命令 -> 回 ERR CMD */
    BSP_UART_CMD_ERR_RANGE   /**< 参数格式/精度非法 -> 回 ERR RANGE */
} bsp_uart_cmd_id_t;

/** @brief 解析结果：指令 + 数值（定点整数，单位见各枚举注释） */
typedef struct {
    bsp_uart_cmd_id_t id;   /**< 指令类型 */
    int32_t value;          /**< 定点数值（仅 SET_* / RATE 有效） */
} bsp_uart_cmd_t;

/**
 * @brief 初始化 USART2（PA2=TX AF 推挽，PA3=RX 上拉输入，115200 8N1）并使能 RX 中断
 */
void bsp_uart_init(void);

/**
 * @brief USART2 中断入口转发（在 main.c 的 USART2_IRQHandler 中调用）
 */
void bsp_uart_irq_handler(void);

/**
 * @brief 发送 C 字符串（阻塞，超时 100ms；仅主循环调用）
 * @param s 以 '\0' 结尾的字符串
 */
void bsp_uart_puts(const char *s);

/**
 * @brief 发送原始字节（阻塞；仅主循环调用）
 * @param data 数据指针
 * @param len  字节数
 */
void bsp_uart_write(const uint8_t *data, uint16_t len);

/**
 * @brief 从 RX 环形缓冲取出一行（以 '\n' 结束；忽略 '\r'；空行/超长行丢弃）
 * @param buf     输出缓冲（保证 '\0' 结尾）
 * @param max_len 输出缓冲大小（字节）
 * @return 1=取到一行，0=暂无完整行
 * @note 仅主循环调用（内部使用静态行缓存，非可重入）。
 */
uint8_t bsp_uart_getline(char *buf, uint16_t max_len);

/**
 * @brief 将一行文本解析为指令（纯逻辑，不访问硬件；可在主机单测）
 * @param line 输入行（可含 '\r'，无需以 '\n' 结尾）
 * @param cmd  输出解析结果
 * @return 1=已解析（含 ERR_CMD/ERR_RANGE），0=空行（无指令）
 */
uint8_t bsp_uart_parse(const char *line, bsp_uart_cmd_t *cmd);

/**
 * @brief 输出一行 CSV 遥测（docs/15 §6.3）
 * @param t_ms            时间戳（ms）
 * @param vout_mv         输出电压（mV）
 * @param iout_ma         输出电流（mA）
 * @param vbus_mv         Vbus（mV）
 * @param vboost_mv       Vboost（mV）
 * @param duty_bk_permil  Buck 占空比（‰）
 * @param mode            模式字符串（"CV"/"CC"）
 * @param fault           故障码
 * @note 格式：t_ms,vout_mv,iout_ma,vbus_mv,vboost_mv,duty_bk_permil,mode,fault\r\n
 */
void bsp_uart_send_csv(uint32_t t_ms, uint32_t vout_mv, uint32_t iout_ma, uint32_t vbus_mv,
                       uint32_t vboost_mv, uint32_t duty_bk_permil, const char *mode, uint8_t fault);

#ifdef __cplusplus
}
#endif

#endif /* BSP_UART_H */
