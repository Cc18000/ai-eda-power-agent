# hardware/eda/main_power_v42 — 主电源原理图 v4.2（ECO-018 现货料号替换，8 页 / 129 器件 / 65 网）

> 全部产物来自 **真实 JLCEDA Pro 4.1.128 CLI**（headless）导出，无手改原理图/网表；电路拓扑、取值、网络与 `hardware/eda/main_power_v41`（v4.1，ECO-016 + ECO-017）**完全一致**，仅 13 个位号按 `docs/ECO/ECO-018.md` 换为立创现货料号。未触碰 GUI 工程 `hardware/eda/main_power`、v4.1 及更早交付物、PCB/布局、固件；未 git commit。

## 结果（verify_main_v42.py → PASS）

| 项 | 值 |
|---|---|
| 原理图 | `Schematic_main_power`，8 页：`00_Block_Diagram`、`01_Input_Protection`、`02_Flyback_Primary`、`03_Flyback_Secondary`、`04_Boost_Stage`、`05_Buck_Output`、`06_Sense_Protection`、`07_Aux_MCU_HMI` |
| 器件 | **129**（与 v4.1 相同；13 个位号换 LCSC：D1/D2/D5/D6/D_RCD、R_RT、C31/C32/C33、L2、L4、PS1、U7；T1 仍为工程库自定义件 POE40Q-24ED C39327599） |
| 网表 | **65 网络 / 325 引脚连接 / 33 NC**（全部 No-Connect 标记，含 T1-2/4/5/8；NC 变化仅 U7-4 → U7-1） |
| DRC | **0 error / 0 warn（total 0，byType {}，byRule {}）** |
| verify | 65/65 关键网精确成员（含 U7 重映射后的 VOUT_F/VOUT/I_SENSE/5V_SEC/GND）、全量意图 diff 0、129/65/325/33、8 SVG、BOM v4.2 **129/129** LCSC+MPN 精确一致、52 个独立 LCSC 期望全对、无旧料号（C142454/C2103766/C57112/C84608/C970829/C2060768/C51484194 等） |
| BOM | `hardware/bom/BOM_v4.2.csv`（95 行，与 v4.1 行数相同：EDA 129 位号/129 件含自备 U1 + v2.0 沿用配件 8 行/47 件 + `F1-FUSE` 1 行 + 非 LCSC 8 行）、`LCSC_MAP_v4.2.json`、`BOM_v4.2_summary.md` |
| 库存 | `hardware/bom/STOCK_v4.2.md` / `stock_v42.json`（2026-12-20 **02:46:40** 实时复核：75 个唯一 LCSC、采购 177 件/套、查询失败 0、零库存 0、<10 板 0；T1 C39327599 = 10 只 = 10 板，唯一踩最低线项） |

## 相对 v4.1 的替换（ECO-018；拓扑/取值/网络不变）

| 位号 | LCSC（旧 → 新） | 型号 / 规格 | 接法（pin=net，与 v4.1 相同） | 页 | 封装（EDA 导出） |
|---|---|---|---|---|---|
| D_RCD | C142454 → **C15874** | SS310（MDD，SMA 100V/3A） | 1=CLAMP 2=SW_FLY | 02 | SMA_L4.3-W2.6-LS5.2-RD（旧 L4.4-W2.8-LS5.4） |
| D1 | C142454 → **C15874** | 同上 | 1=REC_P 2=SEC_A | 03 | 同上 |
| D2 | C142454 → **C15874** | 同上 | 1=REC_P 2=SEC_A | 03 | 同上 |
| D5 | C142454 → **C15874** | 同上 | 1=VBOOST 2=SW_BOOST | 04 | 同上 |
| D6 | C142454 → **C15874** | 同上 | 1=SW_BUCK 2=GND | 05 | 同上 |
| R_RT | C2103766 → **C23212** | 0603WAF6801T5E（UNI-ROYAL 6.8k 0603 1%） | 1=UC_VREF 2=UC_RTCT | 02 | R0603（不变） |
| C31/C32/C33 | C57112 → **C1589** | CL10B103KB8NNNC（Samsung 10nF 50V X7R 0603） | 1=VOUT_ADC/VBUS_ADC/VBOOST_ADC 2=GND | 06 | C0603（不变；新引脚 ±15 → gridShift 5） |
| L2 | C51484194 → **C53190548** | PDMTAT3321-102MLG（PROD Tech 1mH ±20% 5A 80mΩ 插件 D=13mm） | 1=VBUS 2=SW_BOOST | 04 | IND-TH_L33.0-W21.0-P15.3-D1.0（EDA 封装名；LCSC 供应商封装「插件,D=13mm」；旧 IND-TH_L33.0-W15.6-P15.00-D1.5） |
| L4 | C84608 → **C167967** | FNR5040S100MT（cjiang 10µH ±20% 2.35A/Isat 2.7A 83mΩ 5×5） | 1=12V_RAW 2=12V_SEC | 07 | IND-SMD_L5.0-W5.0_FNR50XXS（旧 IND-SMD_L5.0-W5.0） |
| PS1 | C970829 → **C2992384** | B2412S-2WR3（YLPTEC 克隆，SIP-4 2W） | 1=VIN_PROT 2=PGND 4=GND 6=12V_RAW | 02 | PWRM-TH_YLPTEC_BXXXXS-2WR3（旧 PWRM-TH_BXXXXS-2WR3；脚位/几何一致） |
| U7 | C2060768 → **C544529** | INA240A2QPWRQ1（TI，TSSOP-8，增益 50，车规 Q1） | **2=VOUT_F 3=VOUT 4=GND 5=5V_SEC 6=GND 7=GND 8=I_SENSE；1=NC** | 06 | TSSOP-8_L4.4-W3.0-P0.65-LS6.4-BL（旧 SOIC-8_L4.9-W3.9-P1.27-LS6.0-BL） |
| T1 | C39327599 不变 | POE40Q-24ED（工程库自定义件） | 1=SW_FLY 3=VIN_PROT 6/7=GND 9/10=SEC_A；2/4/5/8=NC | 02 | XFMR-SMD_L14.5-W13.0-P2.50 |

BOM-only（不进 EDA 网表）：H1,H2 C53244563 → **C46595982**（XFCN PM254V-11-20-H85，1×20P 2.54mm，针长 3.2mm；EDA 库器件可解析但“未绑定符号”，不能放置，本就不需放置）；TRM1 C37354276 → **C125331**（HIWA E0508，线材附件；EDA 库无此器件，符合预期）。

### U7 脚号重映射（TI INA240 数据手册表 6-1；`probe_v42_lib.json` 实测符号引脚与表一致）

| 功能 | 旧 D（SOIC-8，C2060768） | 新 PW（TSSOP-8，C544529） | 网络 |
|---|---|---|---|
| IN+ | 8 | **2** | VOUT_F |
| IN− | 1 | **3** | VOUT |
| GND | 2 | **4** | GND |
| OUT | 5 | **8** | I_SENSE |
| VS | 6 | **5** | 5V_SEC |
| REF2 | 3 | **6** | GND |
| REF1 | 7 | **7** | GND |
| NC | 4 | **1** | NC（已加 No-Connect） |

- 网表层面与 v4.1 的差异：`VOUT_F`（U7-8→U7-2）、`VOUT`（U7-1→U7-3）、`I_SENSE`（U7-5→U7-8）、`5V_SEC`（U7-6→U7-5）、`GND`（U7-2/U7-3→U7-4/U7-6；U7-7 不变）；其余 60 个网逐脚完全相同，总引脚数 325、NC 33 不变。
- 增益 50、Rsh 0.05Ω → 2.5V/A、OCP 2.9V≈1.16A、固件阈值全部不变（仅封装/脚号与 BOM 号变化）。
- 版式：TSSOP-8 的右侧 4 脚（5=VS、6=REF2、7=REF1、8=OUT）在原理图上采用错位短引线 + 普通网络标签（5V_SEC / GND / GND / I_SENSE，`forceLabel`；RS4 左引线缩短到 5），避免 GND 符号图形相互压盖（预览 `preview/06_Sense_Protection.png` 实看无重叠）。

## 文件

| 文件 | 说明 |
|---|---|
| `MainPower_24V_Isolated/` | 工程副本（`.eprj3` + `sch/Schematic_main_power/*.esch2` ×8 + `.ecfg` + `eprj3-intro.md`；T1 自定义器件内嵌 `02_Flyback_Primary.esch2`；无 pcb/panel 空壳目录，打开工程时由 EDA 自动创建） |
| `Netlist_main_power.net` | Protel2 网表（真实导出，129 器件 / 65 网 / 325 脚；161,873 bytes） |
| `Schematic_main_power_<页>.svg` ×8 | 独立页 SVG（由 SVG zip 包解出，zip 不保留） |
| `preview/00…07_*.png` ×8 | 无头 Edge 2× 预览（3352×2382，等效 1676×1191@2×） |
| `gen_report.json` / `poe40q_create_report.json` / `export_report.json` | 生成（129 placed、0 error、24 gridShift 告警（全部为 0603 符号 ±15 引脚/库件半个栅格偏移，同 v4.1 的 21 条 + C31–C33 新符号 +3）、0 端点碰撞、texts 171 / rects 32 / labels 204 / flags 121 / wires 325、persisted true / consistent ok）、工程库器件创建、导出与 DRC |
| `verify_main.json` / `drc_summary.json` / `BOM_main_power.csv` / `bom_crosscheck.csv` | 校验结果（PASS）、DRC 摘要（total 0）、由网表汇总的 BOM、对 BOM v4.2 的逐位号对账 |

脚本（`tools/`）：`eda/main_power/make_gen_v42.py`、`gen_main_power_v42.js`、`gen_v42_counts.json`、`build_v42_schematic.py`、`export_main_power_v42.js`、`extract_svgs_v42.py`、`verify_main_v42.py`、`probe_v42_lib.js`、`probe_v42_lib.py`（库探测）；`bom/gen_bom_v42.py`、`stock_check_v42.py`。数据：`hardware/bom/probe_v42_lib.json`、`stock_recovery_v41.json`、`stock_v42.json`、`STOCK_v4.2.md`。导读：`docs/35-原理图v4.2导读.md`；ECO 结果：`docs/ECO/ECO-018.md` §4。

## 复现

```bash
PY="D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
cd D:/work/AI_EDA
"$PY" tools/eda/main_power/probe_v42_lib.py          # 可选：库探测 -> hardware/bom/probe_v42_lib.json（临时 PV42_probe_* 副本）
"$PY" tools/eda/main_power/make_gen_v42.py           # 数据表 -> gen_main_power_v42.js（129/65/325/33 断言）
"$PY" tools/eda/main_power/build_v42_schematic.py    # 新 PV42_<HHMMSS>：_gen_create.js → gen → export → 解 SVG → 同步
"$PY" tools/bom/gen_bom_v42.py                       # BOM_v4.2.csv + LCSC_MAP_v4.2.json + 摘要（对实产网表核对）
"$PY" tools/eda/main_power/verify_main_v42.py        # 65 关键网 + 全意图 diff + DRC + BOM 对账 -> verify_main.json
# 预览 PNG（无头 Edge 2x）：
for f in hardware/eda/main_power_v42/Schematic_main_power_0*.svg; do b=$(basename "$f" .svg); pg=${b#Schematic_main_power_}; \
  "/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" --headless=new --disable-gpu --hide-scrollbars \
  --window-size=1676,1191 --force-device-scale-factor=2 \
  --screenshot="D://work//AI_EDA//hardware//eda//main_power_v42//preview//$pg.png" "file:///D:/work/AI_EDA/hardware/eda/main_power_v42/$b.svg"; done
"$PY" tools/bom/stock_check_v42.py                   # STOCK_v4.2.md + stock_v42.json（实时库存，需联网）
```

## 已知事项（如实）

- **T1 工程库器件**：系统库无 C39327599；新会话生成前必须先跑 `poe40q/_gen_create.js`（`build_v42_schematic.py` 已按序执行）。**T1 立创库存 10 只**（2026-12-20 02:46:40 复核仍为 10，10 板）——仅踩 ≥10 板最低线，属 D 级；已留旧库存 10 只、需立即锁单并跟催补货；POE36PR-12ED（25 只）非直替。
- **7 个新 EDA 料号全部由 `lib_Device.getByLcscIds` 解析并成功放置**（C15874 / C23212 / C1589 / C167967 / C2992384 / C544529 / C53190548），**未启用任何二供降级**；二供（C2848687 / C114632 / C100042 / C7427121 / C7500924 / C129949 / C2905423）也已探测可解析，记录在 `probe_v42_lib.json`。
- **U7（TSSOP-8）库存 193 只 = 193 板**（新料中最低），非“海量”；建议补 5–10 只备件，二供 C129949（308 只，同脚位）。
- **L2 封装名注意**：新件 LCSC 供应商封装为「插件,D=13mm」，但 EDA 库自带封装名为 `IND-TH_L33.0-W21.0-P15.3-D1.0`（库命名沿用了旧族）；布局时必须以器件规格书实际脚距/孔径/本体 D=13mm 为准复核，不可按封装名字面理解。Isat 未在 LCSC 列出，到料前索取规格书 + 首件 1A 偏置 L–I/温升复测；感值 ±20%（0.8–1.2mH）需在环路边坡/容差中复核（ECO-018 §3 待验证，不属本次 EDA 范围）。
- **PS1（YLPTEC 克隆件）**：EDA 库把 `Value` 属性填成 "100kHz"（开关频率），原理图显示值随库（与 v4.1 金升阳件显示 "260kHz" 同类现象）；设计规格以 BOM `Value_or_Spec` 为准；−40~+85℃ 降额与脚位/极性首件核对见 BOM。
- **D1/D2/D5/D6/D_RCD 新符号**为 `SS310_C15874`，pin2=A（右）/ pin1=K（左），与旧料 `SS310_C142454` 一致，网表接法未变；封装名变为 `SMA_L4.3-W2.6-LS5.2-RD`（旧 `SMA_L4.4-W2.8-LS5.4-RD`），布局按新库封装。
- **H1/H2（C46595982）**：`getByLcscIds` 可解析但 `sch_SourcePrimitiveComponent.add` 报「来源器件未绑定符号」→ 该件本为结构件、不在 EDA 网表内，BOM 行照常更新；`C125331`（TRM1）EDA 库无器件（线材附件）。
- **U3（TL431AIDBZR）** 库符号 3:ANODE、2:REF 引脚不在 10 单位栅格（`grid.partialParts`），导线端点随引脚坐标；网表与 DRC（0）正常（同 v4.0/v4.1）。
- 24 条 `gridShift` 均为生成器自动对齐告警（0 error），同 v4.1 性质。
- 构建迭代临时工程副本（`D:/work/YJ/Lceda_Pro/projects/PV42_*`）：`PV42_023334`、`PV42_023614`、`PV42_023758`、`PV42_023959`、**`PV42_024144`（最终交付对应）**、`PV42_probe_023013`、`PV42_probe_023033`；另有 `PV42_214439` 非本次创建。未删除任何目录。
- 风险（非 EDA）：T1 库存 10；U7 库存 193；L2 感值容差 ±20% 待环路复核；PS1 克隆件温升降额/脚位首件核对；未做布局、未做全 BOM 下单。
