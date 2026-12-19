# hardware/eda/main_power_v41 — 主电源原理图 v4.1（ECO-016 + ECO-017，8 页 / 129 器件 / 65 网）

> 全部产物来自 **真实 JLCEDA Pro 4.1.128 CLI**（headless）导出，无手改原理图/网表；基线为 `hardware/eda/main_power_v40`（v4.0，124 件），未触碰 GUI 工程 `hardware/eda/main_power` 及 v2.0/v3.0/v4.0 交付物。

## 结果（verify_main_v41.py → PASS）

| 项 | 值 |
|---|---|
| 原理图 | `Schematic_main_power`，8 页：`00_Block_Diagram`、`01_Input_Protection`、`02_Flyback_Primary`、`03_Flyback_Secondary`、`04_Boost_Stage`、`05_Buck_Output`、`06_Sense_Protection`、`07_Aux_MCU_HMI` |
| 器件 | **129**（v4.0 124 + 5：C_RECP、R_TL、C_HF、R_COMP、R_BIAS；C_TL 换料 100nF、C_COMP 换料 4.7µF；T1 = 工程库自定义件 POE40Q-24ED C39327599） |
| 网表 | **65 网络 / 325 引脚连接 / 33 NC**（全部 No-Connect 标记，含 T1-2/4/5/8；新增网络 TL_MID、COMP_MID） |
| DRC | **0 error / 0 warn（total 0，byRule {}）** |
| verify | 65/65 关键网（17/17 v4.0 新网 + 2/2 v4.1 新网 TL_MID/COMP_MID）、全量意图 diff 0、129/65/325/33、8 SVG、BOM v4.1 129/129 LCSC+MPN 精确一致、C46550472 数量 2、无遗留料号 |
| BOM | `hardware/bom/BOM_v4.1.csv`（95 行；EDA 129 位号/129 件含自备 U1 + v2.0 沿用配件 8 行/47 件 + `F1-FUSE` 1 行 + 非 LCSC 8 行）、`LCSC_MAP_v4.1.json`、`BOM_v4.1_summary.md` |

## 相对 v4.0 的电路变更（ECO-016 + ECO-017）

| 位号 | LCSC | 值 / 型号 | 接法（pin=net） | 页 | 备注 |
|---|---|---|---|---|---|
| C_RECP | C46550472 | 470µF/35V 固态（与 C1 同料） | 1=REC_P 2=GND | 03 | π 滤波输入电容（REC_P→GND），与 L1 220µH + C1 470µF 构成 π 滤波（ECO-016 P1） |
| R_TL | C25819 | 47kΩ ±1% 0603（0603WAF4702T5E，Basic） | 1=OPTO_K 2=TL_MID | 03 | TL431 补偿串臂 R（新网 TL_MID） |
| C_TL | C14663 | 100nF ±10% 50V X7R 0603（CC0603KRX7R9BB104） | 1=TL_MID 2=FB_REF | 03 | 换料（原 10nF C57112）；与 R_TL 串联 OPTO_K→FB_REF |
| C_HF | C53987 | 4.7nF ±10% 50V X7R 0603（0603B472K500NT，Basic） | 1=OPTO_K 2=FB_REF | 03 | 高频极点，跨 OPTO_K–FB_REF |
| R_COMP | C21190 | 1kΩ ±1% 0603（0603WAF1001T5E） | 1=UC_COMP 2=COMP_MID | 02 | U2 COMP 补偿串联 R（新网 COMP_MID） |
| C_COMP | C19666 | 4.7µF ±10% 16V X5R 0603（CL10A475KO8NNNC，Basic） | 1=COMP_MID 2=PGND | 02 | 换料（原 10nF C57112）；兼自然软启电容 |
| R_BIAS | C26010 | 3.3kΩ ±1% 0805（0805W8F3301T5E，Basic） | 1=VBUS 2=OPTO_K | 03 | TL431 阴极偏置，Ik≥1.03mA（ECO-017） |

- 撤销：v4.0 的 C_TL 10nF（FB_REF↔OPTO_K）与 C_COMP 10nF（UC_COMP→PGND）。
- 未改：其余 122 个位号及其网络完全同 v4.0（R_FBU 16.5k / R_FBL 2.2k / R_LED 4.7k / R_CS 2×0.15Ω / RCD 4×4.7k+22nF / T1 POE40Q-24ED / F1 座 C206887 / F1-FUSE C142702 等）。
- 文本更新：封面/页脚/02、03 页模块说明改为新补偿网络、C_RECP π 滤波与 14W 连续（15W 短时）包络；04/05 页标题与 Boost 注记的 16W/17W 同步改为 14W/15W（仅文字，无网络/器件变化）。

## 文件

| 文件 | 说明 |
|---|---|
| `MainPower_24V_Isolated/` | 工程副本（`.eprj3` + `sch/Schematic_main_power/*.esch2` ×8 + `.ecfg` + `panel/` + `pcb/` 空壳）；T1 自定义器件内嵌 `02_Flyback_Primary.esch2` |
| `Netlist_main_power.net` | Protel2 网表（真实导出，129 器件 / 65 网 / 325 脚） |
| `Schematic_main_power_<页>.svg` ×8 | 独立页 SVG（由 SVG zip 包解出，zip 不保留） |
| `preview/00…07_*.png` ×8 | 无头 Edge 2× 预览（3352×2382，等效 1676×1191@2×） |
| `gen_report.json` / `poe40q_create_report.json` / `export_report.json` | 生成（129 placed、0 error、21 gridShift 告警、0 端点碰撞、texts 171 / rects 32 / labels 201 / flags 124 / wires 325）、工程库器件创建、导出与 DRC |
| `verify_main.json` / `drc_summary.json` / `BOM_main_power.csv` / `bom_crosscheck.csv` | 校验结果（PASS）、DRC 摘要（total 0）、由网表汇总的 BOM、对 BOM v4.1 的逐位号对账 |

脚本（`tools/`）：`eda/main_power/make_gen_v41.py`、`gen_main_power_v41.js`、`gen_v41_counts.json`、`build_v41_schematic.py`、`export_main_power_v41.js`、`extract_svgs_v41.py`、`verify_main_v41.py`、`probe_v41_lib.js`（库探测）；`bom/gen_bom_v41.py`。数据：`hardware/bom/probe_v41_lib.json`。导读：`docs/34-原理图v4.1导读.md`；ECO 结果：`docs/ECO/ECO-017.md` §5。

## 复现

```bash
PY="D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
cd D:/work/AI_EDA
"$PY" tools/eda/main_power/make_gen_v41.py
"$PY" tools/eda/main_power/build_v41_schematic.py   # 新 PV41_<HHMMSS>：_gen_create.js → gen → export → 解 SVG → 同步
"$PY" tools/bom/gen_bom_v41.py
"$PY" tools/eda/main_power/verify_main_v41.py
# 预览 PNG（无头 Edge 2x，同 docs/34 §7 命令，输出目录 main_power_v41/preview）
```

## 已知事项（如实）

- **T1 工程库器件**：系统库无 C39327599；新会话生成前必须先跑 `poe40q/_gen_create.js`（`build_v41_schematic.py` 已按序执行）。**T1 立创库存 10 只**（2026-12-20 02:05 复核）——仅够 1–3 块样板。
- **U3（TL431AIDBZR）** 库符号 3:ANODE、2:REF 引脚不在 10 单位栅格（`grid.partialParts`），导线端点随引脚坐标；网表与 DRC（0）正常（同 v4.0）。
- **四颗新料均为立创 Basic Part** 且 `lib_Device.getByLcscIds` 可解析：C25819 / C53987 / C19666 / C26010（探测报告 `hardware/bom/probe_v41_lib.json`）。
- 风险：R_BIAS 0805 最坏功耗 ≈106mW/125mW；光耦 LED 电流降至 0.2–0.7mA（CTR 下限需 EVT 复核）；T1 24V 输入属手册应用外；未做布局、未做全 BOM 库存签核（下一步）。
