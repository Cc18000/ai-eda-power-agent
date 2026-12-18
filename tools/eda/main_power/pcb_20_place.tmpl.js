// tools/eda/main_power/pcb_20_place.tmpl.js — PCB 探针 Step 2/3（模板；__CFG__ 由 pcb_probe.py 注入）
// 在已导入网表的 PCB 副本上：
//   1) pcb_Layer.setTheNumberOfCopperLayers(4) → Top / Inner1 / Inner2 / Bottom
//   2) 板框层 BOARD_OUTLINE=11 只能用 pcb_PrimitivePolyline.create（Line 接口不支持板框层）
//   3) 按 hardware/pcb/placement_v16.json 的 1:1 占位框中心做「粗摆」：
//      摆位坐标原点左下、y 向上（mm）；EDA PCB 坐标 mil、原点左上方向 → X = cx*K, Y = (H - cy)*K
//      （封装原点落在占位框中心，属几何粗摆，不是最终电气布局/布线）
const CFG = /*__CFG__*/null;
const out = { step: 'place' };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('p' + Math.random(), ms, r));
const K = 39.37007874015748; // mil per mm
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
const pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || [];
const pcb = pcbs[0];
if (!pcb) { out.error = 'no pcb'; return out; }
const ptab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
out.pcbReady = !!(ptab && await eda.dmt_EditorControl.waitForDocumentReady(ptab));
out.activated = await eda.dmt_EditorControl.activateDocument(ptab);
const W = CFG.board.w_mm * K;
const H = CFG.board.h_mm * K;
out.board = { w_mm: CFG.board.w_mm, h_mm: CFG.board.h_mm, w_mil: W, h_mil: H };
out.setCopperLayersOk = await eda.pcb_Layer.setTheNumberOfCopperLayers(4);
const layers = (await eda.pcb_Layer.getAllLayers()) || [];
out.copperLayerNames = layers.filter(l => l.type === 'SIGNAL').map(l => l.id + ':' + l.name).slice(0, 4);
const poly = eda.pcb_MathPolygon.createPolygon([0, 0, 'L', W, 0, W, H, 0, H, 0, 0]);
const pl = await eda.pcb_PrimitivePolyline.create('', 11, poly, CFG.outline_width_mil, true);
out.outline = { primitiveId: pl.getState_PrimitiveId(), layer: pl.getState_Layer(), lineWidth: pl.getState_LineWidth(), points: pl.getState_Polygon().getSource() };
const ids = (await eda.pcb_PrimitiveComponent.getAllPrimitiveId()) || [];
const comps = ids.length ? ((await eda.pcb_PrimitiveComponent.get(ids)) || []) : [];
const byDes = {};
for (const c of comps) byDes[c.getState_Designator()] = c;
const placed = [];
const missing = [];
for (const it of CFG.items) {
  const c = byDes[it.des];
  if (!c) { missing.push(it.des); continue; }
  const x = it.x_mm * K;
  const y = (CFG.board.h_mm - it.y_mm) * K;
  await eda.pcb_PrimitiveComponent.modify(c.getState_PrimitiveId(), { x: x, y: y, rotation: it.rot, layer: 1 });
  placed.push(it.des);
}
out.placed = placed.length;
out.missing = missing;
const cfgDes = new Set(CFG.items.map(i => i.des));
out.extraInPcb = comps.map(c => c.getState_Designator()).filter(d => !cfgDes.has(d));
out.saved = await eda.pcb_Document.save();
await wait(800);
return out;
