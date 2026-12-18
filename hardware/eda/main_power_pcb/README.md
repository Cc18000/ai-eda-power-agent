# main_power_pcb — v1.6 PCB 前置探针（嘉立创 EDA CLI 真实建板副本）

> 性质：**可行性探针 / 建板脚手架**，不是最终 PCB 布局，**不产 Gerber、不打板**。基线 v1.6（ECO-007，tag `order-ready-v1.6`），板框 180×120 取 `docs/ECO/ECO-008-草案.md` 推荐方案 A2（**草案未签核**，签核前不改 v1.6 任何已签核数值）。
> 已签核的 `hardware/eda/main_power/MainPower_24V_Isolated/` **未被改动**（其中 `pcb/PCB1.epcb2` 仍是 312 字节空占位）。

## 1. 内容

| 路径 | 说明 |
| --- | --- |
| `MainPower_PCB_probe/` | 工程副本（由 `hardware/eda/main_power/MainPower_24V_Isolated/` 复制 + 改名后经 EDA CLI 写入）：`Schematic_main_power`（4 页，未改）+ `PCB1.epcb2`（**139 器件 / 74 网 / 4 层铜 / 板框层 180×120 / 139 件粗摆（封装原点=占位框中心）**） |
| `01_link_import_report.json` | Step 1 回读：`createBoard(sch,pcb) → 同一 Board` + `pcb_Document.importChanges(schUuid, true)` → `importOk:true, compsBefore:0, compsAfter:139, netsAfter:74` |
| `02_place_report.json` | Step 2 回读：`setCopperLayersOk:true`（1:Top / 2:Bottom / 15:Inner1 / 16:Inner2）、板框折线（layer 11, width 10 mil, 点列）、`placed:139, missing:[]` |
| `03_check_report.json` | Step 3 回读：`stackup`（总厚 1.6 mm）、139 器件坐标/旋转/层/焊盘数、板框折线、`nets`（74）、`pcbNetlistComponents/Nets`（139/74）、PCB 级 DRC（`drcPass:false`，未布线预期） |
| `probe_summary.json` | 汇总（`status: PASS`、`gerber_generated: false`、计数与 DRC 摘要） |

## 2. 可复现命令

```bash
# 需本机 lceda-pro CLI；会重建客户端工作区里的 MainPower_PCB_probe 副本并回写本目录
D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe tools/eda/main_power/pcb_probe.py
# 只读校验（入 run_all.sh）：
D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe -m unittest discover -s tools/test -p "test_pcb_probe.py"
```

脚本：`tools/eda/main_power/pcb_probe.py`（编排）+ `tools/eda/main_power/pcb_10_link_import.js` / `pcb_20_place.tmpl.js`（`__CFG__` 注入）/ `pcb_30_check.js`；测试：`tools/test/test_pcb_probe.py`（14 项）。

## 3. EDA CLI 4.1.128 PCB API 实测要点（踩坑记录）

1. **导入网表必须先入 Board**：新工程模板自带游离 `Board1/PCB1`，而 `gen_main_power.js` 的 `createSchematic()` 建的原理图不在 Board 下 → `pcb_Document.importChanges(schUuid, true)` 恒返回 `false`。解：`dmt_Board.createBoard(schematicUuid, pcbUuid)` 把原理图和 PCB 纳入同一 Board（返回板名，如 `Board_main_power`），再 `importChanges(schUuid, true)` → **139 器件 / 74 网**一次导入成功（也无需手工 `pcb_PrimitiveComponent.create`）。
2. **`pcb_Net.setNetlist('Protel2'/'JLCEDA', …)` 无头下不落地**：返回 `true` 但器件/网络不变（不可作为同步手段）；`sch_Netlist.getNetlist('JLCEDA')` 需先激活原理图页，返回 413 KB / 139 件 JSON。
3. **板框层 `BOARD_OUTLINE = 11` 只能用 `pcb_PrimitivePolyline.create`**（`pcb_PrimitiveLine.create` 的 remarks 明确不适用板框层）；路径用 `eda.pcb_MathPolygon.createPolygon([x0,y0,'L', …])` 构造，线宽 10 mil。
4. **铜层数**：`pcb_Layer.setTheNumberOfCopperLayers(4)`；`getAllLayers().filter(type==='SIGNAL')` 会列出全部 34 个候选层，实际生效看前 4 个（1/2/15/16）与 `getStackup()`（总厚 62.99 mil = 1.6 mm）。
5. **摆放**：`pcb_PrimitiveComponent.modify(primitiveId, {x, y, rotation, layer})`；坐标 **mil**。`hardware/pcb/placement_v16.json` 原点在左下、y 向上 → 换算 `X = cx·39.37007874`、`Y = (H − cy)·39.37007874`（H=120 mm）；封装原点落在占位框中心（粗摆）。
6. **PCB 级 DRC**：`pcb_Drc.check(true,false,false)` → `false`（未布线/未铺铜：2 组违规 = 板框-焊盘间距 + 连接错误），属预期；`check(true,false,true)` 返回分组树（`drcMs≈0.7s`）。
7. **运行环境坑**：`shutil.rmtree` 可能被安全回收站拦截；无头会话关闭后服务进程仍持有工程副本句柄 → 重跑前 `lceda-pro stop` 再清理；刚 `open`（尤服务冷启动）时 `getAllSchematicsInfo/getAllPcbsInfo` 需轮询 ~10s 才可见。

## 4. 未做（下一步，不属本探针）

- 隔离带 keepout / 开槽（T1/U4/PS1 带内坐标）、安装孔 4×M3（6,6)(174,6)(6,114)(174,114) 全层无铜、Dy 限高区；
- 按 `docs/19` 就近/热回路/Kelvin/栅极布局规则精摆（含封装原点偏移与实际 courtyard 对齐、跨带件 T1/U4/PS1 固定位）；
- 过孔/走线/铺铜/内层平面分割、PCB DRC 清零、DFM、Gerber（严格等 ECO-008 签核 + Round 5 复评之后，严禁虚假 Gerber）；
- 附注：本目录 5.3 MB（含 1.66 MB `PCB1.epcb2`），可随时由 `pcb_probe.py` 重建。
