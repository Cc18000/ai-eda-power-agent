# -*- coding: utf-8 -*-
"""
tools/test/test_pcb_probe.py — v1.6 PCB 前置探针产物校验（真实 EDA CLI 建板：网表导入 / 板框 / 4 层 / 1:1 粗摆）

只读文件（由 tools/eda/main_power/pcb_probe.py 真实跑 EDA CLI 生成）：
  hardware/eda/main_power_pcb/{01_link_import_report,02_place_report,02b_mech_report,03_check_report,probe_summary}.json
  hardware/eda/main_power_pcb/MainPower_PCB_probe/（工程副本）
  hardware/pcb/placement_v16.json、hardware/eda/main_power/verify_main.json
校验点：
  A. 链接/导入：createBoard 后 importChanges(force) 成功 → 139 器件 / 74 网（与 verify_main.json 一致）
  B. 叠层：4 层铜（1:Top / 2:Bottom / 15:Inner1 / 16:Inner2），总厚 1.6 mm（stackup）
  C. 板框：板框层(11) 仅 1 条闭合折线，宽 10 mil，包围盒 180×120 mm
  D. 粗摆：139 件全部按 placement_v16.json 占位框中心落位（X=cx·K，Y=(H−cy)·K，误差 <0.01 mil），旋转一致，全在板框内
  E. 边界：未产 Gerber；已签核基线 v1.8 工程（ECO-010）未被本探针改动（PCB1.epcb2 仍为空占位）；PCB 级 DRC 未通过（未布线，预期）
  F. 机械要素（Step 2.5）：4×M3 非金属化孔（MULTI Ø3.2mm，孔心 (6,6)(174,6)(6,114)(174,114)）、
     4 个孔禁布圆 r=4.6mm、隔离带禁布 50..56×全高（MULTI 规则 [2,5,6,7,8]）、铣槽引导线 52..54×全高（机械层 14）；
     回读一致；DRC 仅把骑跨件 T1/U4/PS1 标为禁止区域器件（ECO-008 E8-04 例外未加）
  G. 铜层能力（Step 2.6）：2 脚顶层网络（LED10_A）2 段狗腿走线（顶层 12mil）、GND 通孔 Ø12/24mil、
     底层 GND 实心覆铜 55×43mm（rebuild 1 个 poured / 1 fill）；DRC 前后：Connection Error 74→73 网络
     （LED10_A 消除）、Clearance Error 5→5 叶（不新增）；过孔经覆铜连地未被 DRC 认可（已记 summary）
  H. 跨层能力（Step 2.7）：混层 2 脚网络 NRST：顶层 1 段（SMD 焊盘→过孔）+ NRST 通孔 Ø12/24mil @(6760,3860)mil
     + 底层 3 段（过孔→THT 焊盘）；整网络布通后 Connection Error 73→72 网 / 360→358 叶，NRST 清零，
     Clearance 5→5 不新增（DRC 认可过孔跨层连通）
"""
import glob
import io
import json
import os
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb')
PROJ_DIR = os.path.join(OUT, 'MainPower_PCB_probe')
# ECO-010 后基线 = v1.8（hardware/eda/main_power_v18，仅原理图，PCB1.epcb2 为 313B 空占位）；
# 旧 hardware/eda/main_power/ = v1.7 图纸 + 甲方 GUI 建的 PCB2（工作区副本，不再作签核占位断言）
SIGNED_PCB = os.path.join(ROOT, 'hardware', 'eda', 'main_power_v18', 'MainPower_24V_Isolated', 'pcb', 'PCB1.epcb2')
K = 39.37007874015748  # mil per mm


def load(path):
    with io.open(path, encoding='utf-8') as f:
        return json.load(f)


def parse_pts(points):
    """板框折线点序列：数字与 'L' 混合 → [(x,y), ...]"""
    nums = [float(v) for v in points if not isinstance(v, str)]
    return [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]


class TestPcbProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = load(os.path.join(OUT, 'probe_summary.json'))
        cls.rep1 = load(os.path.join(OUT, '01_link_import_report.json'))
        cls.rep2 = load(os.path.join(OUT, '02_place_report.json'))
        cls.rep25 = load(os.path.join(OUT, '02b_mech_report.json'))
        cls.rep26 = load(os.path.join(OUT, '02c_copper_report.json'))
        cls.rep27 = load(os.path.join(OUT, '02d_via_route_report.json'))
        cls.rep3 = load(os.path.join(OUT, '03_check_report.json'))
        cls.place = load(os.path.join(ROOT, 'hardware', 'pcb', 'placement_v16.json'))
        cls.verify = load(os.path.join(ROOT, 'hardware', 'eda', 'main_power', 'verify_main.json'))
        cls.comps = {c['des']: c for c in cls.rep3['comps']}
        cls.items = list(cls.place['items']) + list(cls.place['fixed_straddle'])
        cls.W = cls.summary['board']['w_mm'] * K
        cls.H = cls.summary['board']['h_mm'] * K

    # ---------------- A. 链接与网表导入 ----------------
    def test_a1_summary_pass(self):
        self.assertEqual(self.summary['status'], 'PASS', self.summary.get('problems'))
        self.assertEqual(self.summary['problems'], [])

    def test_a2_linked_and_imported(self):
        self.assertTrue(self.rep1.get('pcbReady'))
        self.assertEqual(self.rep1.get('compsBefore'), 0)
        self.assertTrue(self.rep1.get('importOk'), 'importChanges(force) 必须成功')
        self.assertTrue(self.rep1.get('saved'))
        self.assertEqual(self.rep1.get('compsAfter'), self.verify['components'], '器件数应为 139')
        self.assertEqual(self.rep1.get('netsAfter'), self.verify['nets_total'], '网数应为 74')
        boards = [b['name'] for b in (self.rep1.get('boardsAfter') or [])]
        self.assertEqual(len(boards), 1, '原理图与 PCB 应纳入同一 Board: %r' % boards)

    # ---------------- B. 叠层 ----------------
    def test_b1_four_copper_layers(self):
        self.assertTrue(self.rep2.get('setCopperLayersOk'))
        self.assertEqual(self.rep2.get('copperLayerNames'), ['1:Top Layer', '2:Bottom Layer', '15:Inner1', '16:Inner2'])

    def test_b2_stackup_thickness_1_6mm(self):
        st = self.rep3.get('stackup') or {}
        self.assertEqual(st.get('unit'), 'mil')
        mm = st['totalThickness'] * 0.0254
        self.assertAlmostEqual(mm, 1.6, delta=0.05, msg='总板厚应 ≈1.6mm，实测 %.3fmm' % mm)

    # ---------------- C. 板框 ----------------
    def test_c1_outline_single_polyline_layer11(self):
        outs = self.rep3.get('outlines') or []
        self.assertEqual(len(outs), 1, '板框层只应有 1 条折线')
        self.assertEqual(outs[0]['layer'], 11)
        self.assertEqual(outs[0]['lineWidth'], 10)

    def test_c2_outline_bbox_180x120_closed(self):
        pts = parse_pts(self.rep3['outlines'][0]['points'])
        self.assertGreaterEqual(len(pts), 4)
        self.assertAlmostEqual(pts[0][0], pts[-1][0], places=2, msg='折线应闭合')
        self.assertAlmostEqual(pts[0][1], pts[-1][1], places=2, msg='折线应闭合')
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self.assertAlmostEqual(min(xs), 0.0, places=2)
        self.assertAlmostEqual(min(ys), 0.0, places=2)
        self.assertAlmostEqual(max(xs) / K, 180.0, delta=0.01)
        self.assertAlmostEqual(max(ys) / K, 120.0, delta=0.01)

    # ---------------- D. 粗摆 ----------------
    def test_d1_placement_count_and_ids(self):
        self.assertEqual(len(self.place['items']) + len(self.place['fixed_straddle']), 139)
        self.assertEqual(len(self.comps), 139)
        self.assertEqual(set(self.comps), set(it['des'] for it in self.items))
        self.assertEqual(self.rep2.get('placed'), 139)
        self.assertEqual(self.rep2.get('missing'), [])
        self.assertEqual(self.rep2.get('extraInPcb'), [])

    def test_d2_each_component_at_envelope_center(self):
        max_err = 0.0
        for it in self.items:
            r = it['rect']
            cx = (r[0] + r[2]) / 2.0
            cy = (r[1] + r[3]) / 2.0
            ex = cx * K
            ey = (self.summary['board']['h_mm'] - cy) * K
            c = self.comps[it['des']]
            err = max(abs(c['x'] - ex), abs(c['y'] - ey))
            max_err = max(max_err, err)
            self.assertLess(err, 0.01, '%s 落位误差 %.4f mil' % (it['des'], err))
            self.assertEqual(c['rotation'], int(round(float(it.get('rot', 0)))), '%s 旋转不一致' % it['des'])
            self.assertEqual(c['layer'], 1, '%s 应在顶层' % it['des'])
        self.assertLess(max_err, 0.01)

    def test_d3_all_components_inside_frame(self):
        for des, c in self.comps.items():
            self.assertTrue(0.0 <= c['x'] <= self.W, '%s X 越界 %.2fmil' % (des, c['x']))
            self.assertTrue(0.0 <= c['y'] <= self.H, '%s Y 越界 %.2fmil' % (des, c['y']))

    def test_d4_component_pads_present(self):
        self.assertGreaterEqual(sum(c['pads'] for c in self.comps.values()), 361, '导入器件应带焊盘（≥361 连接脚）')
        self.assertTrue(all(c['pads'] > 0 for c in self.comps.values()))

    # ---------------- E. 网表回读 / 边界 ----------------
    def test_e1_pcb_netlist_matches_schematic(self):
        self.assertEqual(self.rep3.get('nNets'), 74)
        self.assertEqual(self.rep3.get('pcbNetlistComponents'), 139)
        self.assertEqual(self.rep3.get('pcbNetlistNets'), 74)
        self.assertEqual(len(self.rep3.get('nets') or []), 74)

    def test_e2_drc_unrouted_expected_fail(self):
        # 未布线/未铺铜：PCB 级 DRC 不通过是预期；若哪天变 True 反而说明状态可疑（被误标完成）
        self.assertIs(self.rep3.get('drcPass'), False)
        self.assertGreaterEqual(self.rep3.get('drcViolationGroups') or 0, 1)
        self.assertIs(self.summary['drc']['pcb_drc_pass'], False)

    def test_e3_no_gerber_generated(self):
        self.assertIs(self.summary['gerber_generated'], False)
        exts = ('.gbr', '.gtl', '.gbl', '.gts', '.gbs', '.gto', '.gbo', '.gko', '.gm1', '.drl', '.zip')
        hits = []
        for base, _dirs, files in os.walk(OUT):
            for fn in files:
                if fn.lower().endswith(exts) and not fn.lower().endswith('.eprj3'):
                    hits.append(os.path.join(base, fn))
        self.assertEqual(hits, [], '探针目录不得出现 Gerber/钻孔等生产文件: %r' % hits)

    def test_e4_signed_off_project_untouched(self):
        # 探针只动副本：已签核基线 v1.8 工程（ECO-010）里的 PCB1.epcb2 仍是模板空占位（313 字节）
        self.assertTrue(os.path.isfile(SIGNED_PCB))
        self.assertLess(os.path.getsize(SIGNED_PCB), 1000, '主工程 PCB 文件不应被探针写入')
        # 工程副本自身存在且 PCB 已落盘（明显大于空占位）
        probe_eprj = os.path.join(PROJ_DIR, 'MainPower_PCB_probe.eprj3')
        probe_pcb = os.path.join(PROJ_DIR, 'pcb', 'PCB1.epcb2')
        self.assertTrue(os.path.isfile(probe_eprj))
        self.assertTrue(os.path.isfile(probe_pcb))
        self.assertGreater(os.path.getsize(probe_pcb), 10000, '副本 PCB 应已写入器件/板框数据')
        self.assertTrue(glob.glob(os.path.join(PROJ_DIR, 'sch', 'Schematic_main_power', '*.esch2')))

    # ---------------- F. 机械要素（Step 2.5） ----------------
    def test_f1_mech_holes_nonplated_3p2mm(self):
        rep = self.rep25
        self.assertTrue(rep.get('pcbReady'))
        self.assertTrue(rep.get('saved'))
        holes = rep.get('holes') or []
        self.assertEqual(len(holes), 4)
        got = set()
        for h in holes:
            self.assertNotIn('error', h)
            self.assertEqual(h['layer'], 12, '安装孔应为 MULTI(12) 独立焊盘')
            self.assertIs(h['metallization'], False, '安装孔应为非金属化孔壁')
            self.assertEqual(h['net'], '')
            self.assertEqual(h['hole'][0], 'ROUND')
            self.assertAlmostEqual(h['hole'][1], 3.2 * K, delta=0.01, msg='孔 Ø3.2mm')
            self.assertEqual(h['pad'][0], 'ELLIPSE')
            self.assertAlmostEqual(h['pad'][1], 3.2 * K, delta=0.01)
            # EDA 坐标：X = x·K，Y = (H − y)·K（设计原点左下 y 向上 → EDA y 翻转）
            self.assertAlmostEqual(h['x_mil'], h['x_mm'] * K, delta=0.01)
            self.assertAlmostEqual(h['y_mil'], (self.summary['board']['h_mm'] - h['y_mm']) * K, delta=0.01)
            got.add((h['x_mm'], h['y_mm']))
        self.assertEqual(got, {(6.0, 6.0), (174.0, 6.0), (6.0, 114.0), (174.0, 114.0)})

    def test_f2_hole_keepout_circles_r4p6(self):
        kos = self.rep25.get('keepouts') or []
        self.assertEqual(len(kos), 4)
        for k in kos:
            self.assertNotIn('error', k)
            self.assertTrue(k.get('id'))
            self.assertEqual(k['layer'], 12)
            self.assertEqual(set(k['ruleType']), {2, 5, 6, 7, 8})
            self.assertEqual(k['src'][0], 'CIRCLE')
            self.assertAlmostEqual(k['src'][3], 4.6 * K, delta=0.01, msg='禁布圆半径 r=4.6mm')
            self.assertAlmostEqual(k['lineWidth'], 10, delta=0.01)

    def test_f3_band_keepout_rect_50_56_full_height(self):
        br = self.rep25.get('bandRegion') or {}
        self.assertNotIn('error', br)
        self.assertTrue(br.get('id'))
        self.assertEqual(br['layer'], 12)
        self.assertEqual(set(br['ruleType']), {2, 5, 6, 7, 8})
        src = br['src']
        self.assertEqual(src[0], 'R')
        self.assertAlmostEqual(src[1] / K, 50.0, delta=0.01)
        self.assertAlmostEqual(src[2] / K, 120.0, delta=0.01)
        self.assertAlmostEqual(src[3] / K, 6.0, delta=0.01)
        self.assertAlmostEqual(src[4] / K, 120.0, delta=0.01)

    def test_f4_slot_polyline_layer14_52_54(self):
        slot = self.rep25.get('slot') or {}
        self.assertNotIn('error', slot)
        self.assertTrue(slot.get('id'))
        self.assertEqual(slot['layer'], 14, '铣槽引导线应在机械层(14)')
        self.assertEqual(slot['lineWidth'], 10)
        pts = parse_pts(slot['points'])
        self.assertGreaterEqual(len(pts), 4)
        self.assertAlmostEqual(pts[0][0], pts[-1][0], places=2)
        self.assertAlmostEqual(pts[0][1], pts[-1][1], places=2)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self.assertAlmostEqual(min(xs) / K, 52.0, delta=0.01)
        self.assertAlmostEqual(max(xs) / K, 54.0, delta=0.01)
        self.assertAlmostEqual(min(ys) / K, 0.0, delta=0.01)
        self.assertAlmostEqual(max(ys) / K, 120.0, delta=0.01)

    def test_f5_readback_mech_pads_regions_polylines(self):
        pads = self.rep3.get('mechPads') or []
        self.assertEqual(len(pads), 4)
        exp = [(x * K, (self.summary['board']['h_mm'] - y) * K) for x, y in
               ((6.0, 6.0), (174.0, 6.0), (6.0, 114.0), (174.0, 114.0))]
        for p in pads:
            self.assertEqual(p['layer'], 12)
            self.assertIs(p['metallization'], False)
            self.assertEqual(p['number'], '')
            self.assertEqual(p['net'], '')
            self.assertEqual(p['hole'][0], 'ROUND')
            self.assertAlmostEqual(p['hole'][1], 3.2 * K, delta=0.1)
            self.assertEqual(p['pad'][0], 'ELLIPSE')
            self.assertAlmostEqual(p['pad'][1], 3.2 * K, delta=0.1)
            self.assertTrue(any(abs(p['x'] - ex) <= 0.1 and abs(p['y'] - ey) <= 0.1 for ex, ey in exp),
                            '回读安装孔位置 (%.2f, %.2f) 不在四角孔位' % (p['x'], p['y']))
        regs = self.rep3.get('regions') or []
        self.assertEqual(len(regs), 5, '4 个孔禁布圆 + 1 个隔离带矩形')
        circles = [r for r in regs if r['src'][0] == 'CIRCLE']
        rects = [r for r in regs if r['src'][0] == 'R']
        self.assertEqual(len(circles), 4)
        self.assertEqual(len(rects), 1)
        for c in circles:
            self.assertAlmostEqual(c['src'][3], 4.6 * K, delta=0.05)
        self.assertAlmostEqual(rects[0]['src'][1] / K, 50.0, delta=0.01)
        self.assertAlmostEqual(rects[0]['src'][3] / K, 6.0, delta=0.01)
        for r in regs:
            self.assertEqual(r['layer'], 12)
            self.assertEqual(set(r['ruleType']), {2, 5, 6, 7, 8})
        mpl = self.rep3.get('mechPolylines') or []
        self.assertEqual(len(mpl), 1)
        self.assertEqual(mpl[0]['layer'], 14)
        self.assertEqual(mpl[0]['lineWidth'], 10)
        pts = parse_pts(mpl[0]['points'])
        xs = [p[0] for p in pts]
        self.assertAlmostEqual(min(xs) / K, 52.0, delta=0.01)
        self.assertAlmostEqual(max(xs) / K, 54.0, delta=0.01)

    def test_f6_drc_flags_only_straddle_parts(self):
        # 隔离带禁布含 NO_COMPONENTS → 只应标记 3 个跨带件（ECO-008 E8-04 的“仅 T1/U4/PS1 例外”依据）
        self.assertEqual(sorted(d['device'] for d in (self.rep3.get('drcProhibitedDevices') or [])),
                         ['PS1', 'T1', 'U4'])
        self.assertEqual((self.rep3.get('drcObjTypes') or {}).get('Device to Prohibited Region'), 3)
        self.assertEqual(sorted(self.summary['drc']['prohibited_devices'][i]['device'] for i in range(3)),
                         ['PS1', 'T1', 'U4'])
        # 机械要素汇总计数
        self.assertEqual(self.summary['mech']['hole_count'], 4)
        self.assertEqual(self.summary['mech']['hole_keepout_circles'], 4)
        self.assertEqual(self.summary['mech']['slot_layer'], 14)
        self.assertEqual(self.summary['counts']['check_mech_pads'], 4)
        self.assertEqual(self.summary['counts']['check_regions'], 5)

    # ---------------- G. 铜层能力探针（Step 2.6） ----------------
    def test_g1_track_dogleg_two_segments(self):
        rep = self.rep26
        self.assertTrue(rep.get('pcbReady'))
        self.assertTrue(rep.get('saved'))
        pick = rep.get('trackPick') or {}
        self.assertEqual(pick.get('net'), 'LED10_A', '最小可布 2 脚顶层网络应为 LED10_A（第 7 个候选）')
        self.assertEqual(pick.get('candidatesTried'), 7)
        self.assertLess(pick['doglegOffsetMil'], 0)
        lines = rep.get('lines') or []
        self.assertEqual(len(lines), 2, '狗腿走线应为 2 段')
        a, m, b = pick['a'], pick['m'], pick['b']
        for ln in lines:
            self.assertEqual(ln['net'], 'LED10_A')
            self.assertEqual(ln['layer'], 1, '走线在顶层(1)')
            self.assertEqual(ln['w'], 12, '线宽 12mil')
        self.assertAlmostEqual(lines[0]['sx'], a['x_mil'], delta=1e-3)
        self.assertAlmostEqual(lines[0]['sy'], a['y_mil'], delta=1e-3)
        self.assertAlmostEqual(lines[0]['ex'], m['x_mil'], delta=1e-3)
        self.assertAlmostEqual(lines[0]['ey'], m['y_mil'], delta=1e-3)
        self.assertAlmostEqual(lines[1]['sx'], m['x_mil'], delta=1e-3)
        self.assertAlmostEqual(lines[1]['sy'], m['y_mil'], delta=1e-3)
        self.assertAlmostEqual(lines[1]['ex'], b['x_mil'], delta=1e-3)
        self.assertAlmostEqual(lines[1]['ey'], b['y_mil'], delta=1e-3)
        # 走线不得穿过隔离带 50..56mm
        for pt in (m, a, b):
            self.assertFalse(50.0 < pt['x_mil'] / K < 56.0)

    def test_g2_drc_connection_cleared_no_new_clearance(self):
        before = {g['name']: g for g in self.rep26['drcBefore']}
        after = {g['name']: g for g in self.rep26['drcAfter']}
        ce0, ce1 = before['Connection Error'], after['Connection Error']
        self.assertEqual(ce0['subCount'], 74)
        self.assertEqual(ce1['subCount'], 73, '走通 1 个 2 脚网络后未连接网络数应 74→73')
        self.assertEqual(ce0['leafCount'], 361)
        self.assertEqual(ce1['leafCount'], 360)
        self.assertIn('LED10_A', [s['name'] for s in ce0['subs']])
        self.assertNotIn('LED10_A', [s['name'] for s in ce1['subs']], 'LED10_A 应不再报 Connection Error')
        # 不新增 Clearance Error（走线/过孔/覆铜均不引入净空违规）
        cl0, cl1 = before['Clearance Error'], after['Clearance Error']
        self.assertEqual(cl0['leafCount'], 5)
        self.assertEqual(cl1['leafCount'], 5, '不得新增净空违规')
        self.assertEqual({s['name'] for s in cl0['subs']}, {s['name'] for s in cl1['subs']})
        self.assertNotIn('SMD Pad to Track', {s['name'] for s in cl1['subs']})
        # 已知 EDA 行为：GND 66→67（新增独立过孔未被 DRC 认作经覆铜连地）
        gnd0 = next(s['n'] for s in ce0['subs'] if s['name'] == 'GND')
        gnd1 = next(s['n'] for s in ce1['subs'] if s['name'] == 'GND')
        self.assertEqual((gnd0, gnd1), (66, 67))

    def test_g3_via_created_gnd_12_24(self):
        vias = self.rep26.get('vias') or []
        self.assertEqual(len(vias), 1)
        v = vias[0]
        self.assertEqual(v['net'], 'GND')
        self.assertEqual(v['hole'], 12)
        self.assertEqual(v['dia'], 24)
        self.assertEqual(v['type'], 0, 'VIA=0 通孔')
        spot = self.rep26['viaSpot']
        self.assertEqual((spot['x_mm'], spot['y_mm']), (148, 92))
        self.assertAlmostEqual(v['x'], spot['px'], delta=1e-3)
        self.assertAlmostEqual(v['y'], spot['py'], delta=1e-3)
        self.assertGreater(spot['dmin'], 1000, '过孔落点应距最近焊盘 >1000mil')
        self.assertFalse(50.0 - 1.5 < spot['x_mm'] < 56.0 + 1.5, '过孔不得落在隔离带/带边')

    def test_g4_pour_bottom_gnd_rebuilt(self):
        pours = self.rep26.get('pours') or []
        self.assertEqual(len(pours), 1)
        p = pours[0]
        self.assertEqual(p['net'], 'GND')
        self.assertEqual(p['layer'], 2, '覆铜在底层(2)')
        self.assertEqual(p['name'], 'PROBE_GND_POUR')
        self.assertEqual(p['method'], 'solid')
        self.assertEqual(p['priority'], 0)
        src = p['src']
        self.assertEqual(src[0], 'R')
        H = self.summary['board']['h_mm']
        self.assertAlmostEqual(src[1] / K, 123.0, delta=0.01)
        self.assertAlmostEqual(H - src[2] / K, 63.0, delta=0.01)
        self.assertAlmostEqual(src[3] / K, 43.0, delta=0.01)
        self.assertAlmostEqual(src[4] / K, 55.0, delta=0.01)
        self.assertEqual(self.rep26.get('pouredCount'), 1)
        self.assertEqual((self.rep26.get('pouredSample') or {}).get('fillCount'), 1)
        self.assertGreater(self.rep26.get('rebuildMs', -1), 0)
        self.assertEqual((self.summary['copper']['pour']['poured_count']), 1)
        self.assertEqual(self.summary['copper']['pour']['rect_mm'], [123.0, 63.0, 166.0, 118.0])

    def test_g5_step3_readback_and_summary_copper(self):
        lines = self.rep3.get('copperLines') or []
        vias = self.rep3.get('copperVias') or []
        pours = self.rep3.get('copperPours') or []
        # Step 2.6 2 段 (LED10_A) + Step 2.7 4 段 (NRST 顶层 1 + 底层 3)
        self.assertEqual(len(lines), 6)
        self.assertEqual({l['net'] for l in lines}, {'LED10_A', 'NRST'})
        self.assertEqual(len(vias), 2)
        self.assertEqual({(v['net'], v['hole'], v['dia']) for v in vias}, {('GND', 12, 24), ('NRST', 12, 24)})
        self.assertEqual(len(pours), 1)
        self.assertEqual((pours[0]['net'], pours[0]['layer'], pours[0]['name']), ('GND', 2, 'PROBE_GND_POUR'))
        sc = self.summary['copper']
        self.assertEqual(sc['track']['net'], 'LED10_A')
        self.assertEqual(sc['track']['segments'], 2)
        self.assertEqual(sc['track']['width_mil'], 12)
        self.assertEqual((sc['via']['net'], sc['via']['hole_mil'], sc['via']['dia_mil']), ('GND', 12, 24))
        self.assertEqual(sc['drc']['connection_nets_before'], 74)
        self.assertEqual(sc['drc']['connection_nets_after'], 73)
        self.assertEqual(sc['drc']['clearance_leafs_before'], 5)
        self.assertEqual(sc['drc']['clearance_leafs_after'], 5)
        c = self.summary['counts']
        self.assertEqual((c['copper_lines'], c['copper_vias'], c['copper_pours']), (2, 1, 1))
        self.assertEqual((c['via_route_top_lines'], c['via_route_bottom_lines']), (1, 3))
        self.assertEqual((c['check_copper_lines_total'], c['check_copper_vias_total']), (6, 2))
        self.assertIs(self.summary['gerber_generated'], False)

    def test_g6_via_pour_connectivity_known_behavior_documented(self):
        # EDA 4.1.128 无头：覆铜 fill 存在且几何覆盖过孔，但 DRC 仍报 Via(GND) e0 未连接 → 如实登记，不当作已连接
        txt = self.summary['copper'].get('via_pour_connectivity', '')
        self.assertIn('Via(GND)', txt)
        self.assertEqual(self.summary['copper']['drc']['gnd_connection_after'], 67)
        self.assertIn('copper', self.summary)
        self.assertTrue(any('铜层能力' in n for n in self.summary.get('notes', [])))
        self.assertTrue(any('未做' in n and '整板布线' in n for n in self.summary.get('notes', [])))

    # ---------------- H. 跨层能力探针（Step 2.7） ----------------
    def test_h1_nrst_mixed_layer_via_route_created(self):
        rep = self.rep27
        self.assertTrue(rep.get('pcbReady'))
        self.assertTrue(rep.get('saved'))
        via = rep.get('via') or {}
        self.assertNotIn('error', via)
        self.assertEqual(via.get('net'), 'NRST')
        self.assertAlmostEqual(via['x'], 6760.0, delta=1e-6)
        self.assertAlmostEqual(via['y'], 3860.0, delta=1e-6)
        self.assertEqual((via['hole'], via['dia'], via['type']), (12, 24, 0), 'NRST 通孔 Ø12/24mil VIA=0')
        top = rep.get('topLines') or []
        bot = rep.get('bottomLines') or []
        self.assertEqual(len(top), 1, '顶层 1 段：SMD 焊盘 → 过孔')
        self.assertEqual(len(bot), 3, '底层 3 段：过孔 → (6550,3990) → (4990,4500) → THT 焊盘')
        for l in top:
            self.assertNotIn('error', l)
            self.assertEqual((l['net'], l['layer'], l['w']), ('NRST', 1, 12))
        for l in bot:
            self.assertNotIn('error', l)
            self.assertEqual((l['net'], l['layer'], l['w']), ('NRST', 2, 12))
        # 端点链：SMD 焊盘 (6696.1,3934.5) → 过孔 → ... → THT 焊盘 (4932.1,4540)
        self.assertAlmostEqual(top[0]['sx'], 6696.1, delta=1e-3)
        self.assertAlmostEqual(top[0]['sy'], 3934.5, delta=1e-3)
        self.assertAlmostEqual(top[0]['ex'], 6760.0, delta=1e-3)
        self.assertAlmostEqual(top[0]['ey'], 3860.0, delta=1e-3)
        self.assertAlmostEqual(bot[0]['sx'], 6760.0, delta=1e-3)
        self.assertAlmostEqual(bot[0]['sy'], 3860.0, delta=1e-3)
        self.assertAlmostEqual(bot[-1]['ex'], 4932.1, delta=1e-3)
        self.assertAlmostEqual(bot[-1]['ey'], 4540.0, delta=1e-3)
        # 回读：NRST 4 段 + 1 过孔
        self.assertEqual(len(rep.get('nrstLines') or []), 4)
        self.assertEqual(len(rep.get('nrstVias') or []), 1)
        self.assertEqual((rep['nrstVias'][0]['net'], rep['nrstVias'][0]['hole'], rep['nrstVias'][0]['dia']), ('NRST', 12, 24))

    def test_h2_drc_accepts_via_cross_layer_full_net(self):
        b = {g['name']: g for g in self.rep27['drcBefore']}
        a = {g['name']: g for g in self.rep27['drcAfter']}
        ce0, ce1 = b['Connection Error'], a['Connection Error']
        self.assertEqual(ce0['subCount'], 73, 'Step 2.6 之后应为 73 网未连通')
        self.assertEqual(ce1['subCount'], 72, 'NRST 整网络布通后应 73→72')
        self.assertEqual((ce0['leafCount'], ce1['leafCount']), (360, 358), 'NRST 2 个叶子应清零')
        subs0 = {s['name']: s['n'] for s in ce0['subs']}
        subs1 = {s['name']: s['n'] for s in ce1['subs']}
        self.assertEqual(subs0.get('NRST'), 2)
        self.assertNotIn('NRST', subs1, 'NRST 应已从 Connection Error 消失（含 顶层→过孔→底层 换层）')
        # 不新增净空违规
        cl0, cl1 = b['Clearance Error'], a['Clearance Error']
        self.assertEqual((cl0['leafCount'], cl1['leafCount']), (5, 5), '跨层走线/过孔不得引入净空违规')
        self.assertEqual({s['name'] for s in cl0['subs']}, {s['name'] for s in cl1['subs']})
        # 保存后 DRC 复检一致（非瞬时刷新）
        d2 = {g['name']: g for g in self.rep27['drcAfterReopenCheck']}
        self.assertEqual(d2['Connection Error']['subCount'], 72)

    def test_h3_summary_via_route(self):
        vr = self.summary.get('via_route') or {}
        self.assertEqual(vr.get('net'), 'NRST')
        self.assertEqual(vr.get('net_pins'), 2)
        self.assertEqual((vr.get('top_segments'), vr.get('bottom_segments')), (1, 3))
        self.assertEqual((vr['via']['x_mil'], vr['via']['y_mil'], vr['via']['hole_mil'], vr['via']['dia_mil'], vr['via']['type']),
                         (6760.0, 3860.0, 12, 24, 0))
        self.assertEqual((vr['drc']['connection_nets_before'], vr['drc']['connection_nets_after']), (73, 72))
        self.assertEqual((vr['drc']['connection_leafs_before'], vr['drc']['connection_leafs_after']), (360, 358))
        self.assertEqual((vr['drc']['nrst_leaves_before'], vr['drc']['nrst_leaves_after']), (2, None))
        self.assertEqual((vr['drc']['clearance_leafs_before'], vr['drc']['clearance_leafs_after']), (5, 5))
        self.assertIn('整网络布通', vr.get('conclusion', ''))
        self.assertIn('跨层', vr.get('conclusion', ''))
        self.assertIs(self.summary['gerber_generated'], False)


if __name__ == '__main__':
    unittest.main()
