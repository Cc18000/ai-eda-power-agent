# 固件工程（v1.6：ECO-007 PTC 补偿 / LOFC 加速 / 硬件 Vout OVP / 过冲封波）

> **ECO-022（2026-12-20，PR-07 限流边界修复）**：CC 进入/退出门槛改为比例门槛 `h=max(2mA, 1.5%×Ilim)`、退出 `2/3·h`（`app_ctrl_t.cc_hyst_ma`）；修复负载恰为 1.0 A（=Iset）时 CC/CV 每拍切换、CV 环冻结导致 LC 振铃 ±0.2 V 恢复 5.40 ms 的问题 → **2.57 ms**；主机测试 315 checks 0 failed。详见 `docs/ECO/ECO-022.md`。\n>\n> **ECO-021（2026-12-20，整机 26 工况完整验证发现）**：① CC 限流环增益 `Kp 2516→503 (0.15→0.03/A)`、`Ki 503→42 (300→25/s)`（原参数在 6–32 Ω 负载下相位裕度 <0）；② BUCK_SOFT 斜坡 `0.5→0.25 V/ms`（PR-11 上电过冲 55 V +0.222→+0.102 V）；③ 新增 DCM 感知 Buck 前馈 `min(d_ff, sqrt(200·I_eff·Vout/(Vboost−Vout)²))`（空载启动不再过冲/OVS 死锁）；④ OVS 封波期间复位 Type-III 全部状态、解除阈值 `+100mV→+20mV`（消除卸负载 OVS 极限环）；⑤ 软件 Vout OVP `APP_VOUT_OVP_COUNT 2→1`（响应 0.313→0.170 ms，满足 PR-09 ≤200 µs）；⑥ `p_cap` 软启电容电流 `120→60 mA`。**仅固件/模型，不改原理图/BOM**；详见 `docs/ECO/ECO-021.md`。主机测试 315 checks 0 failed。\n>\n> **ECO-020（2026-12-20，整机 LTspice 仿真发现）**：① Boost 交接后前馈改 DCM 感知 `min(d_ff_CCM, √(p_inst/kp))`，交接瞬间与 BUCK_SOFT 入口复位 Boost 环路（`ps_biquad_reset(&boost_v)`），修复大功率冷启 Vboost 崩塌/误触 SW OVP；② Boost 负载功率估计 `p_inst` 加入 Buck 损耗 `Iout·(0.5V+0.55Ω·Iout)`，修复 0.5V/1A 时误留 burst 导致 Vboost 缓降。详见 `docs/ECO/ECO-020.md`；app_logic 测试全过（边界用例已按新公式更新）。
>
> 基线：v1.3 + ECO-004 + ECO-005（v1.4）+ ECO-006（v1.5）+ **ECO-007（v1.6 生效）**；**ECO-017（2026-12-20）固件参数更新：`POUT_MAX_MW=14000`（14W 连续/15W 短时）、`BUCK_SOFT_ILIM_MA=1000`（1.0A 软启限流，R-03 关闭）；环路系数/保护阈值不变**；对应设计：`docs/15-控制与固件详细设计.md`、`docs/14-硬件详细设计计算书.md`、`docs/ECO/ECO-005.md`、`docs/ECO/ECO-006.md`、`docs/ECO/ECO-007.md`、`docs/ECO/ECO-017.md`。
> 本文件按 v1.6 现状维护（旧版中 ±40 mV / 40–80 mA / K×16 / 0.3 A / 1 V/ms / 4.7 k / 恒开 Boost slew / LOFC 5 ms/0.5× / F2 在反馈环内 等口径均已作废）。

## 1. 当前状态（如实）

- **主机测试（PC gcc `-std=c99 -Wall -Wextra -Werror`，0 警告 0 失败）**
  - `tools/test/test_ps_ctrl_core.c`：**27 checks**（Biquad Q31 vs 双精度、功率包络 14W/ECO-017（原 16W/ECO-014）、增益调度、保护掩码）。
  - `tools/test/test_app_logic.c`：**318 checks**（状态机/软启/保护/CC/D1–D4/E5-28..31 + ECO-006 E6-02/03 + ECO-007 E7-03/04/05/10 新断言）。
  - `tools/test/test_bsp_logic.c`：**88 checks**（`app_cmd.c` 串口命令执行 ≥30 例、`bsp_uart_parse` 33 例边界/非法值、`app_control_set_*` 步进校验、`bsp_adc` 换算/新分压 K、ADC-DMA 链接主机桩验证、PB13 故障输入与异步故障请求）。
  - 合计 **433 checks**（27+318+88）；覆盖 `firmware/core`、`firmware/app`（`app_logic.c` / `app_control.c` / `app_cmd.c`）与 `firmware/bsp`（`bsp_adc.c` / `bsp_uart.c` / `bsp_gpio.c` / `bsp_pwm.c`，经 HAL 桩）。
- **语法检查**：`bash tools/test/syntax_check.sh` 通过（`tools/test/hal_stub/stm32f1xx_hal.h` 为**非真实 HAL 桩**，仅语法/类型检查，不等价于 ARM/STM32CubeF1 编译与上板验证）。
- **未在 ARM 工具链下编译**：本机无 `arm-none-eabi-gcc`、Keil 缺 license，且仓库无 STM32CubeF1 HAL 包/CMSIS/启动文件/链接脚本；因此 `bsp/*.c`、`app_control.c`、`main.c` 的“可编译运行”仍须在真实 HAL 下复核（见 §7/§8）。
- **全量回归**：`bash tools/test/run_all.sh` → `RESULT: ALL_PASS`（含计算/规则/Skill/BOM/固件/语法检查/仿真；脚本相对仓库根定位，`AI_EDA_PY`/`AI_EDA_GCC` 可覆盖路径）。

## 2. 目录

```
firmware/
├── main.c                    HAL_Init/72MHz 时钟/安全态优先/外设/TIM2 10kHz 中断/DMA1_Channel1_IRQHandler/主循环(1ms 任务)
├── README.md                 本文件
├── core/
│   └── ps_ctrl_core.h/.c     Type III Q31 biquad、功率包络、增益调度、逐样本保护判据（HAL 无关）
├── app/
│   ├── app_ctrl_params.h     自动生成（tools/sim/gen_fw_params.py，勿手改；由 ECO-003 D1–D4 参数生成）
│   ├── app_logic.h/.c        纯 C 状态机/软启/保护计数/D1–D4 运行策略 + E5-28..31 + E6-02/03 + E7-03/04/05/10（HAL 无关，主机可测）
│   ├── app_control.h/.c      app_logic 与 BSP 回调绑定；10kHz tick 入口；设定/请求 API（步进校验、故障请求码）
│   └── app_cmd.h/.c          串口命令执行（GET/STAT/SET/OUT/RESET/SAVE/CSV/RATE/HELP）+ CSV 遥测节拍
└── bsp/
    ├── bsp_pwm.h/.c          TIM1 4 路 50kHz 中心对齐 + BKIN + MOE + PB14 + 安全关断
    ├── bsp_adc.h/.c          ADC1 4 通道 + DMA1_Channel1 循环 + DMA 中断/句柄链接 + 5 组平均 + Q16 换算
    ├── bsp_gpio.h/.c         PB14 旁路、PC13 运行灯（低有效）、PB0/PB1 按键、PB13 故障输入
    ├── bsp_oled.h/.c         SSD1306 128×64 I2C 最小驱动（5×7 字库，4 行文本，带超时）
    └── bsp_uart.h/.c         USART2 115200（RX 环形缓冲 + 行解析 + CSV 格式化）
tools/test/
├── run_all.sh                全量回归入口（相对仓库根；PY/GCC 可 env 覆盖）
├── syntax_check.sh           非真实 HAL 语法检查（失败返回非 0，不伪装通过）
├── hal_stub/stm32f1xx_hal.h  最小 HAL 桩头文件（非真实 HAL）
├── hal_stub/hal_stub.c       主机链接用桩实现（寄存器后备 + 调用跟踪，非真实 HAL）
├── test_ps_ctrl_core.c       27 checks
├── test_app_logic.c          318 checks
└── test_bsp_logic.c          88 checks
```

## 3. 主机测试命令（仓库根目录）

```bash
# 全量（推荐）
bash tools/test/run_all.sh

# 或单独编译运行（GCC 可用 AI_EDA_GCC 覆盖；Linux 下用 command -v gcc 的路径）
GCC="${AI_EDA_GCC:-D:/tool/soft/mingw64/mingw64/bin/gcc.exe}"

"$GCC" -std=c99 -Wall -Wextra -Werror -Ifirmware/app -Ifirmware/core \
  tools/test/test_ps_ctrl_core.c firmware/core/ps_ctrl_core.c -o build/test_ps_ctrl_core.exe -lm
./build/test_ps_ctrl_core.exe

"$GCC" -std=c99 -Wall -Wextra -Werror -Ifirmware/app -Ifirmware/core -Ifirmware/bsp \
  tools/test/test_app_logic.c firmware/core/ps_ctrl_core.c firmware/app/app_logic.c \
  -o build/test_app_logic.exe -lm
./build/test_app_logic.exe

"$GCC" -std=c99 -Wall -Wextra -Werror -Itools/test/hal_stub -Ifirmware/app -Ifirmware/core -Ifirmware/bsp \
  tools/test/test_bsp_logic.c tools/test/hal_stub/hal_stub.c \
  firmware/core/ps_ctrl_core.c firmware/app/app_logic.c firmware/app/app_control.c firmware/app/app_cmd.c \
  firmware/bsp/bsp_uart.c firmware/bsp/bsp_pwm.c firmware/bsp/bsp_gpio.c firmware/bsp/bsp_adc.c \
  -o build/test_bsp_logic.exe -lm
./build/test_bsp_logic.exe

bash tools/test/syntax_check.sh
```

> `test_bsp_logic.c` 链接 `tools/test/hal_stub/hal_stub.c`（**非真实 HAL**）：只提供寄存器后备与调用跟踪，
> 不能替代真实 STM32CubeF1 HAL 编译与上板验证；`syntax_check.sh` 只用桩头文件做 `-fsyntax-only`。

## 4. 策略/宏口径（v1.6 + ECO-017）

宏由 `tools/sim/gen_fw_params.py` 生成到 `app_ctrl_params.h`（**禁止手改**），`app_logic.h` 仅提供 `#ifndef` 回落默认值：

| 项 | 值/行为 | 来源 |
| --- | --- | --- |
| **slew 策略（E6-03）** | **Boost**：仅 `BOOST_SOFT` 交接前软启期（`soft_gain=1`）按 `BOOST_DUTY_SLEW_Q16=328`（0.005/100 µs）限斜率；交接后 / `BUCK_SOFT` / `RUN` 直接跟随目标（与 `sim_system.py` `if not soft: d=d_cmd` 一致）。**Buck**：仅 `BUCK_SOFT` 按 `BUCK_DUTY_SLEW_Q16=1311`（0.02/100 µs）限斜率；`RUN` 直接跟随目标（含 CV/CC；burst 路径直接输出 dp）。 | E6-03 / R2R-02 |
| Buck 轻载 burst 电流/滞回 | `i_load_est`（Iout 采样 EMA，τ=5 ms）<40 mA 进入、>60 mA 退出；±33 mV 封/恢复；进入先暂停（与 sim `burst_on=False` 一致） | ECO-003 D1 / E5-29 |
| Buck burst 自适应脉冲 | `i_tgt=max(2·i_load_est, 5 mA)`；`dp=min(dff, sqrt(i_tgt/kc))`，`kc=(Vboost−Vref)·Vboost·TSW/(2L·Vref)`（L=2.2 mH、TSW=20 µs → 220 Ω 系数；整数 sqrt 用逐位 `isqrt_u64`，无浮点） | E5-29（与 `sim_system.py` 同公式） |
| Boost 软启增益 | `K_eff = ps_boost_k_q16(Vbus, 65000)×18`（参考**冻结 65 V**）；交接后 `k_eff=ps_boost_k_q16(Vbus, max(Vbref,30 V))` | E5-28 / R2-04 |
| Boost 软启交接 | `vbref≥vbset` 且 `|Vboost−Vset|<300 mV` 连续 10 ms → `boost_handoff_done=1`（k_eff 回调度 K，仍在 BOOST_SOFT）；随后 `Vboost≥Vset−1.5 V` 稳定 10 ms → BUCK_SOFT | E5-30 / R2-06 |
| Boost 守卫/ burst 基准 | 统一 `max(Vbref, Vbset)`；守卫 >基准+1.5 V 封波、回差 0.2 V；burst ±300 mV、1.0 W 进/1.5 W 出 | E5-31 / R2-12 |
| Boost burst 功率估计 | `p_inst ≈ Vboost²/22 kΩ（R4 泄放）+ Vout×Iout`（mW，Buck 效率≈1 近似）；`p_est` EMA τ=2 ms；`p_tgt=clamp(2·p_est, 0.35, 2.0) W`；`dp=min(dff, sqrt(p_tgt/kp))`，`kp=0.5·vv/(vv−Vbus)·Vbus²·TSW/L` | E5-29（与 sim `vo²/rtot=vo²/rpre+vo²/rload` 同口径的可测量近似） |
| **PTC 压降补偿（E7-03）** | `vref_comp = vref + min(Iout_mA×BUCK_PTC_COMP_MOHM/1000, BUCK_PTC_COMP_MAX_MV)`；`BUCK_PTC_COMP_MOHM=100`（0.10 Ω）、`BUCK_PTC_COMP_MAX_MV=150`；仅 CV 电压环（前馈/误差/burst 中心）使用；保护/OVP/CC/状态判据仍用原 `vref/vset`。残差（实阻 0.02–0.12 Ω − 0.10 Ω）：**1 A 时 +80/−20 mV**（0.45 A +36/−9 mV），精度口径 J2 端 ≥5 V 档 ±(1%+80 mV)、0.5–5 V 档 ±(1%+100 mV) | E7-03 / R3-1-02 / R-14 |
| **CV 过冲封波（E7-10）** | `buck_control`（RUN 与 BUCK_SOFT，CV 路径）：`Vout > vref_comp + BUCK_OVERSHOOT_GUARD_MV(300 mV)` → 立即 `duty=0`（不经 slew、抑制 burst 小脉冲）并锁存 `buck_ovs_suspend=1`；`Vout < vref_comp + BUCK_OVERSHOOT_RELEASE_MV(100 mV)` → 解除恢复 Type III（回差 200 mV，冻结 biquad 后继续）；CC 模式不生效。用于限制 F2 开路=负载断开（1A 突卸到 9.1 kΩ 分压）时 C3/L3 过冲（sim 原 14.07 V > OVP 14 V） | E7-10 / sim_eco007 |
| **功率包络（ECO-017，原 ECO-014 R-23）** | `ps_ilimit_ma(Vref,Iset)=min(Iset, 1 A, POUT_MAX_MW/Vref)`，`POUT_MAX_MW=14000`（**14W 连续 / 15W 短时**；ECO-017 §2 / P5：22 V/Lm_min 峰流 2.86 A=77% Isat，原 16W→3.68A=99%）；**≤14 V 由 1A 封顶**；24V→583 mA、30V→466、36V→388、48V→291、55V→254 mA。来源：方案A 单管反激 PER1405-20W/POE40Q-24ED，后级 0.846 → 14W 连续 | ECO-017 §2.2 / P5 |
| Buck 软启 | 0.5 V/ms，限流 `min(Iset, 1.0 A, 14 W/Vref, BUCK_SOFT_ILIM_MA=1000 mA)`，超时 500 ms；12 V/1 A、5 V/1 A 冷启可达设定（ECO-017 关闭 R-03，原 0.8 A 停在 ≈9.6 V） | ECO-003 D2 + ECO-017 |
| Boost 软启斜坡/超时 | 0.4 V/ms，超时 400 ms；BUCK_SOFT abs(Vout−Vset)≤0.15 V 稳定 20 ms，超时 500 ms | ECO-003 D2/D4 |
| 预充/旁路 | Vbus 18–25.5 V 稳定 20 ms → BYPASS；PB14=1 后 20 ms 复核；超时 300 ms | ECO-001 E11 |
| 保护 | Vout OVP 2 次（相对阈值走 τ≈3.2 s 衰减包络 + 绝对 58 V）；Vboost OVP 3 次（基准 `max(Vbref,Vbset)` + τ≈3.2 s 包络 + 绝对 72 V）；Vbus UVLO/OVP 10 次；软件 OCP >1.25 A 持续 5 ms；**LOFC（E7-04）**；**硬件 Vout OVP 识别（E7-05）**；BKIN 立即锁存 | ECO-001/003/006/007 + E5-31 |
| **LOFC（E6-02/E7-04）** | `BUCK_SOFT`（且 `Vref≥90%×Vset`）与 `RUN` 中：Buck 占空比命令 ≥0.90（`APP_LOOP_OPEN_DUTY_Q16=58982`）**或处于轻载 burst**，且 `Vout < 0.25×Vref`（1/4），连续 **2 tick（0.2 ms）** → `FAULT(0x0C LOOP_OPEN)`；条件解除即清零；`BUCK_SOFT` 优先于 500 ms `BUCK_FAIL`。软启重载 CC 平台停在 9.58 V（>0.25×Vref=3 V）不误触发（走 500 ms `BUCK_FAIL`）；ECO-017 起软启限流 1.0 A，12 V/1 A / 5 V/1 A 冷启可达设定（R-03 关闭）；正常软启/RUN 加载/下调设定/CC 限流不误触发。**语义：反馈开路（Rsh/分压断线，Vout≈0）后备保护；F2 已回退至电压反馈点之后，脱扣只断开 J2、反馈环仍闭合，不触发 LOFC。** | E6-02/E7-04 / R3-1-02 |
| **硬件 Vout OVP 识别（E7-05）** | `BKIN`（U8-1 OCP 与 U8-7 硬件 Vout OVP 开漏线与）时按最近 `Vout` 采样分类：`Vout > APP_HW_OVP_VOUT_MV(56000 mV)` → `FAULT(0x0D HW_OVP)`，否则 `0x01 HW_OCP`；锁存/全关/RESET 规则同其它 FAULT | E7-05 / R3-1-01 / R1-13 |
| 设定 API 步进 | `set_vset`：0.1 V（100 mV 整数倍，500..55000）；`set_iset`：10 mA（50..1000）；`set_vbset`：0.5 V（500 mV 整数倍，30000..65000）；联锁 Vboost≥Vout+3 V | E5-32 / R2-15 |
| 外部故障请求 | `app_control_fault()` 只写 `volatile req_fault_code`，下一 10 kHz tick 在 ISR 内调用 `app_logic_fault()`；`bsp_gpio_fault_in()`（PB13 低有效）OR 进 `bkin_flag` | E5-32 / R2-15 |
| ADC 换算 | Vout K=1088368、Iout K=21125、Vbus K=580942、**Vboost K=1281020（R3=100 k/R8=4.3 k 1%，比 24.2558，满量程 80.04 V；72 V→2.968 V）** | E5-34 / R1-16 |
| 设定斜坡（RUN） | Vset 0.5 V/ms、VBset 0.1 V/ms；Vboost_meas<Vref+1 V 禁止提高 Vref | ECO-003 |

补充说明：
- `app_logic.c` `i_load_est` 用固件可测的 `Iout` 采样做 τ=5 ms EMA（sim 的 `i_est−C·(vc−vo_f)/τ` 是其对负载电流的估计；固件有 INA240 直测 Iout，故等价为对实测 Iout 做同 τ 滤波）。
- Boost `p_inst ≈ Vboost²/22 kΩ + Vout×Iout`（mW）为可测量近似：Buck 效率按 ≈1、已含 R4 泄放 0.19 W 与采样输出功率 Vout×Iout（Vout 10 k 预负载经 Vout×Iout 已计入）；与 sim `vo²/rtot` 差 = `P_R5 − P_buck_loss ≈ −0.02 W@12 V…+0.26 W@55 V`（1.0/1.5 W 阈值相对偏移 −1%…+17%，不改 D4 结论；EVT 复核）。
- **E7-03 PTC 残差**：实阻 0.02–0.12 Ω 相对补偿 0.10 Ω → 1 A 时误差 +80/−20 mV（0.45 A +36/−9 mV）；精度口径（J2 端）≥5 V 档 ±(1%+80 mV)、0.5–5 V 档 ±(1%+100 mV)；EVT 可实测校准 `R_PTC_COMP`（若偏正可选 0.07 Ω）。
- **F2 位置语义（E7-02）**：F2 在电压反馈点之后（`VOUT`={Rsh-2,U7-1,R1-1,R5-1,F2-1}，`VOUT_TERM`={F2-2,J2-1}），PTC 脱扣仅隔离 J2，反馈环仍闭合、Buck 维持 VOUT 设定、无高压台阶；LOFC 仅作 Rsh/反馈分压开路后备（非 F2 脱扣保护）。
- RUN 中下调 VBset（如 65→60 V）且轻载时：Vboost 只能经 R4 22 k×230 µF（τ≈5 s）物理泄放，不跟随 0.1 V/ms 斜坡；守卫按 `max(Vbref,Vbset)` 封波使 Vboost 缓慢下降，Vboost OVP 相对阈值用 τ=3.2 s 衰减包络避免误锁存（绝对 72 V 仍 300 µs）；期望行为为**状态保持 RUN、无 OVP 误报**，守卫约 0.3 s 后解除（测试 `test_downward_vbset_physical_bleed`）。界面短时 Vboost>设定属正常物理现象。
- **E6-03 说明**：R2 复审量化“Boost 恒 slew”在轻载→25 W 会导致 Vboost 最低 56.05 V、iL 峰 6.59 A（>L2 Isat 2.5 A）；固件改为仅在软启期 slew、RUN 直接跟随（sim 已在 RUN 直接跟随），从而与 sim 的 D4 模式切换结论（25 W iLpk 1.61 A、Vboost 最低 63.28 V 量级）同构；EVT 仍须录 0→25 W 阶跃的 Vboost/iL。

### 4.1 故障码表（`app_fault_t` / `app_logic_fault_str()` / OLED 行）

| 码 | 枚举 | 字符串（≤21 字符行） | 触发条件 / 恢复 |
| --- | --- | --- | --- |
| 0x00 | `APP_FLT_NONE` | `NONE` | 无故障 |
| 0x01 | `APP_FLT_HW_OCP` | `HW_OCP` | TIM1 BKIN 硬件过流（PB12/PB13 LM393，低有效），立即锁存 |
| 0x02 | `APP_FLT_VOUT_OVP` | `VOUT_OVP` | Vout > min(env+2 V, 58 V) 连续 2 次（200 µs）；env 为 τ≈3.2 s 衰减包络 |
| 0x03 | `APP_FLT_VBOOST_OVP` | `VBOOST_OVP` | Vboost > min(max(Vbref,Vbset)+3 V, 72 V) 连续 3 次（300 µs） |
| 0x04 | `APP_FLT_VBUS_UVLO` | `VBUS_UVLO` | Vbus < 17.5 V 连续 10 次（1 ms） |
| 0x05 | `APP_FLT_VBUS_OVP` | `VBUS_OVP` | Vbus > 27.5 V 连续 10 次（1 ms） |
| 0x06 | `APP_FLT_BOOT_INV_FAIL` | `INV_FAIL` | 预充 Vbus 稳定超时 300 ms 或 BYPASS 20 ms 复核失败 |
| 0x07 | `APP_FLT_BOOST_FAIL` | `BST_FAIL` | BOOST_SOFT 超时 400 ms |
| 0x08 | `APP_FLT_BUCK_FAIL` | `BUCK_FAIL` | BUCK_SOFT 超时 500 ms |
| 0x09/0x0A | — | — | 保留未用 |
| 0x0B | `APP_FLT_OCP_SW_ABN` | `OCP_SW` | Iout > 1.25 A 连续 50 次（5 ms，硬件 OCP 未触发属异常） |
| **0x0C** | **`APP_FLT_LOOP_OPEN`** | **`LOOP_OPEN`** | **E6-02/E7-04 LOFC（反馈开路后备）**：BUCK_SOFT（Vref≥90%×Vset）或 RUN 中占空比饱和（≥0.90）或 burst 激活，且 Vout<0.25×Vref 连续 **2 次（0.2 ms）**；全关 Buck/Boost/逆变/PB14/MOE 并锁存 |
| **0x0D** | **`APP_FLT_HW_OVP`** | **`HW_OVP`** | **E7-05 硬件 Vout OVP**：BKIN（U8-1 OCP / U8-7 OVP 线与）触发且最近 Vout>56 V（0x0D）；否则 0x01 HW_OCP。锁存/全关/RESET 同其它 FAULT |

- 所有 FAULT 均锁存并立即全关（Buck→Boost→逆变→PB14→MOE→运行灯，`on_fault` 一次）；仅 `RESET` 且 Vbus<3 V、Vout<0.2 V 时回 INIT 重走全流程。
- OLED 故障行为 `"FAULT %02X %s"`（如 `"FAULT 0C LOOP_OPEN"` 18 字符、`"FAULT 0D HW_OVP"` 15 字符，均 ≤21）；串口 `STAT` 的 `FAULT=%u` 输出故障码数值（12=0x0C、13=0x0D）。

## 5. 关键实现位置

| 项 | 位置 | 说明 |
| --- | --- | --- |
| 状态机/tick | `firmware/app/app_logic.c` `app_logic_step()` | 10 tick=1 ms；INIT/INV_START/BYPASS/BOOST_SOFT/BUCK_SOFT/RUN/STANDBY/FAULT |
| 故障锁存/关断 | `app_logic.c` `enter_fault()` | 清控制器 → 回调 Buck→Boost→逆变→PB14→MOE→灯 → `on_fault` |
| 保护计数 | `app_logic.c` `protect_check()` | Vout 2 / Vboost 3 / Vbus 10 / 软件 OCP 50 tick；Vout/Vboost 衰减包络（τ≈3.2 s） |
| **LOFC（E6-02/E7-04）** | `app_logic.c` `loop_open_cond()`；`BUCK_SOFT`/`RUN` 分支调用 | 占空比≥0.90（`APP_LOOP_OPEN_DUTY_Q16=58982`）或 burst，且 `Vout×4 < Vref`（`APP_LOOP_OPEN_VOUT_DIV=4`），连续 `APP_LOOP_OPEN_COUNT=2` tick → `FAULT(0x0C)`；`BUCK_SOFT` 需 `Vref≥90%×Vset`；`enter_state`/条件解除清零 `cnt_loop_open` |
| **PTC 补偿（E7-03）** | `app_logic.c` `app_logic_ptc_comp_mv()`；`buck_control()` `vref_comp` | `vref_comp = vref + min(Iout×BUCK_PTC_COMP_MOHM/1000, BUCK_PTC_COMP_MAX_MV)`（100 mΩ/150 mV）；用于 CV 误差/前馈/burst 中心；保护/OVP/CC/state 仍用原 vref/vset |
| **过冲封波（E7-10）** | `app_logic.c` `buck_control()`（RUN/BUCK_SOFT） | `Vout>vref_comp+BUCK_OVERSHOOT_GUARD_MV(300)` → 立即 duty=0、`buck_ovs_suspend=1`（抑制 burst）；`Vout<vref_comp+BUCK_OVERSHOOT_RELEASE_MV(100)` 解除；CC 不生效 |
| **硬件 Vout OVP 识别（E7-05）** | `app_logic.c` `app_logic_step()` BKIN 分支 | `in->vout_mv > APP_HW_OVP_VOUT_MV(56000)` → `APP_FLT_HW_OVP(0x0D)`，否则 `APP_FLT_HW_OCP(0x01)`；`app_logic_fault_str()` 返回 `HW_OVP` |
| **slew（E6-03）** | `app_logic.c` `buck_control()` / `boost_control()` | Boost 仅 `soft_gain=1`（BOOST_SOFT 交接前）用 `slew_u32(...,BOOST_DUTY_SLEW_Q16)`；Buck 仅 `allow_burst=0`（BUCK_SOFT）用 `BUCK_DUTY_SLEW_Q16`；RUN 直接 `duty=target` |
| Buck 控制 | `app_logic.c` `buck_control()` / `buck_burst_dp_q16()` | Type III+前馈+CC PI+抗饱和；E5-29 自适应 burst（`i_load_est` EMA）；BUCK_SOFT slew、RUN 直通 |
| Boost 控制 | `app_logic.c` `boost_control()` / `boost_burst_dp_q16()` | 冻结 65 V×18 软启；`max(Vbref,Vbset)` 守卫/burst；`p_est` EMA+自适应脉冲；仅软启期 slew，RUN 直通（E6-03） |
| 自适应整数 sqrt | `app_logic.c` `isqrt_u64()` | 逐位算法，无浮点/无除法 |
| 回调注入 | `app_logic.h` `app_logic_hal_t`、`app_control.c` `s_app_hal` | 仅输出变化时写硬件；故障时立即全关 |
| 10 kHz 入口 | `app_control.c` `app_control_tick_10k()` | ADC 5 组平均→换算→BKIN/PB13/请求→故障码→`app_logic_step`→镜像 ctx |
| 设定/请求 API | `app_control.c` `app_control_set_*` / `request_*` / `reset` / `fault` | 步进校验、联锁、请求标志；`fault` 仅置 `req_fault_code` |
| TIM2 10 kHz | `main.c` `TIM2_10kHz_Init()` / `HAL_TIM_PeriodElapsedCallback()` | PSC=0、ARR=7199、抢占优先级 1 |
| TIM1/BKIN | `bsp_pwm.c` | ARR=719 中心对齐模式 3；CH2 反相；BKIN 低有效、AOE=0；`safe_off` |
| ADC1+DMA | `bsp_adc.c` `bsp_adc_init()` / `bsp_adc_read_avg()` / `bsp_adc_convert()` | 4 通道扫描、20 组循环、最近 5 组均值、Q16 换算；**初始化前 `__HAL_LINKDMA(&s_hadc1, DMA_Handle, s_hdma_adc1)`；NVIC DMA1_Channel1_IRQn 抢占 2/子 0；`main.c` `DMA1_Channel1_IRQHandler` 调 `HAL_DMA_IRQHandler(&s_hdma_adc1)`**（E5-27） |
| 串口协议 | `bsp_uart.c` `bsp_uart_parse()`、`app_cmd.c` | GET/STAT/SET V/I/VB/OUT ON|OFF/RESET/SAVE/CSV/RATE/HELP；纯 C 解析已主机测试 |

**ADC 触发口径（E5-35 / R2-13）**：TIM1 中心对齐 ARR=719（20 µs 周期），CH1 CCR1=360（50% 固定），
ADC1 外部触发选 `TIM1_CC1`，即 **CNT=360 比较事件，每 20 µs 周期 2 次（≈100 kHz 触发）**；
单轮 4 通道扫描 ≈6.7 µs；10 kHz tick 取最近 5 组 = **50 µs 窗**。
**该点是固定相位，不是开关周期中点/纹波谷点**（Buck 占空比 >0.5 时可能落在导通段内），
Iout 在轻载 40–80 mA 区存在纹波相位偏置（估算 ≤5–10 mA）；列为 **EVT 校准项**：
示波器核对触发相位 + 串口 IOUT 与电子负载比对，目标偏差 ≤5–10 mA，必要时调整触发点/校准系数。

## 6. 引脚（与 docs/15 §1 一致）

PA8–PA11 = TIM1 CH1–CH4（逆变 A/B、Buck、Boost）；PB12 = BKIN（LM393 过流，低有效）；
PB13 = 故障输入（LM393 同网络，`bsp_gpio_fault_in()` 低有效，tick OR 进 `bkin_flag`）；
PB14 = 预充旁路 P-MOS（高=吸合）；PA0/PA1/PA4/PA5 = Vout/Iout/Vbus/Vboost ADC1_IN0/1/4/5；
PA2/PA3 = USART2 TX/RX；PB6/PB7 = OLED I2C1（400 kHz，0x78）；PC13 = 运行 LED（低有效）；
PB0/PB1 = 按键（上拉，低=按下）。

## 7. ISR 时间预算风险与优化方案（E5-36 / R2-10，本 ECO 不改结构）

- **风险**：10 kHz ISR（`app_control_tick_10k` → `app_logic_step`）每 tick 约 6–8 次 64 位软件除法
  （`ps_ilimit_ma`、`ps_buck_k_q16`、`ps_boost_k_q16` 3 次、前馈 2 次、`loop_open_cond` 无除法（仅乘加比较）；
  Boost/Buck burst 用移位与 `isqrt_u64` 避免除法；`app_control_tick_10k` 等辅助路径另计；
  Cortex-M3 无硬件除法，libgcc `__aeabi_uldivmod` 约 200–500 周期/次），加两路 Q31 biquad（各 7 次 64 位乘加）
  与逻辑，估算 **25–55 µs**（按 6–8 次约 30–70 µs 上修），可能超过 **≤35 µs（72 MHz 下 2520 周期）**目标；未经 ARM 实测。生成头中未被 `firmware/` 引用的保留宏（LUT 优化备用）为信息性保留。
- **EVT 必测**：进入/退出 `app_control_tick_10k` 处 GPIO 置高/低，示波器测脉宽；同时核对 `state_ms`
  与 `HAL_GetTick()` 无丢 tick。若 >35 µs，按以下顺序优化（不需改控制策略）：
  1. 增益调度 `ps_buck_k_q16`/`ps_boost_k_q16` 改为 32 位定点（Q16 乘法 + 常数倒数或分段查表），
     或移到 1 kHz 慢路径缓存（Vbus/Vboost 在 1 ms 内变化很小，前馈/增益用缓存值）；
  2. 前馈除法的 Vboost/Vbref 除法改 32 位或 1 kHz 更新；
  3. `ps_ilimit_ma` 的 `14 W/Vref` 改查表/倒数近似（Vref 0.5 V/ms 斜坡下变化慢）；
  4. 保留条件冻结的 biquad 不动（环路系数/零极点不改）；必要时把 Boost/Buck 的 `i_load_est`、
     `p_est` EMA 已在 ISR 内只有乘法移位，无除法。
- 上述优化均需重跑 `test_ps_ctrl_core`/`test_app_logic` 与 EVT 实测，不在 ECO-005 实施。

## 8. HAL 未编译原因与上板步骤（如实）

**未编译原因**：本机无 `arm-none-eabi-gcc`；Keil `armcc` 缺 license；仓库无 STM32CubeF1 HAL 包
（`stm32f1xx_hal.h`、`stm32f1xx_hal_conf.h`）、CMSIS、启动文件 `startup_stm32f103xb.s`、链接脚本。
**已做的替代检查（不等价于真实编译）**：
- `tools/test/syntax_check.sh`：用 `tools/test/hal_stub/stm32f1xx_hal.h`（非真实 HAL）对
  `firmware/core`、`firmware/app`、`firmware/bsp`、`main.c` 做 `gcc -fsyntax-only -Wall -Wextra -Werror`；
- `test_bsp_logic.c` 链接 `hal_stub.c`，覆盖 `bsp_adc_init()` 的 `__HAL_LINKDMA`/NVIC 行为（桩断言
  `DMA_Handle != NULL` 且与 `s_hdma_adc1` 匹配）、`bsp_uart_parse`、`app_cmd_handle_line`、`app_control_set_*`、
  `app_control_fault` 请求码、PB13 接入与 `bsp_adc_convert`；
- **仍须**在真实 STM32CubeF1 HAL + ARM 工具链下编译并核对 API 名/字段（尤其 `ADC_InitTypeDef`、
  `DMA_HandleTypeDef`、`__HAL_LINKDMA`、`DMA1_Channel1_IRQn`、`HAL_DMA_IRQHandler`、`__HAL_RCC_ADC_CONFIG`、
  `IWDG_InitTypeDef`）。

**补齐编译所需（建议 CubeMX 生成 F103C8T6 工程后合并）**：
1. 安装 `arm-none-eabi-gcc`，准备 `STM32CubeF1`（CMSIS + `Drivers/STM32F1xx_HAL_Driver` + `stm32f1xx_hal_conf.h`，
   开启 HAL_TIM/ADC/DMA/UART/I2C/IWDG/GPIO/RCC/CORTEX 模块，需用到 `HAL_ADCEx_Calibration_Start`）。
2. 加 `startup_stm32f103xb.s`、链接脚本（64 KB Flash / 20 KB RAM）；源文件加入 `firmware/main.c`、`firmware/app/*.c`、
   `firmware/core/*.c`、`firmware/bsp/*.c`。`main.c` 提供 `SysTick_Handler`、`TIM2_IRQHandler`、`USART2_IRQHandler`、
   `DMA1_Channel1_IRQHandler`、`HAL_TIM_PeriodElapsedCallback`；`bsp_uart.c` 提供 `HAL_UART_RxCpltCallback/ErrorCallback`；
   若 CubeMX 生成 `stm32f1xx_it.c` 需去掉重复 ISR。
3. 编译选项：`-mcpu=cortex-m3 -mthumb -Os -Wall -Wextra`（ISR 路径无浮点/printf；`snprintf` 仅在主循环/OLED/串口命令）。
4. 上板调试顺序：安全态上电（PB14=0/MOE=0）→ TIM1 50 kHz/CH2 反相/最小脉宽 → ADC 触发点/5 组平均 →
   BKIN 注入（拉低 PB12/PB13，确认 MOE 清零、`FAULT 01`、RESET 需放电）→ 预充旁路时序 →
   BOOST_SOFT（冻结 65V×18、|Vboost−Vset|<0.3V×10ms 交接、Vboost≥Vset−1.5V×10ms 进 BUCK_SOFT）→
   BUCK_SOFT（0.5 V/ms、1.0 A 限流，ECO-017）→ CC/CV 阶跃 → D1/D4 burst 纹波 → 串口命令/CSV → OLED → IWDG。

**上板待办清单**：
- [ ] 安装 `arm-none-eabi-gcc` + CubeF1 HAL 包，合并 CubeMX 工程并完成真实编译（当前不得声称已编译）
- [ ] 核对真实 HAL 的 ADC/DMA/IWDG/I2C/UART 结构体字段与宏名（含 `__HAL_LINKDMA` / `HAL_DMA_IRQHandler`）
- [ ] 示波器：TIM1 50 kHz/CH2 反相/最小脉宽；ADC 触发相位（CNT=360，固定相位非中点）与 Iout 轻载 40–80 mA 偏差（EVT 校准项，目标 ≤5–10 mA）
- [ ] BKIN / PB13 注入测试：硬件封波时间、MOE 清零、逻辑锁存 `FAULT 01`、RESET 放电门槛
- [ ] 预充/旁路时序（Vbus 20 ms 稳定、PB14 吸合）实测
- [ ] D1/D4：Buck burst 纹波（目标 ≤100 mVpp）、Boost 软启峰值（≤Vset+1.5 V）与轻载 DCM burst（p_est、±300 mV）
- [ ] D2：12 V/1.0 A、5 V/1.0 A 满载冷启验证（ECO-017 软启限流 1.0 A，R-03 固件侧已关闭；12 V 峰流 EVT 实测）；
      55 V/0.25 A 满载启动验证（14 W 连续包络内）
- [ ] LOFC（E6-02/E7-04）：12 V/1 A、55 V/0.25 A 稳态后模拟 Rsh/反馈分压开路（拉低 VOUT 采样）→ 2 tick（0.2 ms）内 `FAULT 0C`、PB14=0；空载 burst 同样触发；BUCK_SOFT 重载 CC 卡 9.58 V 走 `BUCK_FAIL` 不误报；F2 脱扣（反馈环外）不触发 LOFC、输出保持
- [ ] PTC 补偿（E7-03）：12 V/1 A、55 V/0.25 A、5 V/1 A 实测 J2 端电压；残差目标 1 A +80/−20 mV，按需校准 `BUCK_PTC_COMP_MOHM`
- [ ] 硬件 Vout OVP（E7-05）：注入 Vout 58 V 经 U8-7 拉低 BKIN → `FAULT 0D HW_OVP`、PB14=0；Vout<56 V BKIN 仍报 0x01 HW_OCP
- [ ] 过冲封波（E7-10）：12 V/1 A 稳态断开 F2/突卸负载（仅 9.1 kΩ 预负载）录 Vout 峰、L3 电流、duty=0 封波，确认 Vout 峰 <14 V 不触 OVP/FAULT
- [ ] slew（E6-03）：录 RUN 轻载→6.5 W/25 W 阶跃 Vboost 谷值与 iL 峰（目标与 sim 一致：25 W iLpk<2.5 A、无 guard/OVP 误越），确认 BOOST_SOFT 软启斜率仍受 0.005/tick 限制
- [ ] CC 环路增益/无扰切换、Vout/Vboost OVP 包络时间常数（Vout 卡高约 0.28 s 锁存、Vboost 约 0.15 s；绝对 58 V/72 V 仍 300 µs）、Vbus 保护 1 ms 实测
- [ ] 下调 VBset 65→60 V 轻载波形：Vboost 物理泄放（τ≈5 s）、守卫/ burst `max(vbref,vbset)`、无 OVP 误报
- [ ] ISR 时间预算：GPIO 翻转测 `app_control_tick_10k` 脉宽 ≤35 µs（否则按 §7 优化）
- [ ] 串口全命令 + CSV 10/100 Hz、OLED 5 Hz、IWDG 200 ms 喂狗与复位
- [ ] Flash SAVE/加载（校准 k/o、设定、CRC16）与 330 Ω 假负载等后续 ECO 项

## 9. 设计说明 / 已知限制

1. **Vout OVP 相对阈值衰减包络**（`APP_VOUT_OVP_DECAY_RC_TICKS=32000`≈3.2 s）：RUN 下调 Vset 时输出电容经负载/10 k 预负载缓慢泄放（τ≈2.4 s），避免下调即误报；稳态包络=Vset（判据与 docs/15 一致）；下调后输出卡高约 0.28 s 锁存；绝对 58 V 仍 200 µs。改变 10 k/输出电容需重算该常数。
2. **Vboost OVP 相对阈值**：`min(72 V, env+3 V)`，`env=max(Vbref,Vbset)` 且以 τ≈3.2 s 衰减（仅下调设定时 `env` 高于新基准；上升/稳态 env=基准）。用于避免下调 VBset 后 Vboost 物理泄放期间 0.3 ms 误锁存；卡高故障约 0.15 s 锁存；绝对 72 V 仍 3 次（300 µs）。
3. **Boost 软启增益**：`ps_boost_k_q16(Vbus, 65000)×18`（冻结 65 V），交接后（`|Vboost−Vset|<300 mV` 连续 10 ms）回调度 K（`max(Vbref,30 V)`），状态仍 BOOST_SOFT；再满足 `Vboost≥Vset−1.5 V` 稳定 10 ms 进 BUCK_SOFT。
4. **Boost 轻载 burst 功率口径**：`p_inst ≈ Vboost²/22 kΩ + Vout×Iout`（mW，近似，含泄放 0.19 W 与采样输出功率；Buck 效率≈1，10 k 预负载经 Vout×Iout 已计入），`p_est` EMA τ=2 ms、`p_tgt=clamp(2·p_est,0.35,2.0) W`、`dp=min(dff,sqrt(p_tgt/kp))`；进入后先暂停，Vboost≤基准−300 mV 才发脉冲，≥基准+300 mV 再暂停；`p_est>1.5 W` 退出回 Type III。与 sim `vo²/rtot=vo²/rpre+vo²/rload` 同口径的可测量近似：差 = `P_R5 − P_buck_loss ≈ −0.02 W@12 V…+0.26 W@55 V`（1.0/1.5 W 阈值相对偏移 −1%…+17%，不改 D4 结论；EVT 复核）。
5. **Buck burst**：`i_load_est`=Iout 采样 EMA（τ=5 ms）；<40 mA 进入、>60 mA 退出；±33 mV；`dp=min(dff,sqrt(i_tgt/kc))`、`i_tgt=max(2·i_load_est,5 mA)`；退出 burst 复位 Type III；软启斜坡期 `vref<vset` 时 `dp=dff`（与 sim 一致）。
6. **CC PI 增益（Q8 2516/503）** 由 sim `kp_i=0.15, ki_i=300` 移植；CC 期间冻结 Type III，退出无扰回 CV；CC 带宽/无扰需 EVT 实测复核。
7. **ADC 触发**：TIM1_CC1 固定相位触发（CNT=360，20 µs 周期 2 次≈100 kHz），5 组=50 µs 窗，**不是中点**；轻载 Iout 相位偏置列为 EVT 校准项（见 `bsp_adc.h`）。
8. **Boost 前馈** `1−Vbus/Vbref` 已启用（`APP_BOOST_FEEDFORWARD_ENABLE=1`，与 sim 一致）。
9. **SAVE 命令**：Flash 参数读写（docs/15 §2.3）未实现，`app_cmd.c` 显式回 `ERR NOT_SUPPORTED`；ADC 校准系数目前为理论默认值（`bsp_adc.h` 中 `ADC_K_*_Q16`/`ADC_O_*`）。
10. **OLED 现状**：固定 4 行文本（V/I、SET、VB/状态/CV-CC、FAULT/ILIM/VB），无次页/`P=` 显示（R2-16 说明项，由文档同步）。
11. **设定步进**：`app_control_set_vset/iset/vbset` 均校验步进与范围/联锁；串口解析拒绝超精度/非法值；内部调用同样受校验。
12. **工频/引脚**：PB13 故障输入已接入 tick（OR 进 bkin_flag）；LM393 与 BKIN 同网，任一拉低即锁存 HW_OCP。
13. **LOFC（E6-02/E7-04）判定口径**：`loop_open_cond()` = (`duty≥0.90` 或 `buck_burst` 激活) 且 `Vout<0.25×Vref`（`Vout×4 < Vref`）；`BUCK_SOFT` 另要求 `Vref≥90%×Vset`（软启后段），RUN 用斜坡后的 `Vref`（下调设定时 Vout 跟随，不满足 `Vout<0.25×Vref`）。连续 **2 tick（0.2 ms）** → `FAULT 0x0C`，条件解除/状态切换清零。burst 模式无 Type III 饱和占空比，故将 burst 激活等同饱和条件（空载反馈开路 Vout=0 仍可 0.2 ms 保护）；不影响正常轻载（Vout≈Vref）。F2 在反馈环外，PTC 脱扣不断环，不靠 LOFC 保护；LOFC 仅作 Rsh/反馈分压断线后备（R-13：0.2 ms 内 L3 峰流 12 V/1 A 5.3 A、5 V/1 A 5.9 A、0.5 V/1 A 6.3 A，双故障可接受，EVT 不主动注入）。
14. **slew 策略（E6-03）**：仅软启期限斜率（Boost：BOOST_SOFT 交接前 0.005/100 µs；Buck：BUCK_SOFT 0.02/100 µs）；RUN 态 Boost/Buck 占空比按 tick 直接跟随目标。与 `sim_system.py` 的 `if not soft: d=d_cmd` 对齐；EVT 需验证 RUN 负载阶跃 iL 峰值 < L2 Isat 2.5 A。
15. **PTC 压降补偿（E7-03）**：`vref_comp = vref + min(Iout_mA×100/1000, 150) mV`，仅 Buck CV 电压环（误差、前馈、burst 中心与过冲封波阈值）使用；`c->vref_mv`/OVP/CC/状态判据仍为原值。macro 由 `app_ctrl_params.h`（SIM 侧）与 `app_logic.h` `#ifndef` 双保险，缺省 100/150。残差按实阻 0.02–0.12 Ω 相对 0.10 Ω：1 A 时 +80/−20 mV、0.45 A 时 +36/−9 mV。
16. **CV 过冲封波（E7-10）**：RUN/BUCK_SOFT 的 CV 路径中 `Vout>vref_comp+300 mV` 立即 duty=0（不经 slew、抑制 burst）并锁存 `buck_ovs_suspend`；`Vout<vref_comp+100 mV` 解除恢复 Type III（回差 200 mV；封波期间冻结 biquad，解除后继续，不改变环路系数）；CC 模式不生效。用于抑制 F2 开路=负载突卸（1 A→9.1 kΩ 分压）时 L3/C3 过冲（sim 原峰 14.07 V > 软 OVP 14 V）。
17. **硬件 Vout OVP 识别（E7-05）**：U8-1（OCP）与 U8-7（硬件 Vout OVP，阈值 57.9 V 分压）开漏线与接 BKIN；固件读 BKIN 时按最近 tick 的 `in->vout_mv`：>56 V 报 `0x0D HW_OVP`，否则 `0x01 HW_OCP`（不新增硬件延时，BKIN 已硬件封波）。
18. **R-12（Boost 1.0–1.5 W 静区，CV/DCM）限制**：仅影响 Vboost 母线；Vout 由 Buck 维持，除非 Vout≥48 V 且从静区直接阶跃到重载（1.2W→25W 最低 51.19 V/iL 2.203 A/恢复 43.9 ms）。操作限制“避免 1.0–1.5 W 长时间稳态后直接 ≥5 W 阶跃”，EVT 录波，v1.6 不改。
