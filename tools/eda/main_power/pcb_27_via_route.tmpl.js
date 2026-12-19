// tools/eda/main_power/pcb_27_via_route.tmpl.js — PCB 探针 Step 2.7（模板；/*__CFG__*/ 由 pcb_probe.py 注入）
// 2 层跨层连通能力探针（在 Step 2.6 铜层能力之后、Step 3 回读之前执行）：
//   选混层 2 脚网络 NRST（Top SMD 焊盘 6696.1,3934.5 ↔ THT 焊盘 4932.1,4540）——
//   1) 顶层(1) 1 段走线：SMD 焊盘 → 过孔 (6760, 3860)
//   2) 过孔：pcb_PrimitiveVia.create('NRST', 6760, 3860, 12, 24)（通孔 VIA=0；落点距全部焊盘 ≥40mil）
//   3) 底层(2) 3 段走线：过孔 → (6550,3990) → (4990,4500) → THT 焊盘
//   路径由离线 A* 给出（10mil 栅格，18mil 净空，避隔离带/孔禁布/板边；只读 pad 列表），本模板只按坐标落线；
//   4) 返回 DRC 前后摘要（Connection Error 分网计数 / Clearance Error）供断言：
//      期望 NRST 从 Connection Error 消失（整网络布通），Clearance Error 不新增。
// 只做能力验证：不产 Gerber、不打板；不改变已签核 v1.6 任何数值。
const CFG = /*__CFG__*/null;
const out = { step: 'via_route' };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('m' + Math.random(), ms, r));
await eda.dmt_Project.waitForReady(undefined, 30000).catch(() => null);
let pcbs = [];
for (let i = 0; i < 40; i++) {
  try { pcbs = (await eda.dmt_Pcb.getAllPcbsInfo()) || []; } catch (e) { pcbs = []; }
  if (pcbs.length) break;
  await wait(500);
}
const pcb = pcbs[0];
if (!pcb) { out.error = 'no pcb'; return out; }
const ptab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
out.pcbReady = !!(ptab && await eda.dmt_EditorControl.waitForDocumentReady(ptab));
out.activated = await eda.dmt_EditorControl.activateDocument(ptab);

const summarize = d => {
  const res = [];
  if (!Array.isArray(d)) return res;
  for (const g of d) {
    const item = { name: g && g.name, subCount: 0, leafCount: 0, subs: [] };
    if (g && Array.isArray(g.list)) {
      item.subCount = g.list.length;
      for (const s of g.list) {
        const n = (s && Array.isArray(s.list)) ? s.list.length : 0;
        item.subs.push({ name: s && s.name, n });
        item.leafCount += n;
      }
    }
    res.push(item);
  }
  return res;
};
out.drcBefore = summarize(await eda.pcb_Drc.check(true, false, true));

// 1) 过孔
try {
  const v = await eda.pcb_PrimitiveVia.create(CFG.net, CFG.via.x_mil, CFG.via.y_mil, CFG.via.hole_mil, CFG.via.dia_mil);
  out.via = { id: v.getState_PrimitiveId(), net: v.getState_Net(), x: v.getState_X(), y: v.getState_Y(), hole: v.getState_HoleDiameter(), dia: v.getState_Diameter(), type: v.getState_ViaType() };
} catch (e) { out.via = { error: String(e && e.message || e) }; }

// 2) 顶层走线：SMD 焊盘 -> 过孔
out.topLines = [];
for (let i = 0; i < CFG.top.length - 1; i++) {
  const a = CFG.top[i], b = CFG.top[i + 1];
  try {
    const l = await eda.pcb_PrimitiveLine.create(CFG.net, 1, a[0], a[1], b[0], b[1], CFG.width_mil, false);
    out.topLines.push({ id: l.getState_PrimitiveId(), net: l.getState_Net(), layer: l.getState_Layer(), sx: l.getState_StartX(), sy: l.getState_StartY(), ex: l.getState_EndX(), ey: l.getState_EndY(), w: l.getState_LineWidth() });
  } catch (e) { out.topLines.push({ error: String(e && e.message || e) }); }
}

// 3) 底层走线：过孔 -> THT 焊盘
out.bottomLines = [];
for (let i = 0; i < CFG.bottom.length - 1; i++) {
  const a = CFG.bottom[i], b = CFG.bottom[i + 1];
  try {
    const l = await eda.pcb_PrimitiveLine.create(CFG.net, 2, a[0], a[1], b[0], b[1], CFG.width_mil, false);
    out.bottomLines.push({ id: l.getState_PrimitiveId(), net: l.getState_Net(), layer: l.getState_Layer(), sx: l.getState_StartX(), sy: l.getState_StartY(), ex: l.getState_EndX(), ey: l.getState_EndY(), w: l.getState_LineWidth() });
  } catch (e) { out.bottomLines.push({ error: String(e && e.message || e) }); }
}

await wait(1000);
out.drcAfter = summarize(await eda.pcb_Drc.check(true, false, true));
out.saved = await eda.pcb_Document.save();
await wait(1200);

// 4) 回读：NRST 全部走线与过孔
try {
  const lids = (await eda.pcb_PrimitiveLine.getAllPrimitiveId()) || [];
  const ls = lids.length ? ((await eda.pcb_PrimitiveLine.get(lids)) || []) : [];
  out.nrstLines = ls.filter(l => l.getState_Net() === CFG.net).map(l => ({ id: l.getState_PrimitiveId(), net: l.getState_Net(), layer: l.getState_Layer(), sx: l.getState_StartX(), sy: l.getState_StartY(), ex: l.getState_EndX(), ey: l.getState_EndY(), w: l.getState_LineWidth() }));
} catch (e) { out.nrstLinesErr = String(e && e.message || e); }
try {
  const vids = (await eda.pcb_PrimitiveVia.getAllPrimitiveId()) || [];
  const vs = vids.length ? ((await eda.pcb_PrimitiveVia.get(vids)) || []) : [];
  out.nrstVias = vs.filter(v => v.getState_Net() === CFG.net).map(v => ({ id: v.getState_PrimitiveId(), net: v.getState_Net(), x: v.getState_X(), y: v.getState_Y(), hole: v.getState_HoleDiameter(), dia: v.getState_Diameter(), type: v.getState_ViaType() }));
} catch (e) { out.nrstViasErr = String(e && e.message || e); }
out.drcAfterReopenCheck = summarize(await eda.pcb_Drc.check(true, false, true));
return out;
