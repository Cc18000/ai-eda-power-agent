---
name: power-design-skill
description: >-
  电源设计 AI 助手（24V 隔离宽输出数控电源 v1.2 基线）。给自然语言/结构化规格，
  用可测试脚本完成参数计算、依赖图与改规格影响面、规则校核；通过嘉立创 EDA CLI
  生成/修改可编辑 .eprj3 工程并导出网表/DRC；输出 ECO 草案与复验清单。
  触发：电源设计、改规格、隔离 DC-DC、BOM/规则校验、嘉立创 EDA 工程生成。
version: "0.1.0"
---

# 电源设计 AI 助手 Skill（v0.1）

> 对应赛项：嘉立创 EDA「AI 驱动硬件开发工具生态热身赛」· AI Agent 赛道。
> 基线：**v1.2**（ECO-001 + ECO-002 生效；ECO-003 草案未生效，涉及轻载 DCM / 容差，详见仓库 docs/ECO）。

## 什么时候用

- 用户给出电源规格（Vin / Vout / Iout / 隔离 / 保护 / 显示）要出方案、参数、BOM、工程；
- 已有设计要**改规格**（例：`Iout_max 1.0→0.5A`、`Vout_max 55→36V`），需要只改受影响部分并出 ECO；
- 需要校验设计规则（变压器饱和、耐压降额、电感电流、ADC 量程、OCP 窗口）；
- 需要用嘉立创 EDA CLI 真实生成/检查 `.eprj3` 工程与网表。

## 硬规则（不可绕过）

1. **关键数字必须由脚本算**（`tools/calc/power_calc.py`），模型不得口算/编造参数。
2. **工程必须真实调用嘉立创 EDA CLI**（`lceda-pro`）读写 `.eprj3`，保留命令/日志/导出物；不得用预设结果冒充。
3. **改规格先锁约束**：改 `spec` 后先跑 `change_spec.py` 出依赖图影响面与 ECO 草案，再动工程/BOM。
4. **风险如实标注**：ECO-003 草案中的轻载/空载 DCM、满载启动、Buck 容差裕度问题，在批准前不得声称已解决。
5. 下单/付款/打板由人确认；Skill 只生成清单与检查。

## 环境

- Python 3.13（numpy/scipy/matplotlib 仅 `tools/sim` 需要；calc/skill 脚本纯标准库）
- 嘉立创 EDA 专业版客户端 v4.1.70+（本机实测 v4.1.128，`D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`）；
  CLI 通过本地 bridge 与编辑器会话通信；无头会话：`lceda-pro open --path <.eprj3> --headless true`。
- 本机实测：`lceda-pro --search <kw>` / `doc api --class-name ... --method-name ...` 是权威接口说明。

## 工作流与命令

```
规格
  ├─ 1) 参数计算      python tools/calc/power_calc.py && python -m unittest tools/calc/test_power_calc.py
  ├─ 2) 规则校验      python tools/skill/power-design-skill/scripts/rule_check.py     （23 项，基线 23/23 PASS）
  ├─ 3) 改规格影响面  python tools/skill/power-design-skill/scripts/change_spec.py --change Vout_max=36 --tag case3_vout_36V
  ├─ 4) 环路/系统仿真 python tools/sim/sim_loops.py ; python tools/sim/sim_system.py   （numpy/scipy）
  ├─ 5) EDA 工程      lceda-pro open --path ... ; invoke --code-file ... （Source API 放置器件/连线/标签/导出）
  └─ 6) ECO / 报告     docs/ECO/、tools/sim/out/system_report.md、cases/<tag>/impact.md
```

### 已验证命令示例（案例 1：555 呼吸灯，2026-12-18 实测）

```bash
CLI="D:/tool/soft/lceda/lceda-pro/lceda-pro.exe"
"$CLI" --help                                  # JLCEDA Pro 4.1.128
"$CLI" mode query                              # HALF_OFFLINE
"$CLI" open --path ".../Case1_555_Breathing_LED.eprj3" --headless true
"$CLI" invoke --session <id> --code-file tools/eda/case1_555/gen_case1.js
"$CLI" invoke --session <id> --code-file tools/eda/case1_555/export_case1.js
python tools/eda/case1_555/parse_netlist.py    # 11 器件/8 网络/28 引脚 全部与设计一致；生成 BOM
```

产出见 `hardware/eda/case1_555/`：`.eprj3` 工程、`P1.esch2`、`Netlist_case1_555.net`、`Schematic_case1_555.svg`、`BOM_case1_555.csv`、`verify_case1.json`。
实测记录：DRC 仅 1 条 `warn/ATTRMATCHCODE`（R1–R4、C1 为扩展库件的属性匹配提示，无 error）；EDA 客户端 BOM API 在 headless 下抛内部错误，BOM 由真实导出网表解析生成（`parse_netlist.py`），已在报告注明。

### 案例 3：改规格增量改版（已跑）

```bash
python scripts/change_spec.py --change Iout_max=0.5 --tag case3_iout_0p5A
python scripts/change_spec.py --change Vout_max=36  --tag case3_vout_36V
```

- 输出 `cases/<tag>/impact.json` + `impact.md`：受影响节点（依赖闭包 + 数值差）、必须改/可选优化/不受影响清单、新功率包络表、ECO 草案、复验清单。
- 设计含义：`Vout_max 55→36` 仅改 Buck 最大占空比（0.846→0.554）与固件上限，功率级/磁性件/PCB 不动；`Iout_max 1→0.5A` 只改固件限流与包络表（热/应力内核以 Pout_max=25W 为保守最坏值，数值不变）。

## 目录

```
power-design-skill/
├── SKILL.md                 本文件
├── scripts/rule_check.py    23 条设计规则校验（读 tools/calc/out/params.json）
├── scripts/change_spec.py   改规格影响面 + ECO 草案生成
├── cases/
│   ├── case2_power_spec.json     主案例规格（v1.2）
│   ├── case3_iout_0p5A/          Iout 1.0→0.5A 输出
│   └── case3_vout_36V/           Vout_max 55→36V 输出
└── tests/test_skill.py      unittest：规则校验/变更影响面/约束校验
```

## 已知边界（如实声明）

- **ECO-003 草案未生效**：轻载/空载 DCM 软启过冲（Boost 峰值 71.1V 逼近 72V OVP；Buck 空载 1–3V 慢摆动）、Buck 满载 0.45A 启动超过 0.3A 软启限流、Buck 容差角（L/C −20% + 延迟+30%）PM 29.5°。详见 `tools/sim/out/system_report.md` 与 `docs/ECO/ECO-003-草案.md`。
- **主电源原理图/PCB 尚未用 CLI 生成**：555 案例已端到端跑通；主电源模块化生成器、ERC/DRC、BOM（主电源）待 ECO-003 批准后进入。
- 多模型对比、演示视频、完整 Skill 打包为后续交付项。
- 本 Skill 当前版本 v0.1（夜间任务产出），负责人：项目组（Cc18000）。
