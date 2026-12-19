# hardware/eda/main_power_v40 — 主电源原理图 v4.0（ECO-015，8 页 / 124 器件 / 63 网）

> 全部产物来自 **真实 JLCEDA Pro 4.1.128 CLI**（headless）导出，无手改原理图/网表；基线为 `hardware/eda/main_power_v20`（v2.0，88 件），未触碰 GUI 工程 `hardware/eda/main_power`。

## 结果（verify_main_v40.py → PASS）

| 项 | 值 |
|---|---|
| 原理图 | `Schematic_main_power`，8 页：`00_Block_Diagram`、`01_Input_Protection`、`02_Flyback_Primary`、`03_Flyback_Secondary`、`04_Boost_Stage`、`05_Buck_Output`、`06_Sense_Protection`、`07_Aux_MCU_HMI` |
| 器件 | **124**（88 − M1 + 37；T1 = 工程库自定义件 POE40Q-24ED C39327599；F1 = 5×20 保险丝座 C206887，保险管 C142702 列 BOM `F1-FUSE` 配件、不上板） |
| 网表 | **63 网络 / 315 引脚连接 / 33 NC**（全部 No-Connect 标记，含 T1-2/4/5/8） |
| DRC | **0 error / 0 warn（total 0，byRule {}）**：ATTRMATCHCODE 0、CHECKFLOATPIN 0、SHOWDANDLING 0 |
| verify | 63/63 关键网（17/17 新网）、全量意图 diff 0、124/63/315/33、8 SVG、BOM v4.0 124/124 LCSC+MPN 精确一致、无遗留料号 |
| BOM | `hardware/bom/BOM_v4.0.csv`（90 行；EDA 124 位号/124 件含自备 U1 + v2.0 沿用配件 8 行/47 件 + `F1-FUSE` 1 行 + 非 LCSC 8 行）、`LCSC_MAP_v4.0.json`、`BOM_v4.0_summary.md` |

## 文件

| 文件 | 说明 |
|---|---|
| `MainPower_24V_Isolated/` | 工程副本（`.eprj3` + `sch/Schematic_main_power/*.esch2` ×8 + `.ecfg` + `panel/` + `pcb/` 空壳）；T1 自定义器件内嵌 `02_Flyback_Primary.esch2` |
| `Netlist_main_power.net` | Protel2 网表（真实导出，63 网 / 315 脚 / 124 器件） |
| `Schematic_main_power_<页>.svg` ×8 | 独立页 SVG（由 SVG zip 包解出，zip 不保留） |
| `preview/00…07_*.png` ×8 | 无头 Edge 2× 预览（1676×1191 @2x） |
| `gen_report.json` / `poe40q_create_report.json` / `export_report.json` | 生成（124 placed、0 error、20 gridShift 告警、0 端点碰撞、texts 170 / rects 32 / labels 192 / flags 123 / wires 315）、工程库器件创建、导出与 DRC |
| `verify_main.json` / `drc_summary.json` / `BOM_main_power.csv` / `bom_crosscheck.csv` | 校验结果（PASS）、DRC 摘要（total 0）、由网表汇总的 BOM、对 BOM v4.0 的逐位号对账 |

脚本（`tools/`）：`eda/main_power/make_gen_v40.py`、`gen_main_power_v40.js`、`build_v40_schematic.py`、`export_main_power_v40.js`、`extract_svgs_v40.py`、`verify_main_v40.py`、`poe40q/_gen_create.js`（已有）；`bom/gen_bom_v40.py`。导读：`docs/33-原理图v4.0导读.md`；ECO 结果：`docs/ECO/ECO-015.md` §8。

## 复现

```bash
PY="D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
cd D:/work/AI_EDA
"$PY" tools/eda/main_power/make_gen_v40.py
"$PY" tools/eda/main_power/build_v40_schematic.py   # 新 PV40_<HHMMSS>：_gen_create.js → gen → export → 解 SVG → 同步
"$PY" tools/bom/gen_bom_v40.py
"$PY" tools/eda/main_power/verify_main_v40.py
```

## 已知事项（如实）

- **T1 工程库器件**：系统库无 C39327599；新会话生成前必须先跑 `poe40q/_gen_create.js`（`build_v40_schematic.py` 已按序执行）。工程库条目只在会话内存，但已放置的器件随 `02_Flyback_Primary.esch2` 内嵌。
- **C_A3** 按任务书接 `VIN_U9`（与 C_A1 同）；v3.0 曾接 `12V_PRI`。12V_PRI 现为 C_A2 10µF + C_VCC/C_VCC2（U2 旁）。详见 `docs/ECO/ECO-015.md` §8。
- **U3（TL431AIDBZR）** 库符号 3:ANODE、2:REF 引脚不在 10 单位栅格（库符号固有，`grid.partialParts`），导线端点随引脚坐标；网表与 DRC（0）正常。
- 风险：T1 立创库存约 10 只（仅够 1–3 块样板）；24V 输入属 POE40Q 手册应用外需 EVT 温升/Vds 实测；R_LED 0603 ≈60mW/100mW 偏紧；光耦 CTR 离散需 EVT 调环路；LTspice 全电路仿真与 PCB 布局未开始。
