const out = { devices: {}, pins: {} };
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
await new Promise(r => eda.sys_Timer.setTimeoutTimer('p0', 800, r));
let schs = null;
for (let i = 0; i < 20; i++) { try { schs = await eda.dmt_Schematic.getAllSchematicsInfo(); } catch (e) {} if (schs && schs.length) break; await new Promise(r => eda.sys_Timer.setTimeoutTimer('w' + i, 300, r)); }
if (!schs || !schs.length) { out.err = 'no sch'; return out; }
const si = schs[0];
const proj = await eda.dmt_Project.getCurrentProjectInfo();
const pageName = si.page[si.page.length - 1].name;
const identity = { projectId: proj.uuid, schematicName: si.name, pageName };
let k = 0;
for (const id of IDS) {
  try {
    let d = await eda.lib_Device.getByLcscIds(id);
    if (Array.isArray(d)) d = d[0];
    if (!d) { out.devices[id] = null; continue; }
    out.devices[id] = { name: d.name, fp: d.footprintName || (d.footprint && d.footprint.name) || '', other: d.otherProperty || {}, uuid: d.uuid };
    const res = await eda.sch_SourcePrimitiveComponent.add({ ...identity, libraryUuid: d.libraryUuid, name: d.name, x: 400 + (k % 8) * 120, y: 600 - Math.floor(k / 8) * 100, designator: 'Z' + (k++), rotation: 0, mirror: false });
    if (!res || !res.ok) { out.pins[id] = { err: JSON.stringify(res && res.error) }; continue; }
    const geo = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: res.value.primitiveId });
    out.pins[id] = (geo && geo.value || []).map(g => ({ n: String(g.pinNumber), nm: String(g.pinName), side: g.side, x: Math.round(g.x - 400), y: Math.round(g.y - 600), pinId: g.pinId }));
  } catch (e) { out.devices[id] = { err: String(e && e.message || e) }; }
}
return out;
