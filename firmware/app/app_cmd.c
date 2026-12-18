/**
 * @file app_cmd.c
 * @brief 串口命令执行与 CSV 遥测节拍实现（主循环上下文）
 * @details 协议：GET/STAT/SET V=/SET I=/SET VB=/OUT ON|OFF/RESET/SAVE/CSV ON|OFF/RATE=/HELP。
 *          - SAVE 本版骨架未实现 Flash 持久化，显式回 "ERR NOT_SUPPORTED"（避免误报成功）。
 *          - RESET 立即检查最近 tick 采样 Vbus<3V 且 Vout<0.2V，满足才置请求，否则回 ERR WAIT_DISCHARGE。
 * @note 依赖 HAL 的 bsp_uart 仅用于发送；本文件本身逻辑简单，编译验证同 firmware/README.md 说明。
 */
#include "app_cmd.h"
#include "bsp_uart.h"
#include <stdio.h>
#include <string.h>

static uint8_t s_csv_on = 0u;        /**< 1=CSV 遥测开启 */
static uint32_t s_csv_rate_hz = 10u; /**< CSV 频率（1..100Hz） */
static uint32_t s_csv_last_ms = 0u;  /**< 上次输出时间戳（ms） */

/** @brief 发送一行响应（自动补 '\n'） */
static void cmd_reply_line(const char *s)
{
    if (!s) return;
    bsp_uart_puts(s);
    bsp_uart_puts("\n");
}

void app_cmd_init(void)
{
    s_csv_on = 0u;
    s_csv_rate_hz = 10u;
    s_csv_last_ms = 0u;
}

void app_cmd_handle_line(app_ctx_t *ctx, const char *line)
{
    bsp_uart_cmd_t cmd;
    char buf[96];

    if (!ctx || !line) return;
    if (!bsp_uart_parse(line, &cmd)) return;   /* 空行忽略 */

    switch (cmd.id) {
    case BSP_UART_CMD_GET: {
        uint32_t vs = ctx->vset_mv;
        uint32_t is = (uint32_t)ctx->iset_ma;
        uint32_t vb = ctx->vbset_mv;
        const char *mode = (ctx->state == APP_ST_RUN && ctx->out.mode_cv == 0u) ? "CC" : "CV";
        uint8_t out_on = (ctx->state >= APP_ST_INV_START && ctx->state <= APP_ST_RUN) ? 1u : 0u;
        (void)snprintf(buf, sizeof(buf), "OK V=%lu.%02lu I=%lu.%03lu VB=%lu.%lu MODE=%s OUT=%u",
                       (unsigned long)(vs / 1000u), (unsigned long)((vs % 1000u) / 10u),
                       (unsigned long)(is / 1000u), (unsigned long)(is % 1000u),
                       (unsigned long)(vb / 1000u), (unsigned long)((vb % 1000u) / 100u),
                       mode, (unsigned int)out_on);
        cmd_reply_line(buf);
        break;
    }
    case BSP_UART_CMD_STAT: {
        uint32_t duty_permil = (uint32_t)(((uint64_t)ctx->out.buck_duty_q16 * 1000u) >> 16);
        const char *mode = ctx->out.mode_cv ? "CV" : "CC";
        (void)snprintf(buf, sizeof(buf),
                       "OK VOUT=%lu IOUT=%lu VBUS=%lu VBOOST=%lu DUTY=%lu MODE=%s FAULT=%u",
                       (unsigned long)ctx->in.vout_mv, (unsigned long)ctx->in.iout_ma,
                       (unsigned long)ctx->in.vbus_mv, (unsigned long)ctx->in.vboost_mv,
                       (unsigned long)duty_permil, mode, (unsigned int)ctx->fault);
        cmd_reply_line(buf);
        break;
    }
    case BSP_UART_CMD_SET_V: {
        uint8_t r = app_control_set_vset(ctx, (uint32_t)cmd.value * 100u);
        cmd_reply_line((r == APP_SET_OK) ? "OK" : ((r == APP_SET_ERR_INTERLOCK) ? "ERR INTERLOCK" : "ERR RANGE"));
        break;
    }
    case BSP_UART_CMD_SET_I: {
        /* 先按 32 位换算 mA 再判上限，防大数值截断到 uint16 后误通过 */
        uint32_t ma = ((uint32_t)cmd.value > 65535u) ? 0xFFFFFFFFu : ((uint32_t)cmd.value * 10u);
        uint8_t r = (ma > ISET_MAX_MA) ? APP_SET_ERR_RANGE : app_control_set_iset(ctx, (uint16_t)ma);
        cmd_reply_line((r == APP_SET_OK) ? "OK" : "ERR RANGE");
        break;
    }
    case BSP_UART_CMD_SET_VB: {
        uint8_t r = app_control_set_vbset(ctx, (uint32_t)cmd.value * 500u);
        cmd_reply_line((r == APP_SET_OK) ? "OK" : ((r == APP_SET_ERR_INTERLOCK) ? "ERR INTERLOCK" : "ERR RANGE"));
        break;
    }
    case BSP_UART_CMD_OUT_ON:
        if (ctx->state == APP_ST_STANDBY) {
            app_control_request_out_on(ctx);
            cmd_reply_line("OK");
        } else {
            cmd_reply_line("ERR STATE");
        }
        break;
    case BSP_UART_CMD_OUT_OFF:
        if (ctx->state == APP_ST_RUN) {
            app_control_request_out_off(ctx);
            cmd_reply_line("OK");
        } else {
            cmd_reply_line("ERR STATE");
        }
        break;
    case BSP_UART_CMD_RESET:
        if (ctx->state != APP_ST_FAULT && ctx->state != APP_ST_STANDBY) {
            cmd_reply_line("ERR STATE");
        } else if (ctx->in.vbus_mv < APP_INIT_VBUS_MAX_MV && ctx->in.vout_mv < APP_INIT_VOUT_MAX_MV) {
            app_control_reset(ctx);
            cmd_reply_line("OK");
        } else {
            cmd_reply_line("ERR WAIT_DISCHARGE");
        }
        break;
    case BSP_UART_CMD_SAVE:
        /* TODO(上板): 写 Flash 末页参数（docs/15 §2.3）；当前工程未含 Flash 驱动，显式报不支持 */
        cmd_reply_line("ERR NOT_SUPPORTED");
        break;
    case BSP_UART_CMD_CSV_ON:
        s_csv_on = 1u;
        s_csv_last_ms = 0u;
        cmd_reply_line("OK");
        break;
    case BSP_UART_CMD_CSV_OFF:
        s_csv_on = 0u;
        cmd_reply_line("OK");
        break;
    case BSP_UART_CMD_RATE:
        if (cmd.value < 1 || cmd.value > 100) {
            cmd_reply_line("ERR RANGE");
        } else {
            s_csv_rate_hz = (uint32_t)cmd.value;
            cmd_reply_line("OK");
        }
        break;
    case BSP_UART_CMD_HELP:
        cmd_reply_line("OK GET STAT SET_V SET_I SET_VB OUT_ON OUT_OFF RESET SAVE CSV RATE HELP");
        break;
    case BSP_UART_CMD_ERR_RANGE:
        cmd_reply_line("ERR RANGE");
        break;
    case BSP_UART_CMD_ERR_CMD:
    default:
        cmd_reply_line("ERR CMD");
        break;
    }
}

void app_cmd_task(app_ctx_t *ctx, uint32_t now_ms)
{
    uint32_t period;
    uint32_t duty_permil;

    if (!ctx || s_csv_on == 0u) return;
    period = 1000u / s_csv_rate_hz;
    if (period == 0u) period = 1u;
    if ((uint32_t)(now_ms - s_csv_last_ms) < period) return;

    s_csv_last_ms = now_ms;
    duty_permil = (uint32_t)(((uint64_t)ctx->out.buck_duty_q16 * 1000u) >> 16);
    bsp_uart_send_csv(now_ms, ctx->in.vout_mv, ctx->in.iout_ma, ctx->in.vbus_mv,
                      ctx->in.vboost_mv, duty_permil,
                      ctx->out.mode_cv ? "CV" : "CC", (uint8_t)ctx->fault);
}
