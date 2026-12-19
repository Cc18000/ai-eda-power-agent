// 输出 v1.8 布局 DRC 明细（Clearance Error 全部叶节点字段）
const out = { detail: [] };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('d' + Math.random(), ms, r));
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
let pcbs = [];
for (let i = 0; i < 60; i++) { try { pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || []; } catch (e) { pcbs = []; } if (pcbs.length) break; await wait(500); }
const pcb = pcbs[0]; if (!pcb) { out.error = 'no pcb'; return out; }
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const d = await eda.pcb_Drc.check(true, false, true);
const keys = ['errorType','errorObjType','ruleName','ruleTypeName'];
const pick = o => { if (!o || typeof o !== 'object') return o; const r = {}; for (const k of Object.keys(o)) { const v = o[k]; if (v === null || typeof v !== 'object') r[k] = v; else if (Array.isArray(v)) r[k] = v.slice(0, 4); else r[k] = pick(v); } return r; };
const walk = (node, grp) => {
  if (Array.isArray(node)) { node.forEach(n => walk(n, grp)); return; }
  if (!node || typeof node !== 'object') return;
  if (node.errorObjType) {
    out.detail.push({ group: grp, type: node.errorObjType, rule: node.ruleName, obj1: pick(node.obj1), obj2: pick(node.obj2) });
    return;
  }
  if (node.name && !node.errorType) { node.list && node.list.forEach(n => walk(n, grp + '/' + node.name)); return; }
  node.list && node.list.forEach(n => walk(n, grp));
};
walk(d, '');
// summarize counts
const cnt = {};
for (const x of out.detail) { const k = x.group.replace(/^\/+/, '') + ' | ' + x.type; cnt[k] = (cnt[k] || 0) + 1; }
out.counts = cnt;
out.n = out.detail.length;
// keep only non-Connection group details (Clearance etc.)
out.clearance = out.detail.filter(x => !/Connection Error/.test(x.group));
return out;
