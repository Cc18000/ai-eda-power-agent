const out = {};
await eda.dmt_Project.waitForReady(undefined, 20000).catch(()=>null);
let schs = await eda.dmt_Schematic.getAllSchematicsInfo();
let sch = schs.find(s=>s.name==='Schematic2');
const proj = await eda.dmt_Project.getCurrentProjectInfo();
const p2 = await eda.dmt_Schematic.createSchematicPage(sch.uuid);
await eda.dmt_Project.waitForReady(undefined, 20000).catch(()=>null);
await new Promise(r=>eda.sys_Timer.setTimeoutTimer('d'+Math.random(), 500, r));
sch = await eda.dmt_Schematic.getSchematicInfo(sch.uuid);
out.pages = sch.page.map(p=>({name:p.name, uuid:p.uuid}));
const p1n = sch.page[0].name, p2n = sch.page[1].name;
const d = await eda.lib_Device.getByLcscIds('C49678'); // 100nF 0805 (C49678)
async function place(des, pageName, x, y, net) {
  const identity = { projectId: proj.uuid, schematicName: sch.name, pageName };
  const res = await eda.sch_SourcePrimitiveComponent.add({ ...identity, libraryUuid: d.libraryUuid, name: d.name, x, y, designator: des, rotation: 0, mirror: false, properties: { Value: '100nF' } });
  if (!res || !res.ok) return {err: res};
  const geo = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: res.value.primitiveId });
  const gs = [];
  for (const g of geo.value) {
    if (g.pinNumber !== '1') continue;
    let dx = g.side==='left' ? -20 : g.side==='right' ? 20 : 0;
    let dy = g.side==='top' ? 20 : g.side==='bottom' ? -20 : 0;
    const w = await eda.sch_SourcePrimitiveWire.add({ ...identity, line: [[g.x,g.y],[g.x+dx,g.y+dy]] });
    const lb = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ ...identity, net, x: g.x+dx, y: g.y+dy, rotation: 0, mirror: false });
    gs.push({pin:g.pinNumber, x:g.x, y:g.y, side:g.side, w: w.ok, lb: lb.ok});
  }
  return { pid: res.value.primitiveId, gs, all: geo.value.map(g=>({n:g.pinNumber, x:g.x,y:g.y,side:g.side})) };
}
out.a = await place('R901', p1n, 300, 300, 'XPAGE_TEST');
out.b = await place('R902', p2n, 300, 300, 'XPAGE_TEST');
await eda.sch_SourceDocument.waitForPersistReady({ projectId: proj.uuid, timeoutMs: 30000 }).catch(e=>String(e));
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 30000 }).catch(e=>String(e));
try { const nl = await eda.sch_Netlist.getNetlist('Protel2'); out.netlist = String(nl).slice(0, 3000); } catch(e) { out.nlErr = String(e && e.message || e); }
return out;
