# POE40Q-24ED 自定义工程库器件（Coilcraft POE 反激变压器，LCSC C39327599）

> 结论（2026-12-19，JLCEDA Pro 4.1.128 headless CLI 实测）：`lib_Device.getByLcscIds('C39327599')` 在系统库中确实为 `null`；
> 已用官方 `eda.lib_*` API 在**工程库（project library）**里创建出可放置、可连线、可导入 PCB 的完整器件
> **POE40Q-24ED**（10 脚方框符号 + 10 焊盘 SMD 封装 + 器件属性），全部验收项在全新临时工程副本 `PVPOE_ACC_231636` 中通过。
> 工程库条目**只存在于当前编辑器会话内存**（不落盘到 `.eprj3` 目录），每个新会话在放置前需先跑一次 `_gen_create.js`（约 15 s）；
> 一旦在原理图放置，符号/封装/器件数据会随 `COMPONENT` 记录**内嵌进 `.esch2`**，工程副本自带该器件（PCB 导入同样可用）。

脚本与产物：`tools/eda/main_power/poe40q/`

| 文件 | 作用 |
| --- | --- |
| `build_poe40q.py` | 生成器：产出 `_gen_create.js`（符号 10 脚、封装焊盘/丝印/占位框几何、器件属性都在此定义） |
| `_gen_create.js` | 已生成、可直接 `invoke` 的创建脚本（约 52 KB，封装源内嵌） |
| `poe40q_run.py` | 运行器：复制 `hardware/eda/main_power_v20/MainPower_24V_Isolated` 到 `D:/work/YJ/Lceda_Pro/projects/PVPOE_*`，改名 `.eprj3`，headless 打开、invoke、关会话 |
| `verify_all.py` | 一键验收：创建 → 放 T1 → 引脚/DRC → 连线打标 → 网表 → PCB 导入，结果写 `results/acceptance.json` |
| `templates/ref_fp_template.efoo` | 封装源样板（取自系统库 PER1405 封装的 CANVAS/LAYER*/PREFERENCE/LAYER_PHYS*/NET/PRIMITIVE* 样板段） |
| `results/acceptance.json` | 本次验收原始返回（UUID、引脚、焊盘、DRC、PCB pad-net） |
| `results/fp_render.png` / `results/sym_render.png` | 封装编辑器 / 符号编辑器真实渲染截图（焊盘号、引脚号、1 脚圆点、方向） |

---

## 1. 复现命令

```bash
PY="D:/work/date/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
cd D:/work/AI_EDA/tools/eda/main_power/poe40q
"$PY" build_poe40q.py      # 可选：重新生成 _gen_create.js
"$PY" verify_all.py        # 全新 PVPOE_ACC_* 副本里跑完整验收（约 60-90 s）
```

在自有工程会话里使用（生成器 v4.0 / PCB 流程）：

```bash
CLI="D:/tool/soft/lceda/lceda-pro/lceda-pro.exe"
# 1) 打开工程（headless 即可），记下 sessionId
"$CLI" open --path "<project.eprj3>" --headless true
# 2) 先创建工程库器件（每次新会话一次；返回 JSON 里 symUuid/fpUuid/devUuid/symPins/fpPads）
"$CLI" invoke --session <sid> --code-file tools/eda/main_power/poe40q/_gen_create.js --timeout 180000
# 3) 再跑原理图生成器（放置/连线/导出），之后照旧 PCB 流程
```

`poe40q_run.py <script.js> [--out x.json] [--name PVPOE_xxx] [--keep] [--visible] [--session <sid>]` 可把任意 JS 投到新的临时工程副本里跑（仅操作 `PVPOE_*` 副本）。

---

## 2. 器件到底存在哪里、UUID 是什么

- **库**：工程库。`lib_LibrariesList.getProjectLibraryUuid()` 返回字面量 `'project'`；`create/get/search` 的 `libraryUuid` 传 `'project'` 即可。
  - 打开库文档 `dmt_EditorControl.openLibraryDocument(libUuid, '2'|'4', uuid)` 时，`libUuid` 必须传**工程 UUID**（`dmt_Project.getCurrentProjectInfo().uuid`，即 `.eprj3` 里那串 64 位 hex），传 `'project'` 返回 `undefined`。
  - `lib_Symbol.getGeometry(uuid, libUuid)` 反过来必须传字面量 `'project'`（传工程 UUID 返回 `undefined`）。
  - `lib_Device.search(...)` 返回的 `libraryUuid` 是另一串 64 位 hex（如 `d00377dc…977c0`），仅作标识，不要拿它去 `get`。
- **持久化**：工程库条目**不写入** `.eprj3` 文件夹（验收工程关闭后目录里没有任何新文件）；它是会话内存态。
  - **新会话 / 新工程副本**要拿到器件：在该会话先跑 `_gen_create.js`（每次生成的 UUID 都不同，是随机 16 位 hex，所以不要硬编码 UUID）。
  - **已放置过的工程副本**：放置动作会把 SYMBOL + FOOTPRINT + DEVICE 三段文档内嵌进对应图页 `.esch2`（`docType:"SYMBOL"/"FOOTPRINT"/"DEVICE"` + `COMPONENT`），拷贝工程目录即自带；重新打开后 `sch_SourcePrimitiveComponent.get` 仍能读出 T1 与 10 个引脚，DRC 正常（实测 `PVPOE_PLACE_231042`）。PCB 导入后 `.epcb2` 同样内嵌该封装与焊盘。
- **本次验收会话的 UUID（仅示例，每次重建都会变）**：
  - symbol `d60404729bf33f61`（名 `POE40Q-24ED`，PART title `POE40Q-24ED.1`，10 PIN，Pin Type=Passive）
  - footprint `65d2709b774f1b04`（名 `XFMR-SMD_L14.5-W13.0-P2.50`）
  - device `6ed016b9fc6ba405`（名 `POE40Q-24ED`）
- **正确查询方式**（`lib_Device.get(devUuid, …)` 对工程库器件一律抛异常，是 4.1.128 的限制）：

```js
const [dev] = await eda.lib_Device.search('POE40Q-24ED', 'project', undefined, undefined, 5, 1);
// dev = { uuid, name:'POE40Q-24ED', symbolUuid, footprintUuid, footprintName:'XFMR-SMD_L14.5-W13.0-P2.50',
//         supplierId:'C39327599', manufacturer:'Coilcraft', manufacturerId:'POE40Q-24ED', otherProperty:{Value,Description,…} }
```

`lib_Device.getByLcscIds('C39327599')` / `getByLcscIds('C39327599','project')` 仍为 `null/undefined`（不检索工程库）。

---

## 3. 生成器 v4.0 放置签名（实测）

```js
const res = await eda.sch_SourcePrimitiveComponent.add({
  projectId: proj.uuid, schematicName: 'Schematic_main_power', pageName,
  libraryUuid: 'project', name: 'POE40Q-24ED',
  x, y, designator: 'T1', rotation: 0, mirror: false
});
// res = { ok: true, value: { primitiveId: '4c113de50c572432', designator: 'T1' } }
```

`rotation: 0, mirror: false` 时引脚连接点（`sch_SourcePrimitiveComponent.get(...).value.pins`，相对器件原点）：

| 引脚 | x | y | 侧 | 说明 |
| --- | --- | --- | --- | --- |
| 1,2,3,4,5 | −40 | +40,+20,0,−20,−40 | 左（rotation 180，Passive） | 自上而下 |
| 10,9,8,7,6 | +40 | +40,+20,0,−20,−40 | 右（rotation 0，Passive） | 自上而下 |

单位 10 mil（40 = 0.4 in = 4 个大格）；引脚长 20，本体框 x∈[−20,20]、y∈[−50,50]。全部引脚在 10 单位栅格上，**无需 gridShift**。
放置后 `properties` 自动带齐：`Value/Description`（长描述）、`Manufacturer: Coilcraft`、`Manufacturer Part: POE40Q-24ED`、`Supplier: LCSC`、`Supplier Part: C39327599`、`Supplier Footprint: SMD-10P_14.5x13.0mm_P2.50mm`、`Datasheet`、`Add into BOM: yes`、`Convert to PCB: yes`、`Footprint/Symbol/Device` UUID。

> 建议 `resolve(id)` 分支：`if (id === 'C39327599' || id === 'POE40Q-24ED')` → 用上面的 `search` 取 `dev`，调用 `add` 时 `libraryUuid: 'project'`；其余料号保持 `getByLcscIds` 原路径。

### 关键坑：`sch_SourcePin.getGeometry` 对工程库器件返回空

实测：同一图页上系统库器件（C206887）`getGeometry` 返回 2 脚；本器件无论立即、延时 4 s、打开符号文档、`waitForAllDocsConsistent`、重开图页，均返回 `{ok:true, value:[]}`（文档说明「器件未绑定符号或符号缺少本体包围盒时返回空列表」）。**替代**：

```js
const comp = await eda.sch_SourcePrimitiveComponent.get({ ...identity, primitiveId });
// comp.value.pins = [{ pinId, pinNumber, pinName, x, y }, …]   (x,y 为绝对连接点坐标)
```

`pins` 足够完成 v4.0 的 stub / 标签 / 碰撞逻辑；`side` 可由 `pin.x < comp.x ? 'left' : 'right'` 推出，引脚长 20、方向 Passive 为固定值。PCB 导入、DRC、网表均不依赖 `getGeometry`。

### 连线与 DRC（验收实测）

- 用 `sch_SourcePrimitiveWire.add({...identity, line:[[x1,y1],[x2,y2]]})` + `sch_SourcePrimitiveAttribute.addNetLabel({...identity, net, x, y, rotation:0, mirror:false})` 给 1/3/4/5/10/9/6/7 脚各接 20 单位 stub 并打标（PRI_DC / PRI_SW / AUX_A / PRI_GND / SEC_A×2 / SEC_RT×2），全部 `ok:true`。
- 未连线时 `sch_Drc.check(false,false,true)` 该页 **0 条**；连线后 5 条 = 4×`SHOWDANDLING`（新加标签的显示提示）+ 1×`CHECKFLOATPIN`（T1 未接的 2、8 脚）。**无任何库/属性错误（ATTRMATCHCODE 等）**。

---

## 4. 封装（XFMR-SMD_L14.5-W13.0-P2.50）

按 Coilcraft Document 1468 第 3 页推荐焊盘（PDF 像素实测复核：列中心距 141 px ↔ 14.99 mm，节距 22.5 px ↔ 2.50 mm，焊盘高 11 px ↔ 1.23 mm；图注 `0.098/2.50 typ` 是节距、`0.048/1.23 typ` 是焊盘高、`0.050/1.27 typ` 是间隙）：

| 项 | mm | mil（PCB 源单位） |
| --- | --- | --- |
| 焊盘（RECT，顶层，plated） | 1.55 × 1.23 | 61.024 × 48.425 |
| 列中心距 | 14.99 | ±295.079 |
| 同列节距 | 2.50 | 98.425 |
| 5 行 y（自上而下） | +5.0, +2.5, 0, −2.5, −5.0 | +196.85, +98.425, 0, −98.425, −196.85 |
| 左列 / 右列 | 1..5 / 10..6（上→下） | x = −295.079 / +295.079 |
| 丝印外框（layer 3，线宽 6） | 17.45 × 13.51 | x ±343.591，y ±265.906 |
| 1 脚圆点（layer 3 实心圆 r=7） | 左上角焊盘 1 上方 | (−279.079, 243.906) |
| 占位框（layer 48，FILL 矩形） | 18.0 × 14.0 | x ±353.691，y ±276.006 |

- 编辑器渲染（`results/fp_render.png`）：1 脚左上（带圆点）、左列 1-5 自上而下、右列 10-6 自上而下，与数据手册顶视图一致（封装画布 +Y 向上）。
- `lib_Footprint.getGeometry(fpUuid,'project')` 回读 10 个 PAD 与上表逐一吻合（`bodyBBox/fullBBox` = ±353.691 / ±276.006；该版本 `getGeometry` 未返回 `courtyardBBox`）。
- 封装源由 `build_poe40q.py` 生成：样板段取系统库 PER1405 封装（`templates/ref_fp_template.efoo`），焊盘/丝印/占位框/ATTR 全部替换。

## 5. PCB 侧（验收实测）

同一会话内：`dmt_Board.createBoard(schUuid, pcbUuid)` → 打开 PCB 文档 → `pcb_Document.importChanges(schUuid, true)` 返回 `true`：

- `pcb_PrimitiveComponent.get(ids)` 找到 `T1`：`footprint.uuid = 65d2709b774f1b04`，`getState_Pads()` 10 个焊盘：`1:PRI_DC, 2:'', 3:PRI_SW, 4:AUX_A, 5:PRI_GND, 6:SEC_RT, 7:SEC_RT, 8:'', 9:SEC_A, 10:SEC_A` —— 按焊盘号与符号引脚号一一对应，网络全部正确导入。
- 保存后的 `pcb/PCB1.epcb2` 内嵌该封装：10 条 `PAD` 记录 `num 1..10`、`centerX ±295.079`、`centerY 196.85/98.425/0/−98.425/−196.85`、`width 61.024 height 48.425`（即 14.99 mm 列距、2.50 mm 节距、1.55×1.23 mm 焊盘）。
- 未连线时导入同样成功（10 焊盘、net 为空）。PCB 流程无需额外步骤；`importChanges` 从图页内嵌数据取封装，不依赖工程库是否还在内存。

---

## 6. 创建流程要点 / 踩坑记录（4.1.128）

1. **不能 copy**：`lib_Device.copy / lib_Symbol.copy / lib_Footprint.copy` 拷入工程库在 headless 下抛异常或返回 `undefined`（拷到系统库同样无效）。只能 `create` 空壳后写文档源。
2. **空壳**：`lib_Symbol.create('project', name, [], 2, desc)`、`lib_Footprint.create('project', name, [], desc)` 均返回 16 位 hex UUID；此时 `getDocumentSource` 只有 `DOCHEAD+META` 骨架（约 400 字符）。
3. **写符号源**：
   - `dmt_EditorControl.openLibraryDocument(<工程UUID>, '2', symUuid)` → `waitForDocumentReady(tab)` → `sys_FileManager.getDocumentSource()` 拿到编辑器**实时格式**骨架（`DOCHEAD` / `CANVAS` / `PART{title,Footprints:[]}`，无 `client` 字段、无 `ELE_PLACEHOLDER`；`PART.id` 为随机 hex，必须沿用）。
   - 在骨架后追加 `PIN` + 每脚 3 个 `ATTR`（Pin Name / Pin Number / Pin Type） + `RECT` + 2 个符号级 `ATTR`（Name / Designator，`parentId` = PART id）；字段集合照实时格式（见 `_gen_create.js` 的 `buildSymSource`）。
   - **源字符串必须以 `\n` 结尾**，否则 `updateDocumentSource` 返回 `false`（逐行二分定位到的唯一原因）。
   - `lib_Symbol.updateDocumentSource(symUuid, <工程UUID>, src)` → `true` 后**必须 `await eda.sch_Document.save()`**（作用于当前激活的库文档）再 `closeDocument(tab)`；不 `save` 直接关，条目会退回空壳（`getDocumentSource` 只剩骨架，`getGeometry` 为 `null`）。`save` 后约 1.2 s 生效。
   - 只 `setDocumentSource` 不 `updateDocumentSource` 同样会被 `closeDocument` 丢弃。
4. **写封装源**：`openLibraryDocument(<工程UUID>, '4', fpUuid)` → `lib_Footprint.updateDocumentSource(fpUuid, <工程UUID>, fpSrc)`（存储格式 efoo：`DOCHEAD` + CANVAS + LAYER* + … + PAD/POLY/FILL + NET/ATTR/PRIMITIVE*，即 `getDocumentSource` 返回的库格式）→ **`await eda.pcb_Document.save()`** → `closeDocument(tab)`。封装源末尾同样补了 `\n`。
5. **建器件**：`lib_Device.create('project', 'POE40Q-24ED', [], { symbolUuid, footprintUuid }, desc, property)`。
   - association **必须扁平** `{symbolUuid, footprintUuid}`；文档示例里的嵌套 `{symbol:{uuid,libraryUuid}, footprint:{…}}` 会抛异常。
   - `property = { designator:'T', addIntoBom:true, addIntoPcb:true, manufacturer:'Coilcraft', manufacturerId:'POE40Q-24ED', supplier:'LCSC', supplierId:'C39327599', otherProperty:{ Value, Description, Manufacturer, 'Manufacturer Part', Supplier, 'Supplier Part', 'Supplier Footprint', Datasheet, 'Add into BOM':'yes', 'Convert to PCB':'yes' } }`。
6. **`lib_Device.get(devUuid, …)` 抛异常**（工程库器件）；用 `lib_Device.search('POE40Q-24ED', 'project', undefined, undefined, 5, 1)` 回读。`lib_Symbol.get(symUuid,'project')`、`lib_Footprint.get(fpUuid,'project')`、`getDocumentSource(...,'project')`、`getGeometry(...,'project')` 正常。
7. **headless 足够**：全部流程（含 `openLibraryDocument` 与 `sch_Document.save()/pcb_Document.save()`）在 `--headless true` 会话内完成；不需要可见窗口。`lib_Symbol.openInEditor` 在 headless 下不可用（工程库符号抛异常、系统库符号返回 `false`），不要用。
8. **时序**：`sch_Document.save()`/`pcb_Document.save()` 之后等 1.2 s 再关文档；`closeDocument` 后等 0.4–0.6 s 再读 `getGeometry`。整段 `_gen_create.js` 约 12–15 s。
9. 本器件未做 3D 模型；`Designator` 默认 `T`（`otherProperty.Designator:'T'`，`search` 结果里可见；放置时以 `add` 的 `designator` 为准）。

---

## 7. 验收对照

| 验收项 | 结果 | 证据 |
| --- | --- | --- |
| 1. 器件/符号/封装回读 | `lib_Device.search` 返回 `POE40Q-24ED`（10 脚符号 + 封装 + 属性）；`lib_Symbol.getGeometry(...,'project')` 10 脚 Passive；`lib_Footprint.getGeometry(...,'project')` 10 焊盘 | `results/acceptance.json` → `create` |
| 2. 新副本放置 + 10 脚 + DRC | `add({libraryUuid:'project', name:'POE40Q-24ED'})` → `ok`，T1；`comp.pins` 10 脚 1..10；DRC 0 条（未连线）/ 仅 `SHOWDANDLING`×4 + `CHECKFLOATPIN`（T1 的 2、8 脚），无库/属性错误 | `results/acceptance.json` → `place` |
| 3. PCB | `importChanges` 成功，T1 10 焊盘，pad-net 与连线一致；`.epcb2` 内嵌 PAD 坐标/尺寸正确 | `results/acceptance.json` → `place.pcbT1`；`results/fp_render.png`、`sym_render.png` |
| 4. 脚本文档 | 本文件 + `poe40q/` 脚本 | — |

临时工程副本（`D:/work/YJ/Lceda_Pro/projects/PVPOE_*`）仅用于验收，可按需清理；未触碰 `MainPower*` 既有工程、`hardware/eda/main_power/MainPower_24V_Isolated` 及任何已签收交付物，未做 git 提交。
