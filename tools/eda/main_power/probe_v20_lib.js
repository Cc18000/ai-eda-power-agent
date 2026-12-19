// probe v20 library: props + symbol pins
const out = { devices: {}, pins: {} };
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
let schs = null;
for (let i = 0; i < 40; i++) {
  try { schs = await eda.dmt_Schematic.getAllSchematicsInfo(); } catch (e) {}
  if (schs && schs.length) break;
  await new Promise(r => eda.sys_Timer.setTimeoutTimer('w' + i, 400, r));
}
try {
  if (!schs || !schs.length) throw new Error('no schematic after wait');
  const si = schs[0];
  const proj = await eda.dmt_Project.getCurrentProjectInfo();
  const pageName = si.page && si.page[0] && si.page[0].name;
  out.sch = { name: si.name, page0: pageName, proj: proj && proj.friendlyName };
  const seen = {};
  let k = 0;
  for (const id of IDS) {
    if (seen[id]) continue; seen[id] = 1;
    try {
      let d = await eda.lib_Device.getByLcscIds(id);
      if (Array.isArray(d)) d = d[0];
      if (!d) { out.devices[id] = { error: 'not found' }; continue; }
      out.devices[id] = { name: d.name, footprint: d.footprintName || (d.footprint && d.footprint.name) || '', other: d.otherProperty || {}, uuid: d.uuid };
      const identity = { projectId: proj.uuid, schematicName: si.name, pageName };
      const res = await eda.sch_SourcePrimitiveComponent.add({ ...identity, libraryUuid: d.libraryUuid, name: d.name, x: 400, y: 400, designator: 'P' + (k++), rotation: 0, mirror: false });
      if (!res || !res.ok) { out.pins[id] = { error: 'place:' + JSON.stringify(res && res.error) }; continue; }
      const pid = res.value.primitiveId;
      const geo = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: pid });
      out.pins[id] = ((geo && geo.value) || []).map(g => ({ n: String(g.pinNumber), nm: String(g.pinName), side: g.side, x: Math.round(g.x - 400), y: Math.round(g.y - 400) }));
    } catch (e) { out.devices[id] = out.devices[id] || { error: String(e && e.message || e) }; }
  }
} catch (e) { out.err = String(e && e.stack || e); }
return out;
