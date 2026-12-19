# 主电源原理图 · 24V 隔离宽输出数控电源（**v1.8 / ECO-010**，嘉立创 EDA CLI 实测）

> 用**真实嘉立创 EDA 专业版 CLI**（`$CLI`，本机示例 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`，JLCEDA Pro 4.1.128，`HALF_OFFLINE`）在**临时副本**上重生成、导出并校验。所有器件来自客户端**系统库**（`lib_Device.getByLcscIds` 解析，无手写符号），导线/网络标签/网络符号/模块框/文字均为真实 Source 记录；未手改 `.eprj3`。
>
> **与 `hardware/eda/main_power/` 的关系**：甲方此刻正在嘉立创 EDA GUI 中打开旧 v1.7 工程 `hardware/eda/main_power/MainPower_24V_Isolated/`（含未提交的 PCB2 等改动）→ 本任务**未改动/未覆盖旧目录及其根下 v1.7 导出文件**；v1.8 从 git `8a7bac6` 的干净 v1.7 工程经临时副本生成，**另存于本目录待切换**（切换由甲方关闭旧工程后另行执行；旧工程保持原样）。

## 1. v1.8 / ECO-010 变更（相对 v1.7 **仅 2 处电气变化**）

| # | 变更 | v1.8 实测（真实网表） |
| --- | --- | --- |
| 1 | **新增 D14 = SS36**（LCSC `C52191496`，SMA，与 D1–D4 同料同库件 `SS36_C52191496`） | 阳极 `A=5V_SEC`、阴极 `K=5V_MCU`（防 USB 5V 与底板 5V_SEC 互灌）；Value 文本 `SS36（60V/3A 肖特基，SMA，5V_SEC→U1-18 防倒灌）`；放在 `09_MCU_HMI` 页 U1-18 附近 `x=170, y=500`（框 A 内，10 单位栅格，无碰撞）；`D14-1[K] ∈ 5V_MCU`、`D14-2[A] ∈ 5V_SEC` |
| 2 | **U1-18 (+5V) 与 C_D1-1 改接新网 `5V_MCU`** | 新网 **`5V_MCU={D14-1, U1-18, C_D1-1}`**；**`5V_SEC={U11-3, C_A11-1, C_A12-1, C_DEC_U7-1, C_DEC_U8-1, D14-2, U7-6, J4-4, U8-8}`**（去掉 `U1-18`、`C_D1-1`，加入 `D14-2`）；`C_D1-2=GND` 不变；其余网/器件全部不变 |

- **计数**：**140 器件 · 75 网络 · 363 引脚连接 · 28 NC 脚**（v1.7 为 139/74/361，新增 D14 2 脚；无单脚网）。
- **文字/页脚同步**：文件头注释 v1.8/ECO-010；00 页版本串改 `v1.8（ECO-010：D14 防倒灌 + U1 排母接口；电气同 v1.7 仅此 2 处）`；全页统计串 `139 器件 · 74 网络 · 361 引脚`→`140 器件 · 75 网络 · 363 引脚`；09 页/00 页说明补 **D14 防倒灌、5V_MCU、U1 由两排 1×20P 2.54mm 排母 H1/H2（8.5mm 高）承接、核心板自备**；09 页新增两行注释（D14/5V_MCU 与 H1/H2/核心板）。
- **`5V_MCU` 不加入 `FLAG_TYPE`**：保持普通网络标签（不新增电源符号，避免版式变动）；`5V_SEC` 仍为 POWER 网络符号。

## 2. 实测环境与工程

- 日期：2026-12-19 v1.8/ECO-010（基线 git `8a7bac6` v1.7 / ECO-009 10 页图纸）。客户端：JLCEDA Pro 4.1.128，`HALF_OFFLINE`。
- 生成方式：`git archive 8a7bac6 hardware/eda/main_power/MainPower_24V_Isolated` → `.workbuddy/overnight/tmp_V18/MainPower_24V_Isolated/`；CLI `open --path <tmp>/...eprj3 --headless true` 得独立 session → `gen_main_power.js` → `export_main_power.js`（base 指向本目录）→ `extract_svgs.py` 解 10 个独立 SVG → 复制到本目录 `MainPower_24V_Isolated/`。**全程不打开/不触碰甲方 GUI 的 `hardware/eda/main_power/` 工程**。
- 工程结构：1 个原理图 `Schematic_main_power`，**10 张图页**（`00_Block_Diagram`、`01_Input_Protection` … `09_MCU_HMI`）；同名网络标签/网络符号跨页互连。
- **重开验证（新 session）**：`reopen_report.json`：`pageOpen=true`、`pageCount=10`、10 页名正确、`desCount=140`、`netCount=75`、DRC `5 warn / 0 error`、`loadWaitMs=3835`。

## 3. 导出与校验结果（全部为真实 CLI 导出）

| 项 | 结果 |
| --- | --- |
| Protel2 网表 `Netlist_main_power.net` | **183,139 B** —— **140 器件 / 75 网络 / 363 引脚连接**；无单脚网；NC 28 脚（T1-2/5、J3-1/2、U1 未用 IO 16、U5/U6/U7 未用脚） |
| 连通性校验 `verify_main.py` | `verify_main.json`：**pass: true**；**65/65** 关键网精确匹配（新增 `5V_MCU={D14-1,U1-18,C_D1-1}`、`5V_SEC` 更新为 9 脚）；与生成器意图 75 网 **0 差异**；`components=140`、`nets_total=75`、`pin_connections=363`；`bom17_lcsc_match=140`、`bom17_lcsc_mismatch=[]`、`legacy_c99_hits=[]`、`problems=[]` |
| 原理图 DRC | **0 error / 5 warning**：`ATTRMATCHCODE` 4 组（**30+30+30+7=97 件**，含 D14 库属性/目录标签差异）、`CHECKFLOATPIN` 1 组 **28 脚**（有意 NC）；无 `NETOBJECTONGRID`、无 `SHOWDANDLING`；矩形/文字/网络符号未引入新告警 |
| SVG / 预览 | 10 个独立 `Schematic_main_power_<页>.svg`（81,571 / 95,113 / 109,440 / 125,136 / 121,122 / 118,134 / 137,936 / 136,672 / 149,782 / 176,604 B）；**本目录无 zip**；`preview/00_Block_Diagram.png … 09_MCU_HMI.png` 10 页 **3352×2382（2×）**，无头 Edge 渲染 |
| BOM | `BOM_main_power.csv` **62 行**（由网表解析）；`bom_crosscheck.csv` 对 **`BOM_v1.7.csv`**（ECO-010 已含 D14/H1H2）：`exact_lcsc=136`、`placeholder_lcsc=4`（自绕 L1/L2/L3/T1）、`exact_mpn=0`、`substitute=0`、`not_in_bom=0`；`bom17_lcsc_match=140/140` |
| LCSC 对账 | `lcsc_sync_report.json`：对 `LCSC_MAP_v1.6.json` 的 139 项全部一致（`lcsc/mpn/value/bom17/c99` mismatch 均空，`pass=true`）；`gen_report.lcsc_sync={source:MAP v1.6,total:140,matched:115,replaced_from_lib:16,placeholder:9,diff:[]}`。**D14 为 ECO-010 新增真实库件（C52191496），不在 MAP v1.6 中，由 `verify_main.py` 对 BOM v1.7 核验** |
| 生成报告 `gen_report.json` | 10 页；`partCount=140`、`wireCount=363`、`labelCount=227`、`flagCount=136`、`textCount=228`、`rectCount=43`、`boxes=35`、`attrHidden=280`；`errorCount=0`、`collisionCount=0`、`warnings=[]`；`ncPins=28`；栅格 `alignedParts=139`、`shiftedParts=0`、`partialParts=[Q9(1:G offgrid)]` |
| 网表 diff `diff_v17_v18.py` | `netlist_diff_v17_v18.json`：**pass=true**（详见 §4） |

## 4. v1.7 → v1.8 diff 证明（`diff_v17_v18.py 8a7bac6`）

- `pass=true`；计数 v1.7 `139/74/361` → v1.8 `140/75/363`；NC 28 一致。
- 器件：仅新增 `D14`（无删除）；原 139 个器件属性（Value/MPN/LCSC/Footprint/PartType 等）**0 变化**，位置未变；D14 `lcsc=C52191496/lib=SS36_C52191496/mpn=SS36`、pins `1:K=5V_MCU / 2:A=5V_SEC`、`p09 (170,500)`。
- 网络：**仅**新增 `5V_MCU={C_D1-1,D14-1,U1-18}`；修改 `5V_SEC`：去掉 `C_D1-1,U1-18`，加入 `D14-2`；**其余 73 网逐脚完全一致**，无删除网。
- 逐位号 `pin→net` 变化的旧位号仅为 `C_D1`（1 脚 5V_SEC→5V_MCU）、`U1`（18 脚 5V_SEC→5V_MCU）；新增 D14 两脚。无单脚网。
- 生成报告对比：`parts` 属性/坐标变化仅新增 D14；`ncPins` 28 个完全一致。

## 5. 09 页渲染目检（`preview/09_MCU_HMI.png`，3352×2382）

- D14 位于框 A 内 U1-18 左下近处（`x=170,y=500`），二极管符号 + `D14` 位号 + `5V_MCU`（左/阴极 K）/`5V_SEC`（右/阳极 A）标签清晰；与 U1 左侧引脚标签（5V_MCU/GND/3V3…）、C_D1/C_D2/C_D3 去耦行均**无重叠**。
- U1-18 标签已显示 `5V_MCU`；C_D1 显示 `5V_MCU ↔ GND`。
- 框 A 顶部 3 行中文注释（含 D14/5V_MCU/H1/H2/核心板自备）在框内、**不压标题栏/框线**；底部速查/新增两行注释（D14 防倒灌、H1/H2 1×20P 2.54mm 8.5mm）不压标题栏；中文/希腊字母（µ、Ω、×）渲染正常。
- 00 页版本串/统计/预览路径已同步 v1.8，渲染正常。

## 6. 复现命令（相对仓库根 `<repo>`，`$CLI` 为 lceda-pro 可执行文件；**不得指向甲方 GUI 打开的旧工程**）

```bash
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"
TMP=".workbuddy/overnight/tmp_V18"
# 0) 从 git 基线导出干净 v1.7 工程到临时副本（不碰工作区旧工程）
mkdir -p "$TMP" hardware/eda/main_power_v18/preview
git archive 8a7bac6 hardware/eda/main_power/MainPower_24V_Isolated | tar -x --strip-components=3 -C "$TMP"/
# 1) 打开临时工程（返回 sessionId）
"$CLI" open --path "D:/work/AI_EDA/$TMP/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
# 2) 生成 v1.8（10 页 → 框/注释 → 140 器件 → 363 导线/符号/标签；D14 + 5V_MCU）
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > hardware/eda/main_power_v18/gen_report.json
# 3) 导出（export_main_power.js 的 base 已指向 hardware/eda/main_power_v18/）
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > hardware/eda/main_power_v18/export_report.json
# 4) 解出 10 个独立 SVG（默认输出 hardware/eda/main_power_v18）
python tools/eda/main_power/extract_svgs.py
# 5) 复制工程到 v1.8 目录（不动 hardware/eda/main_power/）
cp -r "$TMP/MainPower_24V_Isolated" hardware/eda/main_power_v18/MainPower_24V_Isolated
# 6) 校验 + BOM v1.7 对账 + v1.7→v1.8 diff 证明 + 历史 LCSC 对账
python tools/eda/main_power/verify_main.py --base hardware/eda/main_power_v18
python tools/eda/main_power/sync_lcsc_from_map.py
python tools/eda/main_power/diff_v17_v18.py 8a7bac6
# 7) 新 session 打开 v1.8 工程回读（脚本轮询等待 10 页加载）
"$CLI" open --path "D:/work/AI_EDA/hardware/eda/main_power_v18/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <sid2> --code-file tools/eda/main_power/reopen_check.js --timeout 180000 > hardware/eda/main_power_v18/reopen_report.json
# 8) 渲染 10 页 PNG（2×，3352×2382）
for f in hardware/eda/main_power_v18/Schematic_main_power_0*.svg; do b=$(basename "$f" .svg); pg=${b#Schematic_main_power_}; \
  "/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" --headless=new --disable-gpu --hide-scrollbars --window-size=1676,1191 --force-device-scale-factor=2 \
  --screenshot="D:/work/AI_EDA/hardware/eda/main_power_v18/preview/$pg.png" "file:///D:/work/AI_EDA/hardware/eda/main_power_v18/$b.svg"; done
```

## 7. 器件库 / 占位清单（继承 v1.7，9 位不变）

- **占位**：v1.7 实产占位为 **9 位**（`lcsc_sync.placeholder`）：系统库无 MAP LCSC 的 5 位 `F1`(C142702，符号占位 C3165649)、`C_DC1/C_DC2`(C3775356，符号占位 C3767651)、`C2/C3`(C5178523，符号占位 C150382) + 自绕 4 位 `L1/L2/L3/T1`（Supplier/LCSC=`自绕（外购磁材）`，规格 Value/MPN 同 BOM v1.6/v1.7）。**v1.8 不新增占位**（D14 为系统库真实件 `C52191496`，加入 `lcsc_sync.matched`：115）。
- **LCSC/BOM 口径**：`LCSC_MAP_v1.6.json` 仍为 139 项权威映射；ECO-010 新增 D14 由 `BOM_v1.7.csv`（含 D14 C52191496 与 H1/H2 两排 1×20P 2.54mm 母座）覆盖，`verify_main.py` 已对 BOM v1.7 核验 140/140；无 `C99xxxx`/旧料残留。

## 8. 文件清单

- `MainPower_24V_Isolated/`：v1.8 文件夹工程（`.eprj3` + `sch/Schematic_main_power/` 10 页 `.esch2` + `.ecfg` + `pcb/` + `panel/`）
- `Netlist_main_power.net`、`Schematic_main_power_<页>.svg` ×10（无 zip）、`preview/00…09_*.png` ×10
- `gen_report.json`、`export_report.json`、`verify_main.json`、`lcsc_sync_report.json`、`drc_summary.json`、`BOM_main_power.csv`、`bom_crosscheck.csv`、`reopen_report.json`、`netlist_diff_v17_v18.json`
- 更新脚本（`tools/eda/main_power/`）：`gen_main_power.js`、`export_main_power.js`（base→v18）、`extract_svgs.py`（默认 v18/`--out`）、`verify_main.py`（`--base` 默认 v18、65 关键网、BOM v1.7）、`sync_lcsc_from_map.py`（v18/BOM v1.7）、新增 `diff_v17_v18.py`

## 9. 遗留 / 注意

1. **切换待办**：本目录 v1.8 为待切换版本；甲方关闭 EDA GUI 后再由负责人决定是否替换 `hardware/eda/main_power/`（旧 v1.7 工程及其未提交 PCB 改动保持原样，未动）。
2. **D14 封装/属性**：采用系统库 `SS36_C52191496`（SMA，与 D1–D4 同库件），BOM v1.7 封装 `SMA-SMD_L4.4-W2.7-LS5.4-RD` 与 EDA 符号封装需 PCB 阶段按系统库实际 footprint 核对；D14 不在 `LCSC_MAP_v1.6.json`（无 v1.7 map），供应商/MPN/Value 已由网表/BOM v1.7 校验一致。
3. **DRC 5 warn**：4 组 `ATTRMATCHCODE`（97 件）+ 1 组 `CHECKFLOATPIN`（28 个有意 NC 脚）；0 error、无 `NETOBJECTONGRID`、无 `SHOWDANDLING`。
4. **EDA 未建 H1/H2 器件**：H1/H2 为 PCB 结构件（两排 1×20P 2.54mm 排母，8.5mm 高），仅在 09/00 页注释与 BOM v1.7 中体现，不进入 EDA 网表（不改变 140/75/363 计数）；U1 核心板自备不计价。
5. **无 PCB/固件同步**：本次仅为原理图 v1.8 EDA 副本；PCB/Gerber、固件 0x0C/0x0D 等与本目录无关；未 git commit。
