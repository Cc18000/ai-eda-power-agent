// pcb_v5_rottest.js — temporarily move J3 to (50,50)mm rot 90 to learn EDA rotation direction, then restore rot 0/layer 1 at original pos. No save.
const out = { step: 'rottest' };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('r' + Math.random(), ms, r));
const K = 39.37007874015748;
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
let pcbs = [];
for (let i = 0; i < 40; i++) { try { pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || []; } catch (e) { pcbs = []; } if (pcbs.length) break; await wait(400); }
const pcb = pcbs[0]; if (!pcb) { out.error = 'no pcb'; return out; }
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const ids = (await eda.pcb_PrimitiveComponent.getAllPrimitiveId()) || [];
const comps = (await eda.pcb_PrimitiveComponent.get(ids)) || [];
const j3 = comps.find(c => c.getState_Designator() === 'J3');
const orig = { id: j3.getState_PrimitiveId(), x: j3.getState_X(), y: j3.getState_Y(), rot: j3.getState_Rotation(), layer: j3.getState_Layer() };
out.orig = orig;
const cx = 50 * K, cy = (100 - 50) * K;
await eda.pcb_PrimitiveComponent.modify(orig.id, { x: cx, y: cy, rotation: 90, layer: 1 });
await wait(600);
const pids = (await eda.pcb_PrimitivePad.getAllPrimitiveId()) || [];
const pads = (await eda.pcb_PrimitivePad.get(pids)) || [];
out.rot90pads = pads.filter(p => Math.abs(p.getState_X() - cx) < 400 && Math.abs(p.getState_Y() - cy) < 400)
  .map(p => ({ num: p.getState_PadNumber(), dx_mm: +((p.getState_X() - cx) / K).toFixed(2), dy_design_mm: +(-(p.getState_Y() - cy) / K).toFixed(2), pad: p.getState_Pad() }));
const j3b = (await eda.pcb_PrimitiveComponent.get([orig.id]))[0];
out.rotAfter = j3b.getState_Rotation();
await eda.pcb_PrimitiveComponent.modify(orig.id, { x: orig.x, y: orig.y, rotation: orig.rot, layer: orig.layer });
await wait(400);
const j3c = (await eda.pcb_PrimitiveComponent.get([orig.id]))[0];
out.restored = { x: j3c.getState_X(), y: j3c.getState_Y(), rot: j3c.getState_Rotation(), layer: j3c.getState_Layer() };
return out;
