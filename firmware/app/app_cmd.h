/**
 * @file app_cmd.h
 * @brief 串口命令执行与 CSV 遥测节拍（主循环调用；协议文本见 docs/15 §6.2/§6.3）
 * @details 依赖 bsp_uart（收行/解析/发送）与 app_control（设定/请求/复位 API）。
 *          命令文本由 bsp_uart_parse() 解析为 bsp_uart_cmd_t，本模块执行并回 "OK"/"ERR ..."。
 *          CSV 遥测默认关闭；"CSV ON" 后按 RATE（默认 10Hz，1–100Hz）输出最近 tick 的采样与控制量。
 */
#ifndef APP_CMD_H
#define APP_CMD_H

#include <stdint.h>
#include "app_control.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @brief 初始化命令/遥测模块（CSV 关闭、频率 10Hz）
 */
void app_cmd_init(void);

/**
 * @brief 处理一行串口命令（不区分大小写，行内无需 '\n'），并发送响应
 * @param ctx  应用上下文
 * @param line 输入行（'\0' 结尾）
 * @note 仅主循环调用；响应经 bsp_uart_puts() 阻塞发送（115200 下 ≤1ms/行）。
 */
void app_cmd_handle_line(app_ctx_t *ctx, const char *line);

/**
 * @brief 1ms 任务：CSV 遥测节拍（按设定频率输出一行）
 * @param ctx    应用上下文（取最近 tick 的 in/out 镜像）
 * @param now_ms 当前 HAL_GetTick() 毫秒时基
 */
void app_cmd_task(app_ctx_t *ctx, uint32_t now_ms);

#ifdef __cplusplus
}
#endif

#endif /* APP_CMD_H */
