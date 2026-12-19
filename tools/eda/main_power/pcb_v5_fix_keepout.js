// pcb_v5_fix_keepout.js — 4 孔禁布区域半径由 4.9mm 纠正为 4.6mm（规则 2/5/6/7/8）；隔离带区域 X37.5–43.5 规则 5/6/7/8 重建；无槽。
const out = { step: 'fix_keepout' };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('k' + Math.random(), ms, r));
const K = 39.37007874015748, H = 100.0;
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
let pcbs = [];
for (let i = 0; i < 60; i++) { try { pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || []; } catch (e) { pcbs = []; } if (pcbs.length) break; await wait(500); }
const pcb = pcbs[0]; if (!pcb) { out.error = 'no pcb'; return out; }
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const ids = (await eda.pcb_PrimitiveRegion.getAllPrimitiveId()) || [];
out.before = ids.length;
try { out.del = await eda.pcb_PrimitiveRegion.delete(ids); } catch (e) { out.delErr = String(e && e.message || e).slice(0, 300); }
await wait(800);
let ids2 = (await eda.pcb_PrimitiveRegion.getAllPrimitiveId()) || [];
out.afterDelete = ids2.length;
if (ids2.length) {
  try { out.del2 = await eda.pcb_PrimitiveRegion.remove(ids2); } catch (e) { out.del2Err = String(e && e.message || e).slice(0, 300); }
  await wait(800);
  out.afterRemove = ((await eda.pcb_PrimitiveRegion.getAllPrimitiveId()) || []).length;
}
const ids3 = (await eda.pcb_PrimitiveRegion.getAllPrimitiveId()) || [];
out.created = [];
if (ids3.length === 0) {
  const holes = [[6.0, 5.0], [94.0, 6.0], [32.5, 84.0], [32.5, 15.0]];
  for (let i = 0; i < holes.length; i++) {
    const h = holes[i];
    try {
      const poly = eda.pcb_MathPolygon.createPolygon(['CIRCLE', h[0] * K, (H - h[1]) * K, 4.6 * K]);
      const rg = await eda.pcb_PrimitiveRegion.create(12, poly, [2, 5, 6, 7, 8], 'MH_KEEPOUT_' + (i + 1), 10, false);
      out.created.push({ name: rg && rg.getState_RegionName(), rules: rg && rg.getState_RuleType(), src: rg && rg.getState_ComplexPolygon().getSource() });
    } catch (e) { out.created.push({ err: String(e && e.message || e).slice(0, 200) }); }
  }
  try {
    const poly = eda.pcb_MathPolygon.createPolygon(['R', 37.5 * K, H * K, 6.0 * K, H * K, 0, 0]);
    const rg = await eda.pcb_PrimitiveRegion.create(12, poly, [5, 6, 7, 8], 'ISO_BAND_KEEPOUT', 10, false);
    out.created.push({ name: rg && rg.getState_RegionName(), rules: rg && rg.getState_RuleType(), src: rg && rg.getState_ComplexPolygon().getSource() });
  } catch (e) { out.created.push({ err: String(e && e.message || e).slice(0, 200) }); }
  await wait(500);
  out.saved = await eda.pcb_Document.save();
  await wait(1000);
}
const all = (await eda.pcb_PrimitiveRegion.getAllPrimitiveId()) || [];
const regs = all.length ? ((await eda.pcb_PrimitiveRegion.get(all)) || []) : [];
out.final = regs.map(r => ({ layer: r.getState_Layer(), rules: r.getState_RuleType(), src: r.getState_ComplexPolygon && r.getState_ComplexPolygon().getSource() }));
return out;
