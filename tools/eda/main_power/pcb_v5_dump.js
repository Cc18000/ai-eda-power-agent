// tools/eda/main_power/pcb_v5_dump.js — dump per-component pad geometry; pad->component via refs[].primitiveId (short suffix of pad id)
const out = { step: 'v5_dump' };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('q' + Math.random(), ms, r));
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
let pcbs = [];
for (let i = 0; i < 60; i++) { try { pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || []; } catch (e) { pcbs = []; } if (pcbs.length) break; await wait(400); }
const pcb = pcbs[0]; if (!pcb) { out.error = 'no pcb'; return out; }
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const ap = (await eda.pcb_PrimitivePad.getAllPrimitiveId()) || [];
const allRaw = ap.length ? ((await eda.pcb_PrimitivePad.get(ap)) || []) : [];
const allPads = allRaw.map(p => ({ id: p.getState_PrimitiveId(), num: p.getState_PadNumber(), x: p.getState_X(), y: p.getState_Y(), layer: p.getState_Layer(), net: p.getState_Net() || '', pad: p.getState_Pad(), hole: p.getState_Hole(), rot: p.getState_Rotation(), metal: p.getState_Metallization(), padType: p.getState_PadType() }));
const ids = (await eda.pcb_PrimitiveComponent.getAllPrimitiveId()) || [];
const comps = ids.length ? ((await eda.pcb_PrimitiveComponent.get(ids)) || []) : [];
out.allPads = allPads;
out.comps = comps.map(c => {
  const refs = c.getState_Pads() || [];
  return { des: c.getState_Designator(), x: c.getState_X(), y: c.getState_Y(), rot: c.getState_Rotation(), layer: c.getState_Layer(),
           refs: refs.map(r => ({ pid: r.primitiveId, num: r.padNumber, net: r.net || '' })) };
});
return out;
