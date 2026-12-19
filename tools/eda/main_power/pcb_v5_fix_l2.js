// tools/eda/main_power/pcb_v5_fix_l2.js — correct L2 (C53190548 PDMTAT3321-102MLG) TH pads.
// Datasheet PROD Tech PDMTAT-Series A2.0 p.10 "3321-立式": PDMTAT3321-102MLG body 33.0x33.0x21.0 mm Max, lead pitch 15.3±0.5 mm, lead Ø1.5±0.1 mm.
// Library footprint IND-TH_L33.0-W21.0-P15.3-D1.0: pitch 15.3 / body 33 OK, but pad Ø2.0 / drill Ø1.2 is undersized for a 1.5 mm lead -> set pad Ø3.2 / drill Ø2.0 mm (positions unchanged).
const CFG = { drill_mm: 2.0, pad_mm: 3.2 };
const out = { step: 'fix_l2', cfg: CFG, pads: [] };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('f' + Math.random(), ms, r));
const K = 39.37007874015748;
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
let pcbs = [];
for (let i = 0; i < 40; i++) { try { pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || []; } catch (e) { pcbs = []; } if (pcbs.length) break; await wait(400); }
const pcb = pcbs[0]; if (!pcb) { out.error = 'no pcb'; return out; }
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const ids = (await eda.pcb_PrimitiveComponent.getAllPrimitiveId()) || [];
const comps = (await eda.pcb_PrimitiveComponent.get(ids)) || [];
const l2 = comps.find(c => c.getState_Designator() === 'L2');
if (!l2) { out.error = 'L2 not found'; return out; }
const refs = l2.getState_Pads() || [];
const pids = (await eda.pcb_PrimitivePad.getAllPrimitiveId()) || [];
const pads = (await eda.pcb_PrimitivePad.get(pids)) || [];
const D = CFG.drill_mm * K, P = CFG.pad_mm * K;
for (const r of refs) {
  const p = pads.find(q => q.getState_PrimitiveId().endsWith(r.primitiveId) && q.getState_PadNumber() === r.padNumber && Math.hypot(q.getState_X() - l2.getState_X(), q.getState_Y() - l2.getState_Y()) < 2000);
  if (!p) { out.pads.push({ num: r.padNumber, err: 'not found' }); continue; }
  const id = p.getState_PrimitiveId();
  const rec = { id, num: r.padNumber, before: { pad: p.getState_Pad(), hole: p.getState_Hole() } };
  let ok = false;
  for (let k = 0; k < 4 && !ok; k++) {
    try { await eda.pcb_PrimitivePad.modify(id, { pad: ['ELLIPSE', P, P], hole: ['ROUND', D] }); } catch (e) { rec.err = String(e && e.message || e).slice(0, 200); }
    await wait(700);
    const p2 = (await eda.pcb_PrimitivePad.get([id]))[0];
    rec.after = p2 ? { pad: p2.getState_Pad(), hole: p2.getState_Hole() } : null;
    ok = !!(p2 && Math.abs(p2.getState_Pad()[1] - P) < 0.5 && Math.abs(p2.getState_Hole()[1] - D) < 0.5);
  }
  rec.ok = ok; out.pads.push(rec);
}
out.saved = await eda.pcb_Document.save();
await wait(1000);
return out;
