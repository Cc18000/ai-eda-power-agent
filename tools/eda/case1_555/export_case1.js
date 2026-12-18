const out = { files: [], drc: null, errs: [] };
const base = 'D:/work/AI_EDA/hardware/eda/case1_555/';
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:30000}).catch(()=>null);
try { out.drc = await eda.sch_Drc.check(false, false, true); } catch(e) { out.errs.push('drc:' + (e && e.message || e)); }
try {
  const bom = await eda.sch_ManufactureData.getBomFile('BOM_case1_555', 'csv');
  if (bom) { const ok = await eda.sys_FileSystem.saveFileToFileSystem(base + 'BOM_case1_555.csv', bom); out.files.push({name:'BOM_case1_555.csv', size:bom.size, type:bom.type, ok}); }
  else out.errs.push('bom undefined');
} catch(e) { out.errs.push('bom:' + (e && (e.message || e))); }
try {
  const net = await eda.sch_ManufactureData.getNetlistFile('Netlist_case1_555', 'Protel2');
  if (net) { const ok = await eda.sys_FileSystem.saveFileToFileSystem(base + 'Netlist_case1_555.net', net); out.files.push({name:'Netlist_case1_555.net', size:net.size, ok}); }
  else out.errs.push('netlist undefined');
} catch(e) { out.errs.push('netlist:' + (e && (e.message || e))); }
try {
  const svg = await eda.sch_ManufactureData.getSvgFile('Schematic_case1_555');
  if (svg) { const ok = await eda.sys_FileSystem.saveFileToFileSystem(base + 'Schematic_case1_555.svg', svg); out.files.push({name:svg.name || 'Schematic_case1_555.svg', size:svg.size, type:svg.type, ok}); }
  else out.errs.push('svg undefined');
} catch(e) { out.errs.push('svg:' + (e && (e.message || e))); }
return out;
