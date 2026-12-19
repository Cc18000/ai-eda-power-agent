// tools/eda/main_power/layout_v5_place.tmpl.js — v5 布局放置（顶/底层 + 旋转；配置由 layout_v5_apply.py 注入；比 v18 增加 PCB 就绪重试）
const CFG = /*__CFG__*/null;
const out = { step: 'place_v18' };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('p' + Math.random(), ms, r));
const K = 39.37007874015748; // mil per mm
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
let pcbs = [];
for (let i = 0; i < 60; i++) { try { pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || []; } catch (e) { pcbs = []; } if (pcbs.length) break; await wait(500); }
const pcb = pcbs[0];
if (!pcb) { out.error = 'no pcb'; return out; }
const ptab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
out.pcbReady = !!(ptab && await eda.dmt_EditorControl.waitForDocumentReady(ptab));
out.activated = await eda.dmt_EditorControl.activateDocument(ptab);
const W = CFG.board.w_mm * K, H = CFG.board.h_mm * K;
out.board = { w_mm: CFG.board.w_mm, h_mm: CFG.board.h_mm };
out.setCopperLayersOk = await eda.pcb_Layer.setTheNumberOfCopperLayers(4);
const layers = (await eda.pcb_Layer.getAllLayers()) || [];
out.copperLayerNames = layers.filter(l => l.type === 'SIGNAL').map(l => l.id + ':' + l.name).slice(0, 4);
const poly = eda.pcb_MathPolygon.createPolygon([0, 0, 'L', W, 0, W, H, 0, H, 0, 0]);
const pl = await eda.pcb_PrimitivePolyline.create('', 11, poly, CFG.outline_width_mil, true);
out.outline = { primitiveId: pl.getState_PrimitiveId(), layer: pl.getState_Layer(), lineWidth: pl.getState_LineWidth() };
const ids = (await eda.pcb_PrimitiveComponent.getAllPrimitiveId()) || [];
const comps = ids.length ? ((await eda.pcb_PrimitiveComponent.get(ids)) || []) : [];
const byDes = {};
for (const c of comps) byDes[c.getState_Designator()] = c;
const placed = [], missing = [], details = [];
for (const it of CFG.items) {
  const c = byDes[it.des];
  if (!c) { missing.push(it.des); continue; }
  const x = it.x_mm * K, y = (CFG.board.h_mm - it.y_mm) * K;
  try {
    await eda.pcb_PrimitiveComponent.modify(c.getState_PrimitiveId(), { x: x, y: y, rotation: it.rot, layer: it.layer });
    placed.push(it.des);
    details.push({ des: it.des, x: x, y: y, rot: it.rot, layer: it.layer });
  } catch (e) { missing.push(it.des + ':' + String(e && e.message || e)); }
}
out.placed = placed.length;
out.missing = missing;
out.details = details;
out.saved = await eda.pcb_Document.save();
await wait(800);
return out;
