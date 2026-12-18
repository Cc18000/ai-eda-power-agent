/**
 * @file bsp_uart.c
 * @brief USART2 收发环形缓冲 + 行协议解析 + CSV 遥测骨架实现（STM32F103 HAL 库）
 * @details RX：单字节 HAL_UART_Receive_IT + HAL_UART_RxCpltCallback 入 64B 环形缓冲；
 *          TX：阻塞 HAL_UART_Transmit（主循环使用，超时 100ms）。
 *          解析器 bsp_uart_parse() 为纯 C（只依赖 string.h），可在主机上单独测试。
 * @note 未在 ARM 工具链下编译验证（本机无 arm-none-eabi-gcc / HAL 包），详见 firmware/README.md。
 */
#include "stm32f1xx_hal.h"
#include "bsp_uart.h"
#include <string.h>
#include <stdio.h>

#define UART_RX_RING     64u    /**< RX 环形缓冲大小（2 的幂，便于取模） */
#define UART_LINE_MAX    64u    /**< 行缓存最大长度（含 '\0' 预留 1 字节） */

static UART_HandleTypeDef s_huart2;      /**< USART2 句柄 */
static uint8_t s_rx_byte = 0u;           /**< HAL 单字节接收暂存 */
static uint8_t s_rx_ring[UART_RX_RING];  /**< RX 环形缓冲（ISR 写 head，主循环读 tail） */
static volatile uint16_t s_rx_head = 0u; /**< 写索引（ISR） */
static volatile uint16_t s_rx_tail = 0u; /**< 读索引（主循环） */
static volatile uint16_t s_rx_drops = 0u;/**< 环形缓冲溢出丢字节计数 */

/* ====================================================================== */
/* RX 环形缓冲                                                             */
/* ====================================================================== */

/** @brief ISR 入队一个字节（满则丢弃并计数） */
static void rx_push(uint8_t b)
{
    uint16_t next = (uint16_t)((s_rx_head + 1u) % UART_RX_RING);
    if (next == s_rx_tail) {
        s_rx_drops++;
        return;
    }
    s_rx_ring[s_rx_head] = b;
    s_rx_head = next;
}

/** @brief 主循环出队一个字节；1=成功，0=空 */
static uint8_t rx_pop(uint8_t *b)
{
    if (s_rx_tail == s_rx_head) return 0u;
    *b = s_rx_ring[s_rx_tail];
    s_rx_tail = (uint16_t)((s_rx_tail + 1u) % UART_RX_RING);
    return 1u;
}

/** @brief HAL 接收完成回调：入队并重新武装下一字节接收 */
void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART2) {
        rx_push(s_rx_byte);
        (void)HAL_UART_Receive_IT(&s_huart2, &s_rx_byte, 1u);
    }
}

/** @brief HAL 接收错误回调（ORE/FE/NE/PE）：重新武装接收，避免中断卡死 */
void HAL_UART_ErrorCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART2) {
        (void)HAL_UART_Receive_IT(&s_huart2, &s_rx_byte, 1u);
    }
}

/* ====================================================================== */
/* 硬件初始化 / 收发                                                       */
/* ====================================================================== */

void bsp_uart_init(void)
{
    GPIO_InitTypeDef g;

    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_USART2_CLK_ENABLE();

    /* PA2 = USART2_TX 复用推挽；PA3 = USART2_RX 输入上拉 */
    memset(&g, 0, sizeof(g));
    g.Pin = GPIO_PIN_2;
    g.Mode = GPIO_MODE_AF_PP;
    g.Speed = GPIO_SPEED_FREQ_HIGH;
    HAL_GPIO_Init(GPIOA, &g);
    memset(&g, 0, sizeof(g));
    g.Pin = GPIO_PIN_3;
    g.Mode = GPIO_MODE_INPUT;
    g.Pull = GPIO_PULLUP;
    HAL_GPIO_Init(GPIOA, &g);

    memset(&s_huart2, 0, sizeof(s_huart2));
    s_huart2.Instance = USART2;
    s_huart2.Init.BaudRate = 115200u;
    s_huart2.Init.WordLength = UART_WORDLENGTH_8B;
    s_huart2.Init.StopBits = UART_STOPBITS_1;
    s_huart2.Init.Parity = UART_PARITY_NONE;
    s_huart2.Init.Mode = UART_MODE_TX_RX;
    s_huart2.Init.HwFlowCtl = UART_HWCONTROL_NONE;
    s_huart2.Init.OverSampling = UART_OVERSAMPLING_16;
    if (HAL_UART_Init(&s_huart2) != HAL_OK) return;

    HAL_NVIC_SetPriority(USART2_IRQn, 3, 0);   /* 低于 TIM2 控制中断（1） */
    HAL_NVIC_EnableIRQ(USART2_IRQn);
    (void)HAL_UART_Receive_IT(&s_huart2, &s_rx_byte, 1u);
}

void bsp_uart_irq_handler(void)
{
    HAL_UART_IRQHandler(&s_huart2);
}

void bsp_uart_write(const uint8_t *data, uint16_t len)
{
    if (!data || len == 0u) return;
    (void)HAL_UART_Transmit(&s_huart2, (uint8_t *)(uintptr_t)data, len, 100u);
}

void bsp_uart_puts(const char *s)
{
    size_t len;
    if (!s) return;
    len = strlen(s);
    if (len == 0u) return;
    bsp_uart_write((const uint8_t *)s, (uint16_t)((len > 0xFFFFu) ? 0xFFFFu : len));
}

uint8_t bsp_uart_getline(char *buf, uint16_t max_len)
{
    static char acc[UART_LINE_MAX];
    static uint16_t acc_len = 0u;
    static uint8_t overflow = 0u;
    uint8_t b;

    if (!buf || max_len == 0u) return 0u;

    while (rx_pop(&b)) {
        if (b == (uint8_t)'\r') continue;
        if (b == (uint8_t)'\n') {
            if (overflow != 0u || acc_len == 0u) {
                /* 超长行或空行：丢弃 */
                acc_len = 0u;
                overflow = 0u;
                continue;
            }
            {
                uint16_t n = (acc_len < (uint16_t)(max_len - 1u)) ? acc_len : (uint16_t)(max_len - 1u);
                memcpy(buf, acc, n);
                buf[n] = '\0';
            }
            acc_len = 0u;
            overflow = 0u;
            return 1u;
        }
        if (acc_len < (uint16_t)(UART_LINE_MAX - 1u)) {
            acc[acc_len++] = (char)b;
        } else {
            overflow = 1u;   /* 超过 63 字节：整行丢弃直到 '\n' */
        }
    }
    return 0u;
}

/* ====================================================================== */
/* 协议解析（纯 C）                                                         */
/* ====================================================================== */

/**
 * @brief 规范化输入行：去首尾/重复空格，小写转大写，去 '\r'
 * @param line 输入
 * @param out  输出（大写、单空格分隔）
 * @param outsz 输出缓冲大小
 * @return 1=成功，0=超长
 */
static uint8_t normalize_line(const char *line, char *out, uint16_t outsz)
{
    uint16_t n = 0u;
    uint8_t pending_space = 0u;

    while (*line != '\0') {
        char ch = *line++;
        if (ch == '\r' || ch == '\n') continue;
        if (ch == ' ' || ch == '\t') {
            if (n > 0u) pending_space = 1u;
            continue;
        }
        if (pending_space != 0u) {
            if ((uint16_t)(n + 2u) > outsz) return 0u;
            out[n++] = ' ';
            pending_space = 0u;
        }
        if (ch >= 'a' && ch <= 'z') ch = (char)(ch - 'a' + 'A');
        if ((uint16_t)(n + 1u) >= outsz) return 0u;
        out[n++] = ch;
    }
    out[n] = '\0';
    return 1u;
}

/**
 * @brief 解析无符号定点小数（整数部分 + 最多 frac_digits 位小数）
 * @param s           数字串（必须以 '\0' 结尾）
 * @param frac_digits 小数位数（0..2）
 * @param scaled      输出：数值 × 10^frac_digits
 * @return 1=成功，0=格式错误（含负数、多余小数位、非数字）
 */
static uint8_t parse_fixed(const char *s, uint8_t frac_digits, uint32_t *scaled)
{
    uint32_t ip = 0u;
    uint32_t fp = 0u;
    uint8_t digits = 0u;
    uint8_t i;

    if (!s || !scaled || *s == '\0') return 0u;

    while (*s >= '0' && *s <= '9') {
        ip = ip * 10u + (uint32_t)(*s - '0');
        if (ip > 100000u) return 0u;   /* 防溢出（设定值上限 65000） */
        s++;
        digits++;
    }
    if (digits == 0u) return 0u;

    if (*s == '.') {
        s++;
        for (i = 0u; i < frac_digits; i++) {
            fp *= 10u;
            if (*s >= '0' && *s <= '9') {
                fp += (uint32_t)(*s - '0');
                s++;
            }
        }
        if (*s >= '0' && *s <= '9') return 0u;   /* 小数位超出规定精度（如 I=0.505） */
    }
    if (*s != '\0') return 0u;

    for (i = 0u; i < frac_digits; i++) ip *= 10u;
    *scaled = ip + fp;
    return 1u;
}

uint8_t bsp_uart_parse(const char *line, bsp_uart_cmd_t *cmd)
{
    char s[48];
    uint32_t v = 0u;

    if (!line || !cmd) return 0u;
    cmd->id = BSP_UART_CMD_NONE;
    cmd->value = 0;

    if (!normalize_line(line, s, (uint16_t)sizeof(s))) {
        cmd->id = BSP_UART_CMD_ERR_CMD;   /* 过长行视为非法命令 */
        return 1u;
    }
    if (s[0] == '\0') return 0u;

    /* ---- 无参数命令 ---- */
    if (strcmp(s, "GET") == 0) { cmd->id = BSP_UART_CMD_GET; return 1u; }
    if (strcmp(s, "STAT") == 0) { cmd->id = BSP_UART_CMD_STAT; return 1u; }
    if (strcmp(s, "RESET") == 0) { cmd->id = BSP_UART_CMD_RESET; return 1u; }
    if (strcmp(s, "SAVE") == 0) { cmd->id = BSP_UART_CMD_SAVE; return 1u; }
    if (strcmp(s, "HELP") == 0) { cmd->id = BSP_UART_CMD_HELP; return 1u; }
    if (strcmp(s, "OUT ON") == 0) { cmd->id = BSP_UART_CMD_OUT_ON; return 1u; }
    if (strcmp(s, "OUT OFF") == 0) { cmd->id = BSP_UART_CMD_OUT_OFF; return 1u; }
    if (strcmp(s, "CSV ON") == 0) { cmd->id = BSP_UART_CMD_CSV_ON; return 1u; }
    if (strcmp(s, "CSV OFF") == 0) { cmd->id = BSP_UART_CMD_CSV_OFF; return 1u; }

    /* ---- RATE=<hz> ---- */
    if (strncmp(s, "RATE=", 5u) == 0) {
        if (!parse_fixed(s + 5, 0u, &v) || v < 1u || v > 100u) {
            cmd->id = BSP_UART_CMD_ERR_RANGE;
            return 1u;
        }
        cmd->id = BSP_UART_CMD_RATE;
        cmd->value = (int32_t)v;
        return 1u;
    }

    /* ---- SET V=/I=/VB= ---- */
    if (strncmp(s, "SET ", 4u) == 0) {
        const char *a = s + 4;
        if (a[0] == 'V' && a[1] == 'B' && a[2] == '=') {
            /* 单位 0.5V：先解析到 0.1V，再须为 5 的倍数 */
            if (!parse_fixed(a + 3, 1u, &v) || (v % 5u) != 0u) {
                cmd->id = BSP_UART_CMD_ERR_RANGE;
                return 1u;
            }
            cmd->id = BSP_UART_CMD_SET_VB;
            cmd->value = (int32_t)(v / 5u);
            return 1u;
        }
        if (a[0] == 'V' && a[1] == '=') {
            if (!parse_fixed(a + 2, 1u, &v)) {
                cmd->id = BSP_UART_CMD_ERR_RANGE;
                return 1u;
            }
            cmd->id = BSP_UART_CMD_SET_V;
            cmd->value = (int32_t)v;   /* 0.1V 单位 */
            return 1u;
        }
        if (a[0] == 'I' && a[1] == '=') {
            if (!parse_fixed(a + 2, 2u, &v)) {
                cmd->id = BSP_UART_CMD_ERR_RANGE;
                return 1u;
            }
            cmd->id = BSP_UART_CMD_SET_I;
            cmd->value = (int32_t)v;   /* 0.01A 单位 */
            return 1u;
        }
        cmd->id = BSP_UART_CMD_ERR_CMD;
        return 1u;
    }

    cmd->id = BSP_UART_CMD_ERR_CMD;
    return 1u;
}

/* ====================================================================== */
/* CSV 遥测                                                                */
/* ====================================================================== */

void bsp_uart_send_csv(uint32_t t_ms, uint32_t vout_mv, uint32_t iout_ma, uint32_t vbus_mv,
                       uint32_t vboost_mv, uint32_t duty_bk_permil, const char *mode, uint8_t fault)
{
    char buf[96];
    int n = snprintf(buf, sizeof(buf), "%lu,%lu,%lu,%lu,%lu,%lu,%s,%u\r\n",
                     (unsigned long)t_ms, (unsigned long)vout_mv, (unsigned long)iout_ma,
                     (unsigned long)vbus_mv, (unsigned long)vboost_mv,
                     (unsigned long)duty_bk_permil, mode ? mode : "?", (unsigned int)fault);
    if (n > 0) {
        uint16_t len = (n < (int)sizeof(buf)) ? (uint16_t)n : (uint16_t)(sizeof(buf) - 1u);
        bsp_uart_write((const uint8_t *)buf, len);
    }
}
