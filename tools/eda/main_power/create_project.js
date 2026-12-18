// Create the MainPower project in the client workspace (idempotent-ish: removes a previous project of the same name if present)
const out = {};
const FRIEND = 'MainPower_24V_Isolated';
try {
  const all = await eda.dmt_Project.getAllProjectsUuid();
  out.existing = all;
  if (Array.isArray(all)) {
    for (const p of all) {
      const id = typeof p === 'string' ? p : (p.uuid || p);
      try {
        const info = await eda.dmt_Project.getProjectInfo(id);
        if (info && (info.friendlyName === FRIEND || info.friendlyName === 'MainPower 24V Isolated CNC Supply (v1.2)')) {
          out.deleted = await eda.dmt_Project.deleteProject(id);
        }
      } catch (e) {}
    }
  }
} catch (e) { out.listErr = String(e && e.message || e); }
const pid = await eda.dmt_Project.createProject(FRIEND, 'MainPower_24V_Isolated', undefined, undefined, 'AI_EDA main power schematic: 24V isolated wide-output CNC power supply (BOM v1.2)', 'eprj3');
out.pid = pid;
await new Promise(r=>eda.sys_Timer.setTimeoutTimer('dly'+Math.random(), 2500, r));
try { out.info = await eda.dmt_Project.getProjectInfo(pid); } catch(e) { out.infoErr = String(e && e.message || e); }
return out;
