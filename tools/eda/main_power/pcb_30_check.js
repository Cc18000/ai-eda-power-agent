// tools/eda/main_power/pcb_30_check.js — PCB 探针 Step 3/3：回读 PCB 副本状态供 python 断言
// 读出：叠层/铜层、器件坐标与旋转、板框层(11)折线、网络列表、PCB 网表、PCB 级 DRC（未布线预期不通过）
// 调用：lceda-pro invoke --session <sid> --code-file tools/eda/main_power/pcb_30_check.js --timeout 300000
const out = { step: 'check' };
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
const pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || [];
const pcb = pcbs[0];
if (!pcb) { out.error = 'no pcb'; return out; }
out.pcb = { uuid: pcb.uuid, name: pcb.name, board: pcb.parentBoardName };
const ptab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
out.pcbReady = !!(ptab && await eda.dmt_EditorControl.waitForDocumentReady(ptab));
out.activated = await eda.dmt_EditorControl.activateDocument(ptab);
try {
  const st = await eda.pcb_Layer.getStackup();
  out.stackup = {
    unit: st && st.unit,
    totalThickness: st && st.totalThickness,
    layers: ((st && st.layers) || []).map(l => ({ zIndex: l.zIndex, id: l.id, name: l.name, type: l.type, thickness: l.thickness, material: l.material }))
  };
} catch (e) { out.stackupErr = String(e && e.message || e); }
const ids = (await eda.pcb_PrimitiveComponent.getAllPrimitiveId()) || [];
const comps = ids.length ? ((await eda.pcb_PrimitiveComponent.get(ids)) || []) : [];
out.comps = comps.map(c => ({ des: c.getState_Designator(), x: c.getState_X(), y: c.getState_Y(), rotation: c.getState_Rotation(), layer: c.getState_Layer(), pads: (c.getState_Pads() || []).length }));
try {
  const pids = (await eda.pcb_PrimitivePolyline.getAllPrimitiveId()) || [];
  const pls = pids.length ? ((await eda.pcb_PrimitivePolyline.get(pids)) || []) : [];
  out.outlines = pls.filter(p => p.getState_Layer() === 11).map(p => ({ primitiveId: p.getState_PrimitiveId(), layer: p.getState_Layer(), lineWidth: p.getState_LineWidth(), points: p.getState_Polygon().getSource() }));
} catch (e) { out.outlineErr = String(e && e.message || e); }
try {
  const nets = (await eda.pcb_Net.getAllNetsName()) || [];
  out.nNets = nets.length;
  out.nets = nets;
} catch (e) { out.netsErr = String(e && e.message || e); }
try {
  const nl = JSON.parse(String((await eda.pcb_Net.getNetlist()) || '{}'));
  out.pcbNetlistComponents = Object.keys(nl.components || {}).length;
  const netNames = {};
  for (const comp of Object.values(nl.components || {})) {
    const pim = comp.pinInfoMap || {};
    for (const p of Object.values(pim)) { if (p && p.net) netNames[p.net] = 1; }
  }
  out.pcbNetlistNets = Object.keys(netNames).length;
} catch (e) { out.nlErr = String(e && e.message || e); }
try {
  const t0 = Date.now();
  out.drcPass = await eda.pcb_Drc.check(true, false, false);
  out.drcMs = Date.now() - t0;
} catch (e) { out.drcErr = String(e && e.message || e); }
try {
  const t1 = Date.now();
  const d = await eda.pcb_Drc.check(true, false, true);
  out.drcMs2 = Date.now() - t1;
  out.drcViolationGroups = Array.isArray(d) ? d.length : null;
  out.drcSample = Array.isArray(d) ? d.slice(0, 2).map(x => (typeof x === 'string' ? x : JSON.stringify(x)).slice(0, 260)) : null;
} catch (e) { out.drcDetailErr = String(e && e.message || e); }
return out;
