/**
 * @file bsp_oled.c
 * @brief SSD1306 128×64 I2C OLED 最小驱动实现（STM32F103 HAL I2C）
 * @details I2C 地址 0x78（7bit 0x3C<<1）；控制字节 0x00=命令、0x40=数据（作为 MemAddress 传给
 *          HAL_I2C_Mem_Write，MemAddSize=8bit）。无显存镜像，直接按行写 GDDRAM。
 *          字体：5×7 点阵（0x20..0x5A），每字符占 6 列（第 6 列空白）。
 * @note 未在 ARM 工具链下编译验证（本机无 arm-none-eabi-gcc / HAL 包），详见 firmware/README.md。
 */
#include "stm32f1xx_hal.h"
#include "bsp_oled.h"
#include <string.h>

#define OLED_I2C_ADDR    0x78u    /**< SSD1306 7bit 地址 0x3C 左移 1 位 */
#define OLED_CTRL_CMD    0x00u    /**< 后续字节为命令 */
#define OLED_CTRL_DATA   0x40u    /**< 后续字节为 GDDRAM 数据 */
#define OLED_COLS        21u      /**< 128px / 6px = 21 字符/行 */
#define OLED_CMD_TIMEOUT 5u       /**< 命令写超时（ms） */
#define OLED_DAT_TIMEOUT 10u      /**< 数据写超时（ms） */

static I2C_HandleTypeDef s_hi2c1;
static uint8_t s_oled_ready = 0u;
static uint16_t s_oled_err = 0u;

/** @brief 5×7 点阵字库：0x20..0x5A（59 个字符，每字符 5 列，LSB=顶部像素） */
static const uint8_t s_font5x7[59][5] = {
    { 0x00, 0x00, 0x00, 0x00, 0x00 }, /* 0x20 ' ' */
    { 0x00, 0x00, 0x5F, 0x00, 0x00 }, /* 0x21 '!' */
    { 0x00, 0x07, 0x00, 0x07, 0x00 }, /* 0x22 '"' */
    { 0x14, 0x7F, 0x14, 0x7F, 0x14 }, /* 0x23 '#' */
    { 0x24, 0x2A, 0x7F, 0x2A, 0x12 }, /* 0x24 '$' */
    { 0x23, 0x13, 0x08, 0x64, 0x62 }, /* 0x25 '%' */
    { 0x36, 0x49, 0x55, 0x22, 0x50 }, /* 0x26 '&' */
    { 0x00, 0x05, 0x03, 0x00, 0x00 }, /* 0x27 ''' */
    { 0x00, 0x1C, 0x22, 0x41, 0x00 }, /* 0x28 '(' */
    { 0x00, 0x41, 0x22, 0x1C, 0x00 }, /* 0x29 ')' */
    { 0x14, 0x08, 0x3E, 0x08, 0x14 }, /* 0x2A '*' */
    { 0x08, 0x08, 0x3E, 0x08, 0x08 }, /* 0x2B '+' */
    { 0x00, 0x50, 0x30, 0x00, 0x00 }, /* 0x2C ',' */
    { 0x08, 0x08, 0x08, 0x08, 0x08 }, /* 0x2D '-' */
    { 0x00, 0x60, 0x60, 0x00, 0x00 }, /* 0x2E '.' */
    { 0x20, 0x10, 0x08, 0x04, 0x02 }, /* 0x2F '/' */
    { 0x3E, 0x51, 0x49, 0x45, 0x3E }, /* 0x30 '0' */
    { 0x00, 0x42, 0x7F, 0x40, 0x00 }, /* 0x31 '1' */
    { 0x42, 0x61, 0x51, 0x49, 0x46 }, /* 0x32 '2' */
    { 0x21, 0x41, 0x45, 0x4B, 0x31 }, /* 0x33 '3' */
    { 0x18, 0x14, 0x12, 0x7F, 0x10 }, /* 0x34 '4' */
    { 0x27, 0x45, 0x45, 0x45, 0x39 }, /* 0x35 '5' */
    { 0x3C, 0x4A, 0x49, 0x49, 0x30 }, /* 0x36 '6' */
    { 0x01, 0x71, 0x09, 0x05, 0x03 }, /* 0x37 '7' */
    { 0x36, 0x49, 0x49, 0x49, 0x36 }, /* 0x38 '8' */
    { 0x06, 0x49, 0x49, 0x29, 0x1E }, /* 0x39 '9' */
    { 0x00, 0x36, 0x36, 0x00, 0x00 }, /* 0x3A ':' */
    { 0x00, 0x56, 0x36, 0x00, 0x00 }, /* 0x3B ';' */
    { 0x00, 0x08, 0x14, 0x22, 0x41 }, /* 0x3C '<' */
    { 0x14, 0x14, 0x14, 0x14, 0x14 }, /* 0x3D '=' */
    { 0x41, 0x22, 0x14, 0x08, 0x00 }, /* 0x3E '>' */
    { 0x02, 0x01, 0x51, 0x09, 0x06 }, /* 0x3F '?' */
    { 0x32, 0x49, 0x79, 0x41, 0x3E }, /* 0x40 '@' */
    { 0x7E, 0x11, 0x11, 0x11, 0x7E }, /* 0x41 'A' */
    { 0x7F, 0x49, 0x49, 0x49, 0x36 }, /* 0x42 'B' */
    { 0x3E, 0x41, 0x41, 0x41, 0x22 }, /* 0x43 'C' */
    { 0x7F, 0x41, 0x41, 0x22, 0x1C }, /* 0x44 'D' */
    { 0x7F, 0x49, 0x49, 0x49, 0x41 }, /* 0x45 'E' */
    { 0x7F, 0x09, 0x09, 0x09, 0x01 }, /* 0x46 'F' */
    { 0x3E, 0x41, 0x49, 0x49, 0x7A }, /* 0x47 'G' */
    { 0x7F, 0x08, 0x08, 0x08, 0x7F }, /* 0x48 'H' */
    { 0x00, 0x41, 0x7F, 0x41, 0x00 }, /* 0x49 'I' */
    { 0x20, 0x40, 0x41, 0x3F, 0x01 }, /* 0x4A 'J' */
    { 0x7F, 0x08, 0x14, 0x22, 0x41 }, /* 0x4B 'K' */
    { 0x7F, 0x40, 0x40, 0x40, 0x40 }, /* 0x4C 'L' */
    { 0x7F, 0x02, 0x04, 0x02, 0x7F }, /* 0x4D 'M' */
    { 0x7F, 0x04, 0x08, 0x10, 0x7F }, /* 0x4E 'N' */
    { 0x3E, 0x41, 0x41, 0x41, 0x3E }, /* 0x4F 'O' */
    { 0x7F, 0x09, 0x09, 0x09, 0x06 }, /* 0x50 'P' */
    { 0x3E, 0x41, 0x51, 0x21, 0x5E }, /* 0x51 'Q' */
    { 0x7F, 0x09, 0x19, 0x29, 0x46 }, /* 0x52 'R' */
    { 0x46, 0x49, 0x49, 0x49, 0x31 }, /* 0x53 'S' */
    { 0x01, 0x01, 0x7F, 0x01, 0x01 }, /* 0x54 'T' */
    { 0x3F, 0x40, 0x40, 0x40, 0x3F }, /* 0x55 'U' */
    { 0x1F, 0x20, 0x40, 0x20, 0x1F }, /* 0x56 'V' */
    { 0x3F, 0x40, 0x38, 0x40, 0x3F }, /* 0x57 'W' */
    { 0x63, 0x14, 0x08, 0x14, 0x63 }, /* 0x58 'X' */
    { 0x07, 0x08, 0x70, 0x08, 0x07 }, /* 0x59 'Y' */
    { 0x61, 0x51, 0x49, 0x45, 0x43 }  /* 0x5A 'Z' */
};

/** @brief 取字符点阵（小写转大写；不支持的字符返回空白） */
static const uint8_t *font5x7(char ch)
{
    static const uint8_t blank[5] = { 0x00, 0x00, 0x00, 0x00, 0x00 };
    if (ch >= 'a' && ch <= 'z') ch = (char)(ch - 'a' + 'A');
    if (ch < 0x20 || ch > 0x5A) return blank;
    return s_font5x7[(uint8_t)ch - 0x20u];
}

/** @brief 写命令序列（控制字节 0x00）；失败计数并返回 0 */
static uint8_t oled_write_cmd(const uint8_t *cmds, uint16_t len)
{
    if (HAL_I2C_Mem_Write(&s_hi2c1, OLED_I2C_ADDR, OLED_CTRL_CMD, I2C_MEMADD_SIZE_8BIT,
                          (uint8_t *)(uintptr_t)cmds, len, OLED_CMD_TIMEOUT) != HAL_OK) {
        s_oled_err++;
        return 0u;
    }
    return 1u;
}

/** @brief 写显示数据（控制字节 0x40）；失败计数并返回 0 */
static uint8_t oled_write_data(const uint8_t *data, uint16_t len)
{
    if (HAL_I2C_Mem_Write(&s_hi2c1, OLED_I2C_ADDR, OLED_CTRL_DATA, I2C_MEMADD_SIZE_8BIT,
                          (uint8_t *)(uintptr_t)data, len, OLED_DAT_TIMEOUT) != HAL_OK) {
        s_oled_err++;
        return 0u;
    }
    return 1u;
}

void bsp_oled_init(void)
{
    GPIO_InitTypeDef g;
    /* SSD1306 128×64 标准初始化序列（内部电荷泵 0x8D 0x14） */
    static const uint8_t init_seq[] = {
        0xAEu,             /* 关显示 */
        0xD5u, 0x80u,      /* 时钟分频 */
        0xA8u, 0x3Fu,      /* 复用率 64 */
        0xD3u, 0x00u,      /* 显示偏移 0 */
        0x40u,             /* 起始行 0 */
        0x8Du, 0x14u,      /* 电荷泵开（内部） */
        0x20u, 0x00u,      /* 水平寻址模式 */
        0xA1u,             /* 段重映射：列 127→SEG0 */
        0xC8u,             /* 扫描方向：COM63→COM0 */
        0xDAu, 0x12u,      /* COM 引脚硬件配置 */
        0x81u, 0xCFu,      /* 对比度 */
        0xD9u, 0xF1u,      /* 预充电周期 */
        0xDBu, 0x40u,      /* VCOMH */
        0xA4u,             /* 显示跟随 GDDRAM */
        0xA6u,             /* 正常显示（非反相） */
        0x2Eu,             /* 停止滚动 */
        0xAFu              /* 开显示 */
    };

    __HAL_RCC_GPIOB_CLK_ENABLE();
    __HAL_RCC_I2C1_CLK_ENABLE();

    /* PB6=SCL / PB7=SDA：复用开漏 */
    memset(&g, 0, sizeof(g));
    g.Pin = GPIO_PIN_6 | GPIO_PIN_7;
    g.Mode = GPIO_MODE_AF_OD;
    g.Pull = GPIO_NOPULL;
    g.Speed = GPIO_SPEED_FREQ_HIGH;
    HAL_GPIO_Init(GPIOB, &g);

    memset(&s_hi2c1, 0, sizeof(s_hi2c1));
    s_hi2c1.Instance = I2C1;
    s_hi2c1.Init.ClockSpeed = 400000u;
    s_hi2c1.Init.DutyCycle = I2C_DUTYCYCLE_2;
    s_hi2c1.Init.OwnAddress1 = 0u;
    s_hi2c1.Init.AddressingMode = I2C_ADDRESSINGMODE_7BIT;
    s_hi2c1.Init.DualAddressMode = I2C_DUALADDRESS_DISABLE;
    s_hi2c1.Init.OwnAddress2 = 0u;
    s_hi2c1.Init.GeneralCallMode = I2C_GENERALCALL_DISABLE;
    s_hi2c1.Init.NoStretchMode = I2C_NOSTRETCH_DISABLE;
    if (HAL_I2C_Init(&s_hi2c1) != HAL_OK) {
        s_oled_ready = 0u;
        return;
    }

    s_oled_ready = oled_write_cmd(init_seq, (uint16_t)sizeof(init_seq));
    if (s_oled_ready != 0u) {
        bsp_oled_clear();
    }
}

void bsp_oled_clear(void)
{
    static const uint8_t zeros[16] = { 0 };
    uint8_t page;

    if (s_oled_ready == 0u) return;
    for (page = 0u; page < 8u; page++) {
        uint8_t cmds[3];
        uint8_t i;
        cmds[0] = (uint8_t)(0xB0u | page);   /* 页地址 */
        cmds[1] = 0x00u;                     /* 列低 4 位 = 0 */
        cmds[2] = 0x10u;                     /* 列高 4 位 = 0 */
        if (!oled_write_cmd(cmds, 3u)) return;
        for (i = 0u; i < 8u; i++) {          /* 8×16 = 128 列 */
            if (!oled_write_data(zeros, 16u)) return;
        }
    }
}

void bsp_oled_show_lines(const char lines[4][24])
{
    uint8_t buf[OLED_COLS * 6u];
    uint8_t row;

    if (!lines || s_oled_ready == 0u) return;

    for (row = 0u; row < 4u; row++) {
        uint8_t cmds[3];
        uint8_t col;
        cmds[0] = (uint8_t)(0xB0u | (uint8_t)(row * 2u));  /* 行 i → 页 2i（隔行留白） */
        cmds[1] = 0x00u;
        cmds[2] = 0x10u;
        if (!oled_write_cmd(cmds, 3u)) return;

        for (col = 0u; col < OLED_COLS; col++) {
            char ch = lines[row][col];
            const uint8_t *glyph;
            if (ch == '\0') ch = ' ';
            glyph = font5x7(ch);
            memset(&buf[col * 6u], 0, 6u);
            memcpy(&buf[col * 6u], glyph, 5u);
            buf[col * 6u + 5u] = 0x00u;     /* 字符间隔 1 列 */
        }
        if (!oled_write_data(buf, (uint16_t)sizeof(buf))) return;
    }
}

uint16_t bsp_oled_error_count(void)
{
    return s_oled_err;
}
