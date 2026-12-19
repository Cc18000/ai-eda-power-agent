// tools/eda/main_power/pcb_31_dump_pads.js — 回读每个器件的焊盘几何（mil；EDA 坐标）
const out = { step: 'dump_pads' };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('d' + Math.random(), ms, r));
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
let pcbs = [];
for (let i = 0; i < 60; i++) { try { pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || []; } catch (e) { pcbs = []; } if (pcbs.length) break; await wait(500); }
const pcb = pcbs[0]; if (!pcb) { out.error = 'no pcb'; return out; }
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const ap = (await eda.pcb_PrimitivePad.getAllPrimitiveId()) || [];
const allRaw = ap.length ? ((await eda.pcb_PrimitivePad.get(ap)) || []) : [];
const packPad = p => ({
  id: p.getState_PrimitiveId(), num: p.getState_PadNumber(), x: p.getState_X(), y: p.getState_Y(),
  layer: p.getState_Layer(), net: p.getState_Net(), pad: p.getState_Pad(), hole: p.getState_Hole(),
  rot: p.getState_Rotation(), metal: p.getState_Metallization(), padType: p.getState_PadType(),
});
const allPads = allRaw.map(packPad);
const byId = {};
for (const p of allPads) byId[p.id] = p;
out.allPads = allPads;
const ids = (await eda.pcb_PrimitiveComponent.getAllPrimitiveId()) || [];
const comps = ids.length ? ((await eda.pcb_PrimitiveComponent.get(ids)) || []) : [];
out.comps = comps.map(c => {
  const refs = c.getState_Pads() || [];
  const pads = refs.map(r => ({ ref: r && r.primitiveId, refNum: r && r.padNumber, refNet: r && r.net }));
  return {
    des: c.getState_Designator(), x: c.getState_X(), y: c.getState_Y(), rot: c.getState_Rotation(),
    layer: c.getState_Layer(), pads,
  };
});
try {
  const pids = (await eda.pcb_PrimitivePolyline.getAllPrimitiveId()) || [];
  const pls = pids.length ? ((await eda.pcb_PrimitivePolyline.get(pids)) || []) : [];
  out.polylines = pls.map(p => ({ id: p.getState_PrimitiveId(), layer: p.getState_Layer(), w: p.getState_LineWidth(), src: p.getState_Polygon().getSource() }));
} catch (e) { out.plErr = String(e && e.message || e); }
return out;
