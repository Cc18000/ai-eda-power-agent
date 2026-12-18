# 固件工程（v0.2：主机可测控制逻辑 + HAL/BSP/应用层完整工程骨架）

> 基线：v1.2 + ECO-003 决策 D1–D4（待负责人合并生效为 v1.3）；对应设计：`docs/15-控制与固件详细设计.md`、`docs/14-硬件详细设计计算书.md`、`.workbuddy/overnight/PLAN.md`。
> **当前状态（如实）**：
> - `firmware/core` + `firmware/app/app_logic` + `firmware/app/app_control` + `firmware/app/app_cmd` 的**纯逻辑部分**已在 PC 上由 gcc（`-std=c99 -Wall -Wextra -Werror`）编译并通过 **175 项**主机测试（`tools/test/test_app_logic.c`，日志 `.workbuddy/overnight/agent_c_tests.log`）；`core` 另有 25 项测试。
> - HAL/BSP/应用层板级代码（`firmware/bsp/*.c`、`app_control.c`、`app_cmd.c`、`firmware/main.c`）**尚未在 ARM 工具链下编译**（本机无 `arm-none-eabi-gcc`，Keil `armcc` 缺 license，且工程缺 STM32CubeF1 HAL 包/启动文件/链接脚本）；仅用 `build/` 下**临时 HAL 桩**（非源码树）做过 gcc 语法/类型检查（全部无警告通过），**不能替代真实 HAL 编译与上板验证**。

## 目录

```
firmware/
├── main.c                    ★新：HAL_Init/72MHz 时钟/安全态优先/外设/TIM2 10kHz 中断/主循环(1ms 任务)
├── README.md                 本文件
├── core/
│   ├── ps_ctrl_core.h/.c     已测试：Type III Q31 biquad、功率包络、增益调度、逐样本保护判据
├── app/
│   ├── app_ctrl_params.h     自动生成（tools/sim/gen_fw_params.py，勿手改；ECO-003 生效后由 A 更新）
│   ├── app_logic.h/.c        ★新：纯 C 状态机/软启/保护计数/运行策略（HAL 无关，主机可测）
│   ├── app_control.h/.c      ★实现：app_logic 与 BSP 回调绑定；10kHz tick 入口；设定与请求 API
│   ├── app_cmd.h/.c          ★新：串口命令执行（GET/STAT/SET/OUT/RESET/CSV/RATE/HELP）+ CSV 遥测节拍
└── bsp/
    ├── bsp_pwm.h/.c          ★新（.h 扩展）：TIM1 4 路 50kHz 中心对齐 + BKIN + MOE + 安全关断
    ├── bsp_adc.h/.c          ★新：ADC1 4 通道 + DMA 循环 + 5 组平均 + Q16 换算（mV/mA）
    ├── bsp_gpio.h/.c         ★新：PB14 旁路、PC13 运行灯（低有效）、PB0/PB1 按键、PB13 故障输入
    ├── bsp_oled.h/.c         ★新：SSD1306 128×64 I2C 最小驱动（5×7 字库，4 行文本，带超时）
    └── bsp_uart.h/.c         ★新：USART2 115200（RX 环形缓冲 + 行解析 + CSV 格式化）
```

主机测试：`tools/test/test_ps_ctrl_core.c`（25 项，原有）、`tools/test/test_app_logic.c`（175 项，新增）。

## 主机测试（本机实测通过）

```bash
GCC=D:/tool/soft/mingw64/mingw64/bin/gcc.exe
"$GCC" -std=c99 -Wall -Wextra -Werror -Ifirmware/app -Ifirmware/core -Ifirmware/bsp \
  tools/test/test_app_logic.c firmware/core/ps_ctrl_core.c firmware/app/app_logic.c \
  -o build/test_app_logic.exe -lm
./build/test_app_logic.exe > .workbuddy/overnight/agent_c_tests.log   # == 175 checks, 0 failed ==
```

> `tools/test/run_all.sh` 现有分支把 `firmware/app/app_control.c firmware/bsp/*.c` 也加入编译，会因缺 HAL 头而落到 "WARN ... skipped"。**请负责人把该分支改为只编译**
> `tools/test/test_app_logic.c firmware/core/ps_ctrl_core.c firmware/app/app_logic.c`（本任务未改 run_all.sh）。

`test_app_logic.c` 覆盖（全部在 10kHz tick + mock HAL 回调/模拟测量反馈下闭环推进）：
1. 正常状态迁移顺序 `INIT→INV_START→BYPASS→BOOST_SOFT→BUCK_SOFT→RUN`、各阶段 20ms 稳定/50ms 自检、总时长；
2. INIT 自检不通过（Vbus≥3V 或 Vout≥0.2V）等待放电不误报；
3. INV_START 300ms 超时 → `BOOT_INV_FAIL`（预充期屏蔽 Vbus UVLO）；BYPASS 复核 Vbus 失败 → `BOOT_INV_FAIL`（早于 UVLO 10 次时由复核判失败，含 0.8ms 边界）；
4. Vout OVP 连续 2 次（严格 > Vset+2V，单次/恢复清零）；Vboost OVP 连续 3 次（>Vbset+3V=68V）；Vbus UVLO(<17.5V)/OVP(>27.5V) 连续 10 次；软件 OCP >1.25A 持续 50 tick=5ms；
5. BKIN → 立即 `FAULT(HW_OCP)` 锁存、回调全关（Buck/Boost/逆变/PB14/MOE）、on_fault 一次；FAULT 下 RESET 未放电被拒（reset_blocked）、已放电回 INIT；STANDBY 的 OUT OFF/OUT ON（回 INV_START）/RESET 规则；
6. BOOST_SOFT 400ms 超时 → `BOOST_FAIL`；BUCK_SOFT 500ms 超时 → `BUCK_FAIL`；
7. D1：Buck 轻载 burst ±40mV 滞回（12039/12040/11961/11960 边界）、Iout 进入 <40mA / 退出 >80mA 边界；
8. D2：`BUCK_SOFT_RAMP_MV_PER_MS` 斜坡、软启限流 `min(Iset, 1A, 25W/Vref, BUCK_SOFT_ILIM_MA)`（30V/55V/200mA 各点）；
9. D4：BOOST_SOFT 有效增益 `K_sched×APP_BOOST_SOFT_K_MULT(16)`、RUN 回调度 K；OVP 守卫 >Vset+1.5V 封脉冲/回差 0.2V 解除（RUN 与 BOOST_SOFT）；轻载 DCM burst ±300mV 与功率阈值（1.0W 进入/1.5W 退出，含边界）；
10. CC 电流环：Iout>Ilim 接管（mode_cv=0）、期间电压环 biquad 完全冻结、占空比下调至 0 不下溢、Iout 回落后无扰回 CV（占空比连续 ≤ 斜率限制）；功率包络 30V→833mA；电压环饱和（Vout=0）条件冻结抗饱和、占空比上限 `BUCK_DUTY_MAX_Q16`；
11. RUN 设定斜坡 Vset 0.5V/ms、VBset 0.1V/ms（降低/恢复）、Vboost 余量联锁（Vboost_meas<Vref+1V 禁止升 Vref）；
12. RUN 下调设定：Vout 空载 24V→12V 不误触相对 OVP（衰减包络），输出卡在 24V 时约 0.3s 后判 `VOUT_OVP`；VBset 65V→60V 时 Vboost 跟随 Vbref 不误触 Vboost OVP；
13. OLED 4 行文本格式（含 ≤21 字符检查、故障行 `FAULT 01 HW_OCP`）、状态/故障名表、`app_logic_fault()` 外部强制故障。

## 关键实现位置（ECO-003 D1–D4）

| 项 | 位置 | 说明 |
| --- | --- | --- |
| 状态机/tick | `firmware/app/app_logic.c:647` `app_logic_step()` | 时基 10 tick=1ms；状态迁移与超时见 `switch`；`INIT` 自检/等待放电 |
| 故障锁存/关断 | `app_logic.c:207` `enter_fault()` | 清全部控制器 → 回调 Buck→Boost→逆变→PB14→MOE→灯 → `on_fault` |
| 保护连续计数 | `app_logic.c:266` `protect_check()` | Vout 2 / Vboost 3 / Vbus 10（UVLO、OVP 独立）/ 软件 OCP 50 tick；按状态屏蔽（预充期屏蔽 Vbus UVLO） |
| Buck 电压环/CC/抗饱和/burst | `app_logic.c:342` `buck_control()` | Type III + 前馈 + bumpless 偏置；CC 增量 PI（`APP_CC_KP_Q8=2516`、`APP_CC_KI_Q8=503`，由 sim `kp_i=0.15/ki_i=300` 换算）；饱和条件冻结；D1 burst ±40mV |
| Boost 电压环/软启 K×16/守卫/burst | `app_logic.c:506` `boost_control()` | 前馈 `1−Vbus/Vbref`（与 `tools/sim/sim_system.py` 一致）；BOOST_SOFT ×16；守卫 Vbset+1.5V/−0.2V 回差；D4 burst ±300mV、1.0W/1.5W 功率阈值 |
| Vout OVP 包络 | `app_logic.h:211` / `app_logic.c:266` | 见下文"设计说明/风险" |
| 回调注入 | `app_logic.h` `app_logic_hal_t`、`app_control.c` `s_app_hal` | 仅输出变化时写硬件；故障时立即全关 |
| 10kHz 入口 | `firmware/app/app_control.c:105` `app_control_tick_10k()` | ADC 5 组平均→换算→BKIN 标志/请求脉冲→`app_logic_step`→镜像 ctx |
| TIM2 10kHz | `firmware/main.c:209` `HAL_TIM_PeriodElapsedCallback()` | PSC=0、ARR=7199、抢占优先级 1 |
| TIM1/BKIN | `firmware/bsp/bsp_pwm.c:44/154/163` | ARR=719 中心对齐模式 3；CH2 反相；BKIN 低有效、AOE=0；`safe_off` 清 MOE/CCER/CCR |
| ADC1+DMA | `firmware/bsp/bsp_adc.c:25/84/120` | 4 通道扫描、Rank 顺序 Vout/Iout/Vbus/Vboost、20 组循环、取最近 5 组均值、Q16 换算（默认 K：1088368/21125/580942/1176513，O=0） |
| 串口协议 | `bsp_uart.c:239` `bsp_uart_parse()`、`app_cmd.c` | 纯 C 解析（另用临时桩程序验证 25 例：SET V/I/VB 定点、RATE、错误码等） |

## 与 `app_ctrl_params.h` 的宏依赖（⚠ 整合前必看）

`app_logic.h` 对以下生成宏做了 `#ifndef` 兜底（缺失时用默认值），**存在则优先用 header 值**：

- 时序/软启：`PRECHARGE_TARGET_MV`(18000)、`PRECHARGE_STABLE_MS`(20)、`PRECHARGE_TIMEOUT_MS`(300)、`BYPASS_SETTLE_MS`(20)、`BOOST_SOFT_RAMP_MV_PER_MS`(400)、`BUCK_SOFT_RAMP_MV_PER_MS`(**兜底 500，PLAN D2**)、`BUCK_SET_RAMP_MV_PER_MS`(500)、`VBOOST_SET_RAMP_MV_PER_MS`(100)、`BUCK_SOFT_ILIM_MA`(**兜底 800，PLAN D2**)、`BUCK_SOFT_TIMEOUT_MS`(500)、`BOOST_SOFT_TIMEOUT_MS`(400)。
- 限幅：`BUCK_DUTY_MAX_Q16`、`BOOST_DUTY_MAX_Q16`、`BUCK_DUTY_SLEW_Q16`、`BOOST_DUTY_SLEW_Q16`。
- 系数数组：`APP_BUCK_B_Q31/A_Q31`、`APP_BOOST_B_Q31/A_Q31`（`app_logic_init()` 调 `ps_biquad_init` 装载，**数组名不可改**，否则 core/app_logic 同时失效）。
- 其他：`VOUT_MIN/MAX_MV`、`ISET_MAX_MA`、`VBOOST_SET_MIN/MAX_MV`、`VBOOST_INTERLOCK_MV`、`OCP_SW_TRIP_MA`、`VOUT_OVP_*`、`VBOOST_OVP_*`、`VBUS_UVLO_MV`、`VBUS_OVP_MV` 等均由 `ps_ctrl_core`/`app_logic` 直接引用。

> ⚠ **当前 `firmware/app/app_ctrl_params.h`（v1.2 生成物）里 `BUCK_SOFT_RAMP_MV_PER_MS=1000u`、`BUCK_SOFT_ILIM_MA=300u` 仍是 ECO-003 之前的 PENDING 值**。因此当前主机测试日志头两行显示 `BUCK_SOFT_RAMP=1000mV/ms BUCK_SOFT_ILIM=300mA`：测试全部通过只是因为在断言里引用了宏。**请 Agent A/负责人在 ECO-003 生效时把 header 更新为 `500u` / `800u`（或删除该宏让兜底 500/800 生效）**，固件即自动采用 D2 值；建议更新后重跑 `test_app_logic.exe` 确认 175 项仍全绿。

## 硬件引脚（与 docs/15 §1 一致）

PA8–PA11 = TIM1 CH1–CH4（逆变 A/B、Buck、Boost）；PB12 = BKIN（LM393 过流，低有效）；
PB14 = 预充旁路 P-MOS（高=吸合）；PA0/PA1/PA4/PA5 = Vout/Iout/Vbus/Vboost ADC；
PA2/PA3 = USART2 TX/RX；PB6/PB7 = OLED I2C1（400kHz，地址 0x78）；PC13 = 运行 LED（Blue Pill 低有效）；
PB0/PB1 = 按键（上拉，低=按下）；PB13 = LM393 故障指示（可选输入）。

## HAL/工具链状态与上板编译步骤（未完成项，如实记录）

**未编译原因**：本机无 `arm-none-eabi-gcc`（PATH/常见目录均无）；Keil `armcc` 缺 license；仓库内无 STM32CubeF1 HAL 包（`stm32f1xx_hal.h`、`stm32f1xx_hal_conf.h`）、CMSIS、启动文件 `startup_stm32f103xb.s`、链接脚本。**因此 BSP/main/app_control/app_cmd 的"可编译"结论不成立，仅是代码完备 + 桩语法检查通过。**

**已做的替代检查（不等价于真实编译）**：在 `build/hal_stub/stm32f1xx_hal.h`（临时目录，`build/` 已 gitignore）按 STM32F1 HAL 字段/签名写了最小桩，用 mingw gcc `-std=c99 -Wall -Wextra -Werror -fsyntax-only` 检查 `bsp_*.c`、`app_control.c`、`app_cmd.c`、`main.c` 全部无警告；并用桩链接运行 `bsp_uart_parse()` 25 例全部通过。**真实 HAL 的 API 名/字段差异（尤其 `ADC_InitTypeDef`、`HAL_IWDG_InitTypeDef`、`__HAL_RCC_ADC_CONFIG`、`HAL_ADC_Start_DMA` 等）需在有 HAL 包后核对。**

**补齐编译所需（建议 CubeMX 生成 F103C8T6 工程后合并）**：
1. 安装 `arm-none-eabi-gcc`（或可用的 Keil/armcc），准备 `STM32CubeF1` 固件包（CMSIS + `Drivers/STM32F1xx_HAL_Driver` + `stm32f1xx_hal_conf.h`，需开启 `HAL_TIM_MODULE`、`HAL_ADC_MODULE`、`HAL_DMA_MODULE`、`HAL_UART_MODULE`、`HAL_I2C_MODULE`、`HAL_IWDG_MODULE`、`HAL_GPIO_MODULE`、`HAL_RCC_MODULE`、`HAL_CORTEX_MODULE`；若用 `HAL_ADCEx_Calibration_Start` 需相应宏）。
2. 加入 `startup_stm32f103xb.s` 与链接脚本（64KB Flash / 20KB RAM），把本目录 `firmware/main.c`、`firmware/app/*.c`、`firmware/core/*.c`、`firmware/bsp/*.c` 加入源文件；`main.c` 已提供 `SysTick_Handler`、`TIM2_IRQHandler`、`USART2_IRQHandler`；`bsp_uart.c` 已提供 `HAL_UART_RxCpltCallback/ErrorCallback`；`main.c` 提供 `HAL_TIM_PeriodElapsedCallback`。若 CubeMX 生成 `stm32f1xx_it.c`/`syscalls.c` 需去掉重复 ISR。
3. 编译选项：`-mcpu=cortex-m3 -mthumb -Os -Wall -Wextra`（注意 ISR 中禁止浮点/printf——本工程 10kHz 路径无浮点/printf，`snprintf` 仅在主循环与 OLED 格式化中使用）。
4. 上板调试顺序：安全态上电（PB14=0/MOE=0）→ TIM1 波形（50kHz、CH2 反相 150ns 最小脉宽）→ ADC 触发点/5 组平均（示波器确认）→ BKIN 注入（短接 INA240 输入/拉低 PB12，确认 MOE 清零、逻辑锁存 `FAULT 01`、RESET 需放电）→ 预充旁路时序 → Boost 软启 → Buck 软启 → CC/CV 阶跃 → burst 纹波 → 串口命令/CSV → OLED → IWDG。

## 设计说明 / 已知风险（上板前需确认）

1. **Vout OVP 相对阈值使用衰减包络**（`APP_VOUT_OVP_DECAY_RC_TICKS=32000`≈3.2s，`app_logic.h:211`）：原因——RUN 中下调 Vset 时 Buck 不能吸流，输出电容只能经负载/10k 预负载泄放（τ≈2.4s，docs/14）；若按新 Vset+2V 立即判，下调设定即误报 OVP。稳态包络=Vset，判据与 docs/15 一致（测试：Vout 14000 不报/14001 报）；卡高约 0.28s 后由包络兜底锁存（慢于 200µs）。若板子改变 10k 预负载/输出电容，应重算 `APP_VOUT_OVP_DECAY_RC_TICKS`。
2. **Vboost OVP 相对阈值 = `min(72V, max(VBset, Vbref)+3V)`**：RUN 下调 VBset 时随 0.1V/ms 斜坡参考判定，避免按尚未到位的新 VBset+3V 在 0.3ms 内误触发（测试覆盖 65V→60V 跟随不报、稳态 68001mV 连续 3 次报）。
3. **Boost 前馈 `1−Vbus/Vbref` 已启用**（`APP_BOOST_FEEDFORWARD_ENABLE=1`）：与 `tools/sim/sim_system.py::sim_boost_soft` 的 D4 缓解仿真一致；docs/15 §4.1 写"默认不加"，如评审要求关闭可加 `-DAPP_BOOST_FEEDFORWARD_ENABLE=0` 重测。
4. **Boost 软启 ×16 施加在调度 K 之上**（`K_eff = ps_boost_k_q16(Vbus, max(Vbref,30V)) × APP_BOOST_SOFT_K_MULT`），与 sim 的 `keff = SL.k_boost(...) * kscale` 同构；`APP_BOOST_SOFT_K_MULT` 默认 16，可调 16–24（D4）。实际峰值/稳定性需上板按 D4 判据（峰值 ≤Vset+1.5V）复核。
5. **Boost 轻载 burst 阈值（1.0W 进入 / 1.5W 退出、±300mV）与 Buck burst 电流阈值（40mA/80mA）为固件策略默认值**（PLAN D1/D4 只给方向与纹波目标 ≤100mVpp）；上板按实测 DCM 边界/纹波微调（`app_logic.h` 中 `APP_*` 宏）。
6. **CC PI 增益（Q8 2516/503）由 sim `kp_i=0.15, ki_i=300` 移植**，仅针对 Buck 受控对象近似；CC 带宽/无扰切换需 EVT 实测复核（docs/15 §9）。
7. **ADC 触发**：STM32F103 的 ADC1 规则组外部触发源没有 TIM1_TRGO（只有 TIM1_CC1/CC2/CC3 事件），故选 `TIM1_CC1`（逆变 50% 固定比较事件，距开关沿约 5µs）；中心对齐下约 100kHz 触发（每 20µs 两次），tick 取最近 5 组（≈50µs 窗）。docs/15 写的"50kHz 触发/20µs"与触发点需示波器确认后定稿。
8. **SET V/VB 在 RUN 中的大步进下调**：逻辑已用斜坡（0.5/0.1V/ms）与上述 OVP 阈值处理；Vout 空载下调后靠 10k 泄放（τ≈2.4s），下调期间界面显示实际 Vout 高于设定属正常物理现象。
9. **SAVE 命令**：Flash 参数读写（docs/15 §2.3）未实现，`app_cmd.c` 显式回 `ERR NOT_SUPPORTED`（不虚报 OK）；校准系数目前为理论默认值（`bsp_adc.h` 中 `ADC_K_*_Q16`/`ADC_O_*`）。
10. **工程依赖**：`app_ctrl_params.h` 需保留系数数组名与上述宏名（见"宏依赖"）；`run_all.sh` 的 app 测试分支需改为只编译 `test_app_logic.c + ps_ctrl_core.c + app_logic.c`。

## 上板待办清单

- [ ] 安装 `arm-none-eabi-gcc` + CubeF1 HAL 包，合并 CubeMX 工程并完成真实编译（当前不得声称已编译）
- [ ] 核对真实 HAL 的 ADC/IWDG/I2C/UART 初始化结构体字段与宏名（尤其 `ADC_InitTypeDef`、`__HAL_RCC_ADC_CONFIG`）
- [ ] 示波器：TIM1 50kHz/CH2 反相/最小脉宽、ADC 触发点与 5 组平均噪声
- [ ] BKIN 注入测试：硬件封波时间、MOE 清零、逻辑锁存 `FAULT 01`、RESET 放电门槛
- [ ] 预充/旁路时序（Vbus 20ms 稳定、PB14 吸合）实测
- [ ] D1/D4：Buck burst 纹波（目标 ≤100mVpp）、Boost 软启峰值（≤Vset+1.5V）与轻载 DCM burst
- [ ] D2：55V/0.45A 满载启动（前提 header `BUCK_SOFT_ILIM_MA` 更新为 800、`BUCK_SOFT_RAMP_MV_PER_MS` 更新为 500）
- [ ] CC 环路增益/无扰切换、Vout OVP 包络时间常数、Vbus 保护 1ms 实测
- [ ] 串口协议全命令 + CSV 10/100Hz、OLED 5Hz、IWDG 200ms 喂狗与复位
- [ ] Flash SAVE/加载（校准 k/o、设定、CRC16）与 330Ω 假负载等后续 ECO 项
