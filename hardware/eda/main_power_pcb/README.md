# main_power_pcb — v1.6 PCB 前置探针（嘉立创 EDA CLI 真实建板副本）

> 性质：**可行性探针 / 建板脚手架**，不是最终 PCB 布局，**不产 Gerber、不打板**。基线 v1.6（ECO-007，tag `order-ready-v1.6`），板框 180×120 取 `docs/ECO/ECO-008-草案.md` 推荐方案 A2（**草案未签核**，签核前不改 v1.6 任何已签核数值）。
> 已签核的 `hardware/eda/main_power/MainPower_24V_Isolated/` **未被改动**（其中 `pcb/PCB1.epcb2` 仍是 312 字节空占位）。

## 1. 内容

| 路径 | 说明 |
| --- | --- |
| `MainPower_PCB_probe/` | 工程副本（由 `hardware/eda/main_power/MainPower_24V_Isolated/` 复制 + 改名后经 EDA CLI 写入）：`Schematic_main_power`（4 页，未改）+ `PCB1.epcb2`（**139 器件 / 74 网 / 4 层铜 / 板框层 180×120 / 139 件粗摆（封装原点=占位框中心）/ 4×M3 非金属化安装孔 / 4 个孔禁布圆 r4.6 / 隔离带禁布 50..56×全高 / 机械层 52..54 铣槽引导线 / 顶层 LED10_A 2 段走线（12mil）/ 1 个 GND 过孔 Ø12·24mil / 底层 GND 实心覆铜 55×43mm / NRST 跨层：顶层 1 段 → NRST 过孔 Ø12·24mil @(6760,3860)mil → 底层 3 段 → THT 焊盘**） |
| `01_link_import_report.json` | Step 1 回读：`createBoard(sch,pcb) → 同一 Board` + `pcb_Document.importChanges(schUuid, true)` → `importOk:true, compsBefore:0, compsAfter:139, netsAfter:74` |
| `02_place_report.json` | Step 2 回读：`setCopperLayersOk:true`（1:Top / 2:Bottom / 15:Inner1 / 16:Inner2）、板框折线（layer 11, width 10 mil, 点列）、`placed:139, missing:[]` |
| `02b_mech_report.json` | Step 2.5 回读（机械要素，docs/21 §3 / ECO-008 草案 A2 坐标）：4 个安装孔（layer 12、非金属化、孔 ROUND Ø3.2mm=125.984mil、空网络、孔心 (6,6)(174,6)(6,114)(174,114)）、4 个孔禁布圆 r=4.6mm、隔离带矩形 50..56×0..120mm、铣槽引导线（layer 14, 52..54×0..120mm, 宽 10mil），区域规则 `[2,5,6,7,8]` |
| `02c_copper_report.json` | Step 2.6 回读（走线/过孔/覆铜能力探针）：`trackPick`=LED10_A（第 7 个候选，狗腿 -870 mil，2 段，顶层 12mil）、`viaCreated`（GND 通孔 12/24 mil，落点 (148,92)mm，最近焊盘净空 1277.9 mil）、`pourCreated`（底层 GND `PROBE_GND_POUR` 55×43mm，`rebuildAllCopperRegions` 1 poured / 1 fill，366 ms）、`drcBefore/drcAfter`（Connection Error 74→73 网络、361→360 叶；Clearance Error 5→5 叶不新增；GND 66→67 = 独立过孔未获连通认可） |
| `02d_via_route_report.json` | Step 2.7 回读（2 层跨层整网络布通探针）：NRST（Top SMD `(6696.1,3934.5)` ↔ THT `(4932.1,4540)` mil）顶层 1 段 `(6696.1,3934.5)→(6760,3860)` + 过孔 `NRST` Ø12/24 mil VIA=0 @(6760,3860) + 底层 3 段 `(6760,3860)→(6550,3990)→(4990,4500)→(4932.1,4540)`（宽 12 mil）；`drcBefore/drcAfter`：Connection Error **73→72 网、360→358 叶，NRST 清零**；Clearance Error 5→5 不新增；`drcAfterReopenCheck` 与 `drcAfter` 一致；回读 `nrstLines`=4、`nrstVias`=1 |
| `03_check_report.json` | Step 3 回读：`stackup`（总厚 1.6 mm）、139 器件坐标/旋转/层/焊盘数、板框折线、`mechPolylines`（层 14 槽线）、`mechPads`（层 12 且 `number==''` 的 4 个安装孔；另 `nPadsLayer12` 含 129 个 THT 器件焊盘）、`regions`（5 个禁止区域）、`copperLines`（6 = LED10_A 2 + NRST 4）/`copperVias`（2 = GND + NRST）/`copperPours`（1）、`nets`（74）、`pcbNetlistComponents/Nets`（139/74）、PCB 级 DRC（`drcPass:false`，未布线预期；`drcObjTypes` / `drcProhibitedDevices`：禁止区域只标记骑跨件 U4/T1/PS1） |
| `probe_summary.json` | 汇总（`status: PASS`、`gerber_generated: false`、计数、`mech` 摘要、`copper` 摘要、`via_route` 摘要、DRC 摘要与说明） |

## 2. 可复现命令

```bash
# 需本机 lceda-pro CLI；会重建客户端工作区里的 MainPower_PCB_probe 副本并回写本目录
D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe tools/eda/main_power/pcb_probe.py
# 只读校验（入 run_all.sh）：
D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe -m unittest discover -s tools/test -p "test_pcb_probe.py"
```

脚本：`tools/eda/main_power/pcb_probe.py`（编排）+ `tools/eda/main_power/pcb_10_link_import.js` / `pcb_20_place.tmpl.js`（`__CFG__` 注入）/ `pcb_25_mech.tmpl.js`（`__CFG__` 注入）/ `pcb_26_copper.tmpl.js`（`__CFG__` 注入）/ `pcb_27_via_route.tmpl.js`（`__CFG__` 注入）/ `pcb_30_check.js`；测试：`tools/test/test_pcb_probe.py`（**29 项**：A–E 14 项 + F 机械要素 6 项 + G 铜层能力 6 项 + H 跨层能力 3 项）。

## 3. EDA CLI 4.1.128 PCB API 实测要点（踩坑记录）

1. **导入网表必须先入 Board**：新工程模板自带游离 `Board1/PCB1`，而 `gen_main_power.js` 的 `createSchematic()` 建的原理图不在 Board 下 → `pcb_Document.importChanges(schUuid, true)` 恒返回 `false`。解：`dmt_Board.createBoard(schematicUuid, pcbUuid)` 把原理图和 PCB 纳入同一 Board（返回板名，如 `Board_main_power`），再 `importChanges(schUuid, true)` → **139 器件 / 74 网**一次导入成功（也无需手工 `pcb_PrimitiveComponent.create`）。
2. **`pcb_Net.setNetlist('Protel2'/'JLCEDA', …)` 无头下不落地**：返回 `true` 但器件/网络不变（不可作为同步手段）；`sch_Netlist.getNetlist('JLCEDA')` 需先激活原理图页，返回 413 KB / 139 件 JSON。
3. **板框层 `BOARD_OUTLINE = 11` 只能用 `pcb_PrimitivePolyline.create`**（`pcb_PrimitiveLine.create` 的 remarks 明确不适用板框层）；路径用 `eda.pcb_MathPolygon.createPolygon([x0,y0,'L', …])` 构造，线宽 10 mil。
4. **铜层数**：`pcb_Layer.setTheNumberOfCopperLayers(4)`；`getAllLayers().filter(type==='SIGNAL')` 会列出全部 34 个候选层，实际生效看前 4 个（1/2/15/16）与 `getStackup()`（总厚 62.99 mil = 1.6 mm）。
5. **摆放**：`pcb_PrimitiveComponent.modify(primitiveId, {x, y, rotation, layer})`；坐标 **mil**。`hardware/pcb/placement_v16.json` 原点在左下、y 向上 → 换算 `X = cx·39.37007874`、`Y = (H − cy)·39.37007874`（H=120 mm）；封装原点落在占位框中心（粗摆）。
6. **PCB 级 DRC**：`pcb_Drc.check(true,false,false)` → `false`（未布线/未铺铜：2 组违规 = 板框-焊盘间距 + 连接错误），属预期；`check(true,false,true)` 返回分组树（`drcMs≈0.7s`）。
7. **运行环境坑**：`shutil.rmtree` 可能被安全回收站拦截；无头会话关闭后服务进程仍持有工程副本句柄 → 重跑前 `lceda-pro stop` 再清理；刚 `open`（尤服务冷启动）时 `getAllSchematicsInfo/getAllPcbsInfo` 需轮询 ~10s 才可见。
8. **安装孔焊盘**：`pcb_PrimitivePad.create(layer=12, padNumber='', x, y, 0, ['ELLIPSE', d, d], '', ['ROUND', d], 0,0,0, false, 0)`（`layer` 只能 1/2/12）。**THT 器件焊盘也在 MULTI(12)**（本板 129 个）→ 回读必须按 `layer==12 && number==''` 才能只取 4 个独立安装孔。
9. **禁止区域**：`pcb_PrimitiveRegion.create(12, poly, [2,5,6,7,8], name, lineWidth, false)`，规则枚举 `NO_COMPONENTS=2 / NO_WIRES=5 / NO_FILLS=6 / NO_POURS=7 / NO_INNER_ELECTRICAL_LAYERS=8`；圆 `['CIRCLE', cx, cy, r]`、矩形 `['R', x, y, w, h, 0, 0]`（`(x,y)` 为 Y-up 左上角）。保存重开后 `get()` 回读：`ruleType` 顺序变 `[2,6,5,7,8]`（按集合比）、`getState_RegionName()` 丢失、`lineWidth` 变 0.2（轮廓线宽，不影响几何）→ 断言只看 `src` 几何与规则集合。
10. **机械层引导线**：`pcb_PrimitivePolyline.create('', 14, poly, 10, false)`（`MECHANICAL=14`）；`pcb_PrimitivePolyline.get(ids)` 同时返回层 11 板框与层 14 槽线，按 `getState_Layer()` 过滤。
11. **坐标翻转**：设计坐标（原点左下、y 向上 mm）→ EDA `X=x·K, Y=(H−y)·K`（同摆放）；孔/带/槽对 Y 对称，翻转前后几何等价。机械要素 `pcb_25_mech.tmpl.js` 的 `x_mil/y_mil` 按此公式记录。
12. **走线**：`pcb_PrimitiveLine.create(net, layer, sx, sy, ex, ey, width, lock)`；焊盘 `pcb_PrimitivePad.get()` 的 X/Y 是绝对坐标。10 个 2 脚顶层网络直连段全被相邻异网焊盘挡 → 2 段狗腿（垂直平分线 ±10..2000mil 扫描）首条净空路径 = LED10_A @ -870mil。
13. **RECT 焊盘净空**：外接圆用半对角线 `hypot(w,h)/2`（用 `max/2` 会低估角部：14mil 模型下仍被 DRC 判 0.5mil 贴边 `RL10_1`）。
14. **覆铜**：`pcb_PrimitivePour.create(net, layer, poly, 'solid', preserveSilos, name, priority, lineWidth, lock)` 后**必须** `rebuildAllCopperRegions()`（返回 poured 数组）；`getState_PourFills()` 返回 `[{path:{complexPolygon},lineWidth,fill,id}]`。
15. **已知未决（Step 2.7 后口径修正）**：底层 GND 覆铜 fill 覆盖过孔，但 DRC 仍报 `Via(GND): e0` 未连接（重开 + rebuild 复测一致）；Step 2.7 已证同板 NRST 经「顶层走线→过孔→底层走线→THT 焊盘」整网络布通后 Connection Error 清零 → **过孔跨层走线被 DRC 认可**，Step 2.6 的 GND 叶子未减少属部分连通/覆铜在 DRC 叶子计数上的未决行为，不能归因为过孔不导通。
16. **部分连通 DRC 叶子不稳定（探索实测）**：2 脚网整网布通立即清零（LED11_A 73→72 网 / 360→358 叶）；3 脚网 Q9_G 只连 2 焊盘 → 3→2 叶；但对 66 脚 GND 批量 12 对相邻焊盘直连（同几何）只减 6 叶（部分对 −1、部分不变，重开一致），GND 过孔经走线连焊盘亦未减 → **连通性判据只认「整网络布通清零」**。
17. **跨层走线**：`pcb_PrimitiveVia.create(net, x, y, 12, 24)`（VIA=0）落点须距全部焊盘 ≥40 mil；同网顶层线段终点=过孔坐标、底层线段起点=过孔坐标、终点=同网 THT 焊盘中心即判连通；12 mil 线宽 + 18 mil 净空设计时 Clearance 不新增（NRST 5→5）。
18. **离线 A* 路由**：读全板 393 焊盘（net/layer/坐标/形状）→ 10 mil 栅格「到焊盘边缘距离」场（RECT 用半对角线；顶层障碍=全部异网焊盘，底层=仅层 12 THT 焊盘）→ 可行格净空 ≥18 mil 且避隔离带/孔禁布/板边 → 过孔格另需距全部焊盘（含同网）≥40 mil → 顶层 A* 到过孔格、底层 A* 到 THT 焊盘 + string-pulling → NRST 4 段 + 1 过孔；近似模型（distance 场）不足以正式布线净空签核（LED11_A 探索中曾因模型差 2 条 Clearance Error，正式阶段须真实净空检查）。

## 4. 未做（下一步，不属本探针）

- 隔离带 3 件例外规则（DRC 已证实全规则 `[2,5,6,7,8]` 会把骑跨件 **T1/U4/PS1** 标为 `Device to Prohibited Region` ×3，正是 ECO-008 E8-04 需“仅这 3 件例外”的依据；探针未加例外/未拆区域）；
- 按 `docs/19` 就近/热回路/Kelvin/栅极布局规则精摆（含封装原点偏移与实际 courtyard 对齐、跨带件 T1/U4/PS1 固定位；当前粗摆为封装原点=占位框中心）；
- 整板走线/过孔/覆铜/内层平面分割、PCB DRC 清零（现 2 组：禁止区域 3 件 + 板框–焊盘 2 脚 + 72 网未布线；Step 2.6/2.7 只验证了单网络走线/过孔/覆铜与 2 层跨层整网络布通 API 可用）、DFM、Gerber（严格等 ECO-008 签核 + Round 5 复评之后，严禁虚假 Gerber）；过孔↔覆铜连通性/部分连通 DRC 计数属已知未决，正式阶段以「整网络布通清零」为判据；
- 附注：本目录约 5.5 MB（含 `PCB1.epcb2`），可随时由 `pcb_probe.py` 重建。
