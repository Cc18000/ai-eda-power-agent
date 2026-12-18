// tools/eda/main_power/pcb_25_mech.tmpl.js — PCB 探针 Step 2.5/3（模板；/*__CFG__*/ 由 pcb_probe.py 注入）
// 在已完成「链接导入 + 4 层 + 180×120 板框 + 1:1 粗摆」的副本 PCB 上，按 docs/21 §3 / ECO-008 草案 A2 坐标试做机械要素：
//   1) 4×M3 非金属化安装孔：MULTI(12) 独立焊盘，孔 ['ROUND', Ø3.2mm]，pad = ELLIPSE 同径，metallization=false，空网络
//   2) 孔禁布：MULTI(12) 圆形禁止区域 r=4.6 mm（Ø3.2 孔 + 3.0 无铜），规则 [2,5,6,7,8]
//   3) 隔离带禁布：MULTI(12) 矩形 50..56 mm × 全高，规则 [2,5,6,7,8]（NO_COMPONENTS/NO_WIRES/NO_FILLS/NO_POURS/NO_INNER_ELECTRICAL_LAYERS）
//   4) 隔离铣槽引导线：机械层 MECHANICAL(14) 闭合折线 52..54 mm × 全高（2.0 mm 宽），线宽 10 mil
// 坐标：设计坐标原点左下、X→右、Y→上（mm）；EDA 坐标 mil 且 Y 需翻转：X = x·K，Y = (H − y)·K（与 pcb_20 粗摆同一换算）
// 仅可行性探针：不产 Gerber、不打板；180×120 为 ECO-008 草案，签核前不代表 v1.6 已生效数值。
const CFG = /*__CFG__*/null;
const out = { step: 'mech' };
const wait = ms => new Promise(r => eda.sys_Timer.setTimeoutTimer('m' + Math.random(), ms, r));
const K = 39.37007874015748; // mil per mm
const H = CFG.board.h_mm;
const ex = x => x * K;
const ey = y => (H - y) * K; // design y-up (mm) -> EDA mil (原点左上 / Y 翻转)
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

// 1) mounting holes: non-plated standalone pads on MULTI (12)
out.holes = [];
const holeD = CFG.hole_d_mm * K;
for (let i = 0; i < CFG.holes.length; i++) {
  const h = CFG.holes[i];
  const x = ex(h.x_mm);
  const y = ey(h.y_mm);
  try {
    const pad = await eda.pcb_PrimitivePad.create(12, '', x, y, 0, ['ELLIPSE', holeD, holeD], '', ['ROUND', holeD], 0, 0, 0, false, 0);
    out.holes.push({
      idx: i + 1, x_mm: h.x_mm, y_mm: h.y_mm, x_mil: x, y_mil: y,
      padId: pad && pad.getState_PrimitiveId(),
      layer: pad && pad.getState_Layer(),
      padNumber: pad && pad.getState_PadNumber(),
      metallization: pad && pad.getState_Metallization(),
      net: pad && pad.getState_Net(),
      hole: pad && pad.getState_Hole(),
      pad: pad && pad.getState_Pad(),
    });
  } catch (e) { out.holes.push({ idx: i + 1, x_mm: h.x_mm, y_mm: h.y_mm, error: String(e && e.message || e) }); }
}

// 2) hole keepout circles r=4.6 mm on MULTI (12)
out.keepouts = [];
for (let i = 0; i < CFG.holes.length; i++) {
  const h = CFG.holes[i];
  try {
    const poly = eda.pcb_MathPolygon.createPolygon(['CIRCLE', ex(h.x_mm), ey(h.y_mm), CFG.hole_keepout_r_mm * K]);
    const rg = await eda.pcb_PrimitiveRegion.create(12, poly, CFG.hole_rules, 'MH_KEEPOUT_' + (i + 1), CFG.region_line_mil, false);
    out.keepouts.push({
      idx: i + 1, x_mm: h.x_mm, y_mm: h.y_mm, r_mm: CFG.hole_keepout_r_mm,
      id: rg && rg.getState_PrimitiveId(), name: rg && rg.getState_RegionName(),
      layer: rg && rg.getState_Layer(), ruleType: rg && rg.getState_RuleType(),
      lineWidth: rg && rg.getState_LineWidth(),
      src: rg && rg.getState_ComplexPolygon && rg.getState_ComplexPolygon().getSource(),
    });
  } catch (e) { out.keepouts.push({ idx: i + 1, x_mm: h.x_mm, y_mm: h.y_mm, error: String(e && e.message || e) }); }
}

// 3) isolation band rectangle keepout on MULTI (12); rect 的 (x, y) 为 Y-up 下的上边 → ey(y0) 为翻转后较大 Y，向下延伸 height
try {
  const b = CFG.band;
  const poly = eda.pcb_MathPolygon.createPolygon(['R', ex(b.x0_mm), ey(b.y0_mm), (b.x1_mm - b.x0_mm) * K, (b.y1_mm - b.y0_mm) * K, 0, 0]);
  const rg = await eda.pcb_PrimitiveRegion.create(12, poly, CFG.band_rules, 'ISO_BAND_KEEPOUT', CFG.region_line_mil, false);
  out.bandRegion = {
    id: rg && rg.getState_PrimitiveId(), name: rg && rg.getState_RegionName(),
    layer: rg && rg.getState_Layer(), ruleType: rg && rg.getState_RuleType(),
    lineWidth: rg && rg.getState_LineWidth(),
    x0_mm: b.x0_mm, x1_mm: b.x1_mm, y0_mm: b.y0_mm, y1_mm: b.y1_mm,
    src: rg && rg.getState_ComplexPolygon && rg.getState_ComplexPolygon().getSource(),
  };
} catch (e) { out.bandRegion = { error: String(e && e.message || e) }; }

// 4) isolation slot 52..54 mm full height on mechanical layer (14) as closed polyline
try {
  const s = CFG.slot;
  const poly = eda.pcb_MathPolygon.createPolygon([
    ex(s.x0_mm), ey(s.y0_mm), 'L',
    ex(s.x1_mm), ey(s.y0_mm),
    ex(s.x1_mm), ey(s.y1_mm),
    ex(s.x0_mm), ey(s.y1_mm),
    ex(s.x0_mm), ey(s.y0_mm),
  ]);
  const pl = await eda.pcb_PrimitivePolyline.create('', CFG.slot_layer, poly, CFG.slot_width_mil, false);
  out.slot = {
    id: pl.getState_PrimitiveId(), layer: pl.getState_Layer(), lineWidth: pl.getState_LineWidth(),
    points: pl.getState_Polygon().getSource(),
    x0_mm: s.x0_mm, x1_mm: s.x1_mm, y0_mm: s.y0_mm, y1_mm: s.y1_mm, width_mm: s.x1_mm - s.x0_mm,
  };
} catch (e) { out.slot = { error: String(e && e.message || e) }; }

out.saved = await eda.pcb_Document.save();
await wait(800);
return out;
