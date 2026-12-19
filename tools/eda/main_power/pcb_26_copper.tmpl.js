// tools/eda/main_power/pcb_26_copper.tmpl.js — PCB 探针 Step 2.6/3（模板；/*__CFG__*/ 由 pcb_probe.py 注入）
// 走线 / 过孔 / 覆铜 能力探针（在 Step 2.5 机械要素之后、Step 3 回读之前执行）：
//   1) 走线：从 PCB 焊盘表里选一个「2 脚、两焊盘均在顶层(1)」的 2 脚网络，按 14 mil 走廊净空搜索
//      2 段狗腿（a→m→b）路径，用 pcb_PrimitiveLine.create(net, 1, ..., 12mil) 画 2 段；
//      （直连 2 脚网络都在 1:1 粗摆里被相邻焊盘挡住 → 探针自动加中间折点绕行；仍只选最省的净空路径）
//   2) 过孔：pcb_PrimitiveVia.create('GND', x, y, 12, 24)（通孔 VIA=0，孔径 12mil / 外径 24mil）；
//      位置按 2 mm 网格全板扫描，取「到全部焊盘外接圆净空最大」的点（确定性 tie-break）
//   3) 覆铜：pcb_PrimitivePour.create('GND', 2, rect, 'solid', false, name, 0, 10, false) 在底层(2)
//      画 GND 覆铜边框 → pcb_PrimitivePour.rebuildAllCopperRegions() 生成覆铜填充；
//   4) 返回 DRC 前后摘要（Connection Error 分网络计数、Clearance Error 分组）供断言。
// 只做能力验证：不产 Gerber、不打板；不改变已签核 v1.6 任何数值。
const CFG = /*__CFG__*/null;
const out = { step: 'copper' };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('m' + Math.random(), ms, r));
const K = 39.37007874015748; // mil per mm
const HW = CFG.board.h_mm;
const WW = CFG.board.w_mm;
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

// ---------- DRC 摘要工具 ----------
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
const drcRaw0 = await eda.pcb_Drc.check(true, false, true);
out.drcBefore = summarize(drcRaw0);

// ---------- 焊盘 / 网络脚数 ----------
const pidAll = (await eda.pcb_PrimitivePad.getAllPrimitiveId()) || [];
const padsRaw = pidAll.length ? ((await eda.pcb_PrimitivePad.get(pidAll)) || []) : [];
const pads = padsRaw.map(p => ({
  id: p.getState_PrimitiveId(), layer: p.getState_Layer(), net: p.getState_Net(),
  x: p.getState_X(), y: p.getState_Y(), num: p.getState_PadNumber(), pad: p.getState_Pad(),
}));
// 焊盘外接圆半径：RECT 必须用半对角线（半长边会低估角部伸出，实测 14mil 净空下仍被 DRC 判 0.5mil 贴边）
const padRadius = p => {
  const t = p.pad[0], w = p.pad[1] || 0, h = p.pad[2] || 0;
  if (t === 'RECT') return Math.hypot(w, h) / 2;
  return Math.max(w, h) / 2;
};
const pinsByNet = {};
try {
  const nl = JSON.parse(String((await eda.pcb_Net.getNetlist()) || '{}'));
  for (const comp of Object.values(nl.components || {})) {
    for (const pin of Object.values(comp.pinInfoMap || {})) {
      if (pin && pin.net) pinsByNet[pin.net] = (pinsByNet[pin.net] || 0) + 1;
    }
  }
} catch (e) { out.nlErr = String(e && e.message || e); }

// ---------- 走线：2 脚网络 + 狗腿路径 ----------
const top = pads.filter(p => p.layer === 1 && p.net);
const byNet = {};
for (const p of top) (byNet[p.net] = byNet[p.net] || []).push(p);
const cands = [];
for (const [net, arr] of Object.entries(byNet)) {
  if (arr.length !== 2) continue;
  const pins = pinsByNet[net] || 0;
  if (pins !== 2) continue;
  const d = Math.hypot(arr[0].x - arr[1].x, arr[0].y - arr[1].y);
  cands.push({ net, d, pins, a: arr[0], b: arr[1] });
}
cands.sort((x, y) => x.d - y.d || (x.net < y.net ? -1 : 1));
out.trackCandidates = cands.map(c => ({ net: c.net, d_mil: c.d, pins: c.pins }));

const segDist = (px, py, ax, ay, bx, by) => {
  const vx = bx - ax, vy = by - ay;
  const L2 = vx * vx + vy * vy;
  if (L2 === 0) return Math.hypot(px - ax, py - ay);
  let t = ((px - ax) * vx + (py - ay) * vy) / L2;
  if (t < 0) t = 0; else if (t > 1) t = 1;
  return Math.hypot(px - (ax + t * vx), py - (ay + t * vy));
};
const inBandX = xMil => { const mm = xMil / K; return mm > CFG.band_x0_mm && mm < CFG.band_x1_mm; };
const pathClear = (net, pts) => {
  const margin = CFG.track.margin_mil;
  const edge = CFG.track.edge_mm * K;
  for (const [x, y] of pts) {
    if (x < edge || x > WW * K - edge || y < edge || y > HW * K - edge) return false;
    if (inBandX(x)) return false;
  }
  for (let i = 0; i < pts.length - 1; i++) {
    const [ax, ay] = pts[i], [bx, by] = pts[i + 1];
    for (let s = 0; s <= 40; s++) {
      const x = ax + (bx - ax) * s / 40;
      if (inBandX(x)) return false;
    }
    for (const p of pads) {
      if (p.net === net) continue;
      if (segDist(p.x, p.y, ax, ay, bx, by) - padRadius(p) < margin) return false;
    }
  }
  return true;
};

const track = { net: null, segments: [], doglegOffsetMil: null, candidatesTried: 0 };
const gapMax = CFG.track.gap_max_mil, gapStep = CFG.track.gap_step_mil;
outer:
for (const c of cands) {
  track.candidatesTried++;
  const a = c.a, b = c.b;
  const dx = b.x - a.x, dy = b.y - a.y, L = Math.hypot(dx, dy) || 1;
  const ux = -dy / L, uy = dx / L;
  const offsets = [0];
  for (let g = gapStep; g <= gapMax; g += gapStep) { offsets.push(g); offsets.push(-g); }
  for (const off of offsets) {
    const m = { x: (a.x + b.x) / 2 + ux * off, y: (a.y + b.y) / 2 + uy * off };
    const pts = [[a.x, a.y], [m.x, m.y], [b.x, b.y]];
    if (pathClear(c.net, pts)) {
      track.net = c.net; track.doglegOffsetMil = off; track.a = a; track.b = b; track.m = m;
      break outer;
    }
  }
}
out.trackPick = track.net ? {
  net: track.net, doglegOffsetMil: track.doglegOffsetMil, candidatesTried: track.candidatesTried,
  a: { x_mil: track.a.x, y_mil: track.a.y, num: track.a.num },
  m: { x_mil: track.m.x, y_mil: track.m.y },
  b: { x_mil: track.b.x, y_mil: track.b.y, num: track.b.num },
} : { net: null, candidatesTried: track.candidatesTried };
out.trackCreated = [];
if (track.net) {
  const segs = [[track.a, track.m], [track.m, track.b]];
  for (const [s, e] of segs) {
    try {
      const ln = await eda.pcb_PrimitiveLine.create(track.net, 1, s.x, s.y, e.x, e.y, CFG.track.width_mil, false);
      out.trackCreated.push({ id: ln.getState_PrimitiveId(), net: ln.getState_Net(), layer: ln.getState_Layer(), sx: ln.getState_StartX(), sy: ln.getState_StartY(), ex: ln.getState_EndX(), ey: ln.getState_EndY(), w: ln.getState_LineWidth() });
    } catch (e) { out.trackCreated.push({ error: String(e && e.message || e) }); }
  }
}

// ---------- 过孔：全板 2mm 网格取最大焊盘净空点 ----------
const viaCfg = CFG.via;
let viaSpot = null;
for (let xmm = viaCfg.margin_mm; xmm <= WW - viaCfg.margin_mm; xmm += viaCfg.grid_mm) {
  for (let ymm = viaCfg.margin_mm; ymm <= HW - viaCfg.margin_mm; ymm += viaCfg.grid_mm) {
    if (xmm > CFG.band_x0_mm - 1.5 && xmm < CFG.band_x1_mm + 1.5) continue;
    let holeOk = true;
    for (const [hx, hy] of CFG.holes_mm) if (Math.hypot(xmm - hx, ymm - hy) < viaCfg.hole_clear_mm) holeOk = false;
    if (!holeOk) continue;
    const px = xmm * K, py = (HW - ymm) * K;
    let dmin = 1e9;
    for (const p of pads) dmin = Math.min(dmin, Math.hypot(p.x - px, p.y - py) - padRadius(p));
    if (!viaSpot || dmin > viaSpot.dmin + 1e-9) viaSpot = { x_mm: xmm, y_mm: ymm, px, py, dmin };
  }
}
out.viaSpot = viaSpot;
try {
  const via = await eda.pcb_PrimitiveVia.create(viaCfg.net, viaSpot.px, viaSpot.py, viaCfg.hole_mil, viaCfg.dia_mil);
  out.viaCreated = { id: via.getState_PrimitiveId(), net: via.getState_Net(), x: via.getState_X(), y: via.getState_Y(), hole: via.getState_HoleDiameter(), dia: via.getState_Diameter(), type: via.getState_ViaType() };
} catch (e) { out.viaCreated = { error: String(e && e.message || e) }; }

// ---------- 覆铜：底层 GND 实心覆铜 + 重建 ----------
try {
  const r = CFG.pour.rect_mm;
  const poly = eda.pcb_MathPolygon.createPolygon(['R', r[0] * K, (HW - r[1]) * K, (r[2] - r[0]) * K, (r[3] - r[1]) * K, 0, 0]);
  const pour = await eda.pcb_PrimitivePour.create(CFG.pour.net, CFG.pour.layer, poly, CFG.pour.fill, CFG.pour.preserve_silos, CFG.pour.name, CFG.pour.priority, CFG.pour.line_mil, false);
  out.pourCreated = { id: pour.getState_PrimitiveId(), net: pour.getState_Net(), layer: pour.getState_Layer(), name: pour.getState_PourName(), method: pour.getState_PourFillMethod(), priority: pour.getState_PourPriority(), lw: pour.getState_LineWidth() };
  const t0 = Date.now();
  const rebuilt = await eda.pcb_PrimitivePour.rebuildAllCopperRegions();
  out.rebuildMs = Date.now() - t0;
  out.pouredCount = Array.isArray(rebuilt) ? rebuilt.length : String(rebuilt);
  if (Array.isArray(rebuilt) && rebuilt[0]) {
    const p0 = rebuilt[0];
    let fills = null;
    try { fills = p0.getState_PourFills && p0.getState_PourFills(); } catch (e) { fills = null; }
    out.pouredSample = {
      id: p0.getState_PrimitiveId && p0.getState_PrimitiveId(),
      pourPrimitiveId: p0.getState_PourPrimitiveId && p0.getState_PourPrimitiveId(),
      layer: p0.getState_Layer && p0.getState_Layer(),
      net: p0.getState_Net && p0.getState_Net(),
      fillCount: Array.isArray(fills) ? fills.length : (fills == null ? null : String(fills).slice(0, 80)),
    };
  }
} catch (e) { out.pourCreated = { error: String(e && e.message || e) }; }

out.saved = await eda.pcb_Document.save();
await wait(1200);

// ---------- 回读 ----------
try {
  const lids = (await eda.pcb_PrimitiveLine.getAllPrimitiveId()) || [];
  const ls = lids.length ? ((await eda.pcb_PrimitiveLine.get(lids)) || []) : [];
  out.lines = ls.map(l => ({ id: l.getState_PrimitiveId(), net: l.getState_Net(), layer: l.getState_Layer(), sx: l.getState_StartX(), sy: l.getState_StartY(), ex: l.getState_EndX(), ey: l.getState_EndY(), w: l.getState_LineWidth() }));
} catch (e) { out.linesErr = String(e && e.message || e); }
try {
  const vids = (await eda.pcb_PrimitiveVia.getAllPrimitiveId()) || [];
  const vs = vids.length ? ((await eda.pcb_PrimitiveVia.get(vids)) || []) : [];
  out.vias = vs.map(v => ({ id: v.getState_PrimitiveId(), net: v.getState_Net(), x: v.getState_X(), y: v.getState_Y(), hole: v.getState_HoleDiameter(), dia: v.getState_Diameter(), type: v.getState_ViaType() }));
} catch (e) { out.viasErr = String(e && e.message || e); }
try {
  const pids = (await eda.pcb_PrimitivePour.getAllPrimitiveId()) || [];
  const ps = pids.length ? ((await eda.pcb_PrimitivePour.get(pids)) || []) : [];
  out.pours = ps.map(p => ({ id: p.getState_PrimitiveId(), net: p.getState_Net(), layer: p.getState_Layer(), name: p.getState_PourName(), method: p.getState_PourFillMethod(), priority: p.getState_PourPriority(), src: p.getState_ComplexPolygon && p.getState_ComplexPolygon().getSource() }));
} catch (e) { out.poursErr = String(e && e.message || e); }

const drcRaw1 = await eda.pcb_Drc.check(true, false, true);
out.drcAfter = summarize(drcRaw1);
return out;
