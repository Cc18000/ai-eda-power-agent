# 主电源原理图 · 24V 隔离宽输出数控电源（v1.5 / ECO-006，嘉立创 EDA CLI 实测）

> 用**真实嘉立创 EDA 专业版 CLI**（`$CLI`，本机示例 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`，JLCEDA Pro 4.1.128，`HALF_OFFLINE`）生成、导出并校验。所有器件均来自客户端**系统库**（`lib_Device.getByLcscIds` 解析，无手写符号），所有导线/网络标签/器件均为真实 Source 记录；未手改 `.eprj3`。v1.5 按 **ECO-006（E6-01 TVS6 齐纳 / E6-04 器件库与料号全量对齐 LCSC_MAP_v1.5 / E6-08 SVG 独立文件去 zip）** 修订并重生成；**网络拓扑与 v1.4 电气连通性零变化**（见 §5 diff 证明）。

## 1. 实测环境与工程

- 日期：2026-12-18 v1；2026-12-19 v2 栅格对齐；2026-12-19 v1.4/ECO-005（137 器件/73 网/356 脚）；**2026-12-19 v1.5/ECO-006 重生成**（137 器件 / 73 网 / 356 连接脚）。
- 生成工作区工程：客户端工作区 `projects/MainPower_24V_Isolated/`，随后整体复制到本目录 `MainPower_24V_Isolated/`（`.eprj3` + `sch/` ×4 + `pcb/` + `panel/`）。
- 工程结构：1 个原理图 `Schematic_main_power`，**4 张图页**（同名网络标签跨页互连）。仓库内 `.eprj3` 新 session 重新打开验证（`tools/eda/main_power/reopen_report.json`）：`pageOpen: true`，4 页名正确，**137 器件 / 73 网**，DRC **5 warn / 0 error** 与生成一致。

## 2. 图页 / 模块清单（v1.5）

| 图页 | 器件数 | 内容 |
| --- | --- | --- |
| `01_Input_Inv_T1` | 38 | J1 **DB2EVC-5.08-2P-BK（C430457）** → F1 **2A/250V 慢断（Value 0218002.MXP，符号占位）** → TVS1 **SMBJ28A（C178227）** → Q7 **AOD4185（C400894）** 防反接（RQ7G 10k + D12 BZT52C12）→ C0 **220µF/50V 固态（C3291472）**/C0B；全桥 Q1–Q4 IRF540N；U2/U3 IR2104；**T1 原边隔直：SW_A→C_DC1∥C_DC2（4.7µF/63V film，符号占位）→T1_P，R_DC 100k**；T1 自绕占位符号（Value `EE30/PC40 20:20 0.6mm（自绕）`） |
| `02_Rect_Boost_Buck_Out` | 43 | 副边 D1–D4 SS36 → `RECT_P` → NTC1 → L1 220µH（自绕占位，Value `220µH/Isat≥2A/DCR≤0.15Ω（自绕 T106-26 49T 0.8mm）`）→ C1 **470µF/35V 固态（C46550472）**→`VBUS`；Q8 AOD4185（RQ8GS 10k + D13 BZT52C12）+ Q9；Boost：L2 1mH（自绕占位 T157-26 98T）、Q5、D5 SS310、C2/C3 **220µF/100V（C5178523，符号占位）**+C2B、R4 22k/1W、U6 TC4427；Buck：Q6、D6 SS310、L3 2.2mH（自绕占位 T157-26 145T）、U5 IR2110（SD_BUCK=RSD3-2+U5-11）、D9+C6；输出 **`VOUT_PRE`→F2 `2920L200/60GR`（C49326266，2920 2.0A/60V）→`VOUT_F`→Rsh `HoRR2512-1W-50mR-1%`（C5127854）→`VOUT`→J2** |
| `03_Aux_Isolated_Power` | 21 | `VIN_PROT`→R9 22Ω/1W→`VIN_U9`（U9-1、**TVS6 `1SMA4752A 33V/1W zener`（1=K→VIN_U9, 2=A→PGND；Supplier/LCSC=C49242706，符号占位 C48580927）**、C_A1 100nF）→U9 78M12→`12V_PRI`→U10 78M05→`5V_PRI`；`VIN_PROT`→PS1 B2412S-2WR3（**C8 `CL31B106KBHNNNE` 10µF/50V X7R 1206（C89632）**/C_A7）→`12V_RAW`→L4 **SWPA5040S100MT（C84608）**→`12V_SEC`→U11 78M05→`5V_SEC`；U4 ADuM1200 VDD1=3V3（C_A5 3V3↔GND）、VDD2=5V_PRI |
| `04_Sense_Protect_MCU` | 35 | 分压采样 R1/R6、R2/R7、R3/R8 4.3k→ADC；U7 INA240A2（IN+=`VOUT_F`、IN−=`VOUT`）→RS4/C34→`IOUT_ADC`；U8 LM393 VCC=5V_SEC、2IN+/2IN−=GND、RP1 顶端 3V3、C_BKIN 100pF/50V C0G（C273672）、C_DEC_U8 5V_SEC↔GND；D10 **KT-0805R（C2295，1=A→LED10_A, 2=K→GND）**、D11 **KT-0805G（C2297）**；U1 STM32F103C8T6 核心板；J3-1/2 NC、3=GND、4=3V3；J4/J5/K1/K2 **TS-1187UWS-6x6x5-160（C49023391）** |

### ECO-006 变更落位（v1.4 → v1.5）

| ID | 项 | v1.5 实测 |
| --- | --- | --- |
| E6-01 | TVS6 | 由 SMAJ33A(C143131) 改为 **33V/1W 齐纳 1SMA4752A**：`Supplier Part/LCSC=C49242706`、`Manufacturer Part=1SMA4752A（PDW 芯格诺）`、`Value=1SMA4752A 33V/1W zener`；符号用系统库同型号 `1SMA4752A`（C48580927，SMA），引脚 `1=K→VIN_U9`、`2=A→PGND`（与现 TVS 方向一致，核对库件引脚定义）；网络 `VIN_U9={R9-2,U9-1,TVS6-1,C_A1-1}` 不变 |
| E6-04 | 全量料号/器件库 | MAP v1.5 的 54 个唯一真实 LCSC 中 **50 个系统库可命中**：112 位未换料同 MAP LCSC、**15 位换为 MAP 系统库件**（C0 C3291472、C1 C46550472、C8 C89632、D10 C2295、D11 C2297、F2 C49326266、J1/J2 C430457 DB2EVC-5.08-2P-BK、K1/K2 C49023391 TS-1187UWS-6x6x5-160、L4 C84608 SWPA5040S100MT、Q7/Q8 C400894 AOD4185、Rsh C5127854 HoRR2512-1W-50mR-1%、TVS1 C178227 SMBJ28A）、**10 位占位/自绕（见 §3）**；Value/MPN/Supplier Part/LCSC 全量按 MAP v1.5 |
| E6-08 | SVG / zip | `verify_main.py` 改为读取 4 个独立 `Schematic_main_power_<页>.svg`（不依赖 zip）；仓库已删除 `Schematic_main_power_svg.zip`；`export_main_power.js` 仅把 zip 暂存 `tools/eda/main_power/logs/svg_bundle_tmp.zip`，由 `extract_svgs.py` 解出 4 个 SVG 后删除临时包 |

## 3. 器件库对齐 LCSC_MAP v1.5 结果（E6-04）

- `gen_report.json` 增补 `lcsc_sync`：`{source:'hardware/bom/LCSC_MAP_v1.5.json', map_version:'v1.5', total:137, matched:112, replaced_from_lib:15, placeholder:[10], diff:[]}`；`lcsc_sync_report.json`（`sync_lcsc_from_map.py`）：`lcsc_mismatch=[]、mpn_mismatch=[]、value_mismatch=[]、bom15_mismatch=[]、c99_hits_in_bom_main=[]、pass=true`。
- `BOM_main_power.csv`：**59 行**（137 器件归并）；`SupplierPart(LCSC)` 与 `BOM_v1.5.csv` 逐位号 **137/137 一致**（`bom_crosscheck.csv` 对照对象已改为 BOM v1.5：`exact_lcsc=133`、`placeholder_lcsc=4`（自绕）、`substitute=0`、`not_in_bom=0`）；BOM/网表无 `C99xxxx` 及旧料（F2 不再 MF-R110、C0 不再 C2992607）。
- **15 位换料（系统库件）**：`C0` SVZ1HM221GCRE00RAXXX(C3291472, 固态 220µF/50V)、`C1` MA35V470M10X13(C46550472, 固态 470µF/35V)、`C8` CL31B106KBHNNNE(C89632, 1206 10µF/50V X7R)、`D10` KT-0805R(C2295)、`D11` KT-0805G(C2297)、`F2` 2920L200/60GR(C49326266, 60V/2.0A/4A trip 2920)、`J1/J2` DB2EVC-5.08-2P-BK(C430457 DORABO)、`K1/K2` TS-1187UWS-6x6x5-160(C49023391，符号 2 脚)、`L4` SWPA5040S100MT(C84608)、`Q7/Q8` AOD4185_C400894(C400894)、`Rsh` HoRR2512-1W-50mR-1%(C5127854)、`TVS1` SMBJ28A_C178227(C178227，符号 `1=C→VIN_F, 2=A→PGND`)。
- **10 位占位/自绕（`lcsc_sync.placeholder`，属性/Value/MPN 已按 MAP，符号/封装待 PCB 阶段锁实或改自绕）**：

| 位号 | 系统库符号（lib LCSC） | MAP 采购身份（Supplier/LCSC + MPN/Value） | 原因/待办 |
| --- | --- | --- | --- |
| F1 | C3165649（0251002.MXL 轴向） | `C142702` / 0218002.MXP（Littelfuse）`2A/250V slow（5×20 慢断）` | MAP C142702 不在系统库；保留原符号占位；PCB 阶段换 5×20 玻璃管+座 C206887 |
| TVS6 | C48580927（1SMA4752A_C48580927，SMA，1=K/2=A） | `C49242706` / 1SMA4752A（PDW 芯格诺）`1SMA4752A 33V/1W zener` | MAP C49242706 不在系统库；用同型号系统库符号占位（SMA 封装一致） |
| C_DC1、C_DC2 | C3767651（TDK B32522C0475M189，P=15） | `C3775356` / R60DN44705030J（KEMET 基美）`4.7µF/63V film（±5%，P=22.5mm）` | MAP C3775356 不在系统库；保留原符号占位；PCB 阶段换 P=22.5 封装 |
| C2、C3 | C150382（PXB100V220UF16*25，220µF/100V 16×25 P7.5） | `C5178523` / NXA100V220M16*20 LO（SAMYOUNG 三莹）`220µF/100V 105℃ 高频低阻电解` | MAP C5178523 不在系统库；用同规格系统库符号占位（避免旧 C99 符号名）；PCB 阶段锁实封装 |
| L1 | C17442802（CDRR157NP-221MC） | `自绕（外购磁材）` / 占位（自绕 T106-26 49T/0.8mm）`220µH/Isat≥2A/DCR≤0.15Ω（自绕 T106-26 49T 0.8mm）` | 自绕磁件：保留占位符号；严禁按占位料号采购 |
| L2 | C186779（AIAP-03-102K） | `自绕（外购磁材）` / 占位（自绕 T157-26 98T/1.2mm）`1mH/Isat≥2.5A/DCR≤0.30Ω（自绕 T157-26 98T 1.2mm）` | 同上 |
| L3 | C723860（LGA0410-222KP52E） | `自绕（外购磁材）` / 占位（自绕 T157-26 145T/1.2mm）`2.2mH/Isat≥1.5A/DCR≤0.35Ω（自绕 T157-26 145T 1.2mm）` | 同上 |
| T1 | C9900292356（EE19-600:600-3+3） | `自绕（外购磁材）` / 占位（自绕 EE30/15/7 PC40+卧式骨架 5+5/6+6，20:20 0.6mm）`EE30/PC40 20:20 0.6mm（自绕）` | 同上；PCB 阶段改 EE30 卧式骨架 |

## 4. 导出与校验结果（v1.5，全部为真实客户端导出）

| 项 | 结果 |
| --- | --- |
| Protel2 网表 | `Netlist_main_power.net`（178,770 B）—— **137 器件 / 73 网络 / 356 个引脚连接**；网络拓扑与 v1.4 语义等价（见 §5） |
| 连通性校验 `verify_main.py` | `verify_main.json`：**pass: true**；**63/63** 手写关键网精确匹配（新增 LED10_A/LED11_A；TVS1/D10/D11 引脚号按新符号更新）；与生成器意图 73 网 **0 差异**；`components=137`、`nets_total=73`、`pin_connections=356`；`bom15_lcsc_match=137`、`bom15_lcsc_mismatch=[]`、`legacy_c99_hits=[]`、`problems=[]`；无单脚网 |
| 原理图 DRC | **0 error / 5 warning**（`drc_summary.json`）：`ATTRMATCHCODE` 4 组（30+30+30+7=97 个系统库器件的 Value/目录属性差异，不影响网表）；`CHECKFLOATPIN` 1 组 29 脚（有意 NC：T1-2/5、J3-1/2、U1 未用 IO 16、U5/U6/U7/U8 未用脚）；无 `NETOBJECTONGRID`、无 `SHOWDANDLING` |
| SVG（E6-08） | `Schematic_main_power_<页>.svg` ×4 独立文件（197,851 / 210,905 / 141,596 / 239,760 B）；`verify_main.py` 直接读取这 4 个文件检查（不依赖 zip）；**`Schematic_main_power_svg.zip` 已删除** |
| BOM | `BOM_main_power.csv` 由真实网表解析：**59 行**；`bom_crosscheck.csv` 对照 **BOM_v1.5.csv**：`exact_lcsc=133`、`placeholder_lcsc=4`（L1/L2/L3/T1 自绕）、`substitute=0`、`not_in_bom=0` |
| LCSC 对账 | `sync_lcsc_from_map.py` → `lcsc_sync_report.json`：137/137 LCSC/MPN/Value 与 MAP v1.5 一致（TVS6 Value 按指定文本覆盖）、`pass=true` |
| 重新打开仓库工程 | `reopen_report.json`：`pageOpen=true`、4 页名正确、`desCount=137`、`netCount=73`、DRC `5 warn / 0 error` |
| 生成报告 | `gen_report.json`：`partCount=137`、`wireCount=356`、`labelCount=356`、`errorCount=0`、`collisionCount=0`、`lcsc_sync` 如上；栅格 `alignedParts=136`、`shiftedParts=13`、`partialParts=[Q9]` |

## 5. 网表 diff 证明（v1.4 → v1.5，`netlist_diff_v14_v15.json`）

- 运行 `python tools/eda/main_power/diff_netlist_versions.py 00f5992`：器件 **137→137**、网络 **73→73**、连接脚 **356→356**，无增删器件/网络。
- **raw 引脚号 diff = 5 个网络**，全部来自 3 个换料器件的库符号引脚号互换（电气方向不变）：
  - `TVS1`：v1.4 C356769（1=A/2=K）→ v1.5 C178227（1=C/2=A；C≡K 阴极）；`TVS1-1[C]=VIN_F, TVS1-2[A]=PGND`（v1.4 为 TVS1-2=K→VIN_F、TVS1-1=A→PGND）。
  - `D10`/`D11`：v1.4 旧库件 1=K/2=A → v1.5 KT-0805R/G 1=A/2=K；`D10-1[A]=LED10_A, D10-2[K]=GND`、`D11-1[A]=LED11_A, D11-2[K]=GND`（方向不变）。
- **语义 diff（按引脚名、C/K 归一）= 0 个网络**：`semantic_net_diff=[]`、`semantic_equal=true` ⇒ 除 TVS6 值/型号及上述符号脚号外，连接关系零变化。

## 6. 复现命令（相对仓库根 `<repo>`，`$CLI` 为 lceda-pro 可执行文件）

```bash
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"   # 本机示例，可按环境覆盖
WORKSPACE_PROJECT="${WORKSPACE_PROJECT:-D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated}"
# 0) 创建工程（在任一已打开会话中）
"$CLI" invoke --session <anySessionId> --code-file tools/eda/main_power/create_project.js --timeout 60000
# 1) 打开新建工程（返回 sessionId）
"$CLI" open --path "$WORKSPACE_PROJECT/MainPower_24V_Isolated.eprj3" --headless true
# 2) 生成（清空旧图 → 4 页 → 137 器件 → 356 导线 + 356 标签）
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
# 3) 导出网表 / DRC / SVG 临时包
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
# 4) 解出 4 个独立 SVG 并删除临时 zip（交付目录不留 zip）
python tools/eda/main_power/extract_svgs.py
# 5) 同步工程进仓库
rm -rf hardware/eda/main_power/MainPower_24V_Isolated && cp -r "$WORKSPACE_PROJECT" hardware/eda/main_power/MainPower_24V_Isolated
# 6) 校验 + LCSC 对账 + 网表 diff
python tools/eda/main_power/verify_main.py
python tools/eda/main_power/sync_lcsc_from_map.py
python tools/eda/main_power/diff_netlist_versions.py 00f5992
# 7)（可选）仓库内工程重新打开验证（新 session）
"$CLI" open --path "hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <newSid> --code-file tools/eda/main_power/reopen_check.js --timeout 90000 > tools/eda/main_power/reopen_report.json
```

脚本说明见 `tools/eda/main_power/README.md`。

## 7. 文件清单

- `MainPower_24V_Isolated/`：可被嘉立创 EDA 专业版打开的文件夹工程（`.eprj3` + `sch/Schematic_main_power/*.esch2` ×4 + `pcb/` + `panel/`）
- `Netlist_main_power.net`、`Schematic_main_power_<页>.svg` ×4（**无 zip**）、`drc_summary.json`
- `BOM_main_power.csv`、`bom_crosscheck.csv`、`verify_main.json`、`lcsc_sync_report.json`、`netlist_diff_v14_v15.json`
- 脚本与原始报告：`tools/eda/main_power/`（`gen_main_power.js`、`gen_report.json`、`export_main_power.js`、`export_report.json`、`extract_svgs.py`、`verify_main.py`、`sync_lcsc_from_map.py`、`diff_netlist_versions.py`、`compare_netlists.py`、`create_project.js`、`reopen_check.js`、`reopen_report.json`）

## 8. 残余问题 / 下一步（PCB 阶段）

1. **4 个 MAP LCSC 不在客户端系统库**（F1 C142702、C_DC×2 C3775356、TVS6 C49242706、C2/C3 C5178523）：已按 §3 用原符号/同规格系统库符号占位并全量对齐属性（Supplier/LCSC/MPN/Value 为 MAP 值）；PCB 阶段须按 MAP/BOM v1.5 锁实封装（F1 5×20 管+座 C206887、C_DC P=22.5、TVS6 SMA、C2/C3 D16×20 P7.5）。
2. **自绕磁件 L1/L2/L3/T1**：保留占位符号，Value/MPN 按 BOM v1.5 标自绕规格（T106-26 49T/0.8mm、T157-26 98T/1.2mm、T157-26 145T/1.2mm、EE30/PC40 20:20 0.6mm）；Supplier/LCSC=“自绕（外购磁材）”，严禁按占位符号采购。
3. **DRC 剩余 5 warn**：4 组 `ATTRMATCHCODE`（97 件，Value/属性按 MAP 对齐后与库目录标签不同）+ 1 组 `CHECKFLOATPIN`（29 个有意 NC 脚，含 J3-1/2）；0 error、无 `NETOBJECTONGRID`、无单脚网。
4. **TVS1/D10/D11 引脚号互换**：新库符号引脚号与 v1.4 相反（方向已按引脚名核对正确）；PCB 阶段封装焊盘须按新符号 pin 定义核对（见 §5）。
5. **无 PCB**：`pcb/PCB1.epcb2` 为空板，布局布线/Gerber 属 PCB 阶段；BOM v1.5 结构/辅材/PCB 不在本 EDA 目录范围内。
