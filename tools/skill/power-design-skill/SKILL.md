---
name: power-design-skill
description: >-
  电源设计 AI 助手（24V 隔离宽输出数控电源 v1.4 基线）。给自然语言/结构化规格，
  用可测试脚本完成参数计算、依赖图与改规格影响面、23 条规则校核（含改规格规则回归）、环路/系统仿真；
  通过嘉立创 EDA CLI 真实生成/修改可编辑 .eprj3 工程并导出网表/DRC；输出 ECO 草案与复验清单。
  触发：电源设计、改规格、隔离 DC-DC、BOM/规则校验、嘉立创 EDA 工程生成。
version: "0.3.0"
---

# 电源设计 AI 助手 Skill（v0.3）

> 对应赛项：嘉立创 EDA「AI 驱动硬件开发工具生态热身赛」· AI Agent 赛道。
> 基线：**v1.4**（ECO-001/002/003/004/005 均已生效；ECO-003 见 `docs/ECO/ECO-003.md`，ECO-005 见 `docs/ECO/ECO-005.md`，交付总览见 `docs/18-v1.3落地与主电源EDA交付.md`；BOM v1.4 见 `hardware/bom/`）。
> 验收口径：`docs/验收表.md`——本文件所有"已通过/已完成"均可在其中找到证据路径；未完成项在 §已知限制 如实列出。

## v0.3 变更（ECO-005 同步）

- **E5-09/E5-37 隔直电容复核**：T1 原边串 `C_DC1∥C_DC2`=2×4.7µF/63V 并（9.4µF）+100k 泄放 → Vbus 满载 21.65→≈21.1V（24V 输入）、19.76→≈19.2V（22V 输入）；Boost 小信号/时域/Burst/容差按新 Vbus 复跑全部通过，D1–D4 结论对 v1.4 仍有效，环路零极点/系数未改（`tools/sim/out/eco005_vbus_recheck.md`）。
- **E5-39 案例 3 规则回归**：`change_spec.py` 对“变更后的 spec”重算参数并调用 `rule_check.run_rules`，结果写入 `impact.json`（`rule_pass`/`rule_total`/`rule_failures`）与 `impact.md`；`case3_vout_36V` 23/23，`case3_iout_0p5A` **22/23（OCP 窗口失败，必须修复或 ECO 豁免）**。
- **E5-38/E5-40 口径**：自动生成物状态改“v1.4 生效”；规则文档串 18→23 项；Skill 版本 v0.2→v0.3；`test_skill.py` 增至 8 项（含规则数/SKILL 版本/两变体规则回归断言）。

## 什么时候用

- 用户给出电源规格（Vin / Vout / Iout / 隔离 / 保护 / 显示）要出方案、参数、BOM、工程；
- 已有设计要**改规格**（例：`Iout_max 1.0→0.5A`、`Vout_max 55→36V`），需要只改受影响部分并出 ECO；
- 需要校验设计规则（变压器饱和、耐压降额、电感电流、ADC 量程、OCP 窗口，共 23 条）；
- 需要核对环路/启动/轻载/保护策略（Type III 系数、增益调度、burst/软启/守卫参数）；
- 需要用嘉立创 EDA CLI 真实生成/检查 `.eprj3` 工程与网表。

## 硬规则（不可绕过）

1. **关键数字必须由脚本算**（`tools/calc/power_calc.py`），模型不得口算/编造参数。
2. **工程必须真实调用嘉立创 EDA CLI**（`lceda-pro`）读写 `.eprj3`，保留命令/日志/导出物；不得用预设结果冒充。
3. **改规格先锁约束**：改 `spec` 后先跑 `change_spec.py` 出依赖图影响面与 ECO 草案；**“约束校验 PASS”只表示规格范围/联锁合法，是否可放行以 `rule_check.run_rules` 对变更后 spec 的规则回归为准**（`rule_failures` 必须修复或经 ECO 豁免），再动工程/BOM。
4. **风险如实标注**：§已知限制 中的条目（12V/1.0A 冷启不支持、4 容差角 fc 豁免、Boost 25W 均值 −0.22V、案例 3 iout 变体 OCP 规则失败、HAL 未 ARM 编译、EDA 占位件）不得声称已解决；改参数/策略一律走 ECO。
5. 下单/付款/打板由人确认；Skill 只生成清单与检查（当前**无 PCB 布局/Gerber**，只有 §摆放约束文档）。
6. **不编造实测/对比结果**：打样实测、多模型对比未运行前，只能写"未运行/待做"（见 `docs/多模型对比模板.md`）。

## 环境

- Python 3.13（numpy/scipy/matplotlib 仅 `tools/sim` 需要；calc/skill 脚本纯标准库）
- 嘉立创 EDA 专业版客户端 v4.1.70+（本机实测 v4.1.128，`D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`）；
  CLI 通过本地 bridge 与编辑器会话通信；无头会话：`lceda-pro open --path <.eprj3> --headless true`。
- 本机实测：`lceda-pro --search <kw>` / `doc api --class-name ... --method-name ...` 是权威接口说明。
- 固件主机测试：MinGW gcc（`tools/test/run_all.sh` 内写死路径 `D:/tool/soft/mingw64/mingw64/bin/gcc.exe`）。**ARM 工具链（`arm-none-eabi-gcc` + STM32CubeF1 HAL）本机缺失**。

## 工作流与命令

```
规格
  ├─ 1) 参数计算      python tools/calc/power_calc.py --check && python tools/calc/power_calc.py
  │                   python -m unittest discover -s tools/calc -p "test_*.py"      （7 项）
  ├─ 2) 规则校验      python tools/skill/power-design-skill/scripts/rule_check.py    （23 条，基线 23/23 PASS）
  │                   python -m unittest discover -s tools/skill/power-design-skill/tests -p "test_*.py"（8 项）
  ├─ 3) 改规格影响面  python tools/skill/power-design-skill/scripts/change_spec.py --change Vout_max=36 --tag case3_vout_36V
  │                   （同时调用 rule_check.run_rules 做规则回归 → impact.json 的 rule_pass/rule_failures）
  ├─ 4) 仿真/系数     python tools/sim/sim_loops.py ; python tools/sim/sim_system.py ; python tools/sim/gen_fw_params.py
  ├─ 5) EDA 工程      lceda-pro open --path ... ; invoke --code-file ... （Source API 放置器件/连线/标签/导出）
  ├─ 6) ECO / 报告    docs/ECO/、tools/sim/out/{eco003_report.md,eco005_vbus_recheck.md,system_report.md,loop_params*.json}、cases/<tag>/impact.md
  └─ 7) 全量回归      bash tools/test/run_all.sh        （期望输出 ALL_PASS）
```

## v1.4 控制策略与环路参数（ECO-003 生效值；ECO-005 复核不改环路）

**来源**：`docs/ECO/ECO-003.md`；系数落盘 `tools/sim/out/loop_params.json`、`loop_params_discrete.json` → 生成 `firmware/app/app_ctrl_params.h`（`tools/sim/gen_fw_params.py`，勿手改；状态注“v1.4 生效”）。验证报告 `tools/sim/out/eco003_report.md`。

**ECO-005（E5-09/E5-37，v1.4）隔直电容复核**：T1 原边串 `C_DC1∥C_DC2`=2×4.7µF/63V 薄膜并（9.4µF，Xc≈0.34Ω@50kHz）+`R_DC` 100k 泄放 → Vbus 满载压降 ≈0.46–0.50V：21.65→≈21.1V（24V 输入）、19.76→≈19.2V（22V 输入）、23.55→≈23.1V（26V 输入，复核向下取整）。复核（`eco005_vbus_recheck.md`）：Dmax=1−Vbus/65=0.675/0.705/0.645 <0.88；Vbus 19.2V>UVLO 17.5V（余量 1.7V）；25W 启动 iL 峰值最差 1.87A<2.0A（21.5V 时 1.61A）；Boost 轻载软启峰值 66.347V（≤66.5V）、回稳 167.6ms、burst 0.635Vpp/≈44ms。**D1–D4 历史结论对 v1.4 仍有效，环路零极点/系数与阈值宏未改**；D1/D2 为 Buck（Vboost=65V 不变）不重跑。

### 1) Type III 环路系数（10kHz 控制，Ts=100µs）

| 环 | fz1 / fz2 (Hz) | fp1 / fp2 (Hz) | K_nom | 标称表现 |
|---|---|---|---|---|
| Buck 电压环 | **100.70 / 149.95** | **25000 / 80000** | **5.2811** | fc≈337Hz（R=25Ω），PM 53.7°，GM 17.5dB |
| Boost 电压环 | **51.73 / 206.46** | **7913 / 22077** | **1.2785** | fc 144.2Hz，PM 50.6°，GM 27.68dB |

**增益调度公式**（ECO-002 定稿，ECO-003 沿用；误差先乘 `K_eff` 再进单位增益离散 biquad）：

- Buck：`K_eff = K_nom × (65.0 / Vboost_meas)`
- Boost：`K_eff = K_nom × (Vbus_meas / 21.5) × (65.0 / Vboost_ref)^2`

**容差矩阵**（±20% L/C、ESR/DCR +50%、延迟 +30%）：
- Buck 48 工况：单穿越 **48/48**、PM≥40° 48/48、PMmin **40.6°**、GMmin **12.53dB**、fc 235.6–459.9Hz（标称 301–339Hz）。**豁免**：4 个唯一角（L−20%/C−20%/延迟+30%，R=25/121Ω）fc=455–460Hz（超 450Hz 目标 ≤2.2%）；严格 ≤450Hz 会引入 80–124Hz 附加小环（条件稳定），故保留并记录豁免。
- Boost **192 工况**（Vbus 19.76/21.5/21.1/19.2V × Vout 30/45/65V × 25/6.25W × 8 角；21.1/19.2 为 ECO-005 新增行）：单穿越 **192/192**、PMmin **41.9°**、GMmin **9.61dB**、fc 104.1–519.5Hz（30V 低压角最高 519.5Hz，PM≥41.9°/GM≥9.61dB）。
- `sim_loops.py` 标称检验：**65/65 Bode + 13/13 时域 PASS**（Buck 17 Bode + 6 阶跃；Boost 48 Bode（Vbus 21.5/19.76/21.1/19.2V）+ 7 阶跃（含 Vbus 21.1/19.2V）；Vbus 21.1V 时域偏差 0.78V、19.2V 0.892V ≤2V、回稳 ≤3.75ms）。

### 2) 启动 / 轻载 / 保护策略（ECO-003 D1–D4）

| 项 | 生效策略（宏名见 `app_ctrl_params.h`） | 仿真结果 |
|---|---|---|
| **D1 Buck 轻载/空载 burst** | 纯固件滞回，**HYS=33mV**（±2.0LSB，量化后有效带回恒 5LSB=83mV）；`Iout<40mA` 进 burst、`>60mA` 回 Type III（回差 20mA）；不新增假负载硬件 | 1/5/12/36/55V 空载过冲 39.5–45.6mV、回稳 2.8–108ms、稳态纹波 **69.5–84.2mVpp**（≤100mVpp）；12V 空载→0.1A 阶跃最大偏差 0.548V，终值 12.003V |
| **D2 Buck 满载启动** | 软启限流 **`Ilim_soft = min(Iset, 0.8A, 25W/Vout)`**（`BUCK_SOFT_ILIM_MA=800`）、Vref 斜坡 **0.5V/ms**（`BUCK_SOFT_RAMP_MV_PER_MS=500`）、超时 500ms；CC 增量 PI（Kp=0.15、Ki=300/s）+ 冻结电压环 + 退出 bumpless | 55V/0.45A：过冲 −0.097V、回稳 153.6ms、iLpk 0.59A；12V/0.1A：过冲 0.102V、23.3ms。**边界：12V/1.0A 冷启动不可达（停在 9.58V）** |
| **D3 容差重构** | 上表新系数写入 `loop_params*.json` 与 `app_ctrl_params.h` | 见上（Buck 48/48、Boost 192/192（含 ECO-005 Vbus 21.1/19.2V 新增行）；`sim_loops` 65+13 全过） |
| **D4 Boost 软启/轻载** | 软启临时增益 **K×18**（`BOOST_SOFT_KSCALE_X=18`），`|Vboost−Vset|<0.3V` 连续 **10ms** 切回 K_nom；**守卫 `Vboost>Vset+1.5V` 立即封 Boost 脉冲**（`BOOST_GUARD_MARGIN_MV=1500`，绝对值 72V 仍锁存 FAULT）；轻载 burst：`P_est<1.0W` 进入 / `>1.5W` 退出，**Vboost 滞回 ±300mV**，脉冲功率目标 `clamp(2×P_est, 0.35, 2.0)W` | 空载峰值 **66.339V**、回稳 158.3ms、终值 64.999V；burst 64.705–65.326V（621mVpp，≈22.4Hz）；25W iLpk **1.61A**（<2.0A 限）；guard-on 峰值 66.577V（反应过冲 +77mV）；强制守卫关冲至 72.4V 时 116.7ms 锁存 FAULT；Buck 12V/0.1A 纹波仅 +3.28mVpp。**ECO-005 复核**：Vbus 21.1V/19.2V 空载峰值 66.340/66.347V、回稳 159.8/167.6ms、burst 624.1/635.3mVpp；25W iLpk 1.63/1.87A（<2.0A） |

> 实现备注（固件）：Boost 前馈 `1−Vbus/Vbref` 已启用（`APP_BOOST_FEEDFORWARD_ENABLE=1`）；ADC 触发用 `TIM1_CC1`（F103 无 ADC 外部 TIM1_TRGO）；`SAVE` 写 Flash 未实现（回 `ERR NOT_SUPPORTED`）。

## 案例运行命令（全部为本仓库已核对的脚本/路径）

> 输入/输出/证据文件逐项说明见 `tools/skill/power-design-skill/cases/README.md`。

### 案例 1：555 呼吸灯（CLI 能力基线，2026-12-18 实测）

```bash
CLI="D:/tool/soft/lceda/lceda-pro/lceda-pro.exe"
"$CLI" --help                                                            # JLCEDA Pro 4.1.128
"$CLI" mode query                                                        # HALF_OFFLINE
"$CLI" open --path "<...>/Case1_555_Breathing_LED.eprj3" --headless true
"$CLI" invoke --session <id> --code-file tools/eda/case1_555/gen_case1.js
"$CLI" invoke --session <id> --code-file tools/eda/case1_555/export_case1.js
python tools/eda/case1_555/parse_netlist.py
```

产出在 `hardware/eda/case1_555/`：`.eprj3`、`sch/555_Breathing_LED/P1.esch2`、`Netlist_case1_555.net`、`Schematic_case1_555.svg`、`BOM_case1_555.csv`、`verify_case1.json`。实测记录：网表 11 器件/8 网络/28 引脚与设计一致；DRC 仅 1 条 `warn/ATTRMATCHCODE`（0 error）；EDA 客户端 BOM API 在 headless 下抛内部错误，BOM 由真实导出网表解析生成（`parse_netlist.py`）。

### 案例 2：24V 隔离宽输出数控电源（主案例）

```bash
# 计算 / 规则 / Skill 自测（纯标准库）
python tools/calc/power_calc.py --check
python tools/calc/power_calc.py                               # 写 tools/calc/out/{params.json,dependency_graph.json,summary.md}
python tools/skill/power-design-skill/scripts/rule_check.py   # 23 条规则，基线 23/23
python -m unittest discover -s tools/skill/power-design-skill/tests -p "test_*.py"

# 仿真（需 numpy/scipy/matplotlib）
python tools/sim/sim_loops.py            # 65 Bode + 13 时域（含 ECO-005 Vbus 21.1/19.2V）
python tools/sim/sim_system.py           # ECO-003 D1–D4 + ECO-005 Vbus 复核 → out/{eco003_report.md,eco005_vbus_recheck.md}
python tools/sim/gen_fw_params.py        # 生成 firmware/app/app_ctrl_params.h（状态 v1.4 生效）

# 主电源原理图（真实 lceda-pro CLI；命令与参数见 hardware/eda/main_power/README.md §5）
CLI="D:/tool/soft/lceda/lceda-pro/lceda-pro.exe"
"$CLI" invoke --session <anySessionId> --code-file tools/eda/main_power/create_project.js --timeout 60000
"$CLI" open --path "D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
python tools/eda/main_power/verify_main.py     # 校验网表 → verify_main.json / BOM_main_power.csv / bom_crosscheck.csv / drc_summary.json / SVG

# 全量回归（计算 7 + 规则 23 + Skill 8 + BOM + 固件主机测试 + sim_loops + sim_system）
bash tools/test/run_all.sh
```

主电源已交付证据（`hardware/eda/main_power/`）：4 页原理图 `.eprj3`（`Input_Inv_T1`/`Rect_Boost_Buck_Out`/`Aux_Isolated_Power`/`Sense_Protect_MCU`）、**131 器件 / 73 网络 / 346 引脚**、`verify_main.json` pass（59/59 关键网精确匹配，意图 73 网 0 差异）、DRC **0 error / 6 warn**（v2 栅格对齐重生成后：NETOBJECTONGRID 0、ATTRMATCHCODE 3 组/83 器件、SHOWDANDLING 2、CHECKFLOATPIN 27 个有意 NC；v1 为 438 warn）。BOM v1.2 保留在 `hardware/bom/BOM_v1.2.csv`；BOM v1.3 在 `hardware/bom/BOM_v1.3.csv`（63 行/155 件，自检 PASS，EDA 131/131 覆盖，含 ECO-004 待评审项）。PCB 约束见 `docs/19-PCB布局约束与器件摆放计划.md`（**尚未布局/未出 Gerber**）。

### 案例 3：改规格增量改版（已跑）

```bash
python tools/skill/power-design-skill/scripts/change_spec.py --change Iout_max=0.5 --tag case3_iout_0p5A
python tools/skill/power-design-skill/scripts/change_spec.py --change Vout_max=36  --tag case3_vout_36V
# 产物：cases/<tag>/impact.json + impact.md；多变更可重复 --change（如 --change Vout_max=36 --change Iout_max=0.5）
```

- 输出内容：受影响节点（依赖闭包 + 数值差）、**规则回归（`rule_check.run_rules` 对“变更后的 spec”重算：`impact.json` 的 `rule_pass`/`rule_total`/`rule_failures` + `impact.md` 失败表，失败项 → 必须修复或 ECO 豁免）**、必须改/可选优化/不受影响清单、新功率包络表、ECO 草案、复验清单；越界变更（如 Vout_max>65、Iout_max>1）会被 spec 约束校验拒绝（**spec 约束校验 PASS ≠ 规则全过**）。
- 设计含义：`Vout_max 55→36` 仅改 Buck 最大占空比（0.846→0.554）与固件上限，功率级/磁性件/PCB 不动，规则回归 **23/23 PASS**（`rule_failures=[]`）；`Iout_max 1→0.5A` 改固件限流与包络表（热/应力内核以 Pout_max=25W 为保守最坏值，数值不变），规则回归 **22/23**：`OCP in [1.05,1.35]*Iout` 失败（OCP 实测 1.16A，要求 [0.525,0.675]A）→ **必须重定 RP1（2.9V→1.31–1.70V）或 Rsh/INA240 增益（采样链 4.30–5.52V/A），或经 ECO 明确豁免**；不得再称“保护阈值不需改”。

## 目录

```
power-design-skill/
├── SKILL.md                 本文件（v0.3，基线 v1.4）
├── scripts/rule_check.py    23 条设计规则校验（读 tools/calc/out/params.json）
├── scripts/change_spec.py   改规格影响面 + spec 约束校验 + 规则回归（rule_check）+ ECO 草案生成
├── cases/
│   ├── README.md                  案例 1/2/3 输入/输出/复现命令/证据文件
│   ├── case2_power_spec.json      主案例规格快照（v1.2 基线；权威 SPEC 在 tools/calc/power_calc.py）
│   ├── case3_iout_0p5A/           Iout 1.0→0.5A 输出（impact.json/md；规则回归 22/23，OCP 失败）
│   ├── case3_vout_36V/            Vout_max 55→36V 输出（impact.json/md；规则回归 23/23）
│   └── ut_*/                      tests/test_skill.py 运行时生成的测试夹具目录（非案例）
└── tests/test_skill.py      unittest：规则校验（基线+18 种违例注入）/变更影响面/spec 约束/规则回归/规则数 23/SKILL 版本（共 8 项）
```

## 已知限制（如实声明，勿在报告/宣传中省略）

1. **12V/1.0A 冷启动不支持**：ECO-003 D2 软启限流 0.8A 下停在 9.58V；额定 1A 负载需先空载/轻载启动再接负载，或提高软启限流（须复核 OCP 1.16A 与 L3 饱和，属下一 ECO）。
2. **Buck 4 个容差角 fc 455–460Hz**：超 450Hz 目标 ≤2.2%（PM≥45.5°），记录为容差豁免；EVT 用实际 L/C/ESR 实测复核。Boost 容差 192 工况（含 Vbus 21.1/19.2V）全过，30V 容差角 fc 最高 519.5Hz（PM≥41.9°、GM≥9.6dB）；另：26V 输入（Vbus 23.1V，v1.3 的 23.55V 同）在 30V/25W 全最坏角存在 3 穿越低漂小环（PM 55.1°、GM 8.61dB 合格，v1.3 未列入 D3 矩阵），列为残余观察项。
3. **Boost 25W 稳态均值 64.78V（−0.22V）**：固定相位采样采入 ESR 纹波峰值（6.5W 时 64.97V，在 ±0.5V 内）；guard 反应过冲 +77mV（阈值 66.5V，峰值 66.577V）。ECO-005 后 Vbus 19.2V 时 25W 均值 64.70V、iL 峰值 1.87A（仍 <2.0A，余量 6.5%）。
4. **模型局限**：仿真为开关级平均化模型（无 PCB 寄生/磁芯饱和/噪声/容差分布）；隔直电容压降按 `Irms×Xc` 保守估算（未计电容 ESR/温升与整流换相细节），EVT/DVT 必须实测复验 Vbus 满载压降/纹波。
5. **固件 HAL/BSP 未在 ARM 工具链编译**：缺 `arm-none-eabi-gcc` 与 STM32CubeF1 HAL；已通过的是 PC gcc 主机测试（`app_logic` **175 项** + `core` **25 项**）与临时 HAL 桩语法检查（不等价于真实编译）；真实 HAL 字段/API 名需上板前核对。
6. **案例 3 iout 0.5A 变体规则未闭环**：规则回归 22/23，`OCP in [1.05,1.35]*Iout` 失败（1.16A vs [0.525,0.675]A）；须重定 RP1/Rsh/INA240 增益或经 ECO 豁免，当前**不得**作为“规则通过”的已交付变体。
7. **EDA 为原理图级，含占位/替代件**：T1 用 `EE19-600:600-3+3` 符号占位（实际 EE30/PC40 20:20 自绕）；L2/L3 仅为 2 脚电感符号占位（库件 Isat/DCR 不达标，需自绕/换料）；C2B/C3B/C3C 为直插 10µF/100V 替代 1210 MLCC；F1 为轴向保险丝（无保险丝座）、F2 为 1.1A PTC、NTC1 为 15D-15、Rsh 需核对合金 1%/1W/≤50ppm；D12 BZT52C12 与 KIT 阻容 BOM v1.2 未列、BOM v1.3 已补入（ECO-004 评审项）；Q8 栅源 100k 上拉接源极 `RECT_P`（非 12V，BOM v1.3 已勘误）；BOM v1.3 的 `H1/H2` 排母、`TP1–TP20` 测试点、`MECH1/PCB1` 为非 EDA 行，待 PCB 阶段落位。
8. **无 PCB / 无 Gerber / 未打样实测**：PCB 只完成约束与摆放计划文档（`docs/19`）；BOM 客户端 API 在 headless 下内部错误，BOM 由真实网表解析生成。
9. **多模型对比、演示视频未做**：无 API key，不预填/不编造结果。
10. 本 Skill 版本 v0.3（ECO-005 同步，夜间任务产出），负责人：项目组（Cc18000）。
