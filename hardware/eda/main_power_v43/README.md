# hardware/eda/main_power_v43 — 主电源原理图 v4.3（ECO-019：U8 LM393 输入极性修正，8 页 / 129 器件 / 65 网）

> 全部产物来自 **真实 JLCEDA Pro 4.1.128 CLI**（headless）导出，无手改原理图/网表。电路、器件、取值、料号与 `hardware/eda/main_power_v42`（v4.2）**完全一致**，**唯一改动**是 `docs/ECO/ECO-019.md`：U8（LM393）两对输入引脚交换（2↔3、5↔6），使 OCP/OVP 在"过流/过压"时拉低 `BKIN`，而不是正常时拉低。

- 构建会话：`PV43_115302`（临时工程 `D:/work/YJ/Lceda_Pro/projects/PV43_115302`，已同步并改名 `MainPower_24V_Isolated`）
- 脚本：`tools/eda/main_power/{make_gen_v43.py, gen_main_power_v43.js, gen_v43_counts.json, build_v43_schematic.py, export_main_power_v43.js, extract_svgs_v43.py, verify_main_v43.py}`
- 构建日志：`tools/eda/main_power/build_v43.log`

## 结果（verify_main_v43.py → PASS）

| 项 | 值 |
|---|---|
| 原理图 | `Schematic_main_power`，8 页 `00_Block_Diagram` … `07_Aux_MCU_HMI`（与 v4.2 页名相同） |
| 器件 / 网 / 脚 / NC | **129 / 65 / 325 / 33**（与 v4.2 相同；33 个 NC 全部 No-Connect 标记） |
| DRC | **0 error / 0 warn**（`total 0`，`byType {}`，`byRule {}`） |
| verify | 65/65 关键网精确成员（`KEY_NETS` 已按 U8 交换更新）、意图 diff 0、129/65/325/33、8 SVG、BOM v4.2 **129/129** LCSC+MPN 精确一致、无旧料号 |
| 网表与 v4.2 的差异 | 仅 4 个 U8 引脚归属：`U8-2` OCP_TH→**IOUT_ADC**、`U8-3` IOUT_ADC→**OCP_TH**、`U8-5` VOUT_ADC→**OVP_REF**、`U8-6` OVP_REF→**VOUT_ADC**；其余 64 网逐脚相同 |
| 原理图 SVGs | `Schematic_main_power_00_Block_Diagram.svg` … `_07_Aux_MCU_HMI.svg`（8 个独立文件） |
| 导出报告 | `gen_report.json` / `export_report.json` / `poe40q_create_report.json` / `drc_summary.json` / `verify_main.json` / `bom_crosscheck.csv` / `BOM_main_power.csv` |

## 与 v4.2 的差异（ECO-019）

| U8 引脚 | v4.2 | v4.3 | 作用 |
|---|---|---|---|
| 2（IN1−） | OCP_TH | **IOUT_ADC** | OCP：IN1+ = 2.90 V 阈值，IN1− = 0.4 A/V×Iout；Iout > 1.16 A → OUT1 拉低 BKIN |
| 3（IN1+） | IOUT_ADC | **OCP_TH** | 同上 |
| 5（IN2+） | VOUT_ADC | **OVP_REF** | OVP：IN2+ = 2.81 V 阈值，IN2− = 20.6078×Vout；Vout > 57.9 V → OUT2 拉低 BKIN |
| 6（IN2−） | OVP_REF | **VOUT_ADC** | 同上 |

其余（含 U8 料号 LM393DR、R10/R11 阈值分压、R_OCP 上拉、C_BKIN、RP1 OCP 阈值网络）不变。BOM 不变：v4.3 直接沿用 `hardware/bom/BOM_v4.2.csv`（U8 料号/封装未变）。

## 验证

- 仿真：`tools/sim/ltspice/v42/`（v4.3 网表 `netlist_v43_u8fix.json` 与 EDA 导出一致：U8 2/3/5/6 已交换）→ 报告 `docs/research/ltspice_v43_whole_circuit.md`；门禁 8 工况 `tools/sim/ltspice/v42/cir/gate_v43/gate_v43_summary.md`。
- LTspice GUI 演示：`hardware/sim_v43/MainPower_v43_demo.asc`（129 器件）+ `v43_extra.inc` + `v42_models.lib` + `.asy` 符号。
- 回归：`bash tools/test/run_all.sh`（见 `tools/test/last_run.log`）。
