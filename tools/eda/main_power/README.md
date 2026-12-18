# tools/eda/main_power — 主电源原理图生成/导出/校验脚本（嘉立创 EDA CLI，v1.4 / ECO-005）

配套产物见 `hardware/eda/main_power/`。全部通过**真实** JLCEDA Pro 4.1.128 CLI（`$CLI`，本机示例 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`，`HALF_OFFLINE`）执行，无模拟/无手改工程文件。

## 脚本一览（按执行顺序）

| 文件 | 作用 | 输出 |
| --- | --- | --- |
| `create_project.js` | 在客户端工作区用 `dmt_Project.createProject(..., 'eprj3')` 建工程 `MainPower_24V_Isolated`（落在客户端工作区的 `projects/MainPower_24V_Isolated/`） | stdout JSON（工程 uuid） |
| `gen_main_power.js` | **主生成器**（ECO-005/v1.4）：清空旧原理图 → 建 `Schematic_main_power` + 4 页并改名 → 用 `lib_Device.getByLcscIds` 解析 **137** 个器件 → **两阶段**：① `sch_SourcePrimitiveComponent.add` 按名义栅格 `x=100+140c, y=100+100r` 放置 → `sch_SourcePin.getGeometry` 取引脚几何，按引脚 10 单位余数用 `sch_SourcePrimitiveComponent.update` 对器件做 0/5 单位平移（136 件对齐；Q9 混合余数记入 `grid.partialParts`）→ ② 按**引脚名**映射网络（`NETS` 表，含 ECO-005 新网络 `VOUT_PRE/T1_P/VIN_U9`、新器件 `D13/R9/TVS6/C_DC1/C_DC2/R_DC`）→ 每连接脚 20 单位引出线 `sch_SourcePrimitiveWire.add` + `sch_SourcePrimitiveAttribute.addNetLabel` → 同页端点不同网碰撞自检 → `waitForPersistReady`/`waitForAllDocsConsistent` | `gen_report.json`（放置清单含 `x/y/nominalX/nominalY`、每脚 `pin:name=net`、NC 脚 29、碰撞 0、`grid` 对齐摘要、告警 0） |
| `export_main_power.js` | 导出：`sch_ManufactureData.getNetlistFile(...,'Protel2')`、`getSvgFile`（多页返回 zip 包）、`sch_Drc.check(false,false,true)`、尝试 `getBomFile`（记录真实报错） | `export_report.json`；文件直写 `hardware/eda/main_power/`（Netlist / SVG zip） |
| `verify_main.py` | 解析真实网表 → ① **61** 个手写关键网精确比对（含 `VOUT_PRE/VOUT_F/VOUT/T1_P/SW_A/VIN_U9/SD_BUCK/Q8_G/RECT_P` 等）；② 与 `gen_report.json` 意图全量 73 网 diff；③ 器件 137/引脚 356 统计；④ 解包 SVG；⑤ 由网表生成 `BOM_main_power.csv`；⑥ 对照 `hardware/bom/BOM_v1.2.csv`（历史基线）生成 `bom_crosscheck.csv`；⑦ 摘要 DRC | `hardware/eda/main_power/{verify_main.json,BOM_main_power.csv,bom_crosscheck.csv,drc_summary.json,Schematic_main_power_*.svg}` |
| `compare_netlists.py` | 语义对比两份 Protel2 网表：器件集合/逐器件属性、网络集合/逐网引脚集合、行级差异；`--json` 输出报告 | stdout JSON（历史基线结果在 `logs/netlist_compare.json`） |
| `reopen_check.js` | 在**新 session** 打开仓库内 `hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3`（先等待项目 ready），回读页名/开页/DRC（含 `byRule`）/网表统计 | `reopen_report.json` |
| `probe/` | 库/API 探测脚本（保留作证据）：既有 `probe_lib*.js`、`probe_search*.js`、`probe_place.js`、`probe_geom.js/.json`、`probe_xpage.js`、`rename_probe.js`；ECO-005 新增 `probe_eco005.js` + `probe_eco005.json`（新料号/候选检索：SMBJ28A、4.7µF/63V 薄膜、100pF C0G、10µF/50V 1206、4.3k 1%、22Ω 1W 2512、BZT52C12 等） | — |

## 复现步骤（相对仓库根 `<repo>`，`$CLI` 指向 lceda-pro）

```bash
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"   # 本机示例，可按环境覆盖
# 0) 在任一已打开会话中建工程（输出工程 uuid；工程落在客户端工作区 projects/MainPower_24V_Isolated）
"$CLI" invoke --session <anySid> --code-file tools/eda/main_power/create_project.js --timeout 60000
# 1) 打开工作区工程（记下返回的 sessionId）
"$CLI" open --path "<workspace>/projects/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
# 2) 生成（清空旧图 → 4 页 → 137 器件 → 356 导线 + 356 标签）
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
# 3) 导出 Protel2 网表 / SVG(zip) / DRC
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
# 4) 同步工程进仓库（覆盖已有目录内容，避免嵌套；先关闭仓库副本上的旧 session）
rm -rf hardware/eda/main_power/MainPower_24V_Isolated && cp -r "<workspace>/projects/MainPower_24V_Isolated" hardware/eda/main_power/MainPower_24V_Isolated
# 5) 校验（pass:true, 61/61 关键网, intent diff 0, DRC 0 error/4 warn）
python tools/eda/main_power/verify_main.py
# 6) 新 session 打开仓库内工程回读（可选）
"$CLI" open --path "hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <sid2> --code-file tools/eda/main_power/reopen_check.js --timeout 90000 > tools/eda/main_power/reopen_report.json
```

## 生成器数据说明（`gen_main_power.js`）

- **坐标系（v2 栅格对齐，ECO-005 保持）**：每页 A4（1655×1170）；名义坐标 `x=100+140*col`、`y=100+100*row`（col 0–10，row 0–10，均为 10 单位整数倍）。放置后按实测引脚余数做 0/5 单位 `update` 平移：**136 件完全对齐，10 件平移 5 单位，Q9 记录在 `grid.partialParts`（`1:G` 余数 5）**；ECO-005 新增件坐标：`C_DC1(0,1)`/`C_DC2(1,1)`/`R_DC(2,1)` 在 P1、`D13(10,0)` 在 P2、`R9(1,2)`/`TVS6(2,2)` 在 P3，均无图元碰撞（`collisions: 0`）。
- **DRC 实测**：**0 error / 4 warn**（`drc_summary.json`）：`ATTRMATCHCODE` 3 组（30+30+29=89 个系统库器件 Value/目录属性差异，不影响网表）、`CHECKFLOATPIN` 1 组 29 脚（`gen_report.json` `ncPins`：T1-2/5、U5/U6/U7/U8 未用脚、U1 未用 IO 16 脚、**J3-1/J3-2 有意 NC**），无 `NETOBJECTONGRID`、无 `SHOWDANDLING`。**无单脚网**（`verify_main.json` 校验 `nets_total=73` 且无 1 脚网络）。
- **网络映射**：`NETS[位号]` 以**引脚名**（大写、去尾部 `#`）为键，回退到引脚号（如 2 脚阻容用 `1/2`）。`gen_report.json` 的 `parts[].pins` 保存每个引脚解析出的 `pinNumber:pinName=net`，是 `verify_main.py` 全量比对的"生成意图"来源；`verify_main.py` 的 `KEY_NETS` 是独立手写的 **61 网**精确期望（按 ECO-005 修订）。
- **ECO-005 续修（C_DEC_U8）**：`C_DEC_U8` 已随 `U8-8(VCC)=5V_SEC` 改接 `5V_SEC↔GND`（`C_DEC_U8-1=5V_SEC, 2=GND`），`3V3` 现 12 脚、`5V_SEC` 现 10 脚；`RP1-1` 仍 3V3、`U8-6(2IN−)=GND`、`R_OCP-1=3V3`、`C_A5` 仍 `3V3↔GND` 已核对。仍 137 器件 / 73 网 / 356 脚，DRC 0 error / 4 warn。
- **ECO-005 关键映射注意**：TVS1 由 `C266337 SMBJ30A` 换为 `C356769 SMBJ28A`，新库符号 `1=A(阳极)/2=K(阴极)`，故 `TVS1: {1:PGND, 2:VIN_F}`（与旧符号“1/2 无引脚名”的编号方向不同，已按新符号实际引脚名核对）；TVS6 用 `C143131 SMAJ33A`（`1=K→VIN_U9, 2=A→PGND`）；D13 用 `C541639 BZT52C12`（`C→RECT_P, A→Q8_G`）。
- **修改设计**：改 `PARTS`（位号/LCSC/值/页/行列）与 `NETS` 后重跑步骤 2–5 即可；脚本先删除工程内所有旧原理图再新建，幂等。
- **未连接引脚**（NC）不画线、不贴标签，由 DRC `CHECKFLOATPIN` 提示，清单见 `gen_report.json` 的 `ncPins`（**29 个**：原 27 个 + `J3.1/J3.2`）。

## 实测 API 要点（v4.1.128）

- `lib_Device.getByLcscIds(id)` 返回 `{libraryUuid, name, uuid, footprintName, otherProperty, ...}`；`sch_SourcePrimitiveComponent.add` 的 `libraryUuid/name` 直接取这两个字段（`name` 为器件名如 `IR2104STRPBF`、`0805W8F1003T5E`、`LCKFB-DKX-STM32F103C8T6`）。全部 **137** 器件（含 `C99000xxxxx` 系统库件及新增 `C356769/C3767651/C3040898/C273672/C17667/C175252`）均可命中。
- `lib_Device.search(kw, undefined, undefined, undefined, n, 1)` 模糊检索可用；`batchSearchDevices` 在本版抛 `unexpected batch-search response shape: "result.lists" is not an array`，故未使用。
- `sch_SourcePin.getGeometry` 返回项含 `pinNumber`（如 IR2110 `10=HIN`、`11=SD`、`5=VS`、`7=HO`）、`pinName`（如 TVS/D 的 `A/K/C`）与 `side`；**同一型号不同 LCSC 符号的引脚编号/极性可能不同，新增器件必须用 `gen_report.json` 的 `pin:name` 回读确认**。
- **多页**：`dmt_Schematic.createSchematicPage(schUuid)` 增页；`modifySchematicPageName(pageUuid, name)` 改名立即生效；**同名网络标签跨页互连成立**（Protel2 网表已验证）。`getSvgFile(name)` 对多页原理图返回一个 zip（`application/zip`，内含 `SCH_<sch>_<n>-<page>_<date>.svg`），需解包。
- `modifySchematicName` 需先 `openDocument` 某图页并 `waitForDocumentReady`，改名后等待约 1.5 s 再 `getAllSchematicsInfo` 回读，否则仍读到旧名（生成器已按此处理并回读校验）。
- `sch_ManufactureData.getNetlistFile(name,'Protel2')`、`sys_FileSystem.saveFileToFileSystem(absPath, file)` 正常；`sch_Drc.check(false,false,true)` 返回数组（`type: 'error'|'warn'`, `rule`, `primitives`）；`getBomFile` 在 headless 下抛 `TypeError: Cannot read properties of undefined (reading 'uuid')`（与案例 1 相同），BOM 由真实网表解析得到。
- 客户端工作区工程 `.eprj3` 为"文件夹工程"，CLI `open --path <...>.eprj3` 直接打开；复制到仓库后仍可用新 session 打开（见 `reopen_report.json`：137 器件/73 网/DRC 4 warn）。
