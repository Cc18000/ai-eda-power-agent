# 主电源原理图 · 24V 隔离宽输出数控电源（v1.6 / ECO-007，嘉立创 EDA CLI 实测）

> 用**真实嘉立创 EDA 专业版 CLI**（`$CLI`，本机示例 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`，JLCEDA Pro 4.1.128，`HALF_OFFLINE`）生成、导出并校验。所有器件均来自客户端**系统库**（`lib_Device.getByLcscIds` 解析，无手写符号），所有导线/网络标签/器件均为真实 Source 记录；未手改 `.eprj3`。v1.6 按 **ECO-007（E7-01 TVS6 改 SMAJ26A / E7-02 F2 位置回退恢复 VOUT_TERM / E7-05 U8 第二路硬件 Vout OVP（R10/R11 + OVP_REF）/ MAP v1.6 全量同步）** 修订并重生成。

## 1. 实测环境与工程

- 日期：2026-12-18 v1；v2 栅格对齐；2026-12-19 v1.4/ECO-005（137/73/356）；v1.5/ECO-006（137/73/356，LCSC v1.5）；**2026-12-19 v1.6/ECO-007 重生成**（**139 器件 / 74 网络 / 361 引脚连接**）。
- 生成工作区工程：客户端工作区 `projects/MainPower_24V_Isolated/`，复制到本目录 `MainPower_24V_Isolated/`（`.eprj3` + `sch/` ×4 + `pcb/` + `panel/`）。
- 工程结构：1 个原理图 `Schematic_main_power`，**4 张图页**（同名网络标签跨页互连）。仓库内 `.eprj3` 新 session 重新打开验证（`tools/eda/main_power/reopen_report.json`）：`pageOpen: true`，4 页名正确，**139 器件 / 74 网**，DRC **5 warn / 0 error** 与生成一致。

## 2. ECO-007 变更落位（v1.5 → v1.6，以最终网表为准）

| ID | 项 | v1.6 实测（真实网表） |
| --- | --- | --- |
| E7-01 | TVS6 | 由 1SMA4752A 齐纳改为 **SMAJ26A 单向 TVS**：MAP `C283898` **在客户端系统库可命中**（`SMAJ26A_C283898`，SMA 2P，MPN `SMAJ26A（DOWO 东沃）`），直接换真实库件（不再占位）；`SupplierPart/LCSC=C283898`，`Value=SMAJ26A 26V TVS`；库件通用引脚名 1/2，按 LCSC 单向 TVS 符号约定 **pin1=阴极 K→`VIN_U9`、pin2=阳极 A→`PGND`**（与 TVS2–TVS5 的 1=K/2=A 同向）；`VIN_U9={R9-2,U9-1,TVS6-1,C_A1-1}` 不变 |
| E7-02 | F2 位置回退 | 恢复 `VOUT_TERM`、**删除 `VOUT_PRE`**：**`VOUT_F`={L3-2,C3-1,C3B-1,C3C-1,C3D-1,Rsh-1,U7-8(IN+)}**；**`VOUT`={Rsh-2,U7-1(IN−),R1-1,R5-1,F2-1}**；**`VOUT_TERM`={F2-2,J2-1}**；F2 料号/型号保持 `2920L200/60GR`（`C49326266`，`F2920`）；反馈点在 F2 之前，PTC 脱扣不破坏电压环 |
| E7-05 | 硬件 Vout OVP（U8 第二路） | 新增 **R10=`1.74kΩ ±1% 0805`（C17395，0805W8F1741T5E，`3V3→OVP_REF`）**、**R11=`10kΩ ±1% 0805`（C17414，0805W8F1002T5E，`OVP_REF→GND`）**；新网 **`OVP_REF`={R10-2,R11-1,U8-6(2IN−)}**；`U8-5(2IN+)` 由 GND 改接 **`VOUT_ADC`**（`VOUT_ADC`={RS1-2,C31-1,U1-25,U8-5}）；`U8-7(2OUT)` 由 NC 改接 **`BKIN`**（与 U8-1、R_OCP-2、C_BKIN-1、PB12/PB13 线与，`BKIN`={U8-1,U8-7,R_OCP-2,C_BKIN-1,U1-1,U1-2}）；`U8-6` 不再在 GND，`U8-5` 不再在 GND，`R11-2` 在 GND，`R10-1` 在 3V3；U8-7 不再是 NC（NC 29→**28** 脚） |
| MAP v1.6 | 全量料号/属性同步 | `LCSC_MAP_v1.6.json` **139 位号**逐位号对齐：SupplierPart(LCSC) 与 BOM v1.6 **139/139 一致**（`bom_crosscheck.csv`：`exact_lcsc=135`、`placeholder_lcsc=4` 自绕、`substitute=0`、`not_in_bom=0`）；`lcsc_sync={source:MAP v1.6, total:139, matched:114, replaced_from_lib:16, placeholder:9, diff:[]}`；无 `C99xxxx`/旧料残留 |

### 关键网络表（74 网完整清单见 `verify_main.json` `nets`）

`VIN`(J1-1,F1-1) → `VIN_F`(F1-2,TVS1-1,Q7-2) → `VIN_PROT`(Q7-3,D12-1,Q1-2,Q3-2,TVS2-1,TVS4-1,C0-1,C0B-1,C8-1,C_A7-1,R9-1,PS1-1) → `VIN_U9`(R9-2,U9-1,TVS6-1,C_A1-1) → `12V_PRI`；`SW_A`(Q1-3,Q2-2,TVS2-2,TVS3-1,U2-6,C4-2,RGS1-2,C_DC1-1,C_DC2-1,R_DC-2) → `T1_P`(C_DC1-2,C_DC2-2,R_DC-1,T1-1)；`SEC_A/B` → `RECT_P`(D1-1,D2-1,NTC1-1,Q8-3,RQ8GS-2,D13-1) → `V_NTC` → `VBUS` → `VBOOST` → `SW_BUCK` → **`VOUT_F`(L3-2,C3-1,C3B-1,C3C-1,C3D-1,Rsh-1,U7-8)** → Rsh → **`VOUT`(Rsh-2,U7-1,R1-1,R5-1,F2-1)** → **`VOUT_TERM`(F2-2,J2-1)**；`OVP_REF`(R10-2,R11-1,U8-6)；`VOUT_ADC`(RS1-2,C31-1,U1-25,U8-5)；`BKIN`(U8-1,U8-7,R_OCP-2,C_BKIN-1,U1-1,U1-2)。跨隔离带仅 T1、PS1、U4；`PGND`(27 脚) 与 `GND`(66 脚) 完全分开；无单脚网（J3-1/J3-2 有意 NC，在 28 个 NC 脚内）。

## 3. 器件库对齐 LCSC_MAP v1.6 结果

- `gen_report.json` 的 `lcsc_sync`：`{source:'hardware/bom/LCSC_MAP_v1.6.json', map_version:'v1.6', total:139, matched:114, replaced_from_lib:16, placeholder:9, diff:[]}`；`sync_lcsc_from_map.py` → `lcsc_sync_report.json`：`lcsc_mismatch=[]、mpn_mismatch=[]、value_mismatch=[]、bom16_mismatch=[]、c99_hits_in_bom_main=[]、pass=true`（TVS6 Value 按指定文本 `SMAJ26A 26V TVS` 覆盖 MAP 文案）。
- `BOM_main_power.csv`：**61 行**；`SupplierPart(LCSC)` 与 `BOM_v1.6.csv` 逐位号 **139/139 一致**（135 个真实 LCSC + 4 个自绕占位字符串“自绕（外购磁材）”）；`bom_crosscheck.csv` 已对 BOM v1.6 生成。
- **新增/换料**：`R10` `C17395` `0805W8F1741T5E`（1.74kΩ ±1% 0805）；`R11` `C17414` `0805W8F1002T5E_C17414`（10kΩ ±1% 0805）；`TVS6` `C283898` `SMAJ26A_C283898`（SMA，Value `SMAJ26A 26V TVS`）；`F2` 仍 `C49326266` `2920L200/60GR`（`F2920`）；`C_DC1/2` `C3775356`（符号占位 `C3767651`）；`C8` `C89632` `CL31B106KBHNNNE`；`J1/J2` `C430457` `DB2EVC-5.08-2P-BK`；`C2/C3` `C5178523`（符号占位 `C150382`）；`Q7/Q8` `C400894` `AOD4185_C400894`；`TVS1` `C178227` `SMBJ28A_C178227`；其余同 v1.5。
- **占位白名单（9 位，`lcsc_sync.placeholder`）**：
  - 系统库无 MAP LCSC（5 位，属性写真实 LCSC）：`F1`（占位符号 C3165649 0251002.MXL；MAP C142702 0218002.MXP，PCB 换 5×20 管+座 C206887）；`C_DC1/C_DC2`（占位符号 C3767651 TDK P=15；MAP C3775356 KEMET R60，PCB 换 P=22.5）；`C2/C3`（占位符号 C150382 PXB100V220UF16*25；MAP C5178523，PCB 锁实封装）。
  - 自绕磁件（4 位，Supplier/LCSC=`自绕（外购磁材）`）：`L1`（占位符号 C17442802，Value `220µH/Isat≥2A/DCR≤0.15Ω（自绕 T106-26 49T 0.8mm）`）、`L2`（占位符号 C186779，`1mH/Isat≥2.5A/DCR≤0.30Ω（自绕 T157-26 98T 1.2mm）`）、`L3`（占位符号 C723860，`2.2mH/Isat≥1.5A/DCR≤0.35Ω（自绕 T157-26 145T 1.2mm）`）、`T1`（占位符号 C9900292356 EE19-600:600-3+3，`EE30/PC40 20:20 0.6mm（自绕）`）；严禁按占位料号采购。
- **TVS6 说明**：本轮 `C283898` 在客户端系统库可命中，已直接替换真实库件（v1.5 的 `C48580927` 占位取消，占位由 10→9）；符号引脚名为 `1/2`（无 K/A 文本），按库符号方向 pin1 左=阴极、pin2 右=阳极接线，与 TVS2–TVS5 的 1=K/2=A 一致；PCB 阶段按 SMAJ26A 实物焊盘（SMA/DO-214AC，阴极端对应 pin1）复核。

## 4. 导出与校验结果（v1.6，全部为真实 CLI 导出）

| 项 | 结果 |
| --- | --- |
| Protel2 网表 | `Netlist_main_power.net`（181,862 B）—— **139 器件 / 74 网络 / 361 引脚连接**；无单脚网；NC 28 脚（T1-2/5、J3-1/2、U1 未用 IO 16、U5/U6/U7 未用脚；U8-7 已接 BKIN） |
| 连通性校验 `verify_main.py` | `verify_main.json`：**pass: true**；**64/64** 手写关键网精确匹配（含 `VOUT_F/VOUT/VOUT_TERM/OVP_REF/VOUT_ADC/BKIN/VIN_U9` 更新；`VOUT_PRE` 已删）；与生成器意图 74 网 **0 差异**；`components=139`、`nets_total=74`、`pin_connections=361`；`bom16_lcsc_match=139`、`bom16_lcsc_mismatch=[]`、`legacy_c99_hits=[]`、`problems=[]` |
| 原理图 DRC | **0 error / 5 warning**（`drc_summary.json`）：`ATTRMATCHCODE` 4 组（30+30+30+6=96 个系统库器件 Value/目录属性差异，不影响网表）；`CHECKFLOATPIN` 1 组 28 脚（有意 NC 脚）；无 `NETOBJECTONGRID`、无 `SHOWDANDLING` |
| SVG（E6-08 保持） | 4 个独立 `Schematic_main_power_<页>.svg`（197,801 / 210,865 / 141,420 / 245,219 B）；`verify_main.py` 直接读取 4 个独立文件检查；**交付目录无 zip**（`export_main_power.js` 仅把 zip 暂存 `tools/eda/main_power/logs/svg_bundle_tmp.zip`，`extract_svgs.py` 解出后删除） |
| BOM | `BOM_main_power.csv` **61 行**；`bom_crosscheck.csv` 对 `BOM_v1.6.csv`：`exact_lcsc=135`、`placeholder_lcsc=4`、`exact_mpn=0`、`substitute=0`、`not_in_bom=0` |
| LCSC 对账 | `sync_lcsc_from_map.py` → `lcsc_sync_report.json`：`pass=true`，139/139 LCSC/MPN/Value 与 MAP v1.6 一致（TVS6 Value 指定覆盖），无 C99 |
| 重新打开仓库工程 | `reopen_report.json`：`pageOpen=true`，4 页名正确，`desCount=139`、`netCount=74`、DRC `5 warn / 0 error` |
| 生成报告 | `gen_report.json`：`partCount=139`、`wireCount=361`、`labelCount=361`、`errorCount=0`、`collisionCount=0`、`lcsc_sync` 如上；栅格 `alignedParts=138`、`shiftedParts=13`、`partialParts=[Q9]` |

## 5. 网表 diff 证明（v1.5 → v1.6，`netlist_diff_v15_v16.json`）

- 运行 `python tools/eda/main_power/diff_eco007.py 06e23b8`（v1.5 commit）：`pass=true`、`eco007_connectivity_proof=true`。
- 器件 137→139（仅新增 **R10、R11**，无删除）；网络 73→74（删除 `VOUT_PRE`，新增 `OVP_REF`、`VOUT_TERM`）；连接脚 356→**361**（R10/R11 各 2 脚 + U8-7 1 脚）。
- 实际网络成员变化**精确等于** ECO-007：`VOUT_F` −F2-2 +C3-1/C3B-1/C3C-1/C3D-1/L3-2；`VOUT` −J2-1 +F2-1；`VOUT_TERM` +F2-2/J2-1；`OVP_REF` +R10-2/R11-1/U8-6；`VOUT_ADC` +U8-5；`BKIN` +U8-7；`3V3` +R10-1；`GND` −U8-5/U8-6 +R11-2；`VOUT_PRE` 删除；**其余 65 网逐脚不变**。逐位号 pin→net 变化的位号仅为 `C3,C3B,C3C,C3D,F2,J2,L3,R10,R11,U8`；LCSC/PartType 变化仅 `TVS6`（C49242706→C283898）。
- 属性文本同步（非连接变化）：`value_changes` 14 位、`mpn_changes` 6 位（MAP v1.6 Value/MPN 文案：TVS6、TVS2–5 文案、D12/D13、F1、J1/J2、L4、Q7/Q8、C8）。

## 6. 复现命令（相对仓库根 `<repo>`，`$CLI` 为 lceda-pro 可执行文件）

```bash
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"   # 本机示例，可按环境覆盖
WORKSPACE_PROJECT="${WORKSPACE_PROJECT:-D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated}"
# 0) 创建工程（在任一已打开会话中）
"$CLI" invoke --session <anySessionId> --code-file tools/eda/main_power/create_project.js --timeout 60000
# 1) 打开新建工程（返回 sessionId）
"$CLI" open --path "$WORKSPACE_PROJECT/MainPower_24V_Isolated.eprj3" --headless true
# 2) 生成（清空旧图 → 4 页 → 139 器件 → 361 导线 + 361 标签）
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
# 3) 导出网表 / DRC / SVG 临时包
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
# 4) 解出 4 个独立 SVG 并删除临时 zip
python tools/eda/main_power/extract_svgs.py
# 5) 同步工程进仓库
rm -rf hardware/eda/main_power/MainPower_24V_Isolated && cp -r "$WORKSPACE_PROJECT" hardware/eda/main_power/MainPower_24V_Isolated
# 6) 校验 + LCSC 对账 + ECO-007 diff 证明
python tools/eda/main_power/verify_main.py
python tools/eda/main_power/sync_lcsc_from_map.py
python tools/eda/main_power/diff_eco007.py 06e23b8
# 7)（可选）仓库内工程重新打开验证（新 session）
"$CLI" open --path "hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <newSid> --code-file tools/eda/main_power/reopen_check.js --timeout 90000 > tools/eda/main_power/reopen_report.json
```

脚本说明见 `tools/eda/main_power/README.md`。

## 7. 文件清单

- `MainPower_24V_Isolated/`：可被嘉立创 EDA 专业版打开的文件夹工程（`.eprj3` + `sch/Schematic_main_power/*.esch2` ×4 + `pcb/` + `panel/`）
- `Netlist_main_power.net`、`Schematic_main_power_<页>.svg` ×4（**无 zip**）、`drc_summary.json`
- `BOM_main_power.csv`、`bom_crosscheck.csv`、`verify_main.json`、`lcsc_sync_report.json`、`netlist_diff_v15_v16.json`
- 脚本与原始报告：`tools/eda/main_power/`（`gen_main_power.js`、`gen_report.json`、`export_main_power.js`、`export_report.json`、`extract_svgs.py`、`verify_main.py`、`sync_lcsc_from_map.py`、`diff_eco007.py`、`create_project.js`、`reopen_check.js`、`reopen_report.json`）

## 8. 残余问题 / 下一步（PCB 阶段）

1. **占位 9 位**：系统库无 MAP LCSC 的 `F1`(C142702，5×20 管+座 C206887)、`C_DC1/C_DC2`(C3775356，P=22.5 封装)、`C2/C3`(C5178523，D16×20 P7.5 封装) 保留/借用符号占位，SupplierPart/LCSC/MPN/Value 已按 MAP v1.6；自绕 `L1/L2/L3/T1` 保留占位符号 + 自绕规格 Value/MPN，供应商=`自绕（外购磁材）`。PCB 阶段须按 BOM v1.6 锁实封装，严禁按占位符号采购。
2. **TVS6 引脚方向**：C283898 库件引脚文本为 1/2；按 LCSC 单向 TVS 符号方向（pin1=阴极→VIN_U9，pin2=阳极→PGND）接线；PCB/装配按 SMA 实物阴极色带与焊盘 1 对应复核。
3. **DRC 剩余 5 warn**：4 组 `ATTRMATCHCODE`（96 件，MAP Value/属性与库目录标签差异）+ 1 组 `CHECKFLOATPIN`（28 个有意 NC 脚：T1-2/5、J3-1/2、U1/U5/U6/U7 未用脚）；0 error、无 `NETOBJECTONGRID`、无单脚网。
4. **无 PCB / 结构辅材**：`pcb/PCB1.epcb2` 为空板；板框 160×110（E7-06）、BOM v1.6 结构/辅材/PCB 计数不在本 EDA 目录范围。
5. **F2 位置回退后 PTC 压降**：位于反馈环外，由固件 0.10Ω 补偿（E7-03/§1.1 残差口径）；本目录只保证网络/器件位置按 E7-02 落地。

## 渲染预览（PNG，由 4 页 SVG 无头渲染，仅供快速查看）

| 页 | 文件 |
|---|---|
| 01 输入保护+逆变+T1 | `preview/01_Input_Inv_T1.png` |
| 02 整流+LC+Boost+Buck+输出 | `preview/02_Rect_Boost_Buck_Out.png` |
| 03 辅助电源（78M12/78M05/U4/PS1/U11） | `preview/03_Aux_Isolated_Power.png` |
| 04 采样/保护/MCU/接口 | `preview/04_Sense_Protect_MCU.png` |

说明：图纸为 **Source API 程序化生成** 的“引脚短引线 + 网络标签”紧凑风格（电气连接/网表/DRC 为准），模块未加框线与文字注释，版面留白较多且个别器件靠近标题栏；属于可读性待美化项（不影响网表/BOM/下单），如需“工业图纸版式”另立图纸美化变更并复跑 verify/DRC。
