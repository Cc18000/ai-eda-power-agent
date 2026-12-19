// tools/eda/main_power/pcb_210_dir_pref.tmpl.js — PCB 探针 Step 2.10（模板；/*__CFG__*/ 由 pcb_dir_probe.py 注入）
// 极速引擎「层方向偏好 layers[].dir + 方向偏置 bias」对走线取向影响的量化探针（pcb_Document.startAutoRouting · ULTRA_FAST 作业模型）：
//   在 Step 2.7 之后的副本 PCB（139 件 / 74 网 / 4 层 / 180×120 草案 / 粗摆 / 机械要素 / LED10_A+NRST 探针铜 /
//   底层 GND 覆铜）上，沿用 Step 2.9 的 engineConfig（pitch 5 / plane L15 GND / PWR_WIDE+SIG_DEFAULT classes /
//   skipNets 8 难网），只改 layers[].dir / bias，启动全部未布网络自动布线，轮询 getAutoJobStatus 到终态，落盘后回读：
//   铜走线/过孔/覆铜、层·线宽·过孔直方图、**按层的走线取向统计**（水平 H / 垂直 V / 斜线 D 的段数与长度，量测 dir 偏好是否生效）、
//   DRC 前后摘要。
// 只做能力验证：不产 Gerber、不打板；不改已签核 v1.6 任何数值；180×120 板框为 ECO-008 草案（签核前不代表 v1.6 生效值）。
const CFG = /*__CFG__*/null;
const out = { step: 'dir_pref' };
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

// ---------- 铜层现状（不改叠层类型；15/16 保持 SIGNAL，仅由 engineConfig.layers 声明 15 为 plane） ----------
const dumpCopper = async () => {
  try {
    const ls = (await eda.pcb_Layer.getAllLayers()) || [];
    return ls.filter(l => l && l.layerStatus === 1 && (l.id === 1 || l.id === 2 || (l.id >= 15 && l.id <= 46)))
      .map(l => ({ id: l.id, name: l.name, type: l.type, layerStatus: l.layerStatus }));
  } catch (e) { return 'err:' + String(e && e.message || e); }
};
out.layersBefore = await dumpCopper();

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
    const orient = {};
    for (const l of ls) {
      const n = String(l.getState_Net());
      byNet[n] = byNet[n] || { lines: 0, vias: 0, widths: {} };
      byNet[n].lines++;
      const k = 'L' + l.getState_Layer();
      layerHist[k] = (layerHist[k] || 0) + 1;
      const w = String(l.getState_LineWidth());
      widthHist[w] = (widthHist[w] || 0) + 1;
      byNet[n].widths[w] = (byNet[n].widths[w] || 0) + 1;
      // 取向统计：纯水平 dx、纯垂直 dy、其余记斜线 D；len 为段长（mil）
      const dx = Math.abs(l.getState_EndX() - l.getState_StartX());
      const dy = Math.abs(l.getState_EndY() - l.getState_StartY());
      const len = Math.sqrt(dx * dx + dy * dy);
      const o = dy < 1e-6 ? 'H' : (dx < 1e-6 ? 'V' : 'D');
      orient[k] = orient[k] || { H: { n: 0, len: 0 }, V: { n: 0, len: 0 }, D: { n: 0, len: 0 } };
      orient[k][o].n++;
      orient[k][o].len += len;
    }
    for (const k of Object.keys(orient)) {
      for (const o of ['H', 'V', 'D']) orient[k][o].len = Math.round(orient[k][o].len * 10) / 10;
    }
    const vids = (await eda.pcb_PrimitiveVia.getAllPrimitiveId()) || [];
    const vs = vids.length ? ((await eda.pcb_PrimitiveVia.get(vids)) || []) : [];
    const viaHist = {};
    for (const v of vs) {
      const n = String(v.getState_Net());
      byNet[n] = byNet[n] || { lines: 0, vias: 0, widths: {} };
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
    r.orient = orient;
  } catch (e) { r.error = String(e && e.message || e); }
  try {
    const pids = (await eda.pcb_PrimitivePour.getAllPrimitiveId()) || [];
    const ps = pids.length ? ((await eda.pcb_PrimitivePour.get(pids)) || []) : [];
    r.pours = ps.map(p => ({ layer: p.getState_Layer(), net: p.getState_Net(), name: p.getState_PourName(), method: p.getState_PourFillMethod() }));
  } catch (e) { r.poursErr = String(e && e.message || e); }
  return r;
};

const drcRaw0 = await eda.pcb_Drc.check(true, false, true);
out.drcBefore = summarize(drcRaw0);
out.countsBefore = await countPrims();
out.poursBefore = (await readback()).pours;

// ---------- 作业 ----------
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
  const maxMs = (CFG.wait_s || 240) * 1000;
  const pollMs = CFG.poll_ms || 1000;
  let i = 0;
  while (Date.now() - t0 < maxMs) {
    st = await eda.pcb_Document.getAutoJobStatus(job.jobId);
    if (i % 10 === 0 || isTerminal(st)) {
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
    out.logSummary = lg ? { n: (lg.logs || []).length, lines: (lg.logs || []).map(l => l.level + ':' + l.message), progress: lg.progress || null } : null;
  } catch (e) { out.logErr = String(e && e.message || e); }
} catch (e) { out.jobErr = String(e && e.message || e); }

// ---------- 落盘 + 回读 ----------
try { out.saved = await eda.pcb_Document.save(); } catch (e) { out.saved = 'err:' + e; }
await wait(1500);
out.readback = await readback();
out.countsAfter = await countPrims();
out.layersAfterSave = await dumpCopper();
const drcRaw1 = await eda.pcb_Drc.check(true, false, true);
out.drcAfter = summarize(drcRaw1);
return out;
