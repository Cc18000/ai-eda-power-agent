# 主电源原理图 · 24V 隔离宽输出数控电源（v1.4 / ECO-005，嘉立创 EDA CLI 实测）

> 用**真实嘉立创 EDA 专业版 CLI**（`$CLI`，本机示例 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`，JLCEDA Pro 4.1.128，`HALF_OFFLINE`）生成、导出并校验。所有器件均来自客户端**系统库**（`lib_Device.getByLcscIds` 解析，无手写符号），所有导线/网络标签/器件均为真实 Source 记录；未手改 `.eprj3`。本版按 **ECO-005 §2.1（E5-01…E5-12）** 修订并经 CLI 重生成。

## 1. 实测环境与工程

- 日期：2026-12-18（v1）；2026-12-19 v2 栅格对齐；**2026-12-19 v1.4 / ECO-005 重生成**（137 器件 / 73 网 / 356 连接脚）。客户端：JLCEDA Pro 4.1.128，`HALF_OFFLINE`。
- 生成工作区工程：客户端工作区 `projects/MainPower_24V_Isolated/`（`dmt_Project.createProject` 创建），随后**整体复制**到本目录 `MainPower_24V_Isolated/`（含 `.eprj3`、`sch/`、`pcb/`、`panel/`，约 3.4 MB）。
- 工程结构：1 个原理图 `Schematic_main_power`，**4 张图页**（同原理图多 page，同名网络标签跨页互连；已用 CLI 实测 `probe/probe_xpage.js`）。
- 仓库内 `.eprj3` 重新打开验证（`reopen_report.json`，**新 session** 打开 `hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3`）：`pageOpen: true`，4 页名称正确，**137 器件 / 73 网**，DRC **4 warn（0 error）** 与生成时一致 → 可重新打开并复现。

## 2. 图页 / 模块清单（v1.4）

| 图页 | 器件数 | 内容 |
| --- | --- | --- |
| `01_Input_Inv_T1` | 38 | J1 输入 → F1 2A/250V 慢断 → TVS1 **SMBJ28A** → Q7 P-MOS 防反接（RQ7G **10k** 下拉 + D12 BZT52C12 栅源钳位）→ C0 **220µF/50V** / C0B；全桥 Q1–Q4（IRF540N）+ RG1–RG4 10Ω + RGS1–RGS4 10k + TVS2–TVS5 SMAJ33A；U2/U3 IR2104（10k IN 下拉 RIN1/2、10k SD 上拉 RSD1/2、D7/D8 1N4148 + C4/C5 1µF 自举）；**T1 原边隔直：SW_A→C_DC1∥C_DC2（4.7µF/63V 薄膜）→T1_P，R_DC 100k 跨接**；T1 占位符号（Value `EE30/PC40 20:20 0.6mm`） |
| `02_Rect_Boost_Buck_Out` | 43 | T1 副边 → D1–D4 SS36 全桥 → `RECT_P` → NTC1 15Ω → L1 220µH（Value 标 `Isat>=2A/DCR<=0.15R`）→ C1 470µF 得 `VBUS`；预充旁路 Q8 P-MOS（**RQ8GS 10k** + **D13 BZT52C12：C→RECT_P、A→Q8_G**）+ Q9 2N7002（RQ9G 10k 串栅、RQ9PD 100k 下拉），PB14 控制；Boost：L2 1mH（`Isat>=2.5A/DCR<=0.30R`）、Q5 IRF540N、D5 SS310、C2 220µF/100V + C2B 10µF/100V、R4 22k/1W、U6 TC4427；Buck：Q6 IRF540N、D6 SS310、L3 2.2mH（`Isat>=1.5A/DCR<=0.35R`）、**U5 IR2110（VDD=3V3、VCC=12V_SEC、SD=GND 经 RSD3 10k 下拉；SD_BUCK 网=RSD3-2+U5-11）**、D9+C6 自举、RIN3 10k 下拉；输出：**`VOUT_PRE`（L3-2/C3/C3B/C3C/C3D-1）→ F2（60R150 PTC，F2-1 入、F2-2 出）→ `VOUT_F`（Rsh-1/U7-8 IN+）→ Rsh 0.05Ω → `VOUT`（Rsh-2/U7-1 IN−/R1/R5/J2-1）**；R5 10k/1W 泄放；去耦 C_DEC_U5/U6 |
| `03_Aux_Isolated_Power` | 21 | **`VIN_PROT`→R9 22Ω/1W→`VIN_U9`（U9-1、TVS6 SMAJ33A 对 PGND、C_A1 100nF）**→U9 78M12→`12V_PRI`（C_A2/C_A3）→U10 78M05→`5V_PRI`（C_A4/C_A6）；`VIN_PROT`→PS1 B2412S-2WR3（**C8 10µF/50V 1206**/C_A7 输入）→`12V_RAW`→L4 10µH→`12V_SEC`（C7/C_A8/C_A10）→U11 78M05→`5V_SEC`（C_A11/C_A12）；**U4 ADuM1200：VDD1=3V3（C_A5 3V3↔GND）、VDD2=5V_PRI**，VIA/VIB=PA8/PA9→VOA/VOB 送 U2/U3 |
| `04_Sense_Protect_MCU` | 35 | Vout 分压 R1 100k/R6 5.1k + RS1/C31 → `VOUT_ADC`(PA0)；Vbus R2/R7 + RS2/C32 → `VBUS_ADC`(PA4)；Vboost **R3 100k / R8 4.3k 1%** + RS3/C33 → `VBOOST_ADC`(PA5)；U7 INA240A2（IN+=`VOUT_F`、IN−=`VOUT`、VS=5V_SEC）→ I_SENSE → RS4/C34 → `IOUT_ADC`(PA1)；**U8 LM393：VCC=5V_SEC、2IN+=GND、2IN−=GND、RP1 顶端仍 3V3**，1OUT/R_OCP 10k 上拉→`BKIN`(PB12/PB13)，**C_BKIN 100pF/50V C0G**；D10 电源灯（3V3）、D11 运行灯（PC13）；U1 STM32F103C8T6 核心板；**J3：1/2 NC（不建网）、3=GND、4=3V3**（SWD 烧录用核心板自带 4P 排针 PA13/PA14）；J4 USART2、J5 OLED、K1 SET、K2 RESET；去耦 C_D1/C_D2/C_D3/**C_DEC_U8（5V_SEC↔GND，随 U8 VCC）**/C_DEC_U7 |

**默认上电安全态**：IR2104 IN（RIN1/2 10k 下拉）低→LO 高（下管续流）；IR2110 HIN 下拉→HO 低→Q6 关断；U5 **SD=0（RSD3 10k 下拉到 GND）使能 Buck**（修正 E5-01）；TC4427 INA 下拉→Q5 关断；Q8 栅源 10k 上拉→旁路断开（预充经 NTC1）；Q7 栅极经 D12/RQ7G 10k 钳位；SD_A/SD_B 经 RSD1/2 10k 上拉使能。

### ECO-005 变更落位表（v1.3 → v1.4，以最终网表为准）

| ID | 位号/网络 | v1.3 | v1.4（实测网表） |
| --- | --- | --- | --- |
| E5-01 | RSD3 / `SD_BUCK` | RSD3 10k 上拉 3V3 | **RSD3-1=GND、RSD3-2=`SD_BUCK`（只含 RSD3-2、U5-11）** |
| E5-02 | U4-1 / C_A5 | VDD1=5V_SEC、C_A5 5V_SEC↔GND | **U4-1=3V3、C_A5-1=3V3、C_A5-2=GND（GND1）** |
| E5-03 | U8-8 / U8-6 / RP1 / C_DEC_U8 | VCC=3V3、2IN−=3V3、C_DEC_U8 在 3V3 | **U8-8=5V_SEC、U8-6=GND（2IN−）、U8-5=GND（2IN+）、RP1-1 仍 3V3；C_DEC_U8-1=5V_SEC、C_DEC_U8-2=GND** |
| E5-04 | Q8 / D13 / RQ8GS | RQ8GS 100k，无钳位 | **新增 D13 BZT52C12（SOD-123，C→RECT_P=1，A→Q8_G=2）；RQ8GS=10k（C17414）** |
| E5-05 | RQ7G | 100k | **10k（C17414）** |
| E5-06 | C_BKIN | 100nF/50V | **100pF/50V C0G 0805（C273672，Value `100pF/50V C0G`）** |
| E5-07 | C8 | 10µF/25V 0805（C15850） | **10µF/50V 1206（C3040898，CL31A106KCHNNNE，Value `10uF/50V`）** |
| E5-08 | F2 / 输出网络 | F2 在 Rsh 后：`VOUT`→F2→`VOUT_TERM`→J2 | **`VOUT_PRE`={L3-2,C3-1,C3B-1,C3C-1,C3D-1,F2-1}；`VOUT_F`={F2-2,Rsh-1,U7-8}；`VOUT`={Rsh-2,U7-1,R1-1,R5-1,J2-1}；删除 `VOUT_TERM`；F2 Value `60R150`** |
| E5-09 | T1 原边隔直 | SW_A 直连 T1-1 | **`T1_P`={C_DC1-2,C_DC2-2,R_DC-1,T1-1}；`SW_A` 增加 C_DC1-1/C_DC2-1/R_DC-2、不含 T1-1；C_DC1/C_DC2=4.7µF/63V film（C3767651 TDK B32522C0475M189）；R_DC=100k（C149504）** |
| E5-10 | TVS1 / C0 / U9 输入 | TVS1 SMBJ30A；C0 220µF/35V；VIN_PROT 直连 U9-1 | **TVS1=SMBJ28A（C356769；新符号 1=A→PGND、2=K→VIN_F）；C0 Value `220uF/50V`（同符号 C2992607）；`VIN_PROT`={…,C8-1,C_A7-1,PS1-1,R9-1}；`VIN_U9`={R9-2,U9-1,TVS6-1,C_A1-1}，TVS6=SMAJ33A（C143131，K=1→VIN_U9，A=2→PGND）；R9=22Ω/1W 2512（C175252），C_A1 迁至 VIN_U9** |
| E5-11 | R8 | 4.7k（C17673） | **4.3k 1% 0805（C17667，0805W8F4301T5E），Value `4.3k`；R3 仍 100k** |
| E5-12 | J3-1/J3-2 | 单脚网 SWDIO/SWCLK | **NC（不建网），`SWDIO/SWCLK` 网删除；J3-3=GND、J3-4=3V3 不变** |
| 其它 | F1/L1/L2/L3/T1 值文本 | — | F1 `2A/250V slow`；L1 `220uH/Isat>=2A/DCR<=0.15R`、L2 `1mH/Isat>=2.5A/DCR<=0.30R`、L3 `2.2mH/Isat>=1.5A/DCR<=0.35R`、T1 `EE30/PC40 20:20 0.6mm`（占位符号/LCSC 不变） |

### 关键网络表（73 网完整清单见 `verify_main.json` 的 `nets` 字段）

`VIN`(J1-1,F1-1) → `VIN_F`(F1-2,TVS1-2,Q7-2) → `VIN_PROT`(Q7-3,D12-1,Q1-2,Q3-2,TVS2-1,TVS4-1,C0-1,C0B-1,C8-1,C_A7-1,R9-1,PS1-1) → **`VIN_U9`(R9-2,U9-1,TVS6-1,C_A1-1)** → `12V_PRI`；`SW_A`(Q1-3,Q2-2,TVS2-2,TVS3-1,U2-6,C4-2,RGS1-2,C_DC1-1,C_DC2-1,R_DC-2) → **`T1_P`(C_DC1-2,C_DC2-2,R_DC-1,T1-1)**；`SW_B`(…,T1-3)；`SEC_A/B` → `RECT_P`(D1-1,D2-1,NTC1-1,Q8-3,RQ8GS-2,D13-1) → `V_NTC` → `VBUS` → `SW_BOOST` → `VBOOST` → `SW_BUCK` → **`VOUT_PRE`(L3-2,C3-1,C3B-1,C3C-1,C3D-1,F2-1)** → **`VOUT_F`(F2-2,Rsh-1,U7-8)** → **`VOUT`(Rsh-2,U7-1,R1-1,R5-1,J2-1)**。跨隔离带仅 T1、PS1、U4 三个器件；`PGND`(27 脚) 与 `GND`(67 脚) 完全分开；**无单脚网**（J3-1/J3-2 为有意 NC）。

## 3. 器件库解析与替代说明（v1.4）

全部 **137** 个器件由 `lib_Device.getByLcscIds` 命中系统库；BOM 中 12 个 IC/模块 LCSC 编号全部命中（C2960/C2967/C15219/C5804606/C2060768/C67470/C2566/C52191496/C142454/C970829/C49678/C22396880）。新增/换料（完整对照见 `bom_crosscheck.csv`，以 BOM v1.2 为历史基线）：

| 位号 | 采用库器件（LCSC / 型号 / 封装） | 说明 / 待办 |
| --- | --- | --- |
| D13 | `C541639` BZT52C12（SOD-123，SOD-123_L2.7-W1.6-LS3.7-RD-1） | 与 D12 同料号；阴极→RECT_P、阳极→Q8_G |
| TVS1 | `C356769` SMBJ28A（SMB_L4.6-W3.6-LS5.3-L-FD，Vrwm 28V/Vbr 31.1V/Vc 45.4V） | 新符号 **1=A/2=K**，已按 `pin:name` 正确接线 |
| TVS6 | `C143131` SMAJ33A（SMA，1=K/2=A） | 与 TVS2–TVS5 同料号 |
| R9 | `C175252` CRH2512F22R0E04Z（22Ω ±1% 1W 2512） | 系统库标注 2W 档同系列，满足 ≥1W |
| R_DC | `C149504` 0805W8F1003T5E（100k 0805 1%） | — |
| C_DC1 / C_DC2 | `C3767651` TDK B32522C0475M189（4.7µF ±20% 63V 薄膜，CAP-TH_L18.0-W7.0-P15.00-D0.9） | **系统库可用薄膜电容符号；TH 封装，注释“PCB 阶段锁实封装”**；Value `4.7uF/63V film` |
| C_BKIN | `C273672` 08055A101J4T2A（100pF ±5% 50V NP0/C0G 0805） | 替代原 100nF（同封装） |
| C8 | `C3040898` CL31A106KCHNNNE（1206 10µF/50V X5R） | 替代原 C15850（0805 25V）；已换 1206 封装 |
| C0 | 沿用 `C2992607` 符号（XT220UF35V90RV0076），Value 改 `220uF/50V` | 同符号改值；**库 MPN 仍标 35V，BOM/PCB 阶段须按 220µF/50V 低 ESR 实料落位** |
| R8 | `C17667` 0805W8F4301T5E（4.3kΩ ±1% 0805） | 与 R3 100k 组成 100k/4.3k 分压 |
| RQ7G / RQ8GS | `C17414` 0805W8F1002T5E_C17414（10kΩ ±1% 0805） | 由 100k 改 10k |
| F2 | 沿用 `C208481` MF-R110 符号，Value 改 `60R150` | **符号/封装仍为 MF-R110 库件（TH 径向），需在 PCB 阶段按 60V/1.5A PTC（60R150）复核封装与焊盘** |
| F1 | `C3165649` 0251002.MXL（Littelfuse 251 系列 2A 250V 慢断） | 沿用；Value `2A/250V slow`；无保险丝座符号 |
| T1 | `C9900292356` EE19-600:600-3+3 | **占位符号**：2/5 脚 NC；Value 标 `EE30/PC40 20:20 0.6mm`，投板前换实测/自绕件符号与封装 |
| L1 / L2 / L3 | `C17442802` CDRR157NP-221MC / `C186779` AIAP-03-102K / `C723860` LGA0410-222KP52E | 占位符号，Value 已标规格（Isat/DCR）；投板前按实料/自绕件核对封装 |
| C2/C3、C2B/C3B/C3C、C1、Rsh、NTC1、Q7/Q8 等 | 沿用 v1.3 库件 | Q7/Q8 现用 `C2984007` AOD4185（ECO-005 E5-22 计划换 C400894，属 BOM/采购项，本 ECO 不改网络） |

**未在 BOM v1.2 单列但已在图中落位的器件**：去耦/滤波、栅极/下拉电阻、D12/D13、TVS2–TVS6 等（共 `not_in_bom=53`，见 `bom_crosscheck.csv`；BOM v1.4 由 BOM 侧另行更新，不在本 EDA 脚本范围）。

## 4. 导出与校验结果（v1.4，全部为真实客户端导出）

| 项 | 结果 |
| --- | --- |
| Protel2 网表 | `Netlist_main_power.net`（158,649 B）—— **137 器件 / 73 网络 / 356 个引脚连接**；与 v1.3 相比：器件 +6（C_DC1/C_DC2/D13/R9/R_DC/TVS6），网络 73→73（+VOUT_PRE/T1_P/VIN_U9，−VOUT_TERM/SWDIO/SWCLK），连接脚 346→356 |
| 连通性校验 `verify_main.py` | `verify_main.json`：**pass: true**；**61/61** 手写关键网精确匹配（已按 ECO-005 更新 `KEY_NETS`）；与生成器意图（`gen_report.json`）73 网 **0 差异**；`components=137`、`nets_total=73`、`pin_connections=356`、`problems=[]`；无单脚网 |
| 原理图 DRC `sch_Drc.check(false,false,true)` | **0 error / 4 warning**（`drc_summary.json`）：`ATTRMATCHCODE` 3 组（30+30+29=89 个系统库器件 Value/目录属性差异，不影响网表）；`CHECKFLOATPIN` 1 组 29 脚（**有意 NC**：T1-2/5、U5/U6/U7/U8 未用脚 9 个、U1 未用 IO 16 个、**J3-1/J3-2**）；`NETOBJECTONGRID=0`；`SHOWDANDLING` 本版实测 0 |
| SVG | `Schematic_main_power_svg.zip`（多页 zip，内 4 页 SVG）→ `verify_main.py` 解包为 `Schematic_main_power_<页名>.svg` ×4 |
| BOM | 客户端 `getBomFile` 仍抛 `TypeError: Cannot read properties of undefined (reading 'uuid')`（headless 已知问题，`export_report.json` 记录）；`BOM_main_power.csv` 由**真实网表**解析生成：**60 行**（137 器件按型号+值+封装+LCSC+MPN 归并） |
| BOM 对照（历史基线 BOM v1.2） | `bom_crosscheck.csv`：`exact_lcsc` 21、`substitute` 63、`not_in_bom` 53（137 器件全覆盖） |
| 重新打开仓库工程 | `reopen_report.json`：`pageOpen: true`，4 页名正确，`netCount=73`、`desCount=137`、DRC `4 warn / 0 error` |
| 生成报告 | `gen_report.json`：`partCount=137`、`wireCount=356`、`labelCount=356`、`errorCount=0`、`collisionCount=0`、`persisted=true`、`consistent.ok=true`；栅格：`alignedParts=136`、`shiftedParts=10`、`partialParts=[Q9]` |

### 栅格与 DRC 对比（v1.3 → v1.4）

| 指标 | v1.3（基线 48f2ffb） | v1.4（ECO-005） |
| --- | --- | --- |
| 器件 / 网络 / 连接脚 | 131 / 73 / 346 | **137 / 73 / 356** |
| DRC error | 0 | **0** |
| DRC warn | 6（SHOWDANDLING 2、ATTRMATCHCODE 3 组 83 件、CHECKFLOATPIN 1 组 27 脚） | **4**（ATTRMATCHCODE 3 组 89 件、CHECKFLOATPIN 1 组 29 脚） |
| NETOBJECTONGRID | 0 | **0** |
| 单脚网 | 2（SWDIO/SWCLK） | **0** |
| Protel2 网表 | 151,532 B | 158,649 B |

## 5. 复现命令（相对仓库根 `<repo>`，`$CLI` 为 lceda-pro 可执行文件）

```bash
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"   # 本机示例，可按环境覆盖
WORKSPACE_PROJECT="${WORKSPACE_PROJECT:-D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated}" # 客户端工作区工程
# 0) 创建工程（在任一已打开会话中；工程落到客户端工作区）
"$CLI" invoke --session <anySessionId> --code-file tools/eda/main_power/create_project.js --timeout 60000
# 1) 打开新建工程（返回 sessionId）
"$CLI" open --path "$WORKSPACE_PROJECT/MainPower_24V_Isolated.eprj3" --headless true
# 2) 生成原理图（清空旧图 → 1 原理图 4 页 → 137 器件 → 356 导线 + 356 标签）
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
# 3) 导出网表 / SVG(zip) / DRC / 尝试 BOM
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
# 4) 同步工程进仓库（覆盖已有目录内容，保持目录结构不嵌套）
rm -rf hardware/eda/main_power/MainPower_24V_Isolated && cp -r "$WORKSPACE_PROJECT" hardware/eda/main_power/MainPower_24V_Isolated
# 5) 校验 + 生成 BOM/对照/DRC 摘要 + 解包 SVG
python tools/eda/main_power/verify_main.py
# 5b) 网表对比（旧版可从 git HEAD 取；历史 v1 基线在 logs/v1_baseline）
git show HEAD:hardware/eda/main_power/Netlist_main_power.net > /tmp/old.net && python tools/eda/main_power/compare_netlists.py /tmp/old.net hardware/eda/main_power/Netlist_main_power.net
# 6)（可选）仓库内工程重新打开验证（新 session，脚本内含等待工程 ready）
"$CLI" open --path "hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <newSid> --code-file tools/eda/main_power/reopen_check.js --timeout 90000 > tools/eda/main_power/reopen_report.json
```

脚本说明见 `tools/eda/main_power/README.md`。

## 6. 文件清单

- `MainPower_24V_Isolated/`：可被嘉立创 EDA 专业版打开的文件夹工程（`.eprj3` + `sch/Schematic_main_power/*.esch2` ×4 + `pcb/` + `panel/`）
- `Netlist_main_power.net`、`Schematic_main_power_svg.zip`、`Schematic_main_power_<页>.svg` ×4、`drc_summary.json`
- `BOM_main_power.csv`、`bom_crosscheck.csv`、`verify_main.json`
- 生成/导出/校验脚本与原始报告：`tools/eda/main_power/`（`gen_main_power.js`、`gen_report.json`、`export_main_power.js`、`export_report.json`、`verify_main.py`、`compare_netlists.py`、`reopen_check.js`、`reopen_report.json`、`probe/`、`logs/`）

## 7. 残余问题 / 下一步（PCB 阶段）

1. **封装待 PCB 阶段锁实**：`C_DC1/C_DC2` 用系统库 TH 薄膜电容 `C3767651`（注释“PCB 阶段锁实封装”）；`F2` 仍用 `C208481 MF-R110` 符号但 Value 改 `60R150`（60V/1.5A PTC），需换/核实真实 60R150 封装与焊盘；`C0` 沿用 35V 电解符号（Value 改 50V），需按 220µF/50V 低 ESR 实料封装核对。
2. **占位符号**：`T1`（EE19 符号，Value 标 EE30/PC40 20:20 0.6mm）、`L1/L2/L3`（Value 标 Isat/DCR 规格）仍为占位库件，投板前须按实料/自绕件替换符号与封装。
3. **C8** 已换 `C3040898`（1206，10µF/50V）；`C_BKIN` 换 `C273672`（0805 100pF/50V C0G）；`R8` 换 `C17667`（4.3k 1% 0805）。
4. **U8 周边已核对无遗留**：`U8` VCC（U8-8）与去耦 `C_DEC_U8` 均在 `5V_SEC↔GND`；`RP1-1` 顶端仍 `3V3`（`RP1-1=3V3, RP1-2=OCP_TH, RP1-3=GND`）、`U8-6(2IN−)=GND`、`U8-5(2IN+)=GND`、`R_OCP-1=3V3`（上拉 `R_OCP-2=BKIN`）。`U4` 侧 `VDD1(U4-1)=3V3` 且 `C_A5-1=3V3/C_A5-2=GND` 已核对。
5. **DRC 剩余 4 warn**：3 组 `ATTRMATCHCODE`（系统库 Value/目录属性差异，不影响连接）与 1 组 `CHECKFLOATPIN`（29 个有意 NC 脚，含 J3-1/2），均属预期；无 `NETOBJECTONGRID`、无单脚网。
6. **无 PCB**：`pcb/PCB1.epcb2` 为空板，布局布线/Gerber 属 PCB 阶段（ECO-005 R-07）。
