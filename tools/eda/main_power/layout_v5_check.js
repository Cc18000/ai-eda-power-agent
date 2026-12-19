// tools/eda/main_power/layout_v5_check.js — v5 DRC 回读（pcb_30_check.js + PCB 就绪重试）
// 读出：叠层/铜层、器件坐标与旋转、板框层(11)折线、机械层(14)槽线、MULTI(12)安装孔焊盘与禁止区域、网络列表、PCB 网表、PCB 级 DRC（未布线预期不通过）
// 调用：lceda-pro invoke --session <sid> --code-file tools/eda/main_power/pcb_30_check.js --timeout 300000
const out = { step: 'check' };
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
let pcbs = [];
for (let i = 0; i < 60; i++) { try { pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || []; } catch (e) { pcbs = []; } if (pcbs.length) break; await new Promise(r => eda.sys_Timer.setTimeoutTimer('c' + Math.random(), 500, r)); }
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
  out.mechPolylines = pls.filter(p => p.getState_Layer() === 14).map(p => ({ primitiveId: p.getState_PrimitiveId(), layer: p.getState_Layer(), lineWidth: p.getState_LineWidth(), points: p.getState_Polygon().getSource() }));
} catch (e) { out.outlineErr = String(e && e.message || e); }
// 机械要素回读：MULTI(12) 上的独立焊盘（安装孔）与禁止区域（孔禁布圆 + 隔离带）
try {
  const pads = (await eda.pcb_PrimitivePad.getAllPrimitiveId()) || [];
  const all = pads.length ? ((await eda.pcb_PrimitivePad.get(pads)) || []) : [];
  out.mechPads = all.filter(p => p.getState_Layer() === 12 && p.getState_PadNumber() === '').map(p => ({
    id: p.getState_PrimitiveId(), layer: p.getState_Layer(), number: p.getState_PadNumber(),
    x: p.getState_X(), y: p.getState_Y(), pad: p.getState_Pad(), hole: p.getState_Hole(),
    metallization: p.getState_Metallization(), net: p.getState_Net(), padType: p.getState_PadType()
  }));
  out.nPadsLayer12 = all.filter(p => p.getState_Layer() === 12).length; // 含 THT 器件多层焊盘
  out.nAllPads = all.length;
} catch (e) { out.padsErr = String(e && e.message || e); }
try {
  const rids = (await eda.pcb_PrimitiveRegion.getAllPrimitiveId()) || [];
  const all = rids.length ? ((await eda.pcb_PrimitiveRegion.get(rids)) || []) : [];
  out.regions = all.map(r => ({
    id: r.getState_PrimitiveId(), layer: r.getState_Layer(),
    ruleType: r.getState_RuleType(), lineWidth: r.getState_LineWidth(),
    src: r.getState_ComplexPolygon && r.getState_ComplexPolygon().getSource()
  }));
} catch (e) { out.regionsErr = String(e && e.message || e); }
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
// 铜层能力探针回读：走线(Line) / 过孔(Via) / 覆铜(Pour)（Step 2.6）
try {
  const lids = (await eda.pcb_PrimitiveLine.getAllPrimitiveId()) || [];
  const ls = lids.length ? ((await eda.pcb_PrimitiveLine.get(lids)) || []) : [];
  out.copperLines = ls.map(l => ({ id: l.getState_PrimitiveId(), net: l.getState_Net(), layer: l.getState_Layer(), sx: l.getState_StartX(), sy: l.getState_StartY(), ex: l.getState_EndX(), ey: l.getState_EndY(), w: l.getState_LineWidth() }));
} catch (e) { out.copperLinesErr = String(e && e.message || e); }
try {
  const vids = (await eda.pcb_PrimitiveVia.getAllPrimitiveId()) || [];
  const vs = vids.length ? ((await eda.pcb_PrimitiveVia.get(vids)) || []) : [];
  out.copperVias = vs.map(v => ({ id: v.getState_PrimitiveId(), net: v.getState_Net(), x: v.getState_X(), y: v.getState_Y(), hole: v.getState_HoleDiameter(), dia: v.getState_Diameter(), type: v.getState_ViaType() }));
} catch (e) { out.copperViasErr = String(e && e.message || e); }
try {
  const pids = (await eda.pcb_PrimitivePour.getAllPrimitiveId()) || [];
  const ps = pids.length ? ((await eda.pcb_PrimitivePour.get(pids)) || []) : [];
  out.copperPours = ps.map(p => ({ id: p.getState_PrimitiveId(), net: p.getState_Net(), layer: p.getState_Layer(), name: p.getState_PourName(), method: p.getState_PourFillMethod(), priority: p.getState_PourPriority(), src: p.getState_ComplexPolygon && p.getState_ComplexPolygon().getSource() }));
} catch (e) { out.copperPoursErr = String(e && e.message || e); }
try {
  const t1 = Date.now();
  const d = await eda.pcb_Drc.check(true, false, true);
  out.drcMs2 = Date.now() - t1;
  out.drcViolationGroups = Array.isArray(d) ? d.length : null;
  out.drcSample = Array.isArray(d) ? d.slice(0, 2).map(x => (typeof x === 'string' ? x : JSON.stringify(x)).slice(0, 260)) : null;
  // 紧凑违规摘要：按 errorObjType 计数 + 被禁止区域拦截的器件位号（Device to Prohibited Region 的 obj2）
  const types = {};
  const prohibited = [];
  const walk = node => {
    if (Array.isArray(node)) { node.forEach(walk); return; }
    if (!node || typeof node !== 'object') return;
    if (node.errorObjType) {
      types[node.errorObjType] = (types[node.errorObjType] || 0) + 1;
      if (node.errorObjType === 'Device to Prohibited Region') {
        const suf = v => String((v && (v.suffix || v.name)) || '').replace(/^:\s*/, '');
        prohibited.push({ region: suf(node.obj1), device: suf(node.obj2) });
      }
    }
    if (node.list) walk(node.list);
  };
  walk(d);
  out.drcObjTypes = types;
  out.drcProhibitedDevices = prohibited;
  out.drcTopGroups = Array.isArray(d) ? d.map(x => x && x.name) : null;
} catch (e) { out.drcDetailErr = String(e && e.message || e); }
return out;
