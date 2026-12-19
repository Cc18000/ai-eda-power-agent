// probe_v42_lib.js — ECO-018 / v4.2: resolve + place every NEW LCSC id (+ documented fallbacks)
// in a real EDA session and dump device props, pins (number/name/side/x/y) and footprint.
// Output -> hardware/bom/probe_v42_lib.json (written by the runner from the returned value).
const PRIMARY = ["C15874", "C23212", "C1589", "C167967", "C2992384", "C544529", "C53190548"];
const FALLBACK = ["C2848687", "C114632", "C100042", "C7427121", "C7500924", "C129949", "C2905423"];
const BOMONLY = ["C46595982", "C125331"];
const IDS = PRIMARY.concat(FALLBACK, BOMONLY);
const out = { primary: PRIMARY, fallback: FALLBACK, bom_only: BOMONLY, devices: {}, pins: {}, placed: {} };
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
  for (let n = 0; n < 2; n++) { const pu = await eda.dmt_Schematic.createSchematicPage(si.uuid); if (pu) break; await new Promise(r => eda.sys_Timer.setTimeoutTimer('cp' + n, 500, r)); }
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
    out.devices[id] = { name: d.name, fp: d.footprintName || (d.footprint && d.footprint.name) || d.footprint || '', other: d.otherProperty || {}, uuid: d.uuid, libraryUuid: d.libraryUuid, keys: Object.keys(d) };
    const x0 = 400 + (k % 8) * 160, y0 = 700 - Math.floor(k / 8) * 140;
    const res = await eda.sch_SourcePrimitiveComponent.add({ ...identity, libraryUuid: d.libraryUuid, name: d.name, x: x0, y: y0, designator: 'Z' + (k++), rotation: 0, mirror: false });
    if (!res || !res.ok) { out.placed[id] = { err: JSON.stringify(res && res.error) }; continue; }
    out.placed[id] = { pid: res.value.primitiveId };
    const geo = await eda.sch_SourcePin.getGeometry({ ...identity, primitiveId: res.value.primitiveId });
    out.pins[id] = (geo && geo.value || []).map(g => ({ n: String(g.pinNumber), nm: String(g.pinName), side: g.side, x: Math.round(g.x - x0), y: Math.round(g.y - y0), pinId: g.pinId }));
    const comp = await eda.sch_SourcePrimitiveComponent.get({ ...identity, primitiveId: res.value.primitiveId });
    const cv = (comp && comp.value) || {};
    out.placed[id].device = cv.device || null;
    out.placed[id].name = cv.name || null;
    out.placed[id].footprint = cv.footprint || null;
  } catch (e) { out.devices[id] = { err: String(e && e.message || e) }; }
}
return out;
