# power-design-skill 案例说明（案例 1 / 2 / 3）

> 对应基线：**v1.6**（ECO-001/002/003/004/005/006/007 生效；**ECO-007 见 `docs/ECO/ECO-007.md`（含 §1.1 追加 E7-10 / §1.2 负责人裁定）**）。本文件只列**已存在的脚本、路径与已跑出的结果**；未做的环节（主案例 PCB 布局/打样实测、ARM 编译、多模型对比、**Round 4 终审已完成（R4-1/R4-2 条件签核；R4-3 器件条件/PCB NO；条件项已闭环于 POLISH 批次）**）明确标"未做"。  
> 通用前置：仓库根 `<repo>`（本机示例 `D:/work/AI_EDA`）；`python` 为 Python 3.13（calc/skill/bom 脚本纯标准库）；`tools/sim/*` 需 numpy/scipy/matplotlib；EDA 操作需本机 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`（本机示例；JLCEDA Pro 4.1.128，`HALF_OFFLINE`）。

## 总览

| 案例 | 类型 | 输入 | 核心输出 | 状态 |
| --- | --- | --- | --- | --- |
| 1 · 555 呼吸灯 | EDA CLI 能力基线 | "锂电供电 555 呼吸灯，Type-C 充电" | 可编辑 `.eprj3` + 网表/SVG/BOM/校验 JSON | ✅ 已跑（原理图级；无 PCB/Gerber） |
| 2 · 24V 隔离宽输出数控电源 | 主案例（计算→规则→仿真→原理图→固件逻辑→ECO-007 修复） | `case2_power_spec.json` / `tools/calc/power_calc.py` 的 `SPEC`（Vin 22–26V、Vout 0.5–55V、Iout≤1A、Pout≤25W、隔离、OCP/OLED） | 参数/依赖图、23 条规则、65+13 环路工况、ECO-003 D1–D4 + ECO-005 Vbus 复核 + ECO-006 切换复核（`eco006_report.md`）+ **ECO-007 复算（`eco007_report.md`）**、4 页原理图 `.eprj3`、BOM v1.6、固件参数头（77 宏）与主机测试 **431 项** | ✅ 计算/仿真/原理图/固件纯逻辑已跑；⬜ PCB/Gerber、ARM 编译、打样实测未做；✅ Round 4 条件签核（条件项已闭环于 POLISH 批次；tag 由负责人打）进行中 |
| 3 · 改规格增量改版 | 依赖图影响面 + 规则回归 + ECO 草案 | 案例 2 基线上 `Iout_max 1.0→0.5A` 或 `Vout_max 55→36V` | `impact.json` + `impact.md`（受影响节点、规则回归结果、必须改/可选优化/不受影响、包络表、ECO 草案、复验清单） | ✅ 两个变体已跑并入库（vout 规则 23/23；iout 规则 22/23，OCP 失败须修复或 ECO 豁免） |

---

## 案例 1 · 555 呼吸灯（官方练习同款，CLI 能力基线）

**输入**：自然语言规格"锂电供电 555 呼吸灯，Type-C 充电"（案例 1 为 CLI 生成链路验证，输入规格文档见仓库 `docs/` 历史与 `hardware/eda/case1_555/README.md`）。

**复现命令**（脚本在 `tools/eda/case1_555/`，产物在 `hardware/eda/case1_555/`）：

```bash
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"   # 本机示例
"$CLI" --help
"$CLI" mode query
"$CLI" open --path "<...>/Case1_555_Breathing_LED.eprj3" --headless true
"$CLI" invoke --session <id> --code-file tools/eda/case1_555/gen_case1.js
"$CLI" invoke --session <id> --code-file tools/eda/case1_555/export_case1.js
python tools/eda/case1_555/parse_netlist.py
```

**输出与证据文件**：

| 文件 | 内容 |
| --- | --- |
| `hardware/eda/case1_555/Case1_555_Breathing_LED.eprj3` | 可被嘉立创 EDA 专业版打开的工程 |
| `hardware/eda/case1_555/sch/555_Breathing_LED/P1.esch2` | 原理图源文件（`lceda-pro format validate` 通过） |
| `hardware/eda/case1_555/Netlist_case1_555.net` | 真实导出的 Protel2 网表：11 器件 / 8 网络（VCC/GND/DIS/THR/CV/OUT/RC/LEDA）/ 28 引脚连接 |
| `hardware/eda/case1_555/verify_case1.json` | `verify_case1.js` 校验结果 `pass: true` |
| `hardware/eda/case1_555/Schematic_case1_555.svg` | 原理图 SVG |
| `hardware/eda/case1_555/BOM_case1_555.csv` | 由真实网表解析生成的 BOM（9 行，11 器件归并） |
| `tools/eda/case1_555/{gen_case1.js,export_case1.js,verify_case1.js,parse_netlist.py,gen_report.json,verify_report.json}` | 生成/导出/校验脚本与原始报告 |
| `hardware/eda/case1_555/README.md` | 实测记录：DRC 仅 1 条 `warn/ATTRMATCHCODE`（0 error）；客户端 BOM API 在 headless 下内部错误，故 BOM 由网表解析 |

**未做/边界**：无 PCB 布局、无 Gerber；仅验证"CLI 真实生成可编辑原理图 → 导出网表 → 校验"链路。

---

## 案例 2 · 24V 隔离宽输出数控电源（主案例）

**输入**：`tools/skill/power-design-skill/cases/case2_power_spec.json`（主案例规格快照，`baseline: v1.2`）。**权威 SPEC 在 `tools/calc/power_calc.py` 的 `SPEC`**，`change_spec.py` 直接加载它作为基线；`case2_power_spec.json` 仅作规格记录，不参与计算。

**复现命令**（均已在全量回归 `bash tools/test/run_all.sh` → `ALL_PASS` 中执行；日志 `tools/test/last_run.log`，已入库）：

```bash
# ① 参数计算 + 依赖图
python tools/calc/power_calc.py --check
python tools/calc/power_calc.py
python -m unittest discover -s tools/calc -p "test_*.py"          # 7 项

# ② 规则校验（23 条）+ Skill 自测
python tools/skill/power-design-skill/scripts/rule_check.py
python -m unittest discover -s tools/skill/power-design-skill/tests -p "test_*.py"   # 8 项

# ③ BOM v1.6（v1.2–v1.5 输出逐字节不变）+ 映射/清单
python tools/bom/gen_bom.py      # BOM v1.6: rows=81 qty=213 pass=True eda=139/139 lcsc_rows=68 ext_rows=13 c99=0 dnp_rows=4 dnp_pos=30 checks=43/43 budget=259.59-446.35 cap=500 within=True map_ok=True

# ④ 环路/系统/ECO-006/ECO-007 仿真 + 固件参数头生成
python tools/sim/sim_loops.py
python tools/sim/sim_system.py
python tools/sim/sim_eco006.py
python tools/sim/sim_eco007.py
python tools/sim/gen_fw_params.py

# ⑤ 主电源原理图（真实 lceda-pro CLI，完整参数见 hardware/eda/main_power/README.md §5 与 tools/eda/main_power/README.md）
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"   # 本机示例
"$CLI" invoke --session <anySessionId> --code-file tools/eda/main_power/create_project.js --timeout 60000
"$CLI" open --path "<workspace>/projects/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
python tools/eda/main_power/extract_svgs.py
python tools/eda/main_power/verify_main.py
python tools/eda/main_power/sync_lcsc_from_map.py
python tools/eda/main_power/diff_eco007.py 06e23b8

# ⑥ 固件主机测试 / 全量回归
bash tools/test/run_all.sh
```

**输出与证据文件**：

| 阶段 | 证据文件 | 结果 |
| --- | --- | --- |
| 计算 | `tools/calc/out/params.json`、`dependency_graph.json`、`summary.md`；`tools/calc/test_power_calc.py` | 7/7 单测；`--check` 7 项 PASS |
| 规则 | `tools/skill/power-design-skill/scripts/rule_check.py` 标准输出；`tests/test_skill.py` | 23/23 PASS；单测 8/8（含 18 种违例注入、规则数 23、SKILL 版本断言 `0.5.0`/`Skill（v0.5）`、两变体规则回归） |
| 环路仿真 | `tools/sim/out/{sim_report.md,loop_params.json,loop_params_discrete.json,bode_*.png,step_responses.png}` | `sim_loops.py` **65/65 Bode + 13/13 时域**（含 ECO-005 Vbus 21.1/19.2V 新增工况）；ECO-007 未改零极点/K/调度，数值不变 |
| 系统仿真（ECO-003 + ECO-005） | `tools/sim/out/{eco003_report.md,eco005_vbus_recheck.md,eco003_params.json,system_results.json,boost_burst_waveforms.png,startup_waveforms.png,buck_boost_ripple.png}` | D1–D4 全 PASS（含已声明边界/豁免）；Buck 容差 48/48（8 角 `pass_fc460`）、Boost 192/192；ECO-005 隔直电容后 Vbus 19.2/21.1/23.1V 复核 PASS（Dmax 0.705/0.675/0.645<0.88、UVLO 余量 ≥1.7V、25W iLpk 最差 1.87A） |
| **ECO-006 切换复核** | `tools/sim/out/{eco006_report.md,eco006_results.json}`；`tools/sim/sim_eco006.py` | 修复后（slew 仅软启期、RUN 直通）核心 light↔25W **4/4 PASS**：@21.5V 63.281V/iL 1.699A/恢复 11.3ms（未触守卫）；@19.2V 63.006V/1.944A/13.2ms；25W→轻 iL 1.311/1.473A（守卫封波 4.14/4.45ms）；**反事实（恒 slew）2/4 FAIL**：light→25W 56.048V/6.585A @21.5V、55.943V/6.911A @19.2V；静区观察 R-12：1.2W→25W 51.19V/iL 2.203A/恢复 43.9ms、25W→1.2W 恢复 430.7ms（v1.6 不改） |
| **ECO-007 复算** | `tools/sim/out/{eco007_report.md,eco007_results.json}`；`tools/sim/sim_eco007.py` | **TVS6 SMAJ26A PASS**：45.4V 浪涌 VIN_U9=29.852–**32.679V**（≤35V，余量 2.32V；P_R9 7.36–10.99W、P_TVS6 18.9–21.1W 脉冲）；正常 25.34–26.07V 不导通；旧 1SMA4752A 40.38–41.46V/6.6–8.4W FAIL 对照。**F2 开路=负载断开（过冲封波 300/100mV）**：12V/1A 峰 **12.758V（+0.758V）**、55V/0.45A 峰 **55.426V（+0.426V）**，duty max 0.1954/0.8836、iL 峰 1.045/0.483A、不触软 OVP（14V/57V 余量 1.24/1.57V）/FAULT/LOFC、C3 ≤12.76/55.43V；严格 +0.6V 12V FAIL → **§1.2 裁定 ≤Vset+0.8V 且不触 OVP/FAULT**；封波前预测 14.073V→FAULT 0x02；旧拓扑 5ms 反事实 **101.8V/15.1A**；恢复 F2 0→1A 跌落 1.559/1.182V（既有带宽限制，记录不入判据）。**PTC 补偿**：1A 残差 +80/−20mV、0.45A +36/−9mV。**LOFC 0.2ms**：反馈失效 iL 峰 5.3/5.9/6.3/1.0A@0.2ms（0.3ms 7.3A@12V，R-13；C3 ≤14.5V）。D1–D4/ECO-005/ECO-006 数值逐项一致 |
| 固件参数 | `firmware/app/app_ctrl_params.h`（由 `gen_fw_params.py` 生成，勿手改；状态注 v1.6 基线） | Buck fz 100.70/149.95、fp 25000/80000、K 5.2811；Boost 51.73/206.46、7913/22077、K 1.2785；共 **77 宏**：旧 73 值不变 + `BUCK_PTC_COMP_MOHM=100`/`BUCK_PTC_COMP_MAX_MV=150`/`BUCK_OVERSHOOT_GUARD_MV=300`/`BUCK_OVERSHOOT_RELEASE_MV=100` |
| 主电源原理图 | `hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3`（4 页）、`Netlist_main_power.net`、`Schematic_main_power_*.svg` ×4（独立文件，无 zip）、`BOM_main_power.csv`、`bom_crosscheck.csv`、`drc_summary.json`、`reopen_report.json` | **139 器件 / 74 网 / 361 引脚连接**；DRC **0 error / 5 warn**（ATTRMATCHCODE 4 组 30+30+30+6=**96 件** + CHECKFLOATPIN 1 组 **28 脚** NC：T1-2/5、U5/U6/U7 未用脚 8、U1 未用 IO 16、J3-1/J3-2；NETOBJECTONGRID=0、SHOWDANDLING=0；0 单脚网）；4 页重开一致 |
| 网表校验 | `hardware/eda/main_power/verify_main.json` | `pass: true`；**64/64** 关键网；generator 意图 **74** 网 0 差异；`problems=[]`；`components=139, nets_total=74, pin_connections=361`；`bom16_lcsc_match=139`、`bom16_lcsc_mismatch=[]`、`legacy_c99_hits=[]` |
| EDA↔BOM 对齐 | `hardware/eda/main_power/lcsc_sync_report.json`、`hardware/bom/LCSC_MAP_v1.6.json` | `pass=true`；`lcsc_sync={total:139, matched:114, replaced_from_lib:16, placeholder:9}`；`BOM_main_power.csv` ↔ `BOM_v1.6.csv` LCSC **139/139 一致**（135 exact + 4 自绕“自绕（外购磁材）”；placeholder 9 位 = F1、C_DC1/2、C2/C3 符号占位 + L1/L2/L3、T1 自绕，属性/LCSC 已对齐、封装待 PCB 锁实；TVS6 已为真实库件 `SMAJ26A_C283898`） |
| 网表版本 diff | `hardware/eda/main_power/netlist_diff_v15_v16.json`（`diff_eco007.py 06e23b8`） | **pass=true / `eco007_connectivity_proof=true`**：器件 137→139（+R10、+R11）；网络 73→74（−`VOUT_PRE`，+`OVP_REF`、+`VOUT_TERM`）；连接 356→361；变化网络精确为 `VOUT_F`/`VOUT`/`VOUT_TERM`/`OVP_REF`/`VOUT_ADC`/`BKIN`/`3V3`/`GND` 与删除 `VOUT_PRE`，其余 65 网逐脚不变；LCSC/PartType 变化仅 TVS6（`C49242706→C283898`，`1SMA4752A_C48580927→SMAJ26A_C283898`）；（历史）`netlist_diff_v14_v15.json` 保留 |
| EDA 脚本与报告 | `tools/eda/main_power/{create_project.js,gen_main_power.js,export_main_power.js,extract_svgs.py,verify_main.py,sync_lcsc_from_map.py,diff_eco007.py,diff_netlist_versions.py,reopen_check.js,gen_report.json,export_report.json,reopen_report.json}` | 复现步骤见 `hardware/eda/main_power/README.md` §5 与 `tools/eda/main_power/README.md` |
| BOM | `hardware/bom/BOM_v1.6.csv`（**81 行/213 件**；自检 `bom_v1.6_check.json` **43/43 PASS**）、`BOM_v1.6_summary.md`、`LCSC_MAP_v1.6.json`（139 位号）、`ORDER_CHECKLIST_v1.6.md`；`BOM_v1.2/v1.3/v1.4/v1.5` 保留（逐字节不变） | EDA 139/139 覆盖；LCSC 真实编号 68 行 + 13 行外购/自绕/DNP；C99=0；DNP 4 行/30 位；预算 **¥259.59–446.35** ≤¥500（余量 ¥53.65；含 MOQ 溢出+备件 ¥307.59–534.35；全口径含 PCB/运费 ¥429.59–721.35）；板框 **160×110mm**（PCB 5 片/套估 ¥130–200 另计）；ECO-007 变更：TVS6 SMAJ26A C283898、R10 1.74k C17395 / R11 10k C17414（硬件 Vout OVP 57.9V）、F2 回退反馈点之后（`VOUT`→F2→`VOUT_TERM`）+ 降额四档 25/60/70/85℃=2.0/1.32/1.16/0.90A、BASE1 160×110×3mm、ENCL1 适配 160×110 |
| 固件主机测试 | `tools/test/test_app_logic.c`、`test_ps_ctrl_core.c`、`test_bsp_logic.c`；日志 `tools/test/last_run.log`（已入库） | core **25** + app_logic **318** + bsp_logic **88** = **431 checks**（PC gcc `-std=c99 -Wall -Wextra -Werror`，0 失败）；`syntax_check.sh`（hal_stub 非真实 HAL）PASS；ECO-007 新断言：`test_ptc_comp`、LOFC 更新（16+21 条，第 1/2 tick 与 0.25×Vref 边界）、`test_hw_ovp_bkin` 21 条、`test_overshoot_guard` 29 条 |

**未做/边界（不夸大）**：PCB 布局布线/Gerber、打样焊接实测、固件 ARM 工具链编译均未完成；EDA 原理图含 **9 位占位符号**（F1、C_DC1/2、C2/C3 符号占位 + L1/L2/L3/T1 自绕；LCSC/属性已按 MAP 对齐，封装待 PCB 锁实；TVS6/R10/R11 已为真实库件）；已知限制/残余风险 R-01…R-14 见 `tools/skill/power-design-skill/SKILL.md` §已知限制 与 `docs/验收表.md` §5；**Round 4 条件签核（条件项已闭环于 POLISH 批次；tag 由负责人打）**。PCB 约束见 `docs/19-PCB布局约束与器件摆放计划.md`（v1.6，160×110mm 4 层，尚未布局）。

---

## 案例 3 · 改规格增量改版

**输入**：案例 2 基线上变更：Variant A `Iout_max 1.0 → 0.5`；Variant B `Vout_max 55 → 36`。

**复现命令**：

```bash
python tools/skill/power-design-skill/scripts/change_spec.py --change Iout_max=0.5 --tag case3_iout_0p5A
python tools/skill/power-design-skill/scripts/change_spec.py --change Vout_max=36  --tag case3_vout_36V
# spec 约束校验示例：越界变更会被拒绝（不写为正式案例）
python tools/skill/power-design-skill/scripts/change_spec.py --change Vout_max=70 --tag my_bad_case   # constraint_errors 非空
```

**输出与证据文件**（`cases/<tag>/impact.json` + `impact.md`）：

| 变体 | 目录 | 关键结果（来自 `impact.json`） |
| --- | --- | --- |
| A · Iout 1.0→0.5A | `tools/skill/power-design-skill/cases/case3_iout_0p5A/` | spec 约束校验 PASS；受影响/数值变化节点 **0**（热/应力内核以 Pout_max=25W 为保守最坏值不变）；**规则回归 22/23**：`rule_failures` 列出 `OCP in [1.05,1.35]*Iout`（实测 1.16A，要求 [0.525,0.675]A）→ **必须重定 RP1（OCP_TH 2.9V→1.31–1.70V）或 Rsh/INA240 增益（采样链 4.30–5.52V/A），或经 ECO 明确豁免**；不得称“保护不需改” |
| B · Vout_max 55→36V | `tools/skill/power-design-skill/cases/case3_vout_36V/` | spec 约束校验 PASS；受影响节点 **1**：`Buck_D_max` 0.8462→0.5538（−34.55%，公式 `Vout_max/Vboost`）；**规则回归 23/23，`rule_failures=[]`**；工程含义：仅 Buck 最大占空比与固件上限，功率级/磁性件/PCB 不动 |

`impact.json` 字段：`changes`、`constraint_errors`（仅 spec 范围/联锁）、**`rule_total`/`rule_passed`/`rule_pass`/`rule_failures`**（对“变更后的 spec”重算参数后调用 `rule_check.run_rules` 的 23 条规则回归；失败项须修复或 ECO 豁免）、`affected_nodes`/`changed_nodes`、`impacts`（必须改/可选优化/不受影响）、`envelope_new`（新功率包络表）、`verification`（复验清单）；`impact.md` 为同内容可读版（含“规则回归”失败表、ECO 草案）。

**测试夹具目录**：`tools/skill/power-design-skill/cases/ut_vout_36/`、`.../ut_iout_05/`、`.../ut_multi/`、`.../ut_bad_vout/`、`.../ut_bad_iout/`、`.../ut_bad_vmin/` 由 `tests/test_skill.py` 运行时经 `change_spec.run_case()` 生成，属于单元测试产物（含越界拒绝用例），**不属于**三个可运行案例的正式输出。
