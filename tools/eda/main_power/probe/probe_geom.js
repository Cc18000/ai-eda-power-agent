const parts = [
 ['U1','C22396880'],['U5','C2967'],['U4','C15219'],['U6','C5804606'],['U7','C2060768'],['U8','C67470'],
 ['U9','C347282'],['PS1','C970829'],['Q7','C2984007'],['Q9','C727149'],['D10','C9900066565'],['D11','C9900017027'],
 ['D7','C7437620'],['T1','C9900292356'],['T1b','C9900018138'],['RP1','C48641779'],['F1','C3165649'],['F2','C208481'],
 ['NTC1','C54560843'],['Rsh','C9900015239'],['Rsh2','C9900019300'],['R4','C175352'],['J3','C2691448'],['K1','C9900014294'],
 ['J1','C9900089420'],['J1b','C440880'],['L1','C17442802'],['L4','C9900015114'],['C2','C9900190518'],['C1','C48970703'],
 ['C3B','C55565695'],['C0','C2992607'],['D12','C541639'],['C3D','C28233']
];
await eda.dmt_Project.waitForReady(undefined, 20000).catch(()=>null);
let schs = await eda.dmt_Schematic.getAllSchematicsInfo();
for (const s of schs) { await eda.dmt_Schematic.deleteSchematic(s.uuid); }
await eda.dmt_Project.waitForReady(undefined, 20000).catch(()=>null);
const schUuid = await eda.dmt_Schematic.createSchematic();
await eda.dmt_Project.waitForReady(undefined, 20000).catch(()=>null);
const sch = await eda.dmt_Schematic.getSchematicInfo(schUuid);
const proj = await eda.dmt_Project.getCurrentProjectInfo();
const identity = { projectId: proj.uuid, schematicName: sch.name, pageName: sch.page[0].name };
const out = { sch: sch.name, page: sch.page[0].name, parts: {} };
let i = 0;
for (const [des, id] of parts) {
  try {
    let d = await eda.lib_Device.getByLcscIds(id);
    if (Array.isArray(d)) d = d[0];
    if (!d) { out.parts[des] = 'NOT_FOUND ' + id; continue; }
    const x = 250 + (i % 6) * 250, y = 180 + Math.floor(i / 6) * 190;
    i++;
    const res = await eda.sch_SourcePrimitiveComponent.add({ ...identity, libraryUuid: d.libraryUuid, name: d.name, x, y, designator: des, rotation: 0, mirror: false, properties: { Value: des } });
    if (!res || !res.ok) { out.parts[des] = 'ADD_FAIL ' + JSON.stringify(res); continue; }
    const geo = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: res.value.primitiveId });
    const pins = (geo.value||[]).map(g => `${g.pinNumber}|${g.pinName}|${g.side}|${g.x-x},${g.y-y}`);
    const bb = geo.value && geo.value[0] && geo.value[0].bodyBBox;
    out.parts[des] = { id, name: d.name, fp: d.footprintName, n: pins.length, bb: bb ? [bb.minX-x, bb.minY-y, bb.maxX-x, bb.maxY-y] : null, pins };
  } catch(e) { out.parts[des] = 'ERR ' + (e && e.message || e); }
}
return out;
