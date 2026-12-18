# tools/eda — 嘉立创 EDA CLI 适配说明

- 客户端实测：**JLCEDA Pro 4.1.128**，路径 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`（可执行文件名 `lceda-pro`；无需安装在 C 盘）。
- CLI 检测脚本 `~/.workbuddy/skills/easyeda-cli/scripts/detect-easyeda-cli.sh` 只扫描默认安装位置，未识别 D 盘自定义目录；**以实际路径和 `lceda-pro --help` 输出为准**。
- 模式：`HALF_OFFLINE`；`doctor` 在无编辑器窗口时 `connected:false`，执行 `open --path ...` 后建立 bridge。

## 已跑通命令

```bash
CLI="D:/tool/soft/lceda/lceda-pro/lceda-pro.exe"
"$CLI" --help
"$CLI" mode query
"$CLI" open --path "<...>.eprj3" --headless true
"$CLI" session list
"$CLI" invoke --session <id> --code-file <file.js> --timeout 120000
"$CLI" format validate --file <path.esch2>
"$CLI" doc api --class-name <Class> [--method-name <m>]
```

## 关键 API（实测 v4.1.128）

- 工程：`eda.dmt_Project.createProject(friendly, name, ..., format='eprj3')`（在客户端工作区创建：`D:/work/YJ/Lceda_Pro/projects/<name>/`）；打开已有工程用 CLI `open --path`。
- 原理图：`dmt_Schematic.createSchematic()`、`modifySchematicName`（需先 `openDocument` 图页）、`getAllSchematicsInfo`。
- 器件：`lib_Device.getByLcscIds('C...')` / `search`；放置 `sch_SourcePrimitiveComponent.add({projectId, schematicName, pageName, libraryUuid, name, x, y, designator, rotation, mirror, properties})`；引脚几何 `sch_SourcePin.getGeometry({..., primitiveId})`（返回 side/length/x/y/bodyBBox，**以此生成引出线方向**）。
- 连线/标签：`sch_SourcePrimitiveWire.add({..., line:[[x1,y1],[x2,y2]]})`（只能水平/垂直，端点必须精确重合）；`sch_SourcePrimitiveAttribute.addNetLabel({..., net, x, y})`。
- 落盘：`sch_SourceDocument.waitForPersistReady`、`sch_Document.waitForAllDocsConsistent`。
- 检查/导出：`sch_Drc.check(false,false,true)`（返回违规数组，0 error 但可能有 warn）；`sch_Netlist.getNetlist('Protel2')` 或 `sch_ManufactureData.getNetlistFile(name,'Protel2')`；`getSvgFile`；`sys_FileSystem.saveFileToFileSystem(absPath, File)`（不要用 `saveFile`，会弹保存对话框）。
- 已知问题：`sch_ManufactureData.getBomFile()` 在 headless 会话抛内部错误（`TypeError: Cannot read properties of undefined (reading 'uuid')`）；案例 1 的 BOM 由真实网表解析生成。`.eprj3` 工程中器件依赖系统库（未内嵌全部库文件），打开需本地系统库/在线库可用。

## 目录

- `case1_555/`：555 呼吸灯生成/导出/校验脚本（产物在 `hardware/eda/case1_555/`）
- `main_power/`：主电源模块化原理图生成/导出/校验脚本（**已交付 v1.6**：4 页 / **139 器件 / 74 网 / 361 连接**，`verify_main.py` **64/64**，DRC 0 error/5 warn（96 件+28 脚 NC），`BOM_main_power.csv` ↔ BOM v1.6 LCSC **139/139**；含 `sync_lcsc_from_map.py`、`diff_eco007.py`、`diff_netlist_versions.py`、`extract_svgs.py`；说明见 `tools/eda/main_power/README.md` 与 `hardware/eda/main_power/README.md`）
