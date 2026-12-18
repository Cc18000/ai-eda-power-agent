const out = {};
await eda.dmt_Project.waitForReady(undefined, 20000).catch(()=>null);
let schs = await eda.dmt_Schematic.getAllSchematicsInfo();
out.before = (schs||[]).map(s=>({uuid:s.uuid,name:s.name,pages:(s.page||[]).map(p=>p.name)}));
const schUuid = await eda.dmt_Schematic.createSchematic();
await eda.dmt_Project.waitForReady(undefined, 20000).catch(()=>null);
let sch = await eda.dmt_Schematic.getSchematicInfo(schUuid);
const proj = await eda.dmt_Project.getCurrentProjectInfo();
out.proj = {uuid:proj.uuid, name:proj.friendlyName};
out.sch = {uuid:schUuid, name:sch.name, page: sch.page};
const identity = { projectId: proj.uuid, schematicName: sch.name, pageName: sch.page[0].name };
const d = await eda.lib_Device.getByLcscIds('C2960');
const res = await eda.sch_SourcePrimitiveComponent.add({ ...identity, libraryUuid: d.libraryUuid, name: d.name, x: 600, y: 400, designator: 'U2', rotation: 0, mirror: false, properties: { Value: d.name } });
out.add = res && res.ok ? { ok:true, pid: res.value.primitiveId } : res;
if (res && res.ok) {
  const geo = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: res.value.primitiveId });
  out.geo = geo;
}
return out;
