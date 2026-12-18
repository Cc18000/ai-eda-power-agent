const out = {};
await eda.dmt_Project.waitForReady(undefined, 20000).catch(()=>null);
let schs = await eda.dmt_Schematic.getAllSchematicsInfo();
out.before = schs.map(s=>({uuid:s.uuid,name:s.name,pages:(s.page||[]).map(p=>p.name)}));
const s = schs[0];
const pages = s.page || [];
if (pages[0]) {
  const tab = await eda.dmt_EditorControl.openDocument(pages[0].uuid);
  out.tab = !!tab; out.ready = tab ? await eda.dmt_EditorControl.waitForDocumentReady(tab) : false;
  try {
    const r = await eda.dmt_Schematic.modifySchematicName(s.uuid, 'Schematic_main_power');
    out.renameRet = r;
  } catch(e) { out.renameErr = String(e && e.message || e); }
  await eda.dmt_Project.waitForReady(undefined, 20000).catch(()=>null);
  await new Promise(r=>eda.sys_Timer.setTimeoutTimer('w'+Math.random(), 1500, r));
}
schs = await eda.dmt_Schematic.getAllSchematicsInfo();
out.after = schs.map(s=>({uuid:s.uuid,name:s.name,pages:(s.page||[]).map(p=>p.name)}));
return out;
