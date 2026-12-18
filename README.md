# AI EDA — 电源设计 AI 助手（Power Supply Design Agent）

> 嘉立创 EDA「AI 驱动硬件开发工具生态热身赛」参赛项目 · **AI Agent 赛道（Skill + Workflow）**
> 启动日期：2026-12-18 ｜ 赛期：2026-12-03 ~ 2027-02-12

**一句话**：做一个面向硬件开发者的「电源设计 AI 助手」——用户用自然语言给出电源规格，Agent 按“需求冻结 → 参数计算脚本 → 选型/BOM → 真实调用嘉立创 EDA CLI 生成可编辑 `.eprj3` 工程 → ERC/DRC 与规则校验 → 固件骨架 → 需求变更增量改版”的闭环给出可验证的硬件设计；并用一块真实打样、手工焊接、实测数据回流的 **24V 隔离宽输出数控电源** 作为端到端主案例。

## 当前基线（v1.3，ECO-003 生效 2026-12-19）

| 项 | 定稿内容 |
| --- | --- |
| 输入 | **22–26V DC（标称 24V）**，LRS-50-24 / 24V 适配器；不支持 12V（宽输入留 v2） |
| 输出 | **0.5–55V 可调（步进 0.1V；0.3–0.5V 仅轻载极限）、0–1A，功率包络 `Iout ≤ min(1A, 25W/Vout)`** |
| 主功率链 | 全桥逆变 50kHz（D=0.5）→ EE30 1:1 隔离变压器（20:20）→ 全桥整流 → LC（Vbus≈21.5V，空载）→ Boost（默认 65V，串口可设 30–65V，带联锁）→ 非同步 Buck（50kHz）→ 输出 |
| 隔离 | 只做一次：变压器 + ADuM1200（2 路 PWM）+ B2412S（次级辅助电源）；Boost/Buck 在次级同地 |
| 主控/显示 | STM32F103C8T6 装板；正点原子战舰（F103ZET6）做开发平台；OLED SSD1306；USART2 遥测/设参 |
| 保护 | INA240（0.05Ω，2.5V/A）→ LM393 → TIM1 BKIN 硬件封全部 PWM（≈1.16A/3µs 内）；Vout/Vboost/Vbus 软件 OVP/UVLO；Buck 驱动 IR2110（ECO-001 E1） |
| 负载 | 验收 = 空载 + 小风扇；2804 驱动板＋电机为演示负载（12V 轻载） |
| 控制 | TIM1 4 路 50kHz；TIM2 10kHz 控制中断；ADC 采样+DMA；Buck/Boost Type III + 增益调度（ECO-002/003）。**v1.3**：Buck 轻载纯固件 burst（HYS=33mV，有效带回 83mV，Iout<40mA 进 / >60mA 出）；Buck 软启 `Ilim=min(Iset,0.8A,25W/Vout)`、0.5V/ms；Boost 软启 K×18 + OVP 守卫（Vset+1.5V，72V 锁存）+ 轻载 DCM burst ±300mV（1.0/1.5W 回差） |
| 验证状态 | 参数计算 7/7；环路 `sim_loops` 41/41+11/11；ECO-003 D1–D4 全过（`eco003_report.md`）：Buck 容差 48/48 单穿越/PMmin40.6°/GMmin12.53dB（4 角 fc 455–460Hz 豁免）、Boost 96/96/PMmin42°/GMmin9.61dB；固件主机测试 core 25 + app_logic **175** 全过；EDA 主电源 131 器件/73 网 verify pass；`bash tools/test/run_all.sh` ALL_PASS。**限制**：12V/1.0A 冷启动不支持（需先空载）；HAL 未 ARM 编译；PCB/实测待做 |

> **口径说明**：`docs/01–05` 为归档初稿；`docs/07–11` 为 v1.0/v1.1 立项文件；凡与 `docs/ECO/ECO-001`、`docs/ECO/ECO-002` 及 `docs/14`、`docs/15` 冲突处，以后者为准。`docs/13` 立项申报稿已按 v1.2 下限同步为 0.5–55V。

## 仓库导航

| 想了解 | 看这里 |
| --- | --- |
| 赛事解读与作品定位（为什么不是只交一块板） | [docs/00-赛事解读与参赛定位.md](docs/00-赛事解读与参赛定位.md) |
| 甲方需求书（PRD/SRS：FR/PR/SR/IR/CR 与验收判据） | [docs/09-甲方需求书.md](docs/09-甲方需求书.md) |
| 乙方总体设计方案（模块/4 层叠层/隔离布局/验证策略） | [docs/10-乙方总体设计方案.md](docs/10-乙方总体设计方案.md) |
| 元器件选型与 BOM（立创参考编号/替代料/降额/成本） | [docs/11-元器件选型与BOM.md](docs/11-元器件选型与BOM.md) |
| 项目全生命周期与 8 周里程碑（S0–S6 / G0–G6 / ECO 流程） | [docs/12-项目全生命周期与里程碑计划.md](docs/12-项目全生命周期与里程碑计划.md) |
| **赛事立项申报材料（报名表可直接粘贴）** | [docs/13-赛事立项申报材料.md](docs/13-赛事立项申报材料.md) |
| **硬件详细设计计算书（逐模块公式/数值/选型理由/损耗）** | [docs/14-硬件详细设计计算书.md](docs/14-硬件详细设计计算书.md) |
| **控制与固件详细设计（时序/换算/状态机/环路/协议）** | [docs/15-控制与固件详细设计.md](docs/15-控制与固件详细设计.md) |
| 项目执行总纲（授权/迭代环/验证判据/回退阶梯） | [docs/16-项目执行总纲与设计迭代框架.md](docs/16-项目执行总纲与设计迭代框架.md) |
| v1 小模型定义 / 方案定稿 / 60V 量程与升降压分析 | [docs/07](docs/07-v1小模型定义.md) · [docs/08](docs/08-v1方案定稿.md) · [docs/06](docs/06-输出量程扩展到60V与升降压方案分析.md) |
| 变更记录 | [ECO-001](docs/ECO/ECO-001.md)（v1.0→v1.1） · [ECO-002](docs/ECO/ECO-002.md)（v1.1→v1.2） · **[ECO-003 生效](docs/ECO/ECO-003.md)（v1.2→v1.3 轻载/满载启动/容差/Boost 软启；草案仅存档）** |
| 计算内核（纯标准库，7/7 单测通过） | [tools/calc/power_calc.py](tools/calc/power_calc.py) · 输出 [summary.md](tools/calc/out/summary.md) |
| 环路仿真（小信号 41/41、时域 11/11） | [tools/sim/sim_loops.py](tools/sim/sim_loops.py) · [报告](tools/sim/out/sim_report.md) |
| **系统补充仿真（预充/软启/包络/容差/DCM；发现 ECO-003 问题）** | [tools/sim/out/system_report.md](tools/sim/out/system_report.md) |
| **夜间工作成果与晨会摘要** | [docs/17-夜间工作成果.md](docs/17-夜间工作成果.md) |
| **ECO-003 生效记录（v1.3，D1–D4 结果/参数/豁免/风险）** | [docs/ECO/ECO-003.md](docs/ECO/ECO-003.md) |
| **v1.3 落地与主电源 EDA/固件交付（凌晨）** | [docs/18-v1.3落地与主电源EDA交付.md](docs/18-v1.3落地与主电源EDA交付.md) |
| **赛事目标验收表（判据/方法/状态/证据）** | [docs/验收表.md](docs/验收表.md) |
| **主电源 EDA 工程（真实 CLI：4 页/131 器件/73 网，verify pass）** | [hardware/eda/main_power/README.md](hardware/eda/main_power/README.md) |
| **固件应用逻辑 175 项主机测试 + HAL/BSP 骨架** | [firmware/README.md](firmware/README.md) · `firmware/app/app_logic.c` |
| 自动监督/续跑计划与状态 | [.workbuddy/overnight/PLAN.md](.workbuddy/overnight/PLAN.md) · [STATE.md](.workbuddy/overnight/STATE.md) |
| **Skill v0.1（23 条规则 / 改规格影响面 / 案例 3）** | [tools/skill/power-design-skill/SKILL.md](tools/skill/power-design-skill/SKILL.md) |
| **BOM v1.2（含 ECO-001 生效改动）** | [hardware/bom/BOM_v1.2_summary.md](hardware/bom/BOM_v1.2_summary.md) · [CSV](hardware/bom/BOM_v1.2.csv) |
| **EDA CLI 案例 1：555 呼吸灯（实测跑通）** | [hardware/eda/case1_555/README.md](hardware/eda/case1_555/README.md) · 工程 `.eprj3` 同目录 |
| **固件参数头 + 主机可测控制核心（25/25 单测）** | [firmware/README.md](firmware/README.md) · [app_ctrl_params.h](firmware/app/app_ctrl_params.h) |
| 归档初稿（0–30V/60W 两级方案，仅作储备） | docs/01–05 |

## 目录结构

```
AI_EDA/
├── README.md          总览、基线、导航
├── LICENSE            MIT（代码） + 文档 CC-BY-4.0（见文件头）
├── docs/              需求、方案、计算书、固件设计、ECO、立项申报材料
│   └── ECO/           ECO-001、ECO-002（变更记录）
├── tools/
│   ├── calc/          参数计算内核（power_calc.py + 单测 + 输出 JSON/依赖图）
│   └── sim/           环路与工况仿真（sim_loops.py + 报告/图/参数）
├── hardware/          EDA 工程(.eprj3)、BOM、工艺单、测试波形（待产出）
├── firmware/          STM32F103 固件工程（待产出）
└── references/        手册、应用笔记、规则存档（待补充）
```

## 三个可运行测试案例（参赛要求 ≥3）

| # | 案例 | 考什么 | 状态 |
| --- | --- | --- | --- |
| 1 | 555 呼吸灯 | 打通嘉立创 EDA CLI 全链路（原理图/PCB/BOM/制造文件、ERC/DRC） | ✅ 原理图/网表/DRC/SVG/BOM 已跑通（`hardware/eda/case1_555/`；DRC 0 error/1 warn） |
| 2 | **24V 隔离宽输出数控电源（主案例）** | 全工作流：计算→选型→EDA 生成→校验→固件→实测回流 | 🔄 v1.3：计算/全部仿真/规则/BOM v1.2/**主电源 `.eprj3` 原理图（4 页/131 器件，verify pass）**/应用逻辑 175 测试完成；**PCB 布局、ARM 编译、打样实测待做** |
| 3 | 改规格增量改版 | 锁约束、依赖图增量重算、只改受影响子图/BOM 并输出 ECO | ✅ 计算/依赖图影响面/ECO 草案完成（`cases/case3_iout_0p5A`、`case3_vout_36V`）；EDA 子图增量改版待办 |

## 里程碑（详见 docs/12）

```
S0 立项(G0 12/21) → S1 方案冻结(G1 12/28) → S2 详细设计+投板批准(G2 01/02)
→ S3 EVT(G3 01/11, G4 01/18) → S4 DVT(G5 01/25) → S5 发布/参赛提交(G6 02/08，截止 02/12)
```

## 状态与下一步

- [x] 赛事解读与定位、v1 方案定稿、招投标式文件包、详细设计计算书、固件详细设计、执行总纲
- [x] ECO-001（v1.1）、ECO-002（v1.2）；计算内核 + 单测；环路仿真全通过
- [x] GitHub 公开仓库与首次提交（2026-12-18）；报名立项材料已提交（审核中）
- [x] 夜间工作（docs/17）：EDA CLI 案例1 跑通、系统仿真、Skill v0.1 + 案例3、BOM v1.2、固件参数与控制核心（25/25）
- [x] **ECO-003 生效（v1.3，2026-12-19 00:40）**：D1–D4 实现+仿真全过；参数同步 `app_ctrl_params.h`
- [x] **主电源原理图**（真实 `lceda-pro` CLI，4 页/131 器件/73 网，verify 59/59 关键网 pass，DRC 0 error/438 warn）
- [x] **固件应用逻辑 + HAL/BSP 源码**：主机测试 core 25 + app_logic 175 全过（`run_all.sh` ALL_PASS）
- [ ] PCB 布局布线/DRC/DFM/Gerber（下一阶段，打样需甲方确认）
- [ ] 固件 ARM 编译（arm-none-eabi-gcc + STM32CubeF1 HAL）+ 战舰/Blue Pill 上板调通
- [ ] EDA 警告收敛（NETOBJECTONGRID 432 等）+ BOM/EDA 差异 ECO-004（D12、Q9 上拉、T1/L2/L3 料号）
- [ ] 打样焊接、分级上电、实测记录（`hardware/test/`）
- [ ] 多模型对比、演示视频、完整 Skill 打包与提交材料

## 许可

- 代码（`tools/`、`firmware/` 等）：MIT License（根目录 `LICENSE`）
- 文档（`docs/`、`README.md`）：CC-BY-4.0（见 [docs/LICENSE.md](docs/LICENSE.md)）
