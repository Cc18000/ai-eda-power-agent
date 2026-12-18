const proj = await eda.dmt_Project.getCurrentProjectInfo();
const schs = await eda.dmt_Schematic.getAllSchematicsInfo();
const sch = schs.find(s=>s.uuid===proj.uuid) || schs[0];
// make sure page is active for DRC
let active = false;
if (sch && sch.page && sch.page[0]) {
  const tab = await eda.dmt_EditorControl.openDocument(sch.page[0].uuid);
  active = !!(tab && await eda.dmt_EditorControl.waitForDocumentReady(tab));
}
await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:30000}).catch(()=>null);
let drc = null;
try { drc = await eda.sch_Drc.check(false, false, true); } catch(e) { drc = 'ERR:' + (e && e.message || e); }
let netlist = null, netErr = null;
try { netlist = await eda.sch_Netlist.getNetlist('Protel2'); } catch(e) { netErr = String(e && e.message || e); }
return { project: proj.friendlyName, active, schName: sch && sch.name, drcSummary: Array.isArray(drc) ? drc.map(x=>({type:x.type, title:x.title||x.name||'', msg:x.message||x.tip||''})) : drc, netlistLen: netlist ? netlist.length : 0, netErr, netlistHead: netlist ? netlist.slice(0,200) : null };
