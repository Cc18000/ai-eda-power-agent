// Reopen check: run in a session opened on hardware/eda/main_power/MainPower_24V_Isolated.eprj3
const out = {};
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
await new Promise(r => eda.sys_Timer.setTimeoutTimer('reopen' + Math.random(), 2500, r));
const proj = await eda.dmt_Project.getCurrentProjectInfo();
out.project = { uuid: proj.uuid, name: proj.friendlyName };
const schs = await eda.dmt_Schematic.getAllSchematicsInfo();
out.schematics = (schs || []).map(s => ({ name: s.name, pages: (s.page || []).map(p => p.name) }));
const sch = schs[0];
if (sch && sch.page && sch.page[0]) {
  const tab = await eda.dmt_EditorControl.openDocument(sch.page[0].uuid);
  out.pageOpen = !!(tab && await eda.dmt_EditorControl.waitForDocumentReady(tab));
}
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 30000 }).catch(() => null);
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
return out;
