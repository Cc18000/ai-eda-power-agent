# tools/eda/main_power — 主电源原理图生成/导出/校验脚本（嘉立创 EDA CLI，v1.5 / ECO-006）

配套产物见 `hardware/eda/main_power/`。全部通过**真实** JLCEDA Pro 4.1.128 CLI（`$CLI`，本机示例 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`，`HALF_OFFLINE`）执行，无模拟/无手改工程文件。

## 脚本一览（按执行顺序）

| 文件 | 作用 | 输出 |
| --- | --- | --- |
| `create_project.js` | 在客户端工作区用 `dmt_Project.createProject(..., 'eprj3')` 建工程 `MainPower_24V_Isolated`（落在客户端工作区的 `projects/MainPower_24V_Isolated/`） | stdout JSON（工程 uuid） |
| `gen_main_power.js` | **主生成器**（ECO-006/v1.5）：清空旧原理图 → 建 `Schematic_main_power` + 4 页并改名 → 用 `lib_Device.getByLcscIds` 解析 **137** 个器件（`PARTS` 内嵌 `hardware/bom/LCSC_MAP_v1.5.json` 的 `lcsc/mpn/v`；`id` 为实际解析的系统库件，MAP LCSC 取不到时 `ph` 注明占位）→ 两阶段：① 名义栅格 `x=100+140c, y=100+100r` 放置 + `sch_SourcePin.getGeometry` 取引脚后 0–9 单位对齐（136 件对齐，13 件平移，Q9 混合余数记入 `grid.partialParts`）→ ② 按引脚名/号映射 `NETS` → 20 单位引出线 + 网络标签 → 端点碰撞自检 → 持久化/一致性等待 | `gen_report.json`（137 件、每脚 `pin:name=net`、NC 29、碰撞 0、`lcsc_sync`、`grid`、告警 0） |
| `sync_lcsc_from_map.py` | **E6-04 对账脚本**：读取 MAP v1.5 + `gen_report.json` + `Netlist_main_power.net`/`BOM_main_power.csv`/`BOM_v1.5.csv`，逐位号核对 LCSC/MPN/Value（TVS6 允许 Value 文本覆盖 `1SMA4752A 33V/1W zener`），并检查无 `C99xxxx` 残留；可复跑 | `hardware/eda/main_power/lcsc_sync_report.json`；非 0 退出表示有差异 |
| `export_main_power.js` | 导出：`sch_ManufactureData.getNetlistFile(...,'Protel2')`、`getSvgFile`（多页返回 zip 包，暂存 `tools/eda/main_power/logs/svg_bundle_tmp.zip`，不落仓库交付目录）、`sch_Drc.check(false,false,true)`、尝试 `getBomFile`（记录真实报错） | `export_report.json`；`hardware/eda/main_power/Netlist_main_power.net` |
| `extract_svgs.py` | **E6-08**：把临时 zip 中 4 页 SVG 解为独立 `hardware/eda/main_power/Schematic_main_power_<页>.svg` 并删除临时 zip（及任何遗留 `Schematic_main_power_svg.zip`） | 4 个独立 SVG |
| `verify_main.py` | 解析真实网表：① **63** 个手写关键网精确比对；② 生成器意图全量 73 网 diff；③ 137 器件/356 脚统计；④ **读 4 个独立 SVG 文件**（不依赖 zip）检查存在/非空/`<svg`；⑤ 由网表生成 `BOM_main_power.csv`；⑥ 对照 **BOM_v1.5.csv** 生成 `bom_crosscheck.csv`（LCSC 137/137 一致 + 占位白名单）；⑦ 检查 BOM/网表无 `C99` 旧料；⑧ 读取 `gen_report.lcsc_sync`；⑨ 摘要 DRC | `hardware/eda/main_power/{verify_main.json,BOM_main_power.csv,bom_crosscheck.csv,drc_summary.json}` |
| `diff_netlist_versions.py` | 对比基线 `00f5992`（v1.4）与当前网表：raw 引脚号 diff + 按引脚名（C/K 归一）语义 diff；输出语义等价证明 | `hardware/eda/main_power/netlist_diff_v14_v15.json` |
| `compare_netlists.py` | 通用两份 Protel2 网表语义对比（器件/属性/网络/引脚集合） | stdout JSON |
| `reopen_check.js` | 在**新 session** 打开仓库内 `.eprj3`（先等 ready），回读页名/开页/DRC/网表统计 | `reopen_report.json` |

## 复现步骤（相对仓库根 `<repo>`，`$CLI` 指向 lceda-pro）

```bash
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"   # 本机示例，可按环境覆盖
# 0) 在任一已打开会话中建工程（工程落在客户端工作区 projects/MainPower_24V_Isolated）
"$CLI" invoke --session <anySid> --code-file tools/eda/main_power/create_project.js --timeout 60000
# 1) 打开工作区工程（记下返回的 sessionId）
"$CLI" open --path "<workspace>/projects/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
# 2) 生成（清空旧图 → 4 页 → 137 器件 → 356 导线 + 356 标签）
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
# 3) 导出 Netlist / DRC / SVG 临时包
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
# 4) 解出 4 个独立 SVG 并删除临时 zip（交付目录不留 zip）
python tools/eda/main_power/extract_svgs.py
# 5) 同步工程进仓库（覆盖已有目录内容；先关闭仓库副本上的旧 session）
rm -rf hardware/eda/main_power/MainPower_24V_Isolated && cp -r "<workspace>/projects/MainPower_24V_Isolated" hardware/eda/main_power/MainPower_24V_Isolated
# 6) 校验（pass:true, 63/63 关键网, DRC 0 error/5 warn, BOM v1.5 LCSC 137/137）
python tools/eda/main_power/verify_main.py
python tools/eda/main_power/sync_lcsc_from_map.py
python tools/eda/main_power/diff_netlist_versions.py 00f5992
# 7) 新 session 打开仓库内工程回读（可选）
"$CLI" open --path "hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <sid2> --code-file tools/eda/main_power/reopen_check.js --timeout 90000 > tools/eda/main_power/reopen_report.json
```

## 生成器数据说明（`gen_main_power.js`）

- **PARTS 字段**：`d` 位号、`id` 客户端系统库解析用 LCSC（真实符号来源）、`lcsc` MAP/BOM v1.5 供应商 LCSC（仅当与 `id` 不同时写出）、`old` 上一版 LCSC（用于统计 `replaced_from_lib`）、`v` Value（MAP value；TVS6 用指定文本）、`mpn` MAP MPN、`ph` 占位原因（占位/自绕）、`p/c/r` 页/列/行。导出属性固定为 `Value`、`Manufacturer Part=mpn`、`Supplier Part=lcsc||id`、`LCSC=lcsc||id`。
- **lcsc_sync（gen_report.json）**：`{source:'hardware/bom/LCSC_MAP_v1.5.json', map_version:'v1.5', total:137, matched:112, replaced_from_lib:15, placeholder:[{des,reason,lib_lcsc,map_lcsc}×10], diff:[]}`。`matched` = 112 位未换料的同 MAP LCSC；`replaced_from_lib` = 15 位换到 MAP 系统库件（C0,C1,C8,D10,D11,F2,J1,J2,K1,K2,L4,Q7,Q8,Rsh,TVS1）；`placeholder` = 10 位（详见 hardware README §3）。
- **TVS6（E6-01）**：MAP LCSC `C49242706` 不在客户端系统库；采用系统库同型号 `1SMA4752A`（`C48580927`，SMA，`1=K/2=A`）符号占位，属性 `Supplier Part/LCSC=C49242706`、`Manufacturer Part=1SMA4752A（PDW 芯格诺）`、`Value=1SMA4752A 33V/1W zener`；网络 `TVS6-1[K]=VIN_U9`、`TVS6-2[A]=PGND`（阴极/阳极方向正确）。
- **TVS1 / D10 / D11 引脚号变化**：`TVS1` 换 C178227（`1=C/K→VIN_F, 2=A→PGND`）；`D10/D11` 换 KT-0805R/G（`1=A→LEDxx_A, 2=K→GND`）。电气方向不变，仅库符号引脚号与 v1.4 相反；`diff_netlist_versions.py` 语义 diff = 0。
- **网格/DRC**：136 件完全对齐、13 件平移、Q9 记入 `grid.partialParts`；`collisions=0`。DRC **0 error / 5 warn**：`ATTRMATCHCODE` 4 组（30+30+30+7=97 件，Value/属性按 MAP 对齐后与库目录标签差异）、`CHECKFLOATPIN` 1 组 29 脚（J3-1/2 + T1-2/5 + 未用 IC/IO 脚），无 `NETOBJECTONGRID`、无 `SHOWDANDLING`。无单脚网。
- **未连接引脚**（NC）不画线不贴标签，清单见 `gen_report.json` `ncPins`（29）。

## 实测 API 要点（v4.1.128）

- `lib_Device.getByLcscIds(id)` 返回 `{libraryUuid, name, uuid, footprintName, otherProperty, ...}`；`sch_SourcePrimitiveComponent.add` 的 `libraryUuid/name` 取解析结果。MAP v1.5 的 54 个唯一真实 LCSC 中 50 个可命中，4 个取不到：`C142702`(F1)、`C3775356`(C_DC×2)、`C49242706`(TVS6)、`C5178523`(C2/C3)。
- `lib_Device.search(kw, ...)` 可用；`batchSearchDevices` 在 v4.1.128 抛 shape 错误未用。
- `sch_SourcePin.getGeometry` 返回 `pinNumber/pinName/side/x/y`；**不同 LCSC 符号引脚编号/极性可能不同**，换料后必须回读 `gen_report.json` 的 `pin:name` 并按脚名核对方向。
- 多页：`dmt_Schematic.createSchematicPage` 增页，同名网络标签跨页互连；`getSvgFile(name)` 返回 zip（`SCH_<sch>_<n>-<page>_<date>.svg`）→ `extract_svgs.py` 解为 4 个独立 SVG。**`verify_main.py` 只读这 4 个独立 SVG，不再依赖 zip；交付目录不保存 zip。**
- `getNetlistFile(name,'Protel2')`/`saveFileToFileSystem` 正常；`sch_Drc.check(false,false,true)` 返回数组；`getBomFile` 在 headless 仍抛 `TypeError: Cannot read properties of undefined (reading 'uuid')`，BOM 由真实网表解析生成。
- 仓库内 `.eprj3` 复制后可用新 session `open --path` 打开回读（见 `reopen_report.json`）。
