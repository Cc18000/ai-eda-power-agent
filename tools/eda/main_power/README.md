# tools/eda/main_power — 主电源原理图生成/导出/校验脚本（嘉立创 EDA CLI）

配套产物见 `hardware/eda/main_power/`。全部通过**真实** JLCEDA Pro 4.1.128 CLI（`D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`，`HALF_OFFLINE`）执行，无模拟/无手改工程文件。

## 脚本一览（按执行顺序）

| 文件 | 作用 | 输出 |
| --- | --- | --- |
| `create_project.js` | 在客户端工作区用 `dmt_Project.createProject(..., 'eprj3')` 建工程 `MainPower_24V_Isolated`（落在 `D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated/`） | stdout JSON（工程 uuid） |
| `gen_main_power.js` | **主生成器**：清空旧原理图 → 建 `Schematic_main_power` + 4 页并改名 → 用 `lib_Device.getByLcscIds` 解析 131 个器件 → `sch_SourcePrimitiveComponent.add` 放置 → 每引脚 `sch_SourcePin.getGeometry` 取 `pinNumber/pinName/side/x/y` → 按**引脚名**映射网络（`NETS` 表，含设计原意）→ 每连接脚 20 单位引出线 `sch_SourcePrimitiveWire.add` + `sch_SourcePrimitiveAttribute.addNetLabel` → 同页端点不同网碰撞自检 → `waitForPersistReady`/`waitForAllDocsConsistent` | `gen_report.json`（放置清单、每脚 `pin:name=net`、NC 脚、碰撞、告警） |
| `export_main_power.js` | 导出：`sch_ManufactureData.getNetlistFile(...,'Protel2')`、`getSvgFile`（多页返回 zip 包）、`sch_Drc.check(false,false,true)`、尝试 `getBomFile`（记录真实报错） | `export_report.json`；文件直写 `hardware/eda/main_power/`（Netlist / SVG zip） |
| `verify_main.py` | 解析真实网表 → ① 59 个手写关键网精确比对；② 与 `gen_report.json` 意图全量 73 网 diff；③ 器件数/引脚数统计；④ 解包 SVG；⑤ 由网表生成 `BOM_main_power.csv`；⑥ 对照 `hardware/bom/BOM_v1.2.csv` 生成 `bom_crosscheck.csv`；⑦ 摘要 DRC | `hardware/eda/main_power/{verify_main.json,BOM_main_power.csv,bom_crosscheck.csv,drc_summary.json,Schematic_main_power_*.svg}` |
| `reopen_check.js` | 在**新 session** 打开仓库内 `hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3`，回读页名/开页/DRC/网表统计 | `reopen_report.json` |
| `probe/` | 库/API 探测脚本（保留作证据）：`probe_lib*.js`（`getByLcscIds` 命中 IC 清单）、`probe_search*.js`（按型号关键词检索候选）、`probe_place.js`（IR2104 引脚几何样例）、`probe_geom.js/.json`（34 个候选器件引脚名/编号/side/坐标，用于定义网络映射）、`probe_xpage.js`（验证同原理图跨页同名网络标签合并：`XPAGE_TEST` 跨 P1/P2 成一个网）、`rename_probe.js`（改名 API 行为） | — |

## 复现步骤

```bash
CLI="D:/tool/soft/lceda/lceda-pro/lceda-pro.exe"
# 0) 任一已打开会话中建工程
"$CLI" invoke --session <anySid> --code-file tools/eda/main_power/create_project.js --timeout 60000
# 1) 打开工程（记下返回的 sessionId）
"$CLI" open --path "D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
# 2) 生成
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
# 3) 导出
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
# 4) 复制工程进仓库并校验
cp -r "D:/work/YJ/Lceda_Pro/projects/MainPower_24V_Isolated" hardware/eda/main_power/
python tools/eda/main_power/verify_main.py
# 5) 重新打开仓库工程验证
"$CLI" open --path "D:/work/AI_EDA/hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <sid2> --code-file tools/eda/main_power/reopen_check.js --timeout 90000 > tools/eda/main_power/reopen_report.json
```

## 生成器数据说明（`gen_main_power.js`）

- **坐标系**：每页 A4（1655×1170）；`x=100+142*col`、`y=95+96*row`（col 0–10，row 0–10）。器件按引脚 `side` 向外 20 单位引出线并在端点放 `net` 标签；同一 `(page,x,y)` 出现不同网络会记入 `collisions`（当前 0）。
- **网络映射**：`NETS[位号]` 以**引脚名**（大写、去尾部 `#`）为键，回退到引脚号（如 2 脚阻容用 `1/2`）。`gen_report.json` 的 `parts[].pins` 保存了每个引脚解析出的 `pinNumber:pinName=net`，是 `verify_main.py` 全量比对的"生成意图"来源；`verify_main.py` 的 `KEY_NETS` 是独立手写的 59 网精确期望（按原理图设计逐脚核对）。
- **修改设计**：改 `PARTS`（位号/LCSC/值/页/行列）与 `NETS` 后重跑步骤 2–5 即可；脚本先删除工程内所有旧原理图再新建，幂等。
- **未连接引脚**（NC）不画线、不贴标签，由 DRC `CHECKFLOATPIN` 提示，清单见 `gen_report.json` 的 `ncPins`（27 个）。

## 实测 API 要点（v4.1.128）

- `lib_Device.getByLcscIds(id)` 返回 `{libraryUuid, name, uuid, footprintName, otherProperty, ...}`；`sch_SourcePrimitiveComponent.add` 的 `libraryUuid/name` 直接取这两个字段（`name` 为器件名如 `IR2104STRPBF`、`0805W8F1003T5E`、`LCKFB-DKX-STM32F103C8T6`）。全部 131 器件（含 `C99000xxxxx` 系统库件）均可命中。
- `lib_Device.search(kw, undefined, undefined, undefined, n, 1)` 模糊检索可用；`batchSearchDevices` 在本版抛 `unexpected batch-search response shape: "result.lists" is not an array`，故未使用。
- `sch_SourcePin.getGeometry` 返回项含 `pinNumber`（如 IR2110 `10=HIN`、`11=SD`、`5=VS`、`7=HO`）与 `pinName`，是"按引脚名连网"的关键；同时给出 `side`（left/right/top/bottom）决定引出线方向。
- **多页**：`dmt_Schematic.createSchematicPage(schUuid)` 增页；`modifySchematicPageName(pageUuid, name)` 改名立即生效；**同名网络标签跨页互连成立**（Protel2 网表已验证）。`getSvgFile(name)` 对多页原理图返回一个 zip（`application/zip`，内含 `SCH_<sch>_<n>-<page>_<date>.svg`），需解包。
- `modifySchematicName` 需先 `openDocument` 某图页并 `waitForDocumentReady`，改名后等待约 1.5 s 再 `getAllSchematicsInfo` 回读，否则仍读到旧名（生成器已按此处理并回读校验）。
- `sch_ManufactureData.getNetlistFile(name,'Protel2')`、`sys_FileSystem.saveFileToFileSystem(absPath, file)` 正常；`sch_Drc.check(false,false,true)` 返回数组（`type: 'error'|'warn'`, `rule`, `primitives`）；`getBomFile` 在 headless 下抛 `TypeError: Cannot read properties of undefined (reading 'uuid')`（与案例 1 相同），BOM 由真实网表解析得到。
- 客户端工作区工程 `.eprj3` 为"文件夹工程"，CLI `open --path <...>.eprj3` 直接打开；复制到仓库后仍可用新 session 打开（见 `reopen_report.json`）。
