const IDS = ["C116705", "C54426045", "C23212", "C1589", "C41417332", "C50984", "C354610", "C431344", "C2992384", "C5365313", "C125331", "C129949", "C2060768"];
const out = { devices: {}, pins: {}, placed: {} };
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
await new Promise(r => eda.sys_Timer.setTimeoutTimer('p0', 1000, r));
let schs = null;
for (let i = 0; i < 20; i++) { try { schs = await eda.dmt_Schematic.getAllSchematicsInfo(); } catch (e) {} if (schs && schs.length) break; await new Promise(r => eda.sys_Timer.setTimeoutTimer('w' + i, 300, r)); }
if (!schs || !schs.length) { out.err = 'no sch'; return out; }
const si = schs[0];
const proj = await eda.dmt_Project.getCurrentProjectInfo();
out.sch = { name: si.name, pages: (si.page || []).map(p => p.name), proj: proj && proj.friendlyName };
let pages = si.page || [];
if (!pages.length) {
  for (let n = 0; n < 8; n++) { const pu = await eda.dmt_Schematic.createSchematicPage(si.uuid); if (pu) break; await new Promise(r => eda.sys_Timer.setTimeoutTimer('cp' + n, 500, r)); }
  await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
  await new Promise(r => eda.sys_Timer.setTimeoutTimer('cpw', 1200, r));
  const si2 = await eda.dmt_Schematic.getSchematicInfo(si.uuid);
  pages = (si2 && si2.page) || [];
  out.created = pages.map(p => p.name);
}
if (!pages.length) { out.err = 'no pages'; return out; }
const pageName = pages[0].name;
const identity = { projectId: proj.uuid, schematicName: si.name, pageName };
let k = 0;
for (const id of IDS) {
  try {
    let d = await eda.lib_Device.getByLcscIds(id);
    if (Array.isArray(d)) d = d[0];
    if (!d) { out.devices[id] = null; continue; }
    out.devices[id] = { name: d.name, fp: d.footprintName || (d.footprint && d.footprint.name) || '', other: d.otherProperty || {}, uuid: d.uuid, libraryUuid: d.libraryUuid };
    const res = await eda.sch_SourcePrimitiveComponent.add({ ...identity, libraryUuid: d.libraryUuid, name: d.name, x: 400 + (k % 8) * 120, y: 600 - Math.floor(k / 8) * 100, designator: 'Z' + (k++), rotation: 0, mirror: false });
    if (!res || !res.ok) { out.placed[id] = { err: JSON.stringify(res && res.error) }; continue; }
    out.placed[id] = { pid: res.value.primitiveId };
    const geo = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: res.value.primitiveId });
    out.pins[id] = (geo && geo.value || []).map(g => ({ n: String(g.pinNumber), nm: String(g.pinName), side: g.side, x: Math.round(g.x - 400), y: Math.round(g.y - 600), pinId: g.pinId }));
  } catch (e) { out.devices[id] = { err: String(e && e.message || e) }; }
}
return out;
