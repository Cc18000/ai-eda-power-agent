# power-design-skill 案例说明（案例 1 / 2 / 3）

> 对应基线：**v1.4**（ECO-001/002/003/004/005 生效；ECO-005 见 `docs/ECO/ECO-005.md`）。本文件只列**已存在的脚本、路径与已跑出的结果**；未做的环节（主案例 PCB 布局/打样实测、ARM 编译、多模型对比）明确标"未做"。  
> 通用前置：仓库根目录 `D:/work/AI_EDA`；`py` 为 Python 3.13（calc/skill 脚本纯标准库）；`tools/sim/*` 需 numpy/scipy/matplotlib；EDA 操作需本机 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`（JLCEDA Pro 4.1.128，`HALF_OFFLINE`）。

## 总览

| 案例 | 类型 | 输入 | 核心输出 | 状态 |
| --- | --- | --- | --- | --- |
| 1 · 555 呼吸灯 | EDA CLI 能力基线 | "锂电供电 555 呼吸灯，Type-C 充电" | 可编辑 `.eprj3` + 网表/SVG/BOM/校验 JSON | ✅ 已跑（原理图级；无 PCB/Gerber） |
| 2 · 24V 隔离宽输出数控电源 | 主案例（计算→规则→仿真→原理图→固件逻辑） | `case2_power_spec.json` / `tools/calc/power_calc.py` 的 `SPEC`（Vin 22–26V、Vout 0.5–55V、Iout≤1A、Pout≤25W、隔离、OCP/OLED） | 参数/依赖图、23 条规则、65+13 环路工况、ECO-003 D1–D4 报告 + ECO-005 Vbus 复核、4 页原理图 `.eprj3`、固件参数头与主机测试 | ✅ 计算/仿真/原理图/固件纯逻辑已跑；⬜ PCB/Gerber、ARM 编译、打样实测未做 |
| 3 · 改规格增量改版 | 依赖图影响面 + 规则回归 + ECO 草案 | 案例 2 基线上 `Iout_max 1.0→0.5A` 或 `Vout_max 55→36V` | `impact.json` + `impact.md`（受影响节点、规则回归结果、必须改/可选优化/不受影响、包络表、ECO 草案、复验清单） | ✅ 两个变体已跑并入库（vout 规则 23/23；iout 规则 22/23，OCP 失败须修复或 ECO 豁免） |

---

## 案例 1 · 555 呼吸灯（官方练习同款，CLI 能力基线）

**输入**：自然语言规格"锂电供电 555 呼吸灯，Type-C 充电"（案例 1 为 CLI 生成链路验证，输入规格文档见仓库 `docs/` 历史与 `hardware/eda/case1_555/README.md`）。

**复现命令**（脚本在 `tools/eda/case1_555/`，产物在 `hardware/eda/case1_555/`）：

```bash
CLI="D:/tool/soft/lceda/lceda-pro/lceda-pro.exe"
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

**复现命令**（均已在 2026-12-19 全量回归 `bash tools/test/run_all.sh` → `ALL_PASS` 中执行）：

```bash
# ① 参数计算 + 依赖图
python tools/calc/power_calc.py --check
python tools/calc/power_calc.py
python -m unittest discover -s tools/calc -p "test_*.py"          # 7 项

# ② 规则校验（23 条）+ Skill 自测
python tools/skill/power-design-skill/scripts/rule_check.py
python -m unittest discover -s tools/skill/power-design-skill/tests -p "test_*.py"   # 8 项

# ③ 环路/系统仿真 + 固件参数头生成
python tools/sim/sim_loops.py
python tools/sim/sim_system.py
python tools/sim/gen_fw_params.py

# ④ 主电源原理图（真实 lceda-pro CLI，完整参数见 hardware/eda/main_power/README.md §5）
CLI="D:/tool/soft/lceda/lceda-pro/lceda-pro.exe"
"$CLI" invoke --session <anySessionId> --code-file tools/eda/main_power/create_project.js --timeout 60000
"$CLI" open --path "D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
python tools/eda/main_power/verify_main.py

# ⑤ 固件主机测试 / 全量回归
bash tools/test/run_all.sh
```

**输出与证据文件**：

| 阶段 | 证据文件 | 结果 |
| --- | --- | --- |
| 计算 | `tools/calc/out/params.json`、`dependency_graph.json`、`summary.md`；`tools/calc/test_power_calc.py` | 7/7 单测；`--check` 7 项 PASS |
| 规则 | `tools/skill/power-design-skill/scripts/rule_check.py` 标准输出；`tests/test_skill.py` | 23/23 PASS；单测 8/8（含 18 种违例注入、规则数 23、SKILL 版本、两变体规则回归） |
| 环路仿真 | `tools/sim/out/{sim_report.md,loop_params.json,loop_params_discrete.json,bode_*.png,step_responses.png}` | `sim_loops.py` 65/65 Bode + 13/13 时域（含 ECO-005 Vbus 21.1/19.2V 新增工况） |
| 系统仿真（ECO-003 + ECO-005） | `tools/sim/out/{eco003_report.md,eco005_vbus_recheck.md,eco003_params.json,system_results.json,boost_burst_waveforms.png,startup_waveforms.png,buck_boost_ripple.png}` | D1–D4 全 PASS（含已声明边界/豁免）；Boost 容差 192/192；ECO-005 隔直电容后 Vbus 19.2/21.1/23.1V 复核 PASS（Dmax 0.675/0.705<0.88、UVLO 余量 1.7V、25W iLpk 最差 1.87A） |
| 固件参数 | `firmware/app/app_ctrl_params.h`（由 `gen_fw_params.py` 生成，勿手改；状态注 v1.4 生效） | Buck fz 100.70/149.95、fp 25000/80000、K 5.2811；Boost 51.73/206.46、7913/22077、K 1.2785；D1–D4 宏 |
| 主电源原理图 | `hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3`（4 页）、`Netlist_main_power.net`、`Schematic_main_power_*.svg`、`BOM_main_power.csv`、`bom_crosscheck.csv`、`drc_summary.json`、`reopen_report.json` | 131 器件 / 73 网 / 346 引脚；DRC 0 error / 6 warn（v2 栅格对齐；v1 为 438 warn） |
| 网表校验 | `hardware/eda/main_power/verify_main.json` | `pass: true`；59/59 关键网；与生成器意图 73 网 0 差异 |
| EDA 脚本与报告 | `tools/eda/main_power/{create_project.js,gen_main_power.js,export_main_power.js,verify_main.py,reopen_check.js,gen_report.json,export_report.json,reopen_report.json}` | 复现步骤见 `hardware/eda/main_power/README.md` §5 与 `tools/eda/main_power/README.md` |
| BOM | `hardware/bom/BOM_v1.2.csv`（保留）、`hardware/bom/BOM_v1.3.csv`（下单前对账版，63 行/155 件，自检 `bom_v1.3_check.json`） | v1.2 / v1.3 自检均 PASS |
| 固件主机测试 | `tools/test/test_app_logic.c`、`tools/test/test_ps_ctrl_core.c`；日志 `.workbuddy/overnight/last_test.log` | app_logic 175/175 + core 25/25 PASS（PC gcc `-Werror`） |

**未做/边界（不夸大）**：PCB 布局布线/Gerber、打样焊接实测、固件 ARM 工具链编译均未完成；EDA 原理图含占位/替代件（见 `hardware/eda/main_power/README.md` §3、§7）；已知限制见 `tools/skill/power-design-skill/SKILL.md` §已知限制 与 `docs/验收表.md` §5。PCB 约束见 `docs/19-PCB布局约束与器件摆放计划.md`。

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
