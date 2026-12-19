# tools/eda/main_power — 主电源原理图生成/导出/校验脚本（嘉立创 EDA CLI；v1.8 / ECO-010 脚本已更新）

> **v1.8 / ECO-010 说明（2026-12-19）**：`gen_main_power.js` 已加 D14 / `5V_MCU` 及 v1.8 注释；`export_main_power.js` base 指向 `hardware/eda/main_power_v18/`；`extract_svgs.py` 默认输出 v18；`verify_main.py` 默认 `--base hardware/eda/main_power_v18`、65 关键网、BOM v1.7；新增 `diff_v17_v18.py`。v1.8 产物/命令见 `hardware/eda/main_power_v18/README.md`；旧 v1.7 工程与根导出未改动，以下 v1.7 说明保留作历史参考。
>
> 以下为 v1.7 / ECO-009 历史说明：

配套产物见 `hardware/eda/main_power/`。全部通过**真实** JLCEDA Pro 4.1.128 CLI（`$CLI`，本机示例 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`，`HALF_OFFLINE`）执行，无模拟/无手改工程文件。

## 脚本一览（按执行顺序）

| 文件 | 作用 | 输出 |
| --- | --- | --- |
| `create_project.js` | 在客户端工作区用 `dmt_Project.createProject(..., 'eprj3')` 建工程 `MainPower_24V_Isolated`（落在客户端工作区 `projects/MainPower_24V_Isolated/`） | stdout JSON（工程 pid） |
| `gen_main_power.js` | **主生成器（v1.7 / ECO-009）**：清空旧原理图 → 建 `Schematic_main_power` + **10 页**并改名（`00_Block_Diagram`…`09_MCU_HMI`）→ **Phase 0 图纸辅助**：35 个模块/框图矩形框 + 页标题/模块标题/中文注释/读图文字 224 条 + 00 页连线细条 8 条（`SCH_SourcePrimitiveRectangle/Text`）→ **Phase 1 放置**：按 `PARTS` 的 `p/x/y` 放置 **139** 个器件（`lib_Device.getByLcscIds` 解析；`PARTS` 的 `id/lcsc/old/v/mpn/ph` 与 v1.6 原样一致），读 `sch_SourcePin.getGeometry` 复核 10 单位栅格（138 件对齐；Q9 库符号混合余数记 `grid.partialParts`）→ **Phase 2 连线**：按 `NETS`（**v1.6 映射表原样照抄，0 改动**）为 361 个连接脚画 stub（默认 20，支持 `stub` 逐脚长度、`bend` 直角拐弯、`flagRot` 180° 朝上符号、`forceLabel` 局部改标签）：8 个电源/地网络（`GND→Ground`、`PGND→ProtectGround`、`3V3/5V_SEC/5V_PRI/12V_SEC/12V_PRI/12V_RAW→Power`）用 `addNetFlag` **137 个网络符号**，其余信号 224 个 `addNetLabel`（左侧引脚 `mirror=true` 文字向左）→ **Phase 3 显示**：`updateAttribute(key:'Value'/'Name', valueVisible:false)` 隐藏 MAP 长文本（仅显示开关，278 次=139×2，属性值不变）→ 端点碰撞自检 → 持久化/一致性等待 | `gen_report.json`（139 件、每脚 `pin:name=net`、NC 28、碰撞 0、`lcsc_sync`、`grid`、`layout` 统计、告警 0） |
| `sync_lcsc_from_map.py` | **E6-04/E7 对账脚本**：读取 MAP v1.6 + `gen_report.json` + `Netlist_main_power.net`/`BOM_main_power.csv`/`BOM_v1.6.csv`，逐位号核对 LCSC/MPN/Value（TVS6 允许 Value 文本 `SMAJ26A 26V TVS`），并检查无 `C99xxxx` 残留；可复跑 | `hardware/eda/main_power/lcsc_sync_report.json`；非 0 退出表示有差异 |
| `export_main_power.js` | 导出：`sch_ManufactureData.getNetlistFile(...,'Protel2')`、`getSvgFile`（多页返回 zip，任意页数通用，暂存 `tools/eda/main_power/logs/svg_bundle_tmp.zip`，不落交付目录）、`sch_Drc.check(false,false,true)`、尝试 `getBomFile`（headless 真实报错，记录） | `export_report.json`；`hardware/eda/main_power/Netlist_main_power.net` |
| `extract_svgs.py` | **E6-08**：把临时 zip 中 **10 页** SVG 解为独立 `hardware/eda/main_power/Schematic_main_power_<页>.svg` 并删除临时 zip（及任何遗留 `Schematic_main_power_svg.zip`） | 10 个独立 SVG |
| `verify_main.py` | 解析真实网表：① **64** 个手写关键网精确比对；② 生成器意图全量 74 网 diff；③ 139 器件/361 脚统计；④ **读 10 个独立 SVG 文件**（不依赖 zip）检查存在/非空/`<svg`；⑤ 由网表生成 `BOM_main_power.csv`；⑥ 对照 **BOM_v1.6.csv** 生成 `bom_crosscheck.csv`（`bom16_lcsc_match` 139/139 + 占位白名单）；⑦ 检查 BOM/网表无 `C99` 旧料；⑧ 读取 `gen_report.lcsc_sync`；⑨ 摘要 DRC | `hardware/eda/main_power/{verify_main.json,BOM_main_power.csv,bom_crosscheck.csv,drc_summary.json}` |
| **`diff_v16_v17.py`** | **ECO-009 等价证明**：对比 `7e84171`（v1.6 / order-ready-v1.6）与当前工作树的网表 + 生成报告，断言 74 网逐成员一致、139 器件属性（Value/LCSC/MPN/Footprint/PartType/…）一致、逐脚 `pin→net` 与 NC 28 一致（只允许页名/坐标/版式差异） | `hardware/eda/main_power/netlist_diff_v16_v17.json`；非 0 退出表示不符 |
| `diff_eco007.py` | **ECO-007 证明脚本**：对比 `06e23b8`（v1.5）与当前网表/生成报告，断言连通性变化精确等于 E7-01/E7-02/E7-05 + R10/R11（v1.7 仍通过：未引入额外变化） | `hardware/eda/main_power/netlist_diff_v15_v16.json`；非 0 退出表示不符 |
| `diff_netlist_versions.py` | 历史 v1.4→v1.5 对比脚本（基线 `00f5992`；保留作记录） | `netlist_diff_v14_v15.json`（历史） |
| `compare_netlists.py` | 通用两份 Protel2 网表语义对比 | stdout JSON |
| `reopen_check.js` | 在**新 session** 打开仓库内 `.eprj3`（绝对路径；v1.7 起轮询等待 10 页加载完成，最多约 30 s），回读页名/开页/DRC/网表统计 | `reopen_report.json` |

## 复现步骤（相对仓库根 `<repo>`，`$CLI` 指向 lceda-pro）

```bash
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"   # 本机示例，可按环境覆盖
# 0) 在任一已打开会话中建工程（工程落在客户端工作区 projects/MainPower_24V_Isolated）
"$CLI" invoke --session <anySid> --code-file tools/eda/main_power/create_project.js --timeout 60000
# 1) 打开工作区工程（记下返回的 sessionId）
"$CLI" open --path "<workspace>/projects/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
# 2) 生成（清空旧图 → 10 页 → 框/注释 → 139 器件 → 361 导线 + 137 网络符号 + 224 标签 → 隐藏长文本）
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
# 3) 导出 Netlist / DRC / SVG 临时包
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
# 4) 解出 10 个独立 SVG 并删除临时 zip（交付目录不留 zip）
python tools/eda/main_power/extract_svgs.py
# 5) 同步工程进仓库（覆盖已有目录内容；先关闭指向仓库工程的旧会话）
rm -rf hardware/eda/main_power/MainPower_24V_Isolated && cp -r "<workspace>/projects/MainPower_24V_Isolated" hardware/eda/main_power/MainPower_24V_Isolated
# 6) 校验 + LCSC 对账 + v1.6↔v1.7 等价证明 + 历史 ECO-007 证明
python tools/eda/main_power/verify_main.py
python tools/eda/main_power/sync_lcsc_from_map.py
python tools/eda/main_power/diff_v16_v17.py 7e84171
python tools/eda/main_power/diff_eco007.py 06e23b8
# 7) 新 session 打开仓库内工程回读（绝对路径；可选）
"$CLI" open --path "D:/work/AI_EDA/hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <sid2> --code-file tools/eda/main_power/reopen_check.js --timeout 180000 > tools/eda/main_power/reopen_report.json
# 8) 预览 PNG（10 页，3352×2382 = 2×，无头 Edge --force-device-scale-factor=2，见 hardware/eda/main_power/README.md §5）
# 9) 全量回归
bash tools/test/run_all.sh
```

## 生成器数据说明（`gen_main_power.js`）

- **PARTS 字段**：`d` 位号、`id` 客户端系统库解析用 LCSC、`lcsc` MAP 供应商 LCSC（仅当与 `id` 不同时写出）、`old` 上一版/换料来源 LCSC、`v` Value（MAP v1.6 value；TVS6 用指定文本 `SMAJ26A 26V TVS`）、`mpn` MAP v1.6 MPN、`ph` 占位原因（系统库缺件/自绕）、`p` 页（0=00_Block_Diagram … 9=09_MCU_HMI）、`x/y` 最终锚点（已按引脚晶格对齐；138 件为 10 的整数倍，J1/J2/J3/J4/J5/U6/U7/U8/U1 的 y 或 C2/C3 的 x 为 …5）；可选版式字段 `stub:{pin:len}`、`bend:[pin]`、`flagRot:{pin:rot}`、`forceLabel:[pin]`。`id/lcsc/old/v/mpn/ph` 与 v1.6 完全一致（139 件）。
- **NETS**：v1.6 映射表**原样照抄（0 改动）**；生成器对 8 个电源/地网络自动改用 `addNetFlag`，其余用 `addNetLabel`。
- **BOXES / TEXTS / LINES**：10 页的模块框（x/y/w/h/标题/注释/底部说明）、自由文字、00 页连线（以 1 单位高细矩形绘制，不参与电气规则）。
- **网络符号映射**：`GND→Ground`（65 个）、`PGND→ProtectGround`（27 个）、`3V3(10)/5V_SEC(9)/5V_PRI(4)/12V_SEC(10)/12V_PRI(10)/12V_RAW(2)→Power`；共 137 个；`forceLabel` 5 脚（U7-7 GND、U1-20 3V3、U1-38 3V3、J3-4 3V3、J4-4 5V_SEC）保留同名网络标签（相邻脚间距仅 10，避让）；`flagRot=180` 2 处（U5-2 COM、C_BKIN-2）；`bend` 9 处（Q1/Q3/Q6/Q7/Q8 源极、C4/C5/C6/C_BKIN 下脚，直角拐弯使标签水平）。
- **lcsc_sync（gen_report.json）**：`{source:'hardware/bom/LCSC_MAP_v1.6.json', map_version:'v1.6', total:139, matched:114, replaced_from_lib:16, placeholder:[9], diff:[]}`。`placeholder` 9 位：`F1,C_DC1,C_DC2,C2,C3`（MAP 真 LCSC 不在系统库，符号占位）+ `L1,L2,L3,T1`（自绕，占位符号 + `自绕（外购磁材）`）。
- **DRC**：**0 error / 5 warn**：`ATTRMATCHCODE` 4 组（30+30+30+6=96 件）+ `CHECKFLOATPIN` 1 组 28 脚（NC）；无 `NETOBJECTONGRID`、无 `SHOWDANDLING`；矩形/文字/网络符号未引入新告警。无单脚网；NC 28。
- **未连接引脚**（NC）不画线不贴标签，清单见 `gen_report.json` `ncPins`（28）。

## 实测 API 要点（v4.1.128）

- `lib_Device.getByLcscIds(id)` 返回 `{libraryUuid, name, uuid, footprintName, otherProperty, ...}`；`sch_SourcePrimitiveComponent.add` 的 `libraryUuid/name` 取解析结果。
- **网络符号**：`sch_SourcePrimitiveComponent.addNetFlag({projectId, schematicName, pageName, type:'Power'|'Ground'|'ProtectGround'|'AnalogGround', net, x, y, rotation?, mirror?})`；锚点即引脚连接点；`rotation=0` 时 Power 朝上（T 杠在 y+10、文字居中在 y+10）、Ground/ProtectGround 朝下（竖线 10 + 三横杠至 y−19，不显示文字）；`rotation=180` 朝上地符号；接点放对后与网络标签/其它页同名网络完全互连（探针实测：flag ↔ label ↔ 跨页 label 均同网，见 `.workbuddy/overnight/SCHEMA_V17.md`）。
- **网络标签方向**：`addNetLabel({net,x,y,rotation:0,mirror})` 在水平 stub 上：`mirror=false` 文字向右、`mirror=true` 文字向左；在竖直 stub（top/bottom 引脚）上软件自动把标签存为 `rotation:90`（竖排向上）——因此底部带标签引脚改用直角拐弯 stub（水平收尾）使标签水平向右。
- **文本/矩形**：`sch_SourcePrimitiveText.add({projectId,schematicName,pageName,text,x,y})`（x,y 为文字左基线；默认 Arial 7px，无样式参数；中文/箭头/± µ Ω 等正常渲染）；`sch_SourcePrimitiveRectangle.add({...,x,y,width,height})`（左下角，黑 1px 无填充）。二者不影响网表，DRC 不告警。旧图元 API `sch_PrimitiveText/Rectangle.create` 不落盘到 Source（探针确认），未采用。
- **属性显示**：`sch_SourcePrimitiveComponent.updateAttribute({...,primitiveId,key:'Value'|'Name',valueVisible:false})` 仅改显示开关与位置，不改属性值（网表/ BOM 的 Value 仍保留）；隐藏 `Name` + `Value` 才彻底去掉位号下方的 MAP 长文本。
- `sch_SourcePin.getGeometry` 返回 `pinNumber/pinName/side/x/y/length/bodyBBox`；不同 LCSC 符号引脚编号/极性可能不同，换料后必须回读 `gen_report.json` 的 `pin:name` 并按脚名/极性规范核对方向。
- 多页：`dmt_Schematic.createSchematicPage` 增页，同名网络标签/网络符号跨页互连；`getSvgFile(name)` 返回 zip → `extract_svgs.py` 解为 10 个独立 SVG。**`verify_main.py` 只读 10 个独立 SVG，不依赖 zip；交付目录不保存 zip。**
- `getNetlistFile(name,'Protel2')`/`saveFileToFileSystem` 正常；`sch_Drc.check(false,false,true)` 返回数组；`getBomFile` 在 headless 仍抛 `TypeError: Cannot read properties of undefined (reading 'uuid')`，BOM 由真实网表解析生成。
- 仓库内 `.eprj3` 复制后可用新 session `open --path <绝对路径>` 打开回读（10 页源 5.5 MB，需等待加载；`reopen_report.json`：10 页 / 139 器件 / 74 网 / DRC 5 warn / 0 error）。
