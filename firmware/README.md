# 固件工程（v0.1 骨架 + 主机可测控制核心）

> 基线：v1.2（ECO-001 + ECO-002）；对应设计：`docs/15-控制与固件详细设计.md`。
> **当前状态**：控制核心（纯 C、整数运算）已在 PC 上用 gcc 通过 **25 项**单元测试；
> STM32 HAL 板级代码为骨架（未编译，因为本机没有可用 ARM 工具链：armcc 缺 license，arm-none-eabi-gcc 未安装）。

## 目录

```
firmware/
├── app/
│   ├── app_ctrl_params.h    自动生成（tools/sim/gen_fw_params.py）：ECO-002 系数 Q31 + 全部阈值
│   └── app_control.h        状态机/软启/故障处理接口（Doxygen 文档，待实现）
├── core/
│   ├── ps_ctrl_core.h/.c    ★已测试：Type III Q31 biquad、功率包络限流、增益调度、逐样本保护判据
└── bsp/
    └── bsp_pwm.h            TIM1 4 路 50kHz + BKIN；PB14 预充旁路（Doxygen 文档，待实现）
```

## 主机测试（本机实测通过）

```bash
GCC=D:/tool/soft/mingw64/mingw64/bin/gcc.exe
"$GCC" -std=c99 -Wall -Wextra -Werror -Ifirmware/app -Ifirmware/core \
  tools/test/test_ps_ctrl_core.c firmware/core/ps_ctrl_core.c -o build/test_ps_ctrl_core.exe -lm
./build/test_ps_ctrl_core.exe     # == 25 checks, 0 failed ==
```

覆盖：Buck/Boost biquad 与双精度参考逐点对照（误差 <0.0013 占空比）；功率包络表（12/24/30/36/48/55V、Iset 0.5A）；
增益调度（65/Vboost、Vbus/21.5、(65/Vref)^2）；保护判据（Vout OVP 相对+绝对、Vboost OVP 相对+绝对、Vbus UVLO/OVP、软件 OCP 兜底）。
`-Werror` 无警告。

## 关键实现约定

- `ps_biquad_step_q31()`：输入误差先乘 `K_eff`（Q16）再入环，输出为 Q16 占空比修正量；系数为**单位增益** Q31（`app_ctrl_params.h`）。
- `ps_ilimit_ma(vout_set_mv, iset_ma)`：`min(Iset, 1A, 25W/Vout)`；固件在 RUN 中实时调用。
- 增益调度：Buck `K_eff=K_nom×65/Vboost_meas`；Boost `K_eff=K_nom×Vbus/21.5×(65/Vboost_ref)^2`。
- 保护：硬件 OCP（INA240→LM393→BKIN 封 4 路 PWM）优先级最高；`ps_protect_mask()` 只做软件逐样本判据，
  连续 N 次（Vout 2 次、Vboost 3 次、Vbus 10 次）与锁存/复位在 `app_control` 中实现。

## 待办（ECO-003 批准后）

- [ ] 轻载/空载 DCM 策略（Boost 软启增益/OVP 守卫；Buck burst 或轻载假负载）—— 见 `docs/ECO/ECO-003-草案.md`
- [ ] Buck 环路系数按容差重优化后重生成 `app_ctrl_params.h`
- [ ] 补齐 HAL 实现（`bsp_pwm.c`、`bsp_adc.c`、`bsp_oled.c`、`bsp_uart.c`）并在战舰 F103ZET6 上调试
- [ ] 安装 ARM 工具链（建议 `arm-none-eabi-gcc`，或配置 Keil license 用 armcc）后编译/下载
- [ ] Blue Pill 装板：PWM 50kHz、ADC 中点触发 DMA、BKIN 注入、串口协议、OLED

## 硬件引脚（与 docs/15 一致）

PA8–PA11 = TIM1 CH1–CH4（逆变 A/B、Buck、Boost）；PB12 = BKIN（LM393 过流，低有效）；
PB14 = 预充旁路 P-MOS（高=吸合）；PA0/PA1/PA4/PA5 = Vout/Iout/Vbus/Vboost ADC；
PA2/PA3 = USART2；PB6/PB7 = OLED I2C1；PC13 = 运行 LED。
