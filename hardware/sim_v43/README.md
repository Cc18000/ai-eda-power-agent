# hardware/sim_v43 — v4.3 整机 LTspice 演示工程（24 V → 12 V / 1 A 冷启全过程）

本目录是**按 v4.3 原理图（ECO-019 U8 修正后的网表）生成的整机开关级 LTspice 工程**，用于在 LTspice GUI 中直接打开、运行并观察从 24 V 上电到 12 V/1 A 稳态的完整过程。

## 1. 怎么打开、怎么看（已预置 6 个波形窗格，点 Run 即出图）

1. 用 **LTspice 26（或 24+）** 打开本目录下的 `MainPower_v43_demo.asc`（`File → Open`；本目录文件必须放在一起，不要单独移动 asc）。建议先把 LTspice 窗口最大化；原理图按 9 个功能块排布，**鼠标滚轮缩放、按住右键/拖动平移**，每个块顶部有标题（01 输入保护 … 08 LED，右下角 09 测试台 + U1 固件块说明）。
2. 直接点工具栏 **Run**（或 `Simulation → Run`）。`.tran` 已设为 0.30 s（`300n` 最大步长），本机约 **6–10 分钟**；**运行一开始（不用等结束）就会按 `MainPower_v43_demo.plt` 自动出现 6 个波形窗格**并随时间增长，波形窗口标题为 `MainPower_v43_demo.raw`：
   - 窗格 1：`V(vout)`（F2 前）与 `V(vout_term)`（J2 端，目标 12 V）
   - 窗格 2：`V(vboost)`（65 V 母线）、`V(vbus)`（21.2 V）、`V(vin_prot)`
   - 窗格 3：`V(m_d5)`（Boost 占空比）、`V(m_d6)`（Buck 占空比）
   - 窗格 4：状态 `V(m_bst)`、`V(m_hoff)`、`V(m_ben)`、`V(m_run)`、`V(m_flt)`（故障锁存）
   - 窗格 5：保护/阈值 `V(bkin)`、`V(ocp_th)`、`V(ovp_ref)`
   - 窗格 6：电流 `I(L2)`、`I(L3)`、`I(Rsh)`
3. 不想等重跑时：本目录自带一份同参数跑好的 `MainPower_v43_demo.raw`，在 LTspice 里 `File → Open` 选它（或把 `.raw` 拖进 LTspice 窗口）即可立即按同一 `.plt` 显示这 6 个窗格（**只打开 `.asc` 不点 Run 是不会出现波形的**）。
4. 想再看别的信号，在波形窗口右键 → **Add Traces**（或工具栏 "Add Trace"），输入节点/表达式叠加；常用探针：

| 想看的 | 探针（Add Trace 输入） |
|---|---|
| 输入/隔离/辅源 | `V(vin)` `V(vin_prot)` `V(vbus)` `V(x12v_pri)` `V(x12v_sec)` `V(x5v_sec)` `V(x3v3)` |
| Boost 65 V 母线 | `V(vboost)` `V(sw_boost)` `V(g5)` `I(l2)` `V(m_d5)` `V(m_d6)` |
| Buck 输出 | `V(vout)` `V(vout_term)` `V(vout_f)` `V(sw_buck)` `V(g6)` `I(l3)` `I(rsh)` |
| 反激/TL431 反馈 | `V(sw_fly)` `V(cs_pin)` `V(opto_k)` `V(fb_ref)` `V(uc_comp)` `I(l_t1p)` `I(l_t1s)` |
| 保护/采样 | `V(bkin)` `V(ocp_th)` `V(ovp_ref)` `V(iout_adc)` `V(vout_adc)` `V(m_flt)` `V(m_run)` |
| MCU 内部状态（行为模型） | `V(m_bst)` `V(m_hoff)` `V(m_ben)` `V(m_vbref)` `V(m_vref)` `V(m_vrefc)` `V(m_y5i)` `V(m_y6i)` `V(m_alive)` |

时间轴（本目录自带 `MainPower_v43_demo.raw` 实测，0–300 ms）：

| 时刻 | 事件 |
|---|---|
| 0–≈22 ms | `V(vin)` 0→24 V（0.2 ms 斜坡）；反激起振并自然软启，`V(vbus)` 从 0 升到 **21.2 V**（约 22 ms 到位，纹波 0.09 Vpp）；`12V_PRI`=12 V、`12V_SEC`=11.97 V、`5V_SEC`=5 V、`5V_MCU`=4.51 V、`3V3`=3.30 V 建立；此时 `Vboost≈Vbus`，`Vout=0` |
| **21.9 ms** | `m_alive=1` 且 `tboot` 2 ms 到，`m_bst=1` 进入 BOOST_SOFT |
| 21.9–131.3 ms | Boost 软启：`m_vbref` 以 0.4 V/ms 斜坡 22.2→65 V，`V(vboost)` 跟随到 64.5 V；`m_d5` 升到约 0.67（Buck 未开、仅 22 k 泄放负载，所以 `I(L2)` 很小，≈0.1–0.4 A） |
| 131.3–181.4 ms | `V(vboost)` 稳在 65 V（纹波 0.34 Vpp），等待 Boost→Buck 交接条件（`m_hoff` 延时 10 ms 等） |
| **181.4 ms** | `m_hoff=1`：交接完成，Boost 环路切到 CCM 前馈 + DCM 感知前馈（ECO-020），待 `Vboost≥63.5 V` 持续 10 ms |
| **191.4 ms** | `m_ben=1` 进入 BUCK_SOFT：`m_vref` 以 **0.25 V/ms（ECO-021）** 从 0 升到 12 V（48 ms）；`m_d6` 0→≈0.19；`I(L3)`/`I(Rsh)` 升到 ≈0.98 A |
| **235.2 / 239.7 ms** | `V(vout)` 到 10.8 V（90%）/ 11.88 V（99%）；`V(vout_term)` 峰值 12.081 V（过冲 +0.081 V，≤0.2 V 目标；F2 前 `V(vout)` 峰值 12.180 V） |
| **261.5 ms** | `m_run=1`（12 V 保持 20 ms 后确认进入 RUN） |
| 262–300 ms | 稳态：`V(vout_term)=12.002 V`（末值 11.996 V，纹波 59 mVpp）、`V(vout)=12.100 V`（F2 前，含 PTC 补偿）、`V(vboost)=65.00 V`（纹波 0.340 Vpp，最大 65.47 V）、`V(vbus)=21.21 V`（0.069 Vpp）、`I(rsh)=0.981 A`、`I(L2)` 峰值 0.82 A、`I(L3)` 峰值 1.10 A、`V(bkin)=3.30 V`、`m_flt=0` |

> 本目录 `.raw` 已用 **ECO-022 最终模型 + INA240/LM393 真实动态**重跑（0–300 ms）；正常启动/稳态数值不变。若你之前打开过旧窗口，请关闭后重新打开 `.asc` 点 Run 或直接打开 `.raw`；注意 Buck 软启现在是 0.25 V/ms（≈235 ms 到 90%），属正常现象。

`figures/` 内有由该 `.raw` 渲染的 5 张图：**`00_phases_annotated.png`（推荐先看：5 个阶段带中文标注的总览，ECO-021 最终模型）**、`01_startup_overview.png`（VIN/VBUS/VBOOST、VOUT、占空比、状态机）、`02_sense_protection.png`、`03_switching_startup.png`（≈235 ms 开关周期细节）、`03_switching_steady.png`（299 ms 附近开关周期细节）。

## 2. 文件说明

| 文件 | 内容 |
|---|---|
| `MainPower_v43_demo.asc` | LTspice 原理图：**125 个可视图元**（v4.3 网表的全部 129 器件中除 J3/J4/J5 排针、K1/K2 按键（仅固件 HMI，功率仿真不接）外的功率/控制元件；`V_J1` 输入源替代 J1，`B_LOAD` 为 J2 恒阻负载）。所有连线用**同名网络标签（FLAG）**表示，无长导线 |
| `*.asy` | 9 个行为 IC 的 LTspice 符号（UC3843_V42/TL431_V42/PC817_V42/IR2110_V42/TC4427_V42/INA240_V42/LM393_V42/REG78_V42/B2412S_V42） |
| `v42_models.lib` | 器件模型与行为子电路库（SS310/SS36/1N4148_V42/BZT52C12/LED/SMBJ28A/SMAJ26A/IRF540N_V42/AOD4185 开关模型、UC3843/TL431/PC817/IR2110/TC4427/INA240/LM393/78Mxx/B2412S）。模型名带 `_V42` 后缀以避免与 LTspice 自带 standard.dio/mos 重名 |
| `v43_extra.inc` | 由生成器输出的"未画在 asc 上"的部分：仿真指令（.options/.tran/.meas/.save）、`V_SGND` 隔离参考、`B_LOAD`、T1 耦合参数、**U1 STM32 固件等价行为块**（`m_*` 节点：ADC 抗混叠、Type III 环路、状态机、软启、保护、burst） |
| `MainPower_v43_demo.plt` | **预先配置的 6 面板波形设置**（与 asc/raw 同名，LTspice 运行/打开时自动加载；删掉它才会回到"空窗口"状态） |
| `MainPower_v43_demo.net` | LTspice 从 asc 导出的网表（`LTspice -netlist`），可用于核对 asc 与 `.cir` 一致性 |
| `MainPower_v43_demo.raw` / `.log` | 用 `LTspice.exe -b MainPower_v43_demo.asc` 批处理跑出的完整 300 ms 波形与测量日志（vout_term=11.998 V、vboost=65.01 V、flt=0 等；与 GUI 点 Run 的结果一致） |
| `figures/` | 由 `tools/sim/ltspice/v42/plot_demo_v43.py` 渲染的 4 张 PNG |
| `demo_run.log` | 本次批处理运行的退出码与摘要 |

## 3. 注意事项 / 模型边界

- **U1 未画在 asc 上**：STM32 固件等价块有约 90 个行为节点/受控源，画进原理图会把主功率图淹没；它在 `v43_extra.inc` 中通过同名网络（`PWM_BUCK`、`PWM_BOOST`、`BKIN`、`VOUT_ADC`、`IOUT_ADC`、`VBUS_ADC`、`VBOOST_ADC`、`X3V3`、`X5V_MCU`、`PC13` 等）与原理图相连。asc 右下方有说明文字与 U1 功能框。
- **隔离**：`V_SGND SGND 0 0` 把次级地 SGND 与 SPICE 地 0 用 0 V 源相连（共地近似，只用于电流回路闭合；不模拟 1.5 kV 隔离、共模/寄生电容）。PGND 与 SGND 在网表中同名 GND，图中统一为 `0`。
- **固件等价**：控制环为与 `firmware/app/app_ctrl_params.h` 同零极点/K 的连续时间 Type III（不是 10 kHz 位精确数字 IIR）；已包含 BOOT 状态机、增益调度、前馈、DCM 感知前馈与 ECO-020 三项修正（Boost 环路复位、Buck 损耗功率估计、BUCK_SOFT 电容充电功率估计）、CV/CC 无扰切换、E7-10 过冲封波、Boost 守卫、轻载 burst、F2 压降补偿、软件/硬件保护锁存。
- **模型不包含**：磁饱和/温升/EMI/PCB 寄生/保险丝 I²t、MCU 外设（OLED/UART/按键）；`D9` 等个别模型名带 `_V42` 仅为本工程内部命名。
- **改工况重跑**：`hardware/sim_v43` 的 asc 是 24 V→12 V/0.98 A 固定演示。其它工况（0.5 V/5 V/24 V/55 V、22/26 V 输入、OCP、OVP）由 `tools/sim/ltspice/v42/run_gate_v43.py` 直接生成 `.cir` 批处理运行（结果见 `tools/sim/ltspice/v42/cir/gate_v43/gate_v43_summary.md`）。要改演示设定，可编辑 `tools/sim/ltspice/v42/build_asc_v43.py` 的 `DEMO_CFG`（`vin/vset/iset/iload/tstop`）后运行 `python build_asc_v43.py` 重新生成本目录。
- 若 LTspice 报 "This model has multiple definitions"，说明你把 `v43_extra.inc` 或 `v42_models.lib` 路径改了/模型改名未同步；请保证 4 个文件同目录、原样 include。

## 4. 复现命令

```bash
# 重新生成 asc / plt / inc / 符号（tools/sim/ltspice/v42/build_asc_v43.py）
python tools/sim/ltspice/v42/build_asc_v43.py
# 批处理运行 asc（生成 .raw/.log；GUI 里直接点 Run 等价）
cd hardware/sim_v43 && "D:/tool/soft/LTspice/LTspice/LTspice.exe" -b MainPower_v43_demo.asc
# 出图（01/02 总览 + 03 开关细节）
python tools/sim/ltspice/v42/plot_demo_v43.py
```

> 注意：`MainPower_v43_demo.plt` 必须与 `MainPower_v43_demo.asc`/`.raw` 同目录同名，否则点 Run 后波形窗为空（需手动 Add Traces）。
