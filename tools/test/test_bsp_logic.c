/**
 * @file test_bsp_logic.c
 * @brief 主机端测试：app_cmd 串口命令解析/执行、bsp_uart_parse 边界、app_control_set_* 步进校验、
 *        bsp_adc 换算/ADC-DMA 链接（E5-27/E5-32/E5-33/E5-34）
 * @details 链接 tools/test/hal_stub（非真实 HAL，仅主机桩）与 firmware 源码；不替代真实 STM32 HAL + ARM 编译。
 * 编译运行（仓库根目录）：
 *   gcc -std=c99 -Wall -Wextra -Werror -Itools/test/hal_stub -Ifirmware/app -Ifirmware/core -Ifirmware/bsp \
 *       tools/test/test_bsp_logic.c tools/test/hal_stub/hal_stub.c \
 *       firmware/core/ps_ctrl_core.c firmware/app/app_logic.c firmware/app/app_control.c firmware/app/app_cmd.c \
 *       firmware/bsp/bsp_uart.c firmware/bsp/bsp_pwm.c firmware/bsp/bsp_gpio.c firmware/bsp/bsp_adc.c \
 *       -o build/test_bsp_logic.exe -lm
 */
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "stm32f1xx_hal.h"
#include "bsp_adc.h"
#include "bsp_uart.h"
#include "bsp_gpio.h"
#include "app_control.h"
#include "app_cmd.h"

extern DMA_HandleTypeDef s_hdma_adc1;
extern DMA_HandleTypeDef *g_stub_dma_last;
extern int g_stub_adc_dma_null;
extern int g_stub_adc_dma_mismatch;
extern int g_stub_adc_start_calls;
extern int g_stub_adc_start_ok;
extern int g_stub_nvic_enabled[64];
extern uint32_t g_stub_nvic_prio[64];
extern int g_stub_pb13_low;
extern int g_stub_uart_tx_len;
extern char g_stub_uart_tx_buf[2048];

static int g_checks = 0;
static int g_fails = 0;
#define CHECK(cond, msg) do { \
    g_checks++; \
    if (cond) { printf("[PASS] %s\n", msg); } \
    else { g_fails++; printf("[FAIL] %s  (line %d)\n", msg, __LINE__); } \
} while (0)

static void uart_clear(void)
{
    g_stub_uart_tx_len = 0;
    g_stub_uart_tx_buf[0] = '\0';
}

static const char *cmd_run(app_ctx_t *ctx, const char *line)
{
    uart_clear();
    app_cmd_handle_line(ctx, line);
    return g_stub_uart_tx_buf;
}

/* ====================================================================== */
/* 1) bsp_uart_parse 边界/非法值（≥12 例）                                  */
/* ====================================================================== */
typedef struct {
    const char *line;
    uint8_t ret;
    bsp_uart_cmd_id_t id;
    int32_t value;
} parse_case_t;

static void test_uart_parse(void)
{
    static const parse_case_t cases[] = {
        { "GET",             1u, BSP_UART_CMD_GET,         0 },
        { "  stat\r",        1u, BSP_UART_CMD_STAT,        0 },
        { "SET V=12.0",      1u, BSP_UART_CMD_SET_V,       120 },
        { "set v=55",        1u, BSP_UART_CMD_SET_V,       550 },
        { "SET V=0.4",       1u, BSP_UART_CMD_SET_V,       4 },
        { "SET V=12.05",     1u, BSP_UART_CMD_ERR_RANGE,   0 },
        { "SET V=",          1u, BSP_UART_CMD_ERR_RANGE,   0 },
        { "SET V=-1",        1u, BSP_UART_CMD_ERR_RANGE,   0 },
        { "SET V=abc",       1u, BSP_UART_CMD_ERR_RANGE,   0 },
        { "SET I=1",         1u, BSP_UART_CMD_SET_I,       100 },
        { "SET I=0.50",      1u, BSP_UART_CMD_SET_I,       50 },
        { "SET I=0.05",      1u, BSP_UART_CMD_SET_I,       5 },
        { "SET I=0.505",     1u, BSP_UART_CMD_ERR_RANGE,   0 },
        { "SET I=1.005",     1u, BSP_UART_CMD_ERR_RANGE,   0 },
        { "SET VB=60.0",     1u, BSP_UART_CMD_SET_VB,      120 },
        { "SET VB=65.5",     1u, BSP_UART_CMD_SET_VB,      131 },
        { "SET VB=60",       1u, BSP_UART_CMD_SET_VB,      120 },
        { "SET VB=60.3",     1u, BSP_UART_CMD_ERR_RANGE,   0 },
        { "SET X=1",         1u, BSP_UART_CMD_ERR_CMD,     0 },
        { "OUT ON",          1u, BSP_UART_CMD_OUT_ON,      0 },
        { "out off",         1u, BSP_UART_CMD_OUT_OFF,     0 },
        { "RESET",           1u, BSP_UART_CMD_RESET,       0 },
        { "SAVE",            1u, BSP_UART_CMD_SAVE,        0 },
        { "CSV ON",          1u, BSP_UART_CMD_CSV_ON,      0 },
        { "CSV OFF",         1u, BSP_UART_CMD_CSV_OFF,     0 },
        { "RATE=10",         1u, BSP_UART_CMD_RATE,        10 },
        { "RATE=0",          1u, BSP_UART_CMD_ERR_RANGE,   0 },
        { "RATE=101",        1u, BSP_UART_CMD_ERR_RANGE,   0 },
        { "RATE=10.5",       1u, BSP_UART_CMD_ERR_RANGE,   0 },
        { "HELP",            1u, BSP_UART_CMD_HELP,        0 },
        { "FOO",             1u, BSP_UART_CMD_ERR_CMD,     0 },
        { "",                0u, BSP_UART_CMD_NONE,        0 },
        { "   \r",           0u, BSP_UART_CMD_NONE,        0 },
    };
    size_t i;
    int pass = 1;
    for (i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
        bsp_uart_cmd_t c;
        uint8_t r = bsp_uart_parse(cases[i].line, &c);
        if (r != cases[i].ret || c.id != cases[i].id || c.value != cases[i].value) {
            pass = 0;
            printf("  parse mismatch '%s': r=%u id=%d val=%d (exp r=%u id=%d val=%d)\n",
                   cases[i].line, (unsigned)r, (int)c.id, (int)c.value,
                   (unsigned)cases[i].ret, (int)cases[i].id, (int)cases[i].value);
        }
    }
    CHECK(pass, "bsp_uart_parse: 33 例边界/非法值全部匹配（GET/SET V/I/VB/RATE/OUT/CSV/空行/超精度）");
    {
        char longline[80];
        bsp_uart_cmd_t c;
        uint8_t r;
        memset(longline, 'A', 60);
        longline[60] = '\0';
        r = bsp_uart_parse(longline, &c);
        CHECK(r == 1u && c.id == BSP_UART_CMD_ERR_CMD,
              "bsp_uart_parse: 超长行(60 字符>47) -> ERR_CMD");
    }
}

/* ====================================================================== */
/* 2) app_cmd.c 串口命令执行（≥12 例边界/非法值）                           */
/* ====================================================================== */
static void test_app_cmd(void)
{
    app_ctx_t ctx;

    app_control_init(&ctx);
    app_cmd_init();
    CHECK(ctx.vset_mv == 12000u && ctx.iset_ma == 500u && ctx.vbset_mv == 65000u,
          "app_control_init: 默认 12.0V/0.50A/65.0V");

    CHECK(strcmp(cmd_run(&ctx, "GET"), "OK V=12.00 I=0.500 VB=65.0 MODE=CV OUT=0\n") == 0,
          "app_cmd GET: 默认设定回显格式");

    ctx.out.mode_cv = 1u;
    ctx.out.buck_duty_q16 = 32768u;   /* 0.5 -> DUTY=500‰ */
    ctx.in.vout_mv = 12000u; ctx.in.iout_ma = 500u;
    ctx.in.vbus_mv = 21650u; ctx.in.vboost_mv = 65000u;
    CHECK(strcmp(cmd_run(&ctx, "STAT"),
                 "OK VOUT=12000 IOUT=500 VBUS=21650 VBOOST=65000 DUTY=500 MODE=CV FAULT=0\n") == 0,
          "app_cmd STAT: 遥测格式与 DUTY 千分比换算");

    CHECK(strcmp(cmd_run(&ctx, "SET V=24.0"), "OK\n") == 0 && ctx.vset_mv == 24000u,
          "app_cmd SET V=24.0 -> OK / 24000mV");
    CHECK(strcmp(cmd_run(&ctx, "SET V=24.05"), "ERR RANGE\n") == 0 && ctx.vset_mv == 24000u,
          "app_cmd SET V=24.05（超 0.1V 步进）-> ERR RANGE，设定不变");
    CHECK(strcmp(cmd_run(&ctx, "SET V=0.4"), "ERR RANGE\n") == 0,
          "app_cmd SET V=0.4（<0.5V 下限）-> ERR RANGE");
    CHECK(strcmp(cmd_run(&ctx, "SET V=56.0"), "ERR RANGE\n") == 0,
          "app_cmd SET V=56.0（>55V 上限）-> ERR RANGE");
    CHECK(strcmp(cmd_run(&ctx, "SET V=54.0"), "OK\n") == 0 && ctx.vset_mv == 54000u,
          "app_cmd SET V=54.0 -> OK");
    CHECK(strcmp(cmd_run(&ctx, "SET V=55.0"), "OK\n") == 0 && ctx.vset_mv == 55000u,
          "app_cmd SET V=55.0（上限边界）-> OK");
    CHECK(strcmp(cmd_run(&ctx, "SET VB=57.0"), "ERR INTERLOCK\n") == 0 && ctx.vbset_mv == 65000u,
          "app_cmd SET VB=57.0（57V < Vset 55V+3V 联锁）-> ERR INTERLOCK，设定不变");
    CHECK(strcmp(cmd_run(&ctx, "SET V=12.0"), "OK\n") == 0 && ctx.vset_mv == 12000u,
          "app_cmd SET V=12.0 -> OK（恢复）");

    CHECK(strcmp(cmd_run(&ctx, "SET I=0.50"), "OK\n") == 0 && ctx.iset_ma == 500u,
          "app_cmd SET I=0.50 -> OK / 500mA");
    CHECK(strcmp(cmd_run(&ctx, "SET I=1.00"), "OK\n") == 0 && ctx.iset_ma == 1000u,
          "app_cmd SET I=1.00 -> OK / 1000mA（上限边界）");
    CHECK(strcmp(cmd_run(&ctx, "SET I=1.01"), "ERR RANGE\n") == 0 && ctx.iset_ma == 1000u,
          "app_cmd SET I=1.01（>1A）-> ERR RANGE");
    CHECK(strcmp(cmd_run(&ctx, "SET I=0.04"), "ERR RANGE\n") == 0,
          "app_cmd SET I=0.04（<0.05A 下限）-> ERR RANGE");
    CHECK(strcmp(cmd_run(&ctx, "SET I=0.505"), "ERR RANGE\n") == 0,
          "app_cmd SET I=0.505（>2 位小数）-> ERR RANGE");
    CHECK(strcmp(cmd_run(&ctx, "SET I=0.50"), "OK\n") == 0,
          "app_cmd SET I=0.50 -> OK（恢复）");

    CHECK(strcmp(cmd_run(&ctx, "SET VB=60.0"), "OK\n") == 0 && ctx.vbset_mv == 60000u,
          "app_cmd SET VB=60.0 -> OK / 60000mV");
    CHECK(strcmp(cmd_run(&ctx, "SET VB=60.3"), "ERR RANGE\n") == 0 && ctx.vbset_mv == 60000u,
          "app_cmd SET VB=60.3（非 0.5V 步进）-> ERR RANGE，设定不变");
    CHECK(strcmp(cmd_run(&ctx, "SET VB=65.5"), "ERR RANGE\n") == 0,
          "app_cmd SET VB=65.5（>65V 上限）-> ERR RANGE");
    CHECK(strcmp(cmd_run(&ctx, "SET VB=65.0"), "OK\n") == 0 && ctx.vbset_mv == 65000u,
          "app_cmd SET VB=65.0 -> OK（恢复）");
    CHECK(strcmp(cmd_run(&ctx, "SET V=30.0"), "OK\n") == 0, "app_cmd SET V=30.0 -> OK");
    CHECK(strcmp(cmd_run(&ctx, "SET VB=30.0"), "ERR INTERLOCK\n") == 0 && ctx.vbset_mv == 65000u,
          "app_cmd SET VB=30.0（VBset < Vset+3V 联锁）-> ERR INTERLOCK");
    CHECK(strcmp(cmd_run(&ctx, "SET V=12.0"), "OK\n") == 0, "app_cmd SET V=12.0 -> OK（恢复）");

    CHECK(strcmp(cmd_run(&ctx, "RATE=10"), "OK\n") == 0, "app_cmd RATE=10 -> OK");
    CHECK(strcmp(cmd_run(&ctx, "RATE=0"), "ERR RANGE\n") == 0, "app_cmd RATE=0 -> ERR RANGE");
    CHECK(strcmp(cmd_run(&ctx, "RATE=101"), "ERR RANGE\n") == 0, "app_cmd RATE=101 -> ERR RANGE");
    CHECK(strcmp(cmd_run(&ctx, "OUT ON"), "ERR STATE\n") == 0,
          "app_cmd OUT ON（INIT 非 STANDBY）-> ERR STATE");
    CHECK(strcmp(cmd_run(&ctx, "OUT OFF"), "ERR STATE\n") == 0,
          "app_cmd OUT OFF（INIT 非 RUN）-> ERR STATE");
    CHECK(strcmp(cmd_run(&ctx, "RESET"), "ERR STATE\n") == 0,
          "app_cmd RESET（INIT 非 FAULT/STANDBY）-> ERR STATE");
    CHECK(strcmp(cmd_run(&ctx, "SAVE"), "ERR NOT_SUPPORTED\n") == 0,
          "app_cmd SAVE（未实现 Flash）-> ERR NOT_SUPPORTED");
    CHECK(strcmp(cmd_run(&ctx, "HELP"),
                 "OK GET STAT SET_V SET_I SET_VB OUT_ON OUT_OFF RESET SAVE CSV RATE HELP\n") == 0,
          "app_cmd HELP -> 命令列表");
    CHECK(strcmp(cmd_run(&ctx, "FOO"), "ERR CMD\n") == 0, "app_cmd 未知命令 -> ERR CMD");
    CHECK(strcmp(cmd_run(&ctx, "SET X=1"), "ERR CMD\n") == 0, "app_cmd SET X=1 -> ERR CMD");
    CHECK(strcmp(cmd_run(&ctx, "CSV ON"), "OK\n") == 0, "app_cmd CSV ON -> OK");
    CHECK(strcmp(cmd_run(&ctx, "CSV OFF"), "OK\n") == 0, "app_cmd CSV OFF -> OK");

    /* CSV 遥测节拍：10Hz -> 100ms 周期 */
    app_cmd_init();
    uart_clear();
    app_cmd_task(&ctx, 100u);
    CHECK(g_stub_uart_tx_len == 0, "app_cmd_task: CSV 默认关闭不输出");
    (void)cmd_run(&ctx, "CSV ON");
    uart_clear();
    app_cmd_task(&ctx, 100u);
    CHECK(strstr(g_stub_uart_tx_buf, "100,12000,500,21650,65000,500,CV,0\r\n") != NULL,
          "app_cmd_task: CSV ON 后输出 t,Vout,Iout,Vbus,Vboost,duty‰,mode,fault");
    uart_clear();
    app_cmd_task(&ctx, 150u);
    CHECK(g_stub_uart_tx_len == 0, "app_cmd_task: 10Hz 周期内（+50ms）不重复输出");
}

/* ====================================================================== */
/* 3) app_control_set_* 步进校验（E5-32，≥8 例）                            */
/* ====================================================================== */
static void test_set_api_steps(void)
{
    app_ctx_t ctx;
    app_control_init(&ctx);

    CHECK(app_control_set_vset(&ctx, 12000u) == APP_SET_OK && ctx.vset_mv == 12000u,
          "set_vset(12000) 0.1V 整数倍 -> OK");
    CHECK(app_control_set_vset(&ctx, 12050u) == APP_SET_ERR_RANGE,
          "set_vset(12050) 非 100mV 步进 -> ERR_RANGE");
    CHECK(app_control_set_vset(&ctx, 12001u) == APP_SET_ERR_RANGE,
          "set_vset(12001) 非 100mV 步进 -> ERR_RANGE");
    CHECK(app_control_set_vset(&ctx, 400u) == APP_SET_ERR_RANGE,
          "set_vset(400) < 0.5V 下限 -> ERR_RANGE");
    CHECK(app_control_set_vset(&ctx, 55100u) == APP_SET_ERR_RANGE,
          "set_vset(55100) > 55V 上限 -> ERR_RANGE");
    CHECK(app_control_set_vset(&ctx, 55000u) == APP_SET_OK && ctx.vset_mv == 55000u,
          "set_vset(55000) 上限边界 -> OK");
    CHECK(app_control_set_vset(&ctx, 12000u) == APP_SET_OK, "set_vset(12000) 恢复");
    CHECK(app_control_set_vbset(&ctx, 30000u) == APP_SET_OK && ctx.vbset_mv == 30000u,
          "set_vbset(30000) 下界 OK（用于联锁测试）");
    CHECK(app_control_set_vset(&ctx, 28000u) == APP_SET_ERR_INTERLOCK,
          "set_vset(28000) 与 Vbset=30V 联锁不满足 -> ERR_INTERLOCK");
    CHECK(app_control_set_vbset(&ctx, 65000u) == APP_SET_OK && ctx.vbset_mv == 65000u,
          "set_vbset(65000) 恢复");

    CHECK(app_control_set_iset(&ctx, 500u) == APP_SET_OK && ctx.iset_ma == 500u,
          "set_iset(500) 10mA 整数倍 -> OK");
    CHECK(app_control_set_iset(&ctx, 505u) == APP_SET_ERR_RANGE,
          "set_iset(505) 非 10mA 步进 -> ERR_RANGE");
    CHECK(app_control_set_iset(&ctx, 45u) == APP_SET_ERR_RANGE,
          "set_iset(45) < 50mA 下限 -> ERR_RANGE");
    CHECK(app_control_set_iset(&ctx, 1000u) == APP_SET_OK && ctx.iset_ma == 1000u,
          "set_iset(1000) 上限边界 -> OK");
    CHECK(app_control_set_iset(&ctx, 1010u) == APP_SET_ERR_RANGE,
          "set_iset(1010) > 1A 上限 -> ERR_RANGE");
    CHECK(app_control_set_iset(&ctx, 1001u) == APP_SET_ERR_RANGE,
          "set_iset(1001) 非 10mA 步进 -> ERR_RANGE");

    CHECK(app_control_set_vbset(&ctx, 60000u) == APP_SET_OK && ctx.vbset_mv == 60000u,
          "set_vbset(60000) 0.5V 整数倍 -> OK");
    CHECK(app_control_set_vbset(&ctx, 60300u) == APP_SET_ERR_RANGE,
          "set_vbset(60300) 非 500mV 步进 -> ERR_RANGE");
    CHECK(app_control_set_vbset(&ctx, 65500u) == APP_SET_ERR_RANGE,
          "set_vbset(65500) > 65V 上限 -> ERR_RANGE");
    CHECK(app_control_set_vbset(&ctx, 29500u) == APP_SET_ERR_RANGE,
          "set_vbset(29500) < 30V 下限 -> ERR_RANGE");
    CHECK(app_control_set_vbset(&ctx, 65000u) == APP_SET_OK && ctx.vbset_mv == 65000u,
          "set_vbset(65000) 上限边界 -> OK");
    CHECK(app_control_set_vbset(&ctx, 65000u) == APP_SET_OK, "set_vbset(65000) 边界再次 OK");
    CHECK(app_control_set_vset(&ctx, 30000u) == APP_SET_OK, "set_vset(30000) 用于联锁测试");
    CHECK(app_control_set_vbset(&ctx, 32000u) == APP_SET_ERR_INTERLOCK,
          "set_vbset(32000) < Vset+3V 联锁 -> ERR_INTERLOCK");
}

/* ====================================================================== */
/* 4) bsp_adc 换算/常量 + ADC-DMA 链接（E5-27/E5-34/E5-35）                */
/* ====================================================================== */
static void test_bsp_adc(void)
{
    bsp_adc_raw_t raw;
    bsp_adc_meas_t m;
    uint32_t fs, v72;

    bsp_adc_init();
    CHECK(g_stub_adc_dma_null == 0 && g_stub_adc_dma_mismatch == 0 &&
          g_stub_adc_start_calls == 1 && g_stub_adc_start_ok == 1,
          "E5-27: ADC handle DMA_Handle 已链接（__HAL_LINKDMA）后再 HAL_ADC_Start_DMA，非空且指向 s_hdma_adc1");
    CHECK(g_stub_nvic_enabled[DMA1_Channel1_IRQn] == 1 && g_stub_nvic_prio[DMA1_Channel1_IRQn] == 2u,
          "E5-27: DMA1_Channel1_IRQn 已使能，抢占优先级 2");
    CHECK(g_stub_dma_last == &s_hdma_adc1, "E5-27: HAL_DMA_Init 使用 s_hdma_adc1 句柄");

    CHECK(bsp_adc_scale(0u, 65536, 0) == 0u, "adc_scale: raw=0 -> 0");
    CHECK(bsp_adc_scale(4095u, 65536, 0) == 4095u, "adc_scale: K=1(Q16) 线性");
    CHECK(bsp_adc_scale(10u, 65536, -50) == 0u, "adc_scale: 负值钳 0");

    fs = bsp_adc_scale(4095u, ADC_K_VBOOST_Q16, ADC_O_VBOOST_MV);
    CHECK(fs >= 80040u && fs <= 80048u,
          "E5-34: K_VBOOST=1281020（100k/4.3k=24.2558）满量程 ≈80044mV（80.04V）");
    v72 = bsp_adc_scale(3683u, ADC_K_VBOOST_Q16, ADC_O_VBOOST_MV);
    CHECK(v72 > 71900u && v72 < 72100u,
          "E5-34: 72V 对应 ADC 约 2.968V（raw≈3683）-> 换算 ≈72.0V（旧 4.7k 将饱和到 ~73.5V 满量程）");
    CHECK((uint32_t)((3300u * 104.3 * 100u) / 4.3) / 100u == 80044u,
          "E5-34: 分压比 104.3/4.3 满量程 80.044V 复算");

    raw.vout = 4095u; raw.iout = 4095u; raw.vbus = 4095u; raw.vboost = 4095u;
    bsp_adc_convert(&raw, &m);
    CHECK(m.vout_mv >= 68000u && m.vout_mv <= 68010u,
          "bsp_adc_convert: Vout 满量程 ≈68.00V（K=1088368）");
    CHECK(m.iout_ma >= 1318u && m.iout_ma <= 1322u,
          "bsp_adc_convert: Iout 满量程 ≈1.32A（K=21125）");
    CHECK(m.vbus_mv >= 36295u && m.vbus_mv <= 36305u,
          "bsp_adc_convert: Vbus 满量程 ≈36.3V（K=580942）");
    CHECK(m.vboost_mv >= 80040u && m.vboost_mv <= 80048u,
          "bsp_adc_convert: Vboost 满量程 ≈80.04V（E5-34 新分压）");

    raw.vout = 723u; raw.iout = 1552u; raw.vbus = 2442u; raw.vboost = 3325u;
    bsp_adc_convert(&raw, &m);
    CHECK(m.vout_mv >= 11995u && m.vout_mv <= 12015u,
          "bsp_adc_convert: 12.00V 附近（raw=723）");
    CHECK(m.iout_ma >= 495u && m.iout_ma <= 505u,
          "bsp_adc_convert: 0.50A 附近（raw=1552）");
    CHECK(m.vbus_mv >= 21600u && m.vbus_mv <= 21700u,
          "bsp_adc_convert: 21.65V 附近（raw=2442）");
    CHECK(m.vboost_mv >= 64900u && m.vboost_mv <= 65100u,
          "bsp_adc_convert: 65.0V 附近（raw=3325，R8=4.3k）");
    {
        bsp_adc_raw_t avg;
        DMA1_Channel1->CNDTR = 80u;
        bsp_adc_read_avg(&avg);
        CHECK(avg.vout == 0u && avg.iout == 0u && avg.vbus == 0u && avg.vboost == 0u,
              "bsp_adc_read_avg: 启动后读取最近 5 组（桩缓冲为 0）不越界");
    }
}

/* ====================================================================== */
/* 5) E5-32：app_control_fault 请求码由 tick 处理 + PB13 故障输入接入        */
/* ====================================================================== */
static void test_control_fault_integration(void)
{
    app_ctx_t c1, c2;

    app_control_init(&c1);
    app_control_fault(&c1, APP_FLT_VBUS_OVP);
    CHECK(c1.req_fault_code == (uint8_t)APP_FLT_VBUS_OVP && c1.logic.state == APP_ST_INIT &&
          c1.state == APP_ST_INIT,
          "E5-32: app_control_fault 仅写请求码（不直接改 logic/寄存器，主循环无竞争）");
    app_control_tick_10k(&c1);
    CHECK(c1.state == APP_ST_FAULT && c1.fault == APP_FLT_VBUS_OVP &&
          c1.req_fault_code == 0u,
          "E5-32: 下一 10kHz tick 内处理故障请求 -> FAULT(VBUS_OVP) 并清请求码");

    app_control_init(&c2);
    g_stub_pb13_low = 1;
    CHECK(bsp_gpio_fault_in() == 1u, "E5-32: bsp_gpio_fault_in() 读 PB13 低=故障有效");
    app_control_tick_10k(&c2);
    g_stub_pb13_low = 0;
    CHECK(bsp_gpio_fault_in() == 0u, "E5-32: PB13 恢复高=无故障");
    CHECK(c2.state == APP_ST_FAULT && c2.fault == APP_FLT_HW_OCP,
          "E5-32: tick 将 PB13 故障 OR 进 bkin_flag -> 立即锁存 FAULT(HW_OCP)");
}

int main(void)
{
    printf("== bsp/cmd/control/adc host tests (ECO-005 E5-27/32/33/34) ==\n");
    test_uart_parse();
    test_app_cmd();
    test_set_api_steps();
    test_bsp_adc();
    test_control_fault_integration();
    printf("== %d checks, %d failed ==\n", g_checks, g_fails);
    return g_fails ? 1 : 0;
}
