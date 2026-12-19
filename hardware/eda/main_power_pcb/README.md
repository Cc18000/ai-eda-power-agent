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
| `02e_auto_route_report.json` | **Step 2.8 回读（官方极速自动布线器探针，独立于 `pcb_probe.py` 的副本工程）**：在 Step 2.7 之后的探针副本上 `pcb_Document.startAutoRouting({optimization:2(ULTRA_FAST), existingPrimitiveMode:'keep', engineConfig:{grid:{pitch:5}, skipNets:[8 个首轮未通网]}})` 作业模型；`finalStatus.state=completed`，日志 54 行（含「极速引擎布线完成」「已写回：过孔 186、导线 1231、新建铺铜 0、重建铺铜 1」）；回读铜图元 `lines 6→1261`、`vias 2→188`、`pours 1`，`layerHist {L1:814,L2:160,L15:145,L16:142}`、`widthHist {10:1255,12:6}`、`viaHist {12/24:188}`、`byNet` 64 个网络 |
| `auto_route_summary.json` | Step 2.8 汇总（`status: PASS`、引擎/配置、作业终态与耗时、铜计数、DRC 前后：Connection Error **72 网/358 叶 → 16 网/56 叶**，Clearance Error **5→5 不新增**；`gerber_generated:false`、`project_copy_in_repo:false`） |
| `02f_plane_class_report.json` | **Step 2.9 回读（极速引擎网络类线宽 + 内电层平面探针，独立副本 `MainPower_PCB_plane`）**：`engineConfig` = `layers:[{1,signal,H},{2,signal,V},{15,plane,net:'GND'},{16,signal,H}]` + `classes:[PWR_WIDE(12 功率网,width 30,widths[30,20,12],neck 12,layers[1,2]), SIG_DEFAULT('*',width 12,neck 8,layers[1,2])]` + `grid.pitch=5` + `skipNets` 8 难网；叠层不改（15/16 仍 SIGNAL）；`finalStatus.state=completed`，日志 74 行（`routing layers 1,2,16`、`width tiers 8/10/12/20/30`、`plane net GND IC pins/fan-out`、`pathfinder converged at pass 4 reroutes 12`、`segs 1725 vias 381 len 275126 violations 0 … planeOpen .4`、`已写回：过孔 381、导线 1447、新建铺铜 1、重建铺铜 2`）；回读 `lines 6→1475`、`vias 2→383`、`pours 1→2`（新增 L15 `AUTO_GND_L15` GND solid 平面铺铜）、`layerHist {L1:996,L2:479}`、`widthHist {8:35,12:1254,20:21,30:165}`、`viaHist {12/24:383}` |
| `plane_class_summary.json` | Step 2.9 汇总（`status: PASS`、引擎/配置、`layers_before/after_save` 仍 4 SIGNAL 层、`plane_mode`/`exploration_boundary`、作业终态/关键日志、铜计数、回读（含 `new_pours`、`nets_with_30mil`、`net_widths_selected`）、DRC：Connection Error **72 网/358 叶 → 16 网/56 叶**、Clearance Error **5→5 不新增**；`gerber_generated:false`） |

## 2. 可复现命令

```bash
# 需本机 lceda-pro CLI；会重建客户端工作区里的 MainPower_PCB_probe 副本并回写本目录
D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe tools/eda/main_power/pcb_probe.py
# 只读校验（入 run_all.sh）：
D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe -m unittest discover -s tools/test -p "test_pcb_probe.py"
# Step 2.8 官方极速自动布线器探针（从上面的探针副本再复制一份到 MainPower_PCB_auto，~1 分钟；不改本目录副本）
D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe tools/eda/main_power/pcb_auto_probe.py
D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe -m unittest discover -s tools/test -p "test_pcb_autoroute.py"
# Step 2.9 极速引擎网络类线宽+内电层平面探针（复制副本到 MainPower_PCB_plane，~30 s；不改本目录副本）
D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe tools/eda/main_power/pcb_plane_probe.py
D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe -m unittest discover -s tools/test -p "test_pcb_plane_class.py"
```

脚本：`tools/eda/main_power/pcb_probe.py`（编排）+ `tools/eda/main_power/pcb_10_link_import.js` / `pcb_20_place.tmpl.js`（`__CFG__` 注入）/ `pcb_25_mech.tmpl.js`（`__CFG__` 注入）/ `pcb_26_copper.tmpl.js`（`__CFG__` 注入）/ `pcb_27_via_route.tmpl.js`（`__CFG__` 注入）/ `pcb_30_check.js`；测试：`tools/test/test_pcb_probe.py`（**29 项**：A–E 14 项 + F 机械要素 6 项 + G 铜层能力 6 项 + H 跨层能力 3 项）。
Step 2.8：`tools/eda/main_power/pcb_auto_probe.py`（编排）+ `pcb_28_autoroute.tmpl.js`（`__CFG__` 注入）；测试 `tools/test/test_pcb_autoroute.py`（**8 项**：A 汇总 + B 引擎配置 + C 作业终态/日志 + D 铜几何回读 + E DRC + F 一致性/边界）。**自动布线后的工程副本不复制回仓库**（~5 MB，可由脚本 ~1 分钟复现；证据即两份 JSON）。
Step 2.9：`tools/eda/main_power/pcb_plane_probe.py`（编排）+ `pcb_29_plane_class.tmpl.js`（`__CFG__` 注入）；测试 `tools/test/test_pcb_plane_class.py`（**10 项**：A 汇总 + B 引擎配置/叠层未改 + C 作业终态/日志（writeback/plane/tiers）+ D 铜计数/平面铺铜/层限制/线宽分档 + E DRC + F 一致性/边界）。布线后工程副本（`MainPower_PCB_plane`）同样不复制回仓库。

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

19. **官方极速自动布线器（Step 2.8 实测）**：`pcb_Document.startAutoRouting({optimization:2, existingPrimitiveMode:'keep', engineConfig})` 返回 `{jobId:'fe-auto-…'}` 立即返回（实测 0–1 ms），用 `getAutoJobStatus(jobId)` 轮询到 `running→completed`、`getAutoJobLog(jobId)` 读 `{logs:[{level,message}], progress, result:null}`（极速引擎 `result` 恒 `null`）。**全板 74 网直接跑**（探索，未入探针）：默认网格 pitch 1.9685 mil → `grid 3606×2407`，单 pass 就要数分钟；改 `engineConfig.grid.pitch=5` → `grid 1423×951`，首轮 ~11 s 布完 66 网、8 网 open（BST_B/BST_A/LO_A/LO_B/SW_B/SEC_B/VOUT_F/5V_SEC），随后主协商 pass 到 pass 22 仍 `best 8 open`（`pf early stop`），**623 s 未进终态**（job 停在 running/20%），`cancelAutoJob` 后几何不提交（`countsBefore==countsAfter`，符合文档「只在 completed 提交」）。→ **不能把极速引擎当整板一键布线**；`pfPasses/rounds` 字段未改变该行为。
20. **skipNets 后作业 ~13 s 完成并写回**：`skipNets` 填上面 8 个首轮未通网 → 首轮 0 open，无主协商，~10.7 s `completed`，写回 186 过孔 / 1231 导线（几何清洗「合并共线段 264」；最终回读 1261 段 = 既有 6 + 新增 1255，log 的「导线 1231」是清洗前计数），`重建铺铜 1`（Step 2.6 的 55×43mm GND 覆铜保留并重建）。引擎日志 `segs 1559 vias 186 len 285589 violations 0 open 3V3(2) 5V_PRI(2) GND(2) PGND(3) PWM_A(2) PWM_A_MCU(2) PWM_B(2) PWM_B_MCU(2)`：**自报净空违规 0** 与 DRC Clearance 5→5 一致；但 DRC Connection Error 仍余 **16 网/56 叶**（除 8 个 skip 网外，还有 3V3/5V_PRI/GND/PGND/PWM_A/PWM_B/PWM_A_MCU/PWM_B_MCU 各 2–4 叶——这些网在引擎"sealed precheck"里是被成组保护的半密封网，`sealed .1(3V3) .8(5V_PRI) .4(GND) .2(PGND) .7(PWM_A) …`，引擎判 open 的口径与 DRC 叶子数不完全一致）。**极速引擎把 Inner1(15)/Inner2(16) 当普通布线层用**（L15 145 段 / L16 142 段）→ 正式阶段若内层要做 GND/PGND 平面，必须用 `engineConfig.layers[].use='plane'` 或在 `skipNets` 排除平面网络。默认线宽 10 mil（`auto-cal clr 5.9843/5.9843 neck 10 via 24.0158/12.0078`；本探针未写 classes 宽度档 → 全部新铜 10 mil、过孔 Ø12/24）。`invoke --timeout` 单位是 **毫秒**（传 270 会被当成 270 ms 预算，实测 270 ms 即 `REQUEST_TIMEOUT`）。

21. **内电层 `use='plane'` 与引擎 top/bottom 校验缺陷（Step 2.9 实测）**：`pcb_Layer.modifyLayer(15/16,{type:'PLANE'})` 可用（`getAllLayers()` 回读 type PLANE 且保存后保留）；但 ULTRA_FAST 板模型把启用铜层**按 id 升序**排成 `[1,2,15,16]`，worker 取 `st.layers[0]` / `st.layers[last]` 当 top/bottom 要求 `use==='signal'` → 4 层板只要 **id 最大的铜层 16 的 use 不是 signal**（`engineConfig.layers` 把 16 写成 `plane`，或叠层类型改 PLANE），作业 ~1 s 在 `布线计算 20%` 失败 `AUTOROUTE_WORKER_FAILED: top and bottom layer must be signal layers`，不写回几何（`countsBefore==countsAfter`）。可行路径：**叠层不改**（15/16 保持 SIGNAL），在 `engineConfig.layers` 声明 `{id:15,use:'plane',net:'GND'}` 并保持 16=signal。worker 只对 `use==='plane' && type!=='PLANE'` 的层在输出 `pours[]` 追加整层铺铜（写回 `AUTO_<net>_L<layer>`，solid，`重建铺铜` +1）；真实 `type==='PLANE'` 内层需板内已有平面多边形（`st.planes`）否则不建铺铜。
22. **网络类线宽 `classes`（Step 2.9 实测）**：`classes:[{name,nets,width,widths,neck,priority,layers}]` 首匹配命中即停；`widths:[30,20,12]`+`neck:12`+`width:30` → 日志 `width tiers 8/10/12/20/30`（8 来自 `SIG_DEFAULT.neck`，10 为默认档），回读 `widthHist {8:35,12:1254,20:21,30:165}`：30 mil 只落 PWR_WIDE 的 9 个功率网（`SW_A 45 / 12V_PRI 41 / VOUT 36` 等），8 mil 落信号网细颈；`classes[].layers:[1,2]` 把走线限在 L1/L2（`routing layers 1,2,16`，L15/L16 走线 0 段）。`planeOpen .4` 与 DRC 叶子计数口径不同：L15 GND 整层铺铜后 DRC 仍报 GND 2 叶、PGND 4 叶（平面铺铜未使 DRC 叶子归零，同踩坑 15/16/18）。

## 4. 未做（下一步，不属本探针）

- 隔离带 3 件例外规则（DRC 已证实全规则 `[2,5,6,7,8]` 会把骑跨件 **T1/U4/PS1** 标为 `Device to Prohibited Region` ×3，正是 ECO-008 E8-04 需“仅这 3 件例外”的依据；探针未加例外/未拆区域）；
- 按 `docs/19` 就近/热回路/Kelvin/栅极布局规则精摆（含封装原点偏移与实际 courtyard 对齐、跨带件 T1/U4/PS1 固定位；当前粗摆为封装原点=占位框中心）；
- 整板走线/过孔/覆铜/内层平面分割、PCB DRC 清零（Step 2.7 后 2 组：禁止区域 3 件 + 板框–焊盘 2 脚 + 72 网未布线；Step 2.8 官方极速引擎在粗摆基线上把未布网从 72 压到 16 网/56 叶且不新增净空违规；Step 2.9 叠加上 classes 分档线宽 30/20/12/8 mil + 只布 L1/L2 + L15 GND 整层平面铺铜，残余仍 16 网/56 叶，3 件禁止区域例外、板框–焊盘 2 脚、PGND 平面、平面铺铜 DRC 连通认可未解）、DFM、Gerber（严格等 ECO-008 签核 + Round 5 复评之后，严禁虚假 Gerber）；过孔↔覆铜连通性/部分连通 DRC 计数属已知未决，正式阶段以「整网络布通清零」为判据；Step 2.8/2.9 仅粗摆基线（封装原点=占位框中心）上的能力量测，**不是正式布线**；
- 官方自动布线器的正式用法剩余项：① 隔离带 3 件例外（拆区域/白名单）与 `Device to Prohibited Region×3` 的消除；② 8 个首轮未通网 + 8 个 sealed/open 半通网的人工或分批迭代布线；③ PGND 平面（需先把 PGND 放内层并解决踩坑 21 的 id 排序限制——要么只在内层 15 做单平面（本探针做法）、要么正式叠层确认 15/16 类型后再验证引擎能否接受）；④ `engineConfig.layers[].dir` 层方向偏好本探针未单独量测（仅 H/V 声明生效不报错）；
- 附注：本目录约 5.5 MB（含 `PCB1.epcb2`），可随时由 `pcb_probe.py` 重建。
