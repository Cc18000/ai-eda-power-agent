// tools/eda/main_power/pcb_10_link_import.js — PCB 探针 Step 1/3
// 在一个 MainPower 工程副本（Schematic_main_power + 模板自带 Board1/PCB1）里：
//   1) dmt_Board.createBoard(schematicUuid, pcbUuid) 把原理图与 PCB 纳入同一 Board
//      （实测：未入同一 Board 时 pcb_Document.importChanges 恒返回 false）
//   2) 无头模式 importChanges(schUuid, true) 从原理图导入 139 器件 / 74 网到 PCB1
//   3) 回读器件/网络计数并保存
// 调用：lceda-pro invoke --session <sid> --code-file tools/eda/main_power/pcb_10_link_import.js --timeout 240000
const out = { step: 'link_import' };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('w' + Math.random(), ms, r));
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
// 刚 open 的工程（尤其服务冷启动后）工程树异步加载：轮询直到原理图与 PCB 都可见
let schs = [];
let pcbs = [];
let boards = [];
for (let i = 0; i < 40; i++) {
  try { schs = (await eda.dmt_Schematic.getAllSchematicsInfo()) || []; } catch (e) { schs = []; }
  try { pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || []; } catch (e) { pcbs = []; }
  try { boards = (await eda.dmt_Board.getAllBoardsInfo()) || []; } catch (e) { boards = []; }
  if (schs.length && pcbs.length) break;
  await wait(500);
}
await wait(800);
const proj = await eda.dmt_Project.getCurrentProjectInfo();
out.project = { uuid: proj && proj.uuid, friendlyName: proj && proj.friendlyName };
out.pollCounts = { schematics: schs.length, pcbs: pcbs.length, boards: boards.length };
const sch = schs.find(s => s.name === 'Schematic_main_power') || schs[0];
const pcb = pcbs.find(p => p.name === 'PCB1') || pcbs[0];
if (!sch || !pcb) { out.error = 'schematic or pcb not found'; return out; }
out.schUuid = sch.uuid;
out.pcbUuid = pcb.uuid;
out.boardsBefore = boards.map(b => ({ name: b.name, uuid: b.uuid, pcb: b.pcb && b.pcb.name }));
const si = await eda.dmt_Schematic.getSchematicInfo(sch.uuid);
const pi = await eda.dmt_Pcb.getPcbInfo(pcb.uuid);
out.linkedBefore = !!(si && pi && si.parentBoardName && si.parentBoardName === pi.parentBoardName);
if (!out.linkedBefore) {
  out.createdBoard = await eda.dmt_Board.createBoard(sch.uuid, pcb.uuid);
  await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
  await wait(1500);
} else {
  out.createdBoard = si.parentBoardName;
}
out.boardsAfter = ((await eda.dmt_Board.getAllBoardsInfo()) || []).map(b => ({ name: b.name, uuid: b.uuid, pcb: b.pcb && b.pcb.name }));
const ptab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
out.pcbReady = !!(ptab && await eda.dmt_EditorControl.waitForDocumentReady(ptab));
out.activated = await eda.dmt_EditorControl.activateDocument(ptab);
out.compsBefore = ((await eda.pcb_PrimitiveComponent.getAllPrimitiveId()) || []).length;
out.importOk = await eda.pcb_Document.importChanges(sch.uuid, true);
await wait(4000);
const ids = (await eda.pcb_PrimitiveComponent.getAllPrimitiveId()) || [];
out.compsAfter = ids.length;
const nets = (await eda.pcb_Net.getAllNetsName()) || [];
out.netsAfter = nets.length;
out.netsSample = nets.slice(0, 6);
out.saved = await eda.pcb_Document.save();
await wait(800);
return out;
