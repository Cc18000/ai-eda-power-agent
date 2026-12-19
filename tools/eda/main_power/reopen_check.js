// Reopen check: run in a session opened on hardware/eda/main_power/MainPower_24V_Isolated.eprj3
// v1.7 (ECO-008): 10 pages / 139 parts / 74 nets; the 10-page source is larger so poll until the
// schematic list is loaded before reading pages/DRC/netlist.
const out = {};
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
const t0 = Date.now();
let schs = null;
for (let i = 0; i < 40; i++) {
  await new Promise(r => eda.sys_Timer.setTimeoutTimer('reopen' + Math.random(), 750, r));
  try { schs = await eda.dmt_Schematic.getAllSchematicsInfo(); } catch (e) { schs = null; }
  if (schs && schs.length && schs[0] && schs[0].page && schs[0].page.length >= 10) break;
}
out.loadWaitMs = Date.now() - t0;
const proj = await eda.dmt_Project.getCurrentProjectInfo();
out.project = { uuid: proj.uuid, name: proj.friendlyName };
out.schematics = (schs || []).map(s => ({ name: s.name, pages: (s.page || []).map(p => p.name) }));
const sch = schs[0];
if (sch && sch.page && sch.page[0]) {
  const tab = await eda.dmt_EditorControl.openDocument(sch.page[0].uuid);
  out.pageOpen = !!(tab && await eda.dmt_EditorControl.waitForDocumentReady(tab));
}
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 30000 }).catch(() => null);
await new Promise(r => eda.sys_Timer.setTimeoutTimer('reopen2' + Math.random(), 1500, r));
try {
  const drc = await eda.sch_Drc.check(false, false, true);
  const arr = Array.isArray(drc) ? drc : [];
  const byType = {}; const byRule = {};
  for (const d of arr) { byType[d.type] = (byType[d.type] || 0) + 1; byRule[d.rule] = (byRule[d.rule] || 0) + 1; }
  out.drc = { total: arr.length, byType, byRule };
} catch (e) { out.drcErr = String(e && e.message || e); }
try {
  const nl = await eda.sch_Netlist.getNetlist('Protel2');
  const s = String(nl || '');
  out.netlistLen = s.length;
  out.netCount = (s.match(/\r?\n\(\r?\n/g) || []).length;
  out.desCount = (s.match(/DESIGNATOR\r?\n/g) || []).length;
  out.shaLikeHead = s.slice(0, 60);
} catch (e) { out.nlErr = String(e && e.message || e); }
out.pageCount = (sch && sch.page) ? sch.page.length : 0;
return out;
