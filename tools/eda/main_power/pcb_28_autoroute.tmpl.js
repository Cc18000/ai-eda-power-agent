// tools/eda/main_power/pcb_28_autoroute.tmpl.js — PCB 探针 Step 2.8（模板；/*__CFG__*/ 由 pcb_auto_probe.py 注入）
// 官方极速自动布线器（pcb_Document.startAutoRouting 作业模型 · EPCB_AutoRoutingOptimization.ULTRA_FAST）能力探针：
//   在 Step 1–2.7 之后的副本 PCB（139 件 / 74 网 / 4 层 / 180×120 草案 / 粗摆 / 机械要素 / LED10_A+NRST 探针铜 /
//   底层 GND 覆铜）上，用「保留已有铜（keep）」方式启动全部未布网络自动布线，轮询 getAutoJobStatus 到终态，
//   落盘后回读：铜走线/过孔/覆铜计数与按网络分布、层/线宽直方图、DRC 前后摘要（Connection Error / Clearance Error）。
// 只做能力验证：不产 Gerber、不打板；不改已签核 v1.6 任何数值；180×120 板框为 ECO-008 草案（签核前不代表 v1.6 生效值）。
const CFG = /*__CFG__*/null;
const out = { step: 'auto_route' };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('m' + Math.random(), ms, r));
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
const isTerminal = s => ['completed', 'failed', 'canceled'].indexOf(s && s.state) >= 0;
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

// ---------- 启用铜层（源数据：pcb_Layer.getAllLayers，type=SIGNAL 且 layerStatus=1） ----------
try {
  const layers = (await eda.pcb_Layer.getAllLayers()) || [];
  out.signalLayers = layers.filter(l => l && l.type === 'SIGNAL' && l.layerStatus === 1)
    .map(l => ({ id: l.id, name: l.name }));
} catch (e) { out.layersErr = String(e && e.message || e); out.signalLayers = []; }

// ---------- 计数工具 ----------
const countPrims = async () => {
  const r = {};
  try { r.lines = ((await eda.pcb_PrimitiveLine.getAllPrimitiveId()) || []).length; } catch (e) { r.lines = 'err:' + e; }
  try { r.vias = ((await eda.pcb_PrimitiveVia.getAllPrimitiveId()) || []).length; } catch (e) { r.vias = 'err:' + e; }
  try { r.pours = ((await eda.pcb_PrimitivePour.getAllPrimitiveId()) || []).length; } catch (e) { r.pours = 'err:' + e; }
  return r;
};
const readback = async () => {
  const r = {};
  try {
    const lids = (await eda.pcb_PrimitiveLine.getAllPrimitiveId()) || [];
    const ls = lids.length ? ((await eda.pcb_PrimitiveLine.get(lids)) || []) : [];
    const byNet = {}, layerHist = {}, widthHist = {};
    for (const l of ls) {
      const n = String(l.getState_Net());
      byNet[n] = byNet[n] || { lines: 0, vias: 0 };
      byNet[n].lines++;
      const k = 'L' + l.getState_Layer();
      layerHist[k] = (layerHist[k] || 0) + 1;
      const w = String(l.getState_LineWidth());
      widthHist[w] = (widthHist[w] || 0) + 1;
    }
    const vids = (await eda.pcb_PrimitiveVia.getAllPrimitiveId()) || [];
    const vs = vids.length ? ((await eda.pcb_PrimitiveVia.get(vids)) || []) : [];
    const viaHist = {};
    for (const v of vs) {
      const n = String(v.getState_Net());
      byNet[n] = byNet[n] || { lines: 0, vias: 0 };
      byNet[n].vias++;
      const k = String(v.getState_HoleDiameter()) + '/' + String(v.getState_Diameter());
      viaHist[k] = (viaHist[k] || 0) + 1;
    }
    r.lines = ls.length;
    r.vias = vs.length;
    r.byNet = byNet;
    r.layerHist = layerHist;
    r.widthHist = widthHist;
    r.viaHist = viaHist;
  } catch (e) { r.error = String(e && e.message || e); }
  return r;
};

const drcRaw0 = await eda.pcb_Drc.check(true, false, true);
out.drcBefore = summarize(drcRaw0);
out.countsBefore = await countPrims();

// ---------- 启动极速自动布线作业 ----------
try {
  const t0 = Date.now();
  const job = await eda.pcb_Document.startAutoRouting({
    optimization: CFG.optimization,
    existingPrimitiveMode: CFG.existingPrimitiveMode,
    engineConfig: CFG.engineConfig,
  });
  out.job = job;
  out.startMs = Date.now() - t0;
  out.timeline = [];
  let st = null;
  const maxMs = (CFG.wait_s || 480) * 1000;
  const pollMs = CFG.poll_ms || 1000;
  let i = 0;
  while (Date.now() - t0 < maxMs) {
    st = await eda.pcb_Document.getAutoJobStatus(job.jobId);
    if (i % 15 === 0 || isTerminal(st)) {
      out.timeline.push({
        t: Math.round((Date.now() - t0) / 1000), state: st && st.state, progress: st && st.progress,
        err: st && st.error ? st.error.message : undefined, partial: st && st.partial,
      });
    }
    if (isTerminal(st)) break;
    i++;
    await wait(pollMs);
  }
  out.finalStatus = st || null;
  if (st && st.state !== 'completed' && st.state !== 'failed') {
    out.cancel = await eda.pcb_Document.cancelAutoJob(job.jobId);
  }
  out.jobMs = Date.now() - t0;
  try {
    const lg = await eda.pcb_Document.getAutoJobLog(job.jobId);
    out.logSummary = lg ? {
      n: (lg.logs || []).length,
      lines: (lg.logs || []).map(l => l.level + ':' + l.message),
      progress: lg.progress || null,
    } : null;
  } catch (e) { out.logErr = String(e && e.message || e); }
} catch (e) { out.jobErr = String(e && e.message || e); }

// ---------- 落盘 + 回读 ----------
try { out.saved = await eda.pcb_Document.save(); } catch (e) { out.saved = 'err:' + e; }
await wait(1500);
out.readback = await readback();
out.countsAfter = await countPrims();
const drcRaw1 = await eda.pcb_Drc.check(true, false, true);
out.drcAfter = summarize(drcRaw1);
return out;
