# tools/eda/main_power — 主电源原理图生成/导出/校验脚本（嘉立创 EDA CLI，v1.6 / ECO-007）

配套产物见 `hardware/eda/main_power/`。全部通过**真实** JLCEDA Pro 4.1.128 CLI（`$CLI`，本机示例 `D:/tool/soft/lceda/lceda-pro/lceda-pro.exe`，`HALF_OFFLINE`）执行，无模拟/无手改工程文件。

## 脚本一览（按执行顺序）

| 文件 | 作用 | 输出 |
| --- | --- | --- |
| `create_project.js` | 在客户端工作区用 `dmt_Project.createProject(..., 'eprj3')` 建工程 `MainPower_24V_Isolated`（落在客户端工作区 `projects/MainPower_24V_Isolated/`） | stdout JSON（工程 uuid） |
| `gen_main_power.js` | **主生成器**（ECO-007/v1.6）：清空旧原理图 → 建 `Schematic_main_power` + 4 页并改名 → 用 `lib_Device.getByLcscIds` 解析 **139** 个器件（`PARTS` 内嵌 `hardware/bom/LCSC_MAP_v1.6.json` 的 `lcsc/mpn/v`；`id` 为实际解析系统库件，MAP LCSC 取不到时 `ph` 注明占位；新增 R10/R11、TVS6 换 C283898）→ 两阶段：① 名义栅格 `x=100+140c, y=100+100r` 放置 + `sch_SourcePin.getGeometry` 取引脚后 0–9 单位对齐（138 件对齐，13 件平移，Q9 混合余数记入 `grid.partialParts`）→ ② 按引脚名/号映射 `NETS`（`VOUT_F/VOUT/VOUT_TERM` 回退、`OVP_REF` 新网、U8 第二比较器接线）→ 20 单位引出线 + 网络标签 → 端点碰撞自检 → 持久化/一致性等待 | `gen_report.json`（139 件、每脚 `pin:name=net`、NC 28、碰撞 0、`lcsc_sync`、`grid`、告警 0） |
| `sync_lcsc_from_map.py` | **E6-04/E7 对账脚本**：读取 MAP v1.6 + `gen_report.json` + `Netlist_main_power.net`/`BOM_main_power.csv`/`BOM_v1.6.csv`，逐位号核对 LCSC/MPN/Value（TVS6 允许 Value 文本覆盖 `SMAJ26A 26V TVS`），并检查无 `C99xxxx` 残留；可复跑 | `hardware/eda/main_power/lcsc_sync_report.json`；非 0 退出表示有差异 |
| `export_main_power.js` | 导出：`sch_ManufactureData.getNetlistFile(...,'Protel2')`、`getSvgFile`（多页返回 zip 包，暂存 `tools/eda/main_power/logs/svg_bundle_tmp.zip`，不落交付目录）、`sch_Drc.check(false,false,true)`、尝试 `getBomFile`（记录真实报错） | `export_report.json`；`hardware/eda/main_power/Netlist_main_power.net` |
| `extract_svgs.py` | **E6-08**：把临时 zip 中 4 页 SVG 解为独立 `hardware/eda/main_power/Schematic_main_power_<页>.svg` 并删除临时 zip（及任何遗留 `Schematic_main_power_svg.zip`） | 4 个独立 SVG |
| `verify_main.py` | 解析真实网表：① **64** 个手写关键网精确比对；② 生成器意图全量 74 网 diff；③ 139 器件/361 脚统计；④ **读 4 个独立 SVG 文件**（不依赖 zip）检查存在/非空/`<svg`；⑤ 由网表生成 `BOM_main_power.csv`；⑥ 对照 **BOM_v1.6.csv** 生成 `bom_crosscheck.csv`（`bom16_lcsc_match` 139/139 + 占位白名单）；⑦ 检查 BOM/网表无 `C99` 旧料；⑧ 读取 `gen_report.lcsc_sync`；⑨ 摘要 DRC | `hardware/eda/main_power/{verify_main.json,BOM_main_power.csv,bom_crosscheck.csv,drc_summary.json}` |
| `diff_eco007.py` | **ECO-007 证明脚本**：对比 `06e23b8`（v1.5）与当前网表/生成报告，断言连通性变化精确等于 E7-01/E7-02/E7-05 + R10/R11（无其他） | `hardware/eda/main_power/netlist_diff_v15_v16.json`；非 0 退出表示不符 |
| `diff_netlist_versions.py` | 历史 v1.4→v1.5 对比脚本（基线 `00f5992`；保留作记录） | `netlist_diff_v14_v15.json`（历史） |
| `compare_netlists.py` | 通用两份 Protel2 网表语义对比 | stdout JSON |
| `reopen_check.js` | 在**新 session** 打开仓库内 `.eprj3`（先等 ready），回读页名/开页/DRC/网表统计 | `reopen_report.json` |

## 复现步骤（相对仓库根 `<repo>`，`$CLI` 指向 lceda-pro）

```bash
CLI="${CLI:-D:/tool/soft/lceda/lceda-pro/lceda-pro.exe}"   # 本机示例，可按环境覆盖
# 0) 在任一已打开会话中建工程（工程落在客户端工作区 projects/MainPower_24V_Isolated）
"$CLI" invoke --session <anySid> --code-file tools/eda/main_power/create_project.js --timeout 60000
# 1) 打开工作区工程（记下返回的 sessionId）
"$CLI" open --path "<workspace>/projects/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
# 2) 生成（清空旧图 → 4 页 → 139 器件 → 361 导线 + 361 标签）
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/gen_main_power.js --timeout 420000 > tools/eda/main_power/gen_report.json
# 3) 导出 Netlist / DRC / SVG 临时包
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/export_main_power.js --timeout 180000 > tools/eda/main_power/export_report.json
# 4) 解出 4 个独立 SVG 并删除临时 zip（交付目录不留 zip）
python tools/eda/main_power/extract_svgs.py
# 5) 同步工程进仓库（覆盖已有目录内容）
rm -rf hardware/eda/main_power/MainPower_24V_Isolated && cp -r "<workspace>/projects/MainPower_24V_Isolated" hardware/eda/main_power/MainPower_24V_Isolated
# 6) 校验 + LCSC 对账 + ECO-007 diff 证明
python tools/eda/main_power/verify_main.py
python tools/eda/main_power/sync_lcsc_from_map.py
python tools/eda/main_power/diff_eco007.py 06e23b8
# 7) 新 session 打开仓库内工程回读（可选）
"$CLI" open --path "hardware/eda/main_power/MainPower_24V_Isolated/MainPower_24V_Isolated.eprj3" --headless true
"$CLI" invoke --session <sid2> --code-file tools/eda/main_power/reopen_check.js --timeout 90000 > tools/eda/main_power/reopen_report.json
```

## 生成器数据说明（`gen_main_power.js`）

- **PARTS 字段**：`d` 位号、`id` 客户端系统库解析用 LCSC、`lcsc` MAP 供应商 LCSC（仅当与 `id` 不同时写出）、`old` 上一版/换料来源 LCSC、`v` Value（MAP v1.6 value；TVS6 用指定文本 `SMAJ26A 26V TVS`）、`mpn` MAP v1.6 MPN、`ph` 占位原因（系统库缺件/自绕）、`p/c/r` 页/列/行。导出属性固定为 `Value`、`Manufacturer Part=mpn`、`Supplier Part=lcsc||id`、`LCSC=lcsc||id`。
- **lcsc_sync（gen_report.json）**：`{source:'hardware/bom/LCSC_MAP_v1.6.json', map_version:'v1.6', total:139, matched:114, replaced_from_lib:16, placeholder:[9], diff:[]}`。`placeholder` 9 位：`F1,C_DC1,C_DC2,C2,C3`（MAP 真 LCSC 不在系统库，符号占位）+ `L1,L2,L3,T1`（自绕，占位符号 + `自绕（外购磁材）`）。
- **TVS6（E7-01）**：`C283898` 在客户端系统库可命中（`SMAJ26A_C283898`，SMA 2P，MPN `SMAJ26A（DOWO 东沃）`），直接换真实库件；`Value=SMAJ26A 26V TVS`、`SupplierPart/LCSC=C283898`；`TVS6-1→VIN_U9`、`TVS6-2→PGND`（库引脚名为通用 1/2，按单向 TVS 符号约定 pin1=阴极 K、pin2=阳极 A）。
- **E7-02 网络回退**：`VOUT_F`={L3-2,C3-1,C3B-1,C3C-1,C3D-1,Rsh-1,U7-8}；`VOUT`={Rsh-2,U7-1,R1-1,R5-1,F2-1}；`VOUT_TERM`={F2-2,J2-1}；`VOUT_PRE` 已删；F2 `1=VOUT, 2=VOUT_TERM`。
- **E7-05 硬件 OVP**：新增 `R10`（C17395 `0805W8F1741T5E`，1=`3V3`, 2=`OVP_REF`）与 `R11`（C17414 `0805W8F1002T5E_C17414`，1=`OVP_REF`, 2=`GND`），位于第 4 页 `c7/r4`、`c8/r4`；`U8-5(2IN+)=VOUT_ADC`、`U8-6(2IN−)=OVP_REF`、`U8-7(2OUT)=BKIN`；`OVP_REF={R10-2,R11-1,U8-6}`。
- **网格/DRC**：138 件完全对齐、13 件平移、Q9 记入 `grid.partialParts`；`collisions=0`。DRC **0 error / 5 warn**：`ATTRMATCHCODE` 4 组（30+30+30+6=96 件，MAP 属性与库目录标签差异）、`CHECKFLOATPIN` 1 组 28 脚（J3-1/2、T1-2/5 及未用 IC/IO 脚），无 `NETOBJECTONGRID`、无 `SHOWDANDLING`。无单脚网；NC 28。
- **未连接引脚**（NC）不画线不贴标签，清单见 `gen_report.json` `ncPins`（28）。

## 实测 API 要点（v4.1.128）

- `lib_Device.getByLcscIds(id)` 返回 `{libraryUuid, name, uuid, footprintName, otherProperty, ...}`；`sch_SourcePrimitiveComponent.add` 的 `libraryUuid/name` 取解析结果。v1.6 新增 `C283898`(TVS6 SMAJ26A)、`C17395`(R10 1.74k 0805) 均命中系统库；仍取不到 4 个 MAP LCSC：`C142702`(F1)、`C3775356`(C_DC×2)、`C5178523`(C2/C3)，以符号占位但 SupplierPart/LCSC 按 MAP 真实编号。
- `lib_Device.search(kw, ...)` 可用；`batchSearchDevices` 在 v4.1.128 抛 shape 错误未用。
- `sch_SourcePin.getGeometry` 返回 `pinNumber/pinName/side/x/y`；**不同 LCSC 符号引脚编号/极性可能不同**，换料后必须回读 `gen_report.json` 的 `pin:name` 并按脚名/极性规范核对方向。
- 多页：`dmt_Schematic.createSchematicPage` 增页，同名网络标签跨页互连；`getSvgFile(name)` 返回 zip → `extract_svgs.py` 解为 4 个独立 SVG。**`verify_main.py` 只读 4 个独立 SVG，不依赖 zip；交付目录不保存 zip。**
- `getNetlistFile(name,'Protel2')`/`saveFileToFileSystem` 正常；`sch_Drc.check(false,false,true)` 返回数组；`getBomFile` 在 headless 仍抛 `TypeError: Cannot read properties of undefined (reading 'uuid')`，BOM 由真实网表解析生成。
- 仓库内 `.eprj3` 复制后可用新 session `open --path` 打开回读（见 `reopen_report.json`：139 器件/74 网/DRC 5 warn）。
