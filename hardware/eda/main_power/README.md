# 主电源原理图 · 24V 隔离宽输出数控电源（**v1.7 / ECO-009 图纸规范化**，嘉立创 EDA CLI 实测）

> 用**真实嘉立创 EDA 专业版 CLI**（`$CLI`，本机示例 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`，JLCEDA Pro 4.1.128，`HALF_OFFLINE`）生成、导出并校验。所有器件来自客户端**系统库**（`lib_Device.getByLcscIds` 解析，无手写符号），所有导线/网络标签/网络符号/模块框/文字均为真实 Source 记录；未手改 `.eprj3`。
>
> **v1.7（ECO-009，SCHEMA-V17）只做图纸规范化**：把 v1.6 的 4 页“密排 stub + 网络标签”重排为 **10 页正式图纸**（`00_Block_Diagram` 封面/系统框图 + `01`–`09` 内容页），每页加**模块细线框 + 中文标题 + 注释**，电源/地网络改用**网络符号**（POWER / GROUND / PROTECT_GROUND）。**电气拓扑 0 改动**：139 器件 / 74 网 / 361 引脚连接、NETS 映射、器件 Value/MPN/LCSC 属性与 v1.6（ECO-007，tag `order-ready-v1.6`）**逐项一致**；网表逐网络等价证明见 `netlist_diff_v16_v17.json`。BOM/参数不变（`BOM_main_power.csv` 61 行、LCSC 139/139）。

## 1. 实测环境与工程

- 日期：2026-12-18 v1/v2；2026-12-19 v1.4/ECO-005、v1.5/ECO-006、v1.6/ECO-007（139/74/361）；**2026-12-19 v1.7/ECO-009 图纸规范化重生成（10 页，139 器件 / 74 网络 / 361 引脚连接，电气同 v1.6）**。
- 生成工作区工程：客户端工作区 `projects/MainPower_24V_Isolated/`，同步到本目录 `MainPower_24V_Isolated/`（`.eprj3` + `sch/Schematic_main_power/` ×10 页 `.esch2` + `.ecfg` + `pcb/` + `panel/`）。
- 工程结构：1 个原理图 `Schematic_main_power`，**10 张图页**（同名网络标签/网络符号跨页互连）。仓库内 `.eprj3` 用新 session 重新打开验证（`tools/eda/main_power/reopen_report.json`）：`pageOpen: true`、`pageCount: 10`、10 页名正确、**139 器件 / 74 网**、DRC **5 warn / 0 error** 与生成一致（10 页源文件 5.5 MB，重开需等加载完成，`reopen_check.js` 已改为轮询等待）。

## 2. v1.7 分页与模块（严格按 SCHEMA-V17 分组，不重不漏 139 个位号）

| 页（pageName） | 器件数 | 模块（框） | 器件清单 |
| --- | --- | --- | --- |
| `00_Block_Diagram` | 0 | 封面 + 系统框图（主功率链 8 框 + 辅助/隔离、采样/保护、MCU/HMI、页清单 4 框 + 页脚版本/自检） | —（无器件、无电气连接） |
| `01_Input_Protection` | 10 | A 输入接口与防反接/过压保护；B 输入储能/去耦 | J1,F1,TVS1,Q7,D12,RQ7G,C0,C0B,C8,C_A7 |
| `02_FullBridge_Power` | 15 | A 全桥功率级；B 隔直与隔直/泄放电阻 | Q1–Q4,TVS2–TVS5,RGS1–RGS4,C_DC1,C_DC2,R_DC |
| `03_GateDriver_IR2104` | 14 | A 桥臂驱动（U2）；B 桥臂驱动（U3） | U2,U3,RSD1,RSD2,RIN1,RIN2,RG1–RG4,C4,C5,D7,D8 |
| `04_Transformer_Rectifier_LC` | 18 | A 隔离变压器与副边全桥整流；B 预充限流与旁路；C LC 滤波与 Vbus 采样 | T1,D1–D4,NTC1,Q8,D13,RQ8GS,Q9,RQ9G,RQ9PD,L1,C1,R2,R7,RS2,C32 |
| `05_Boost_Stage` | 15 | A Boost 控制/驱动；B Boost 功率级；C Vboost 采样 | U6,RBP1,R4,C2,C2B,C_DEC_U6,Q5,RG5,RGS5,L2,D5,R3,R8,RS3,C33 |
| `06_Buck_Stage` | 18 | A Buck 高边驱动；B Buck 功率级；C 输出电容/保护/接口 | U5,RSD3,RIN3,C6,D9,C_DEC_U5,RG6,RGS6,Q6,L3,D6,C3,C3B,C3C,C3D,F2,J2,R5 |
| `07_Sense_Protection` | 17 | A 输出电流采样；B Vout 反馈分压；C 硬件 OCP/OVP（LM393 双路） | Rsh,U7,C_DEC_U7,C34,RS4,R1,R6,RS1,C31,U8,C_DEC_U8,RP1,C_OCP,R_OCP,C_BKIN,R10,R11 |
| `08_Aux_Power_Isolation` | 19 | A 初级辅助电源与 U9 输入钳位；B 隔离辅助电源；C PWM 数字隔离 | R9,TVS6,C_A1,U9,C_A2,C_A3,U10,C_A4,C_A6,PS1,C_A8,C7,L4,C_A10,U11,C_A11,C_A12,U4,C_A5 |
| `09_MCU_HMI` | 13 | A MCU 核心板（Blue Pill 40P）；B 接口/按键/指示灯 | U1,J3,J4,J5,K1,K2,D10,D11,RL10,RL11,C_D1,C_D2,C_D3 |
| **合计** | **139** | 35 个模块/图示框（含 00 页 12 框） | 10+15+14+18+15+18+17+19+13 = **139** |

### 2.1 版式规范（v1.7）

- **页面**：A4 横向模板（1676×1191）；标题栏（右下 `x≥945, y≤190`）与图框内所有图形/文字保持安全距离（全部内容位于 `x∈[50,1625], y∈[240,1130]` 或 `x<925` 的左下说明区）；页首中文页标题 + 页脚“图纸说明”3 行。
- **模块框**：每个模块一个 `SCH_SourcePrimitiveRectangle` 细线框（黑 1px，无填充）；框内左上为 `A./B./C.` 中文模块标题，其下为 7px 注释行（关键参数/阈值/信号流/ECO 提示）；部分框底部另有“读图/信号通路”说明。
- **坐标**：全部器件按模块手工网格排布（信号流上/左→下/右），锚点与最终引脚均落 10 单位栅格（138 件全对齐；Q9 2N7002 库符号内部混合余数，仅 `1:G` 脚 off-grid，与 v1.6 相同记入 `gen_report.grid.partialParts`）；**`log`：布局已人工调平，Phase-1 网格对齐 `shiftedParts=0`（无 0–9 单位二次平移）**。连接端点碰撞自检 `collisionCount=0`；同名不同网端点 0 冲突。
- **连线/标签**：
  - **电源/地网络符号（137 个）**：`GND→GROUND`（65）、`PGND→PROTECT_GROUND`（27）、`3V3/5V_SEC/5V_PRI/12V_SEC/12V_PRI/12V_RAW→POWER`（45）；网络名与网表一致；stub 默认 20 单位（拥挤的 IC 相邻引脚用 15–140 单位**分长短 stub 扇出**，避免两个符号/标签相叠或不同网极点共线）。
  - **信号网络（224 个 stub+网络标签）**：左侧引脚标签 `mirror=true`（文字向左延展）、右侧/上/下向右延展；上下引脚默认由软件自动竖排；**底部带标签引脚**（Q1/Q3/Q6/Q7/Q8 源极、C4/C5/C6/C_BKIN 下脚，共 9 脚）用**直角拐弯 stub（下 30→右 40）**使标签水平向右，避免竖排文字回压器件；`U5-2 COM`、`C_BKIN-2` 两个 GND 用 `rotation=180` 朝上地符号，避免与相邻电源脚冲突。
  - **相邻电源/地脚的局部退让（5 脚）**：`U7-7(REF1) GND`、`U1-20/+3.3V 3V3`、`U1-38/+3.3V 3V3`、`J3-4 3V3`、`J4-4 5V_SEC` 因上下相邻行距仅 10 单位、网络符号必然与邻脚导线/符号相叠，保留短 stub + 同名网络标签（与符号同网，不影响连接）；其余 137 个电源/地脚全部为网络符号。
- **器件属性显示**：`Value`/`Name` 长文本（MAP 描述全文）经 `updateAttribute(valueVisible:false)` 隐藏（**仅显示开关，属性值不变**，`attrHidden=278`=139×2），图上只显示位号（设计号/顺序不变）；关键参数改写进模块注释。
- **统计**：`wireCount=361`（全部连接脚各 1 条 stub/拐弯导线）、`labelCount=224`、`flagCount=137`、`textCount=224`（页标题+框标题+注释+读图文字）、`rectCount=43`（35 框 + 00 页 8 条连线/分隔细条）。

## 3. 电气未改声明（v1.7）

- `PARTS` 的 `id/lcsc/old/v/mpn/ph` 与 `NETS` 映射表**原样保留**（仅 `p/x/y` 布局字段与 stub/bend 等版式字段变化）；器件顺序/设计号不变。
- 由 `diff_v16_v17.py` 证明（`netlist_diff_v16_v17.json`，基线 `7e84171` = v1.6 order-ready-v1.6）：
  - Protel2 网表：**74 网 / 361 引脚连接 / 139 器件**；逐网络引脚集合**完全一致**（无增删网、无成员变化）；无单脚网；
  - 逐器件属性（Value / Supplier Part(LCSC) / Manufacturer Part / Footprint / PartType / LCSC Part Name / Description 等）**139/139 完全一致**；
  - `gen_report.json` 逐位号 `value/mpn/lcsc/lib_lcsc/name` 与逐脚 `pin:name=net` 同 v1.6；NC 28 脚清单一致。
- **LCSC 对齐（v1.6 口径不变）**：`lcsc_sync={source:MAP v1.6, total:139, matched:114, replaced_from_lib:16, placeholder:9, diff:[]}`；`sync_lcsc_from_map.py` → `lcsc_sync_report.json` `pass=true`（lcsc/mpn/value/bom16 mismatch 均空、无 C99）。
- **占位 9 位（同 v1.6）**：
  - 系统库无 MAP LCSC（5 位，属性写真实 LCSC）：`F1`（占位符号 C3165649 0251002.MXL；MAP C142702 0218002.MXP，PCB 换 5×20 管+座 C206887）；`C_DC1/C_DC2`（占位符号 C3767651 TDK P=15；MAP C3775356 KEMET R60，PCB 换 P=22.5）；`C2/C3`（占位符号 C150382；MAP C5178523，PCB 锁实封装）。
  - 自绕磁件（4 位，Supplier/LCSC=`自绕（外购磁材）`）：`L1`、`L2`、`L3`、`T1`（占位符号不变，Value/属性按 MAP/BOM v1.6；严禁按占位料号采购）。

## 4. 导出与校验结果（v1.7，全部为真实 CLI 导出）

| 项 | 结果 |
| --- | --- |
| 生成报告 `gen_report.json` | 10 页；`partCount=139`、`wireCount=361`、`labelCount=224`、`flagCount=137`、`textCount=224`、`rectCount=43`、`attrHidden=278`；`errorCount=0`、`collisionCount=0`、`warnings=[]`；`ncPins=28`；栅格 `alignedParts=138`、`shiftedParts=0`、`partialParts=[Q9(1; offgrid 1:G)]` |
| Protel2 网表 `Netlist_main_power.net` | 181,862 B（CRLF）—— **139 器件 / 74 网络 / 361 引脚连接**；无单脚网；NC 28 脚（T1-2/5、J3-1/2、U1 未用 IO 16、U5/U6/U7 未用脚） |
| 连通性校验 `verify_main.py` | `verify_main.json`：**pass: true**；**64/64** 手写关键网精确匹配；与生成器意图 74 网 0 差异；`components=139`、`nets_total=74`、`pin_connections=361`；`bom16_lcsc_match=139`、`bom16_lcsc_mismatch=[]`、`legacy_c99_hits=[]`、`problems=[]`；**10 个独立 SVG** 存在且非空（`pages` = 00…09） |
| 原理图 DRC | **0 error / 5 warning**（`drc_summary.json`，与 v1.6 完全一致）：`ATTRMATCHCODE` 4 组（30+30+30+6=**96 件**，系统库器件属性与目录标签差异）；`CHECKFLOATPIN` 1 组 **28 脚**（有意 NC 脚）。**无新增告警**：文本/矩形/网络符号均未引入 `NETOBJECTONGRID`/`SHOWDANDLING`/其它告警；无 `NETOBJECTONGRID`、无 `SHOWDANDLING` |
| 网表等价证明 `diff_v16_v17.py` | `netlist_diff_v16_v17.json`：**pass=true**（nets_identical / components_identical / generator attrs+pins identical / NC identical 全 true；v1.6↔v1.7 均 139/74/361） |
| 历史证明 `diff_eco007.py 06e23b8` | 仍 `pass=true`、`eco007_connectivity_proof=true`（v1.5→当前网表的连通性差异仍精确等于 ECO-007；v1.7 未引入额外变化） |
| SVG | 10 个独立 `Schematic_main_power_<页>.svg`（00…09，81,056 / 95,109 / 109,436 / 125,132 / 121,118 / 118,130 / 137,932 / 136,668 / 149,778 / 172,710 B）；**交付目录无 zip**（`export_main_power.js` 仅把 zip 暂存 `tools/eda/main_power/logs/svg_bundle_tmp.zip`，`extract_svgs.py` 解出后删除） |
| BOM | `BOM_main_power.csv` **61 行**（由网表解析，同 v1.6）；`bom_crosscheck.csv` 对 `BOM_v1.6.csv`：`exact_lcsc=135`、`placeholder_lcsc=4`、`exact_mpn=0`、`substitute=0`、`not_in_bom=0`（`tools/bom/gen_bom.py` 运行后 BOM 无变化） |
| 重新打开仓库工程 | `tools/eda/main_power/reopen_report.json`：`pageOpen=true`、`pageCount=10`、10 页名正确、`desCount=139`、`netCount=74`、DRC `5 warn / 0 error`、`loadWaitMs=782` |
| 全量回归 | `bash tools/test/run_all.sh` → **ALL_PASS**（BOM v1.2–v1.6 自检、固件 431、pcb_place 14、pcb 探针 29、sim、calc、规则、Skill 全过）；日志 `.workbuddy/overnight/schema_v17_tests.log`、`tools/test/last_run.log` |

## 5. 复现命令（相对仓库根 `<repo>`，`$CLI` 为 lceda-pro 可执行文件）

```bash
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"   # 本机示例，可按环境覆盖
WORKSPACE_PROJECT="${WORKSPACE_PROJECT:-D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated}"
# 0) 创建工程（在任一已打开会话中）
"$CLI" invoke --session <anySessionId> --code-file tools/eda/main_power/create_project.js --timeout 60000
# 1) 打开新建工程（返回 sessionId）
"$CLI" open --path "$WORKSPACE_PROJECT/MainPower_24V_Isolated.eprj3" --headless true
# 2) 生成（清空旧图 → 10 页 → 模块框/注释 → 139 器件 → 361 导线 + 137 网络符号 + 224 网络标签 → 隐藏 Value/Name 长文本）
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
# 3) 导出网表 / DRC / SVG 临时包
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
# 4) 解出 10 个独立 SVG 并删除临时 zip（交付目录不留 zip）
python tools/eda/main_power/extract_svgs.py
# 5) 同步工程进仓库（覆盖 MainPower_24V_Isolated/：.eprj3 + sch/Schematic_main_power/*.esch2 ×10 + .ecfg）
#    注意：先关闭指向仓库工程的旧 EDA 会话，避免文件被占用/回写
rm -rf hardware/eda/main_power/MainPower_24V_Isolated && cp -r "$WORKSPACE_PROJECT" hardware/eda/main_power/MainPower_24V_Isolated
# 6) 预览 PNG（10 页，1676×1191，无头 Edge 渲染 SVG）
for f in hardware/eda/main_power/Schematic_main_power_0*.svg; do b=$(basename "$f" .svg); pg=${b#Schematic_main_power_}; \
  "/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" --headless=new --disable-gpu --hide-scrollbars --window-size=1676,1191 --force-device-scale-factor=2 \
  --screenshot="D://work//AI_EDA//hardware//eda//main_power//preview//$pg.png" "file:///D:/work/AI_EDA/hardware/eda/main_power/$b.svg"; done
# 7) 校验 + LCSC 对账 + 网表等价证明（v1.6↔v1.7、v1.5↔当前）
python tools/eda/main_power/verify_main.py
python tools/eda/main_power/sync_lcsc_from_map.py
python tools/eda/main_power/diff_v16_v17.py 7e84171
python tools/eda/main_power/diff_eco007.py 06e23b8
# 8) 新 session 打开仓库内工程回读（绝对路径；脚本内部轮询等待 10 页加载完成）
"$CLI" open --path "D:/work/AI_EDA/hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <newSid> --code-file tools/eda/main_power/reopen_check.js --timeout 180000 > tools/eda/main_power/reopen_report.json
# 9) 全量回归
bash tools/test/run_all.sh
```

脚本说明见 `tools/eda/main_power/README.md`；图纸逐页导读见 `docs/22-原理图导读v1.7.md`；变更记录见 `docs/ECO/ECO-009.md`。

## 6. 文件清单

- `MainPower_24V_Isolated/`：可被嘉立创 EDA 专业版打开的文件夹工程（`.eprj3` + `sch/Schematic_main_power/` ×10 页 `.esch2` + `.ecfg` + `pcb/` + `panel/`）
- `Netlist_main_power.net`、`Schematic_main_power_<页>.svg` ×10（**无 zip**）、`drc_summary.json`
- `BOM_main_power.csv`、`bom_crosscheck.csv`、`verify_main.json`、`lcsc_sync_report.json`
- `netlist_diff_v14_v15.json`（历史）、`netlist_diff_v15_v16.json`（历史）、**`netlist_diff_v16_v17.json`（v1.7 等价证明）**
- `preview/00_Block_Diagram.png` … `preview/09_MCU_HMI.png`（10 页预览 PNG，3352×2382，2×）
- 脚本与原始报告：`tools/eda/main_power/`（`gen_main_power.js`、`gen_report.json`、`export_main_power.js`、`export_report.json`、`extract_svgs.py`、`verify_main.py`、`sync_lcsc_from_map.py`、`diff_v16_v17.py`、`diff_eco007.py`、`create_project.js`、`reopen_check.js`、`reopen_report.json`）

## 7. 渲染预览（PNG，由 10 页 SVG 无头渲染，3352×2382 = 2× 清晰版）

| 页 | 文件 |
|---|---|
| 00 封面/系统框图 | `preview/00_Block_Diagram.png` |
| 01 输入保护（J1/F1/TVS1/Q7 + 输入储能去耦） | `preview/01_Input_Protection.png` |
| 02 全桥功率级（Q1–Q4 + TVS/偏置 + 隔直 C_DC） | `preview/02_FullBridge_Power.png` |
| 03 栅极驱动（IR2104 ×2） | `preview/03_GateDriver_IR2104.png` |
| 04 变压器/整流/预充/LC（T1 → RECT_P → Vbus） | `preview/04_Transformer_Rectifier_LC.png` |
| 05 Boost 升压级（U6/Q5/L2/D5 + Vboost 采样） | `preview/05_Boost_Stage.png` |
| 06 Buck 降压级（U5/Q6/L3/D6 + 输出电容/F2/J2） | `preview/06_Buck_Stage.png` |
| 07 采样与保护（Rsh/INA240 + Vout 分压 + LM393 OCP/OVP） | `preview/07_Sense_Protection.png` |
| 08 辅助电源与隔离（78M12/78M05/B2412S/ADuM1200） | `preview/08_Aux_Power_Isolation.png` |
| 09 MCU 与人机接口（Blue Pill 40P + J3–J5/K1/K2/LED） | `preview/09_MCU_HMI.png` |

说明：图纸为 Source API 程序化生成的“正式图纸样式”（模块框 + 中文标题/注释 + 电源/地网络符号 + 短 stub 网络标签）；**默认文本字号为 Source API 内部默认 7px（约合 A4 图上 0.18 倍缩放可见），1676×1191 PNG 下可读、A4 打印偏小**（Source 文本接口不提供字号参数，旧图元 API 不落盘，未采用）。

## 8. 残余问题 / 下一步（PCB 阶段）

1. **占位 9 位（不变）**：`F1`、`C_DC1/C_DC2`、`C2/C3` 为符号占位，`L1/L2/L3/T1` 为自绕占位符号；SupplierPart/LCSC/MPN/Value 已按 MAP v1.6；PCB 阶段须按 BOM v1.6 锁实封装，严禁按占位符号采购。
2. **TVS6 引脚方向（不变）**：C283898 库件引脚名 1/2；按单向 TVS 符号方向 pin1=阴极→`VIN_U9`、pin2=阳极→`PGND`；PCB/装配按 SMA 实物阴极色带复核。
3. **DRC 剩余 5 warn（与 v1.6 相同，无新增）**：4 组 `ATTRMATCHCODE`（96 件，MAP Value/属性与库目录标签差异）+ 1 组 `CHECKFLOATPIN`（28 个有意 NC 脚）；0 error、无 `NETOBJECTONGRID`、无 `SHOWDANDLING`、无单脚网。
4. **版式已知不足（不影响电气）**：① 信号跨模块/跨页仍靠**同名网络标签**（如 `SW_A`、`VOUT_F`、`PWM_BUCK`），图上无跨页连线；② 5 个电源/地脚（U7-7、U1-20、U1-38、J3-4、J4-4）为局部避让用网络标签而非符号（同名同网）；③ 默认字号偏小、A4 打印需放大；④ 00 页框图连线和 09 页核心板引脚表为文字/细矩形，不是电气对象。
5. **无 PCB / 结构辅材**：`pcb/PCB1.epcb2` 为空板；板框 160×110（E7-06）、BOM v1.6 结构/辅材/PCB 计数不在本 EDA 目录范围；`docs/ECO/ECO-008-草案.md`（PCB 板框 180×120 草案）另行签核；本轮图纸规范化编号为 **ECO-009**（避让 ECO-008 草案），主题不同。
6. **F2 位置回退后 PTC 压降**：位于反馈环外，由固件 0.10Ω 补偿（E7-03）；本目录只保证网络/器件位置与 v1.6 相同、并按 v1.7 版式重排。
