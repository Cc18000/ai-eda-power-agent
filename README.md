# AI EDA — 电源设计 AI 助手（Power Supply Design Agent）

> 嘉立创 EDA「AI 驱动硬件开发工具生态热身赛」参赛项目 · **AI Agent 赛道（Skill + Workflow）**
> 启动日期：2026-12-18 ｜ 赛期：2026-12-03 ~ 2027-02-12
> 公开仓库：<https://github.com/Cc18000/ai-eda-power-agent>

**一句话**：做一个面向硬件开发者的「电源设计 AI 助手」——用户用自然语言给出电源规格，Agent 按“需求冻结 → 参数计算脚本 → 选型/BOM → 真实调用嘉立创 EDA CLI 生成可编辑 `.eprj3` 工程 → ERC/DRC 与规则校验 → 固件骨架 → 需求变更增量改版”的闭环给出可验证的硬件设计；并用一块真实打样、手工焊接、实测数据回流的 **24V 隔离宽输出数控电源** 作为端到端主案例。

## 当前基线（**v1.5**，ECO-006 生效 2026-12-19）

> 版本链：v1.0 → v1.1（ECO-001）→ v1.2（ECO-002）→ v1.3（ECO-003）→ v1.3+ECO-004（BOM v1.3 对账）→ v1.4（ECO-005，Round 1 评审闭环）→ **v1.5（ECO-006，Round 2 复审闭环）**。
> 变更权威：[docs/ECO/ECO-006.md](docs/ECO/ECO-006.md)（E6-01…E6-10 + 残余风险 R-09…R-12）；ECO-005 未被 ECO-006 修改的条目继续有效（[docs/ECO/ECO-005.md](docs/ECO/ECO-005.md) R-01…R-08）。评审关闭与下单前状态见 [docs/20-v1.4评审关闭与下单前状态.md](docs/20-v1.4评审关闭与下单前状态.md)（已更新为 v1.5 内容，文件名沿用历史链接）。

| 项 | 定稿内容（v1.5） |
| --- | --- |
| 输入 | **22–26V DC（标称 24V）**，LRS-50-24 / 24V 适配器；不支持 12V（宽输入留 v2） |
| 输出 | **0.5–55V 可调（步进 0.1V；0.3–0.5V 仅轻载极限、不保证）、0–1A，功率包络 `Iout ≤ min(1A, 25W/Vout)`** |
| 主功率链 | 全桥逆变 50kHz（D=0.5）→ EE30/PC40 1:1 隔离变压器（20:20，0.6mm 自绕）→ 全桥整流 → NTC1(15Ω)/Q8 预充旁路 → LC（Vbus 空载≈21.5V；隔直电容后满载≈21.1V@24V、≈19.2V@22V）→ Boost（默认 65V，串口可设 30–65V，带联锁）→ 非同步 Buck（50kHz）→ 输出；泄放/预负载：**R4 22k/1W（`VBOOST` 泄放，65V 时 0.19W）+ R5 10k/1W（`VOUT` 输出泄放/预负载，25V 时 0.06W、55V 时 0.30W）**（无“10k 预负载”单一口径） |
| ECO-005 电气变更（v1.4） | U5 IR2110 **SD 经 RSD3 10k 下拉到 GND（使能）**；U4 ADuM1200 **VDD1=3V3**（C_A5 随迁 3V3↔GND）；U8 LM393 **VCC=5V_SEC**（2IN−/2IN+=GND；RP1 顶端仍 3V3；C_DEC_U8 在 5V_SEC）；Q8 新增 **D13 BZT52C12 栅源钳位 + RQ8GS 10k**；RQ7G 改 **10k**；C_BKIN 改 **100pF/50V C0G**（硬件封波总延迟 ≈0.6–1.7 µs ≤3µs）；C8 改 **10µF/50V X7R 1206**；F2 移至采样点前（`VOUT_PRE`→F2→`VOUT_F`→Rsh→`VOUT`）并改 **60V 档 PTC**（C49326266，2.0A hold/4A trip，60℃ 1.32A、85℃≈1.1A 临界）；T1 原边串 **C_DC1∥C_DC2（2×4.7µF/63V 薄膜）+ R_DC 100k**（`T1_P` 自动伏秒平衡）；TVS1 改 **SMBJ28A**、C0 改 **220µF/50V 固态**、U9 输入串 **R9 22Ω/1W + TVS6**（`VIN_U9`）；R8 改 **4.3k**（`K_VBOOST=1281020`，满量程 80.04V）；J3-1/J3-2 置 **NC**（0 单脚网，SWD 用核心板自带 4P 排针） |
| **ECO-006 变更（v1.5）** | **E6-01** TVS6 由 SMAJ33A 改 **33V/1W 齐纳 1SMA4752A（C49242706，SMA，Vz 31.3–34.7V）**：正常 26.4V<Vz 不导通，浪涌时 `VIN_U9`≤34.65V < 78M12 绝对最大 35V（R9 22Ω/1W 保留；持续过压故障过应力 → **R-09**）；**E6-02** 固件新增 **LOFC（输出失反馈/保险开路，故障码 `0x0C LOOP_OPEN`，5 ms）**：`BUCK_SOFT` 末段或 `RUN` 中 Buck 占空比 ≥0.90 或 burst 激活且 `Vout<0.5×Vref` 连续 50 tick → 全关锁存（覆盖 F2 脱扣→占空比饱和→`VOUT_PRE`≈62V 失效模式）；**E6-03** Boost/Buck **duty slew 仅软启期生效、RUN 直接跟随**（与 sim 对齐；恒 slew 反事实 light→25W 56.048V/iL 6.585A，修复后 4/4 PASS）；**E6-04** EDA 器件库按 `LCSC_MAP_v1.5.json` 全量对齐（`BOM_main_power.csv` ↔ `BOM_v1.5.csv` LCSC **137/137 一致**；15 位换库件、10 位占位/自绕）；**E6-05** J1/J2 插头改同品牌 **DORABO DB2EK-5.08-2P-BK-S（C430453）**；**E6-06** C8→**C89632**（10µF/50V X7R 1206，有货）、C_DC→**KEMET R60DN44705030J（C3775356，4.7µF ±5% 63V，P=22.5mm）**；**E6-07** 板框 **150×100mm** 4 层（面积账 ≈11.4k/15k=76%）；**E6-08** SVG 改 4 个独立文件（zip 删除）、`last_run.log` 入库；**E6-09/10** Skill v0.4、文档口径、ISR 6–8 次除法/保留宏说明 |
| 隔离 | 只做一次：变压器 T1 + ADuM1200（2 路 PWM）+ B2412S（次级辅助电源）；Boost/Buck 在次级同地 |
| 主控/显示 | STM32F103C8T6 装板；正点原子战舰（F103ZET6）做开发平台；OLED SSD1306；USART2 遥测/设参 |
| 保护 | INA240（0.05Ω，2.5V/A）→ LM393（5V_SEC 供电）→ TIM1 BKIN 硬件封全部 PWM（≈1.16A，总延迟 ≈0.6–1.7µs）；Vout/Vboost/Vbus 软件 OVP/UVLO（相对阈值带 τ≈3.2s 衰减包络）；Buck 驱动 IR2110（SD=GND 使能）；**LOFC 0x0C（5 ms 失反馈/开源保护）**；TVS6 33V 齐纳局部钳位；F2 60V/2.0A PTC（60℃ 1.32A，R-10） |
| 控制（固件 v1.5） | TIM1 4 路 50kHz；TIM2 10kHz 控制中断；ADC 触发口径 **TIM1_CC1≈100kHz（CNT=360 固定相位，非中点）/5 组 50µs 窗** + DMA（`__HAL_LINKDMA` 已补）；Buck/Boost Type III + 增益调度（ECO-003 系数沿用）。Buck 轻载纯固件 burst（HYS=33mV，`i_load_est` EMA τ=5ms，Iout<40mA 进/>60mA 出，自适应脉冲 `dp=sqrt(i_tgt/kc)`）；Buck 软启 `Ilim=min(Iset,0.8A,25W/Vout)`、0.5V/ms；Boost 软启 **K×18（冻结 65V 参考）** + 守卫（基准 `max(Vbref,Vbset)`+1.5V，回差 0.2V，72V 锁存）+ 交接判据 `|Vboost−Vset|<300mV` 连续 10ms → K_nom、再 `Vboost≥Vset−1.5V` 稳定 10ms 进 BUCK_SOFT；Boost 轻载 burst ±300mV（`p_est` EMA τ=2ms，1.0/1.5W 回差，自适应脉冲）；**slew 仅软启期（RUN 直通）；LOFC 0x0C；`SAVE`→`ERR NOT_SUPPORTED`（Flash 未实现）** |
| 验证状态 | 计算 7/7；`sim_loops` Bode **65/65** + 时域 **13/13**（`tools/sim/out/sim_report.md`）；ECO-003 D1–D4 全过（`eco003_report.md`）＋ ECO-005 隔直电容 Vbus 复核（`eco005_vbus_recheck.md`）：Buck 容差 **48/48** 单穿越/PMmin 40.6°/GMmin 12.53dB（8 个角 fc 455–460Hz 记 `pass_fc460` 豁免）、Boost **192/192**/PMmin 41.9°/GMmin 9.61dB；**ECO-006 切换复核（`eco006_report.md`）：修复后核心 light↔25W 4/4 PASS（@21.5V 63.281V/1.699A/11.3ms；@19.2V 63.006V/1.944A/13.2ms；25W→轻 iL 1.311/1.473A）；反事实 2/4 FAIL（light→25W 56.048V/6.585A）；静区观察 R-12（1.2W→25W 51.19V/2.203A/43.9ms；25W→1.2W 恢复 430.7ms）**；固件主机测试 core 25 + app_logic **255** + bsp_logic 88 = **368 项全过**（`tools/test/last_run.log`）；EDA 主电源 **137 器件 / 73 网 / 356 引脚连接**，`verify_main.json` **63/63** 关键网 pass，DRC **0 error / 5 warn**（ATTRMATCHCODE 4 组 97 件、CHECKFLOATPIN 1 组 29 脚 [NC]；NETOBJECTONGRID=0，0 单脚网），`BOM_main_power.csv` ↔ `BOM_v1.5.csv` LCSC **137/137** 一致（`lcsc_sync_report.json`）；`bash tools/test/run_all.sh` → **ALL_PASS** |
| 采购/BOM | **BOM v1.5**：**79 行 / 211 件**（含 PCB 5 片、选配外壳 1；TVS2–TVS5 与 TVS6 拆为两行）；EDA 137/137 覆盖；LCSC 真实编号 **66** 行 + 13 行外购/自绕/DNP；C99=0；DNP 4 行/30 预留位号；自检 **34/34** PASS；预算（受约束：不含 PCB/运费/已有件/选配外壳）**¥257.61–441.23** ≤ ¥500（余量 ¥58.77）；含 MOQ 溢出/备件约 ¥305.61–526.23（高值略超，需控备件）；全口径含 PCB（150×100 5 片/套 ¥100–160）+运费（¥40–75）¥397.61–676.23（外壳选配 +¥15–30）；`ORDER_CHECKLIST_v1.5.md`：§A 可先购 175 件 **¥117.01–190.03**、§C 自绕材料 ¥125–212 |
| **限制（如实）** | 12V/1.0A 冷启动不支持（0.8A 软启限流停在 ≈9.6V，需先空载/轻载启动再加载，R-03）；Buck 8 角 fc 455–460Hz 豁免（R-04）；Boost 25W 均值 −0.22V + 26V/30V/25W 观察项；**R-12 Boost 1.0–1.5W 静区（CV/DCM）1.2W→25W 最低 51.19V / iL 2.203A / 恢复 43.9ms、25W→1.2W 恢复 430.7ms（v1.5 不改；避免 1.0–1.5W 长时间稳态后直接 ≥5W 阶跃）**；**无 PCB 布局布线/Gerber/DFM**（板框已定 **150×100mm** 4 层，R-07）；**HAL 未经 ARM 工具链编译**（`arm-none-eabi-gcc` + STM32CubeF1 HAL 缺，R-06）；**未打样、未实测**；多模型对比未运行（无 API key）；演示视频未做；案例 3 `Iout 0.5A` 规则回归 **22/23**（OCP 1.16A 不在 [1.05,1.35]×0.5A 窗口，须重定 RP1/Rsh/INA240 或 ECO 豁免）；**Round 3 终审待执行** |

> **口径说明**：`docs/01–06` 为归档初稿（0–30V/60W 两级/分析稿）；`docs/07–11` 为 v1.0/v1.1 立项文件，与 [docs/14](docs/14-硬件详细设计计算书.md)、[docs/15](docs/15-控制与固件详细设计.md)、[docs/ECO/ECO-006.md](docs/ECO/ECO-006.md) 冲突处以后者为准；`docs/13` 立项申报稿已同步到 v1.5；`docs/18` 为 v1.3 时点历史交付记录。

## 仓库导航

| 想了解 | 看这里 |
| --- | --- |
| **v1.5 评审关闭与下单前状态（Round 1 → ECO-005 → Round 2 → ECO-006 → 回归 → Round 3 待做）** | [docs/20-v1.4评审关闭与下单前状态.md](docs/20-v1.4评审关闭与下单前状态.md)（已更新为 v1.5） |
| 独立评审报告（Round 1：电气/一致性固件/采购制造合规；Round 2：复审） | [Round 1 汇总](docs/review/round1_SUMMARY.md) · [R1](docs/review/round1-R1.md) · [R2](docs/review/round1-R2.md) · [R3](docs/review/round1-R3.md) · **[Round 2 R1](docs/review/round2-R1.md) · [R2](docs/review/round2-R2.md) · [R3](docs/review/round2-R3.md)** |
| 变更记录（**ECO-006 为 v1.5 变更权威**） | **[ECO-006](docs/ECO/ECO-006.md)（v1.4→v1.5）** · [ECO-005](docs/ECO/ECO-005.md)（v1.3→v1.4）· [ECO-004](docs/ECO/ECO-004.md) · [ECO-003](docs/ECO/ECO-003.md) · [ECO-002](docs/ECO/ECO-002.md) · [ECO-001](docs/ECO/ECO-001.md) |
| 赛事解读与作品定位（为什么不是只交一块板） | [docs/00-赛事解读与参赛定位.md](docs/00-赛事解读与参赛定位.md) |
| 甲方需求书（PRD/SRS：FR/PR/SR/IR/CR 与验收判据） | [docs/09-甲方需求书.md](docs/09-甲方需求书.md)（含 v1.4 CR-01 预算/板框 + v1.5 ECO-006 变更记录） |
| 乙方总体设计方案（v1.x 历史设计稿） | [docs/10-乙方总体设计方案.md](docs/10-乙方总体设计方案.md) |
| 元器件选型与 BOM（选型理由存档 + ECO-005/006 变更摘要） | [docs/11-元器件选型与BOM.md](docs/11-元器件选型与BOM.md) |
| 项目全生命周期与 8 周里程碑（S0–S6 / G0–G6 / ECO 流程） | [docs/12-项目全生命周期与里程碑计划.md](docs/12-项目全生命周期与里程碑计划.md) |
| **赛事立项申报材料（报名表可直接粘贴，v1.5 同步）** | [docs/13-赛事立项申报材料.md](docs/13-赛事立项申报材料.md) |
| **硬件详细设计计算书（逐模块公式/数值/选型理由/损耗，v1.5）** | [docs/14-硬件详细设计计算书.md](docs/14-硬件详细设计计算书.md) |
| **控制与固件详细设计（时序/换算/状态机/环路/协议/LOFC/slew，v1.5）** | [docs/15-控制与固件详细设计.md](docs/15-控制与固件详细设计.md)（实施现状以 [firmware/README.md](firmware/README.md) 为准） |
| **PCB 布局约束与器件摆放计划（150×100mm 4 层，v1.5 对齐）** | [docs/19-PCB布局约束与器件摆放计划.md](docs/19-PCB布局约束与器件摆放计划.md) |
| 项目执行总纲（授权/迭代环/验证判据/回退阶梯） | [docs/16-项目执行总纲与设计迭代框架.md](docs/16-项目执行总纲与设计迭代框架.md) |
| v1 小模型定义 / 方案定稿 / 60V 量程与升降压分析 | [docs/07](docs/07-v1小模型定义.md) · [docs/08](docs/08-v1方案定稿.md) · [docs/06](docs/06-输出量程扩展到60V与升降压方案分析.md)（历史稿，已被 ECO-001/003/005/006 取代） |
| **BOM v1.5（下单前权威版）** | [BOM_v1.5_summary.md](hardware/bom/BOM_v1.5_summary.md) · [BOM_v1.5.csv](hardware/bom/BOM_v1.5.csv) · 自检 [bom_v1.5_check.json](hardware/bom/bom_v1.5_check.json)（34/34） |
| **EDA↔BOM 料号映射（137 位号，LCSC_MAP v1.5）** | [LCSC_MAP_v1.5.json](hardware/bom/LCSC_MAP_v1.5.json) · [lcsc_sync_report.json](hardware/eda/main_power/lcsc_sync_report.json) |
| **下单前采购清单（A 可先购 / B 等 PCB 冻结 / C 自绕工艺卡 / D 预算 / E 复核 / F 不买 / G 变更日志）** | [ORDER_CHECKLIST_v1.5.md](hardware/bom/ORDER_CHECKLIST_v1.5.md)（§A 可先购 175 件 ¥117.01–190.03；PCB 150×100 5 片/套估 ¥100–160，Gerber 前不下单） |
| **寻源与料号依据（2026-12-19 检索）** | [sourcing_v1.4.md](hardware/bom/sourcing_v1.4.md) · [sourcing_v1.4.json](hardware/bom/sourcing_v1.4.json) |
| 历史 BOM（保留，逐字节不改） | [BOM_v1.4_summary.md](hardware/bom/BOM_v1.4_summary.md) · [BOM_v1.3_summary.md](hardware/bom/BOM_v1.3_summary.md) · [BOM_v1.2_summary.md](hardware/bom/BOM_v1.2_summary.md) |
| 计算内核（纯标准库，7/7 单测通过） | [tools/calc/power_calc.py](tools/calc/power_calc.py) · 输出 [summary.md](tools/calc/out/summary.md) |
| 环路仿真（Bode 65/65、时域 13/13）；系统仿真（预充/软启/包络/容差/DCM） | [sim_loops.py](tools/sim/sim_loops.py) · [sim_report.md](tools/sim/out/sim_report.md) · [sim_system.py](tools/sim/sim_system.py) · [eco003_report.md](tools/sim/out/eco003_report.md) · [eco005_vbus_recheck.md](tools/sim/out/eco005_vbus_recheck.md) |
| **ECO-006 切换复核（slew 修复 vs 恒 slew 反事实 + 静区观察）** | [sim_eco006.py](tools/sim/sim_eco006.py) · [eco006_report.md](tools/sim/out/eco006_report.md) · [eco006_results.json](tools/sim/out/eco006_results.json) |
| **主电源 EDA 工程（真实 CLI：4 页 / 137 器件 / 73 网，verify 63/63，DRC 0 error/5 warn，LCSC 137/137 对齐）** | [hardware/eda/main_power/README.md](hardware/eda/main_power/README.md) |
| **固件工程（v1.5：主机测试 368 项 + LOFC/slew + HAL/BSP 源码；未 ARM 编译）** | [firmware/README.md](firmware/README.md) · `firmware/app/` · `firmware/bsp/` · `firmware/core/` |
| **全量回归入口与最近一次日志** | [tools/test/run_all.sh](tools/test/run_all.sh) · [tools/test/last_run.log](tools/test/last_run.log)（`RESULT: ALL_PASS`，368 checks；已入库）· [syntax_check.sh](tools/test/syntax_check.sh) · `tools/test/hal_stub/`（非真实 HAL 桩） |
| **Skill v0.4（23 条规则 / 改规格影响面 + 规则回归 / 案例 3）** | [tools/skill/power-design-skill/SKILL.md](tools/skill/power-design-skill/SKILL.md) · [cases/README.md](tools/skill/power-design-skill/cases/README.md) |
| **EDA CLI 案例 1：555 呼吸灯（实测跑通）** | [hardware/eda/case1_555/README.md](hardware/eda/case1_555/README.md) · 工程 `.eprj3` 同目录 |
| **赛事目标验收表（判据/方法/证据/状态，v1.5）** | [docs/验收表.md](docs/验收表.md) |
| v1.3 落地与主电源 EDA/固件交付（历史时点记录） | [docs/18-v1.3落地与主电源EDA交付.md](docs/18-v1.3落地与主电源EDA交付.md) |
| 夜间工作成果（v1.2 时点历史记录） | [docs/17-夜间工作成果.md](docs/17-夜间工作成果.md) |
| 多模型对比模板（空表，未运行） | [docs/多模型对比模板.md](docs/多模型对比模板.md) |
| 自动监督/续跑计划与状态 | [.workbuddy/overnight/PLAN.md](.workbuddy/overnight/PLAN.md) · [STATE.md](.workbuddy/overnight/STATE.md) |

## 目录结构

```
AI_EDA/
├── README.md          总览、基线、导航
├── LICENSE            MIT（代码） + 文档 CC-BY-4.0（见文件头）
├── docs/              需求、方案、计算书、固件设计、ECO、评审、验收表
│   ├── ECO/           ECO-001..006（ECO-006 为 v1.5 变更权威）
│   └── review/        Round 1 / Round 2 独立评审（R1/R2/R3，只读）
├── tools/
│   ├── calc/          参数计算内核（power_calc.py + 单测 + 输出 JSON/依赖图）
│   ├── sim/           环路/系统/ECO-006 仿真（sim_loops.py、sim_system.py、sim_eco006.py、gen_fw_params.py + 报告）
│   ├── bom/           BOM 生成器 gen_bom.py（v1.2/v1.3/v1.4/v1.5）+ LCSC_MAP/清单生成脚本
│   ├── eda/           case1_555 / main_power 生成与校验脚本（sync_lcsc_from_map.py、diff_netlist_versions.py、extract_svgs.py）
│   ├── skill/         power-design-skill（SKILL.md v0.4、rule_check、change_spec、cases、tests）
│   └── test/          run_all.sh、syntax_check.sh、hal_stub（非真实 HAL）、3 个主机测试（368 checks）、last_run.log
├── hardware/
│   ├── eda/           case1_555、main_power（.eprj3 4 页/137 器件/73 网、网表、4 个独立 SVG、DRC 0 error/5 warn、verify 63/63、lcsc_sync_report）
│   └── bom/           BOM_v1.5.csv/summary/check、LCSC_MAP_v1.5.json、ORDER_CHECKLIST_v1.5.md、sourcing_v1.4.*；v1.2–v1.4 历史保留
├── firmware/          STM32F103 固件工程（core/ app/ bsp/ main.c；未 ARM 编译；PC 主机测试 368 项；LOFC/slew）
└── references/        手册、应用笔记、规则存档（待补充）
```

## 三个可运行测试案例（参赛要求 ≥3）

| # | 案例 | 考什么 | 状态（v1.5） |
| --- | --- | --- | --- |
| 1 | 555 呼吸灯 | 打通嘉立创 EDA CLI 全链路（原理图/网表/ERC/DRC/SVG/BOM） | ✅ 原理图/网表/DRC/SVG/BOM 已跑通（`hardware/eda/case1_555/`；11 器件/8 网/28 引脚一致，DRC 0 error/1 warn） |
| 2 | **24V 隔离宽输出数控电源（主案例）** | 全工作流：计算→选型→EDA 生成→校验→固件→实测回流 | ✅ 计算 7/7、仿真（Bode 65/65 + 时域 13/13 + D1–D4 + Vbus 复核 + ECO-006 切换复核 4/4）、规则 23/23、BOM v1.5、主电源 `.eprj3`（4 页/137 器件/73 网/356 连接，verify 63/63 pass，DRC 0 error/5 warn，EDA↔BOM LCSC 137/137）、固件主机测试 368 项；🟡 设计满足待实测；⬜ **PCB 布局（150×100）/ARM 编译/打样实测待做** |
| 3 | 改规格增量改版 | 锁约束、依赖图增量重算、只改受影响子图/BOM、规则回归并输出 ECO | ✅ 影响面/规则回归已跑：`Vout 55→36V` **23/23**；`Iout 1.0→0.5A` **22/23**（`OCP in [1.05,1.35]*Iout: 1.16A` FAIL → 须重定 RP1/Rsh/INA240 或 ECO 豁免）；⬜ EDA 子图增量改版待办 |

## 里程碑（详见 docs/12）

```
S0 立项(G0 12/21) → S1 方案冻结(G1 12/28) → S2 详细设计+投板批准(G2 01/02)
→ S3 EVT(G3 01/11, G4 01/18) → S4 DVT(G5 01/25) → S5 发布/参赛提交(G6 02/08，截止 02/12)
```

## 状态与下一步

- [x] 赛事解读与定位、v1 方案定稿、招投标式文件包、详细设计计算书、固件详细设计、执行总纲
- [x] ECO-001（v1.1）、ECO-002（v1.2）、ECO-003（v1.3）、ECO-004（EDA/BOM 对账，BOM v1.3）
- [x] GitHub 公开仓库（<https://github.com/Cc18000/ai-eda-power-agent>）与连续提交；报名立项材料已提交（审核中）
- [x] 夜间工作（docs/17，v1.2 时点）：EDA CLI 案例 1、系统仿真、Skill、案例 3、BOM、固件控制核心
- [x] （历史）主电源原理图 v1.3（131 器件/73 网，DRC 0 error/6 warn，`e716c55`/`dcce809`）与固件 200 项（v1.3）
- [x] （历史）**Round 1 独立评审（3 份报告，NOT READY）→ ECO-005 生效（v1.4）→ 并行实施 → 集成回归（`d1d6fd1`）**：EDA 137 器件/73 网/356 连接（当时 verify 61/61，DRC 0 error/4 warn）；BOM v1.4（78 行/211 件，C99=0，35/35）；固件 321 项；仿真 Bode 65/65 + 13/13 + 容差复核；Skill v0.3（均已被 ECO-006/v1.5 更新：63/63、5 warn、BOM v1.5、368 项、Skill v0.4）
- [x] **Round 2 独立复审（R2R/ R2-1/2/3：新 MAJOR 3+3+4）→ ECO-006 生效（v1.5）→ 并行实施（EDA/FW/SIM/BOM）→ 集成回归 ALL_PASS**：TVS6 齐纳、LOFC 0x0C、RUN 无限 slew（eco006 修复后 4/4 PASS）、EDA↔BOM LCSC 137/137、BOM v1.5（79 行/211 件，34/34，¥257.61–441.23）、板框 150×100、固件 **368 项**、verify **63/63**、DRC 0 error/5 warn；Skill v0.4
- [ ] **Round 3 独立终审** → 通过后打 tag `order-ready-v1.5`（仅代表器件可下单/设计可进 PCB 阶段）
- [ ] **4 层 PCB 布局布线/DRC/Gerber/DFM**（板框 **150×100mm**；封装锁实后按 `docs/19` 执行）——打板需负责人/甲方确认
- [ ] **固件 ARM 编译**（安装 `arm-none-eabi-gcc` + STM32CubeF1 HAL，真 HAL 下核对 API 名并上板）
- [ ] 打样焊接、分级上电、实测记录（`hardware/test/`；含 ISR ≤35µs、Iout 轻载相位校准、Rsh Kelvin 四线、T1/L1–L3 LCR/偏置、TVS6/R9 过压、LOFC 注入、F2 热脱扣、1.2W 静区录波）
- [ ] 多模型对比（需 API key）、演示视频、Skill/参赛材料终稿
- [ ] 案例 3 `Iout 0.5A` OCP 规则失败处置（重定 RP1/Rsh/INA240 或 ECO 豁免）＋ EDA 子图增量改版

## 残余风险（R-01…R-08 见 ECO-005 §3；R-09…R-12 见 ECO-006 §2）

| 编号 | 项 | 处置 |
| --- | --- | --- |
| R-01 | PS1 B2412S 输入仅靠稳态保护，强浪涌下仍可能过压 | 接受（实验室 24V 适配器）；v2 改宽压隔离模块；EVT 记录 |
| R-02 | Rsh 为 2 脚 2512，无独立 Kelvin 网络 | 强制 PCB Kelvin 规则 + EVT 四线毫欧计验收（<1 mΩ，±1.5%） |
| R-03 | 12V/1.0A 冷启动不支持 | 维持；先空载/轻载启动再接满载 |
| R-04 | Buck 8 个极端容差角 fc 455–460Hz（`pass_fc460`），Boost 25W 稳态均值 −0.22V | 维持 ECO-003 豁免记录，EVT 用实际 L/C/ESR 复核 |
| R-05 | 10kHz ISR（约 6–8 次 64 位除法，估算 25–55µs）未经 ARM 实测 | EVT 必测（GPIO 翻转 ≤35µs），超标按 docs/15 §7 优化 |
| R-06 | HAL 未用真实 STM32CubeF1 编译 | hal_stub 语法检查（非真实 HAL）；上板前须真实 HAL 编译 |
| R-07 | 4 层 PCB 布局布线/Gerber 未做 | 下一阶段（PCB 阶段，150×100mm），R-07 闭环后方可打板 |
| R-08 | 多模型对比、演示视频、实测数据未产生 | 无 API key/实机，不编造；模板已备 |
| **R-09** | TVS6（1SMA4752A 齐纳）持续过压故障（非瞬态）下 R9/齐纳可能过应力 | 输入故障工况；瞬态浪涌按设计钳位（≤34.65V）；EVT 缓升过压测试评估 |
| **R-10** | F2 60V/2.0A PTC 高温降额：60℃ 1.32A、85℃≈1.1A 临界 | 限环温 ≤60℃、远离热源 ≥8mm；EVT 测温升；不满足时回负责人改 2.5A/5A 档 |
| **R-11** | L2 Isat≈2.5A、L3≈1.55–1.6A 临界（自绕磁环，AL ±8% 可能下移） | 逐只 LCR/直流偏置抽测筛选；不达标改 T184-26 或回 ECO，不得擅自改电感量 |
| **R-12** | Boost 1.0–1.5W 静区（CV/DCM）：1.2W→25W 最低 51.19V/iL 2.203A/恢复 43.9ms；25W→1.2W 恢复 430.7ms | v1.5 不改（与 slew 无关）；操作限制“避免 1.0–1.5W 长时间稳态后直接 ≥5W 阶跃”；EVT 录波；需 v1.6 无扰复位或 ECO 决策 |

## 许可

- 代码（`tools/`、`firmware/` 等）：MIT License（根目录 `LICENSE`）
- 文档（`docs/`、`README.md`）：CC-BY-4.0（见 [docs/LICENSE.md](docs/LICENSE.md)）
