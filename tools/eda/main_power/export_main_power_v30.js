// Export real artifacts from the generated MainPower schematic:
// Protel2 netlist, multi-page SVG bundle (zip; works for any page count), DRC (full + summary), BOM attempt.
// v1.8 (ECO-010): 10 pages (00_Block_Diagram .. 09_MCU_HMI); writes ONLY hardware/eda/main_power_v30/ (main_power v1.7 untouched); extract_svgs.py unpacks all of them.
const base = 'D:/work/AI_EDA/hardware/eda/main_power_v30/';
const svgTmp = 'D:/work/AI_EDA/tools/eda/main_power/logs/svg_bundle_tmp.zip'; // temp only; extract_svgs.py writes 4 standalone SVGs and removes it (E6-08)
const out = { files: [], drc: null, drcSummary: null, bom: null, errs: [], pages: [] };
const proj = await eda.dmt_Project.getCurrentProjectInfo();
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 30000 }).catch(() => null);
const schs = await eda.dmt_Schematic.getAllSchematicsInfo();
const sch = schs[0];
out.project = proj.friendlyName; out.schematic = sch.name;
out.pages = (sch.page || []).map(p => p.name);

// 0) make page 1 active so DRC sees an open document
if (sch.page && sch.page[0]) {
  try { const tab = await eda.dmt_EditorControl.openDocument(sch.page[0].uuid); if (tab) await eda.dmt_EditorControl.waitForDocumentReady(tab); } catch (e) {}
}

// 1) DRC
try {
  const drc = await eda.sch_Drc.check(false, false, true);
  out.drc = drc;
  const arr = Array.isArray(drc) ? drc : [];
  const byType = {}, byRule = {};
  for (const d of arr) { byType[d.type] = (byType[d.type] || 0) + 1; byRule[d.rule] = (byRule[d.rule] || 0) + 1; }
  out.drcSummary = {
    total: arr.length, byType, byRule,
    items: arr.map(d => ({ type: d.type, rule: d.rule, nPrimitives: (d.primitives || []).length, sample: (d.primitives || []).slice(0, 5).map(p => p.name) }))
  };
} catch (e) { out.errs.push('drc:' + (e && e.message || e)); }

// 2) netlist (Protel2)
try {
  const net = await eda.sch_ManufactureData.getNetlistFile('Netlist_main_power', 'Protel2');
  if (net) {
    const ok = await eda.sys_FileSystem.saveFileToFileSystem(base + 'Netlist_main_power.net', net);
    out.files.push({ name: 'Netlist_main_power.net', size: net.size, ok });
  } else out.errs.push('netlist undefined');
} catch (e) { out.errs.push('netlist:' + (e && e.message || e)); }

// 3) SVG: with a 4-page schematic the client returns one zip bundling all pages' SVGs
try {
  const svg = await eda.sch_ManufactureData.getSvgFile('Schematic_main_power');
  if (svg) {
    const ok = await eda.sys_FileSystem.saveFileToFileSystem(svgTmp, svg);
    out.files.push({ name: 'svg_bundle_tmp.zip', size: svg.size, type: svg.type, ok });
  } else out.errs.push('svg undefined');
} catch (e) { out.errs.push('svg:' + (e && e.message || e)); }

// 4) BOM via client API (known headless issue; record exact error if it fails)
try {
  const bom = await eda.sch_ManufactureData.getBomFile('BOM_main_power', 'csv');
  if (bom) {
    const ok = await eda.sys_FileSystem.saveFileToFileSystem(base + 'BOM_main_power_client.csv', bom);
    out.files.push({ name: 'BOM_main_power_client.csv', size: bom.size, ok });
    out.bom = 'ok';
  } else { out.bom = 'undefined'; out.errs.push('bom:undefined'); }
} catch (e) { out.bom = 'error'; out.errs.push('bom:' + (e && e.message || e)); }

return out;
