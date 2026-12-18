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
  E. 边界：未产 Gerber；已签核 v1.6 工程副本未被本探针改动（主工程 PCB1.epcb2 仍为空占位）；PCB 级 DRC 未通过（未布线，预期）
  F. 机械要素（Step 2.5）：4×M3 非金属化孔（MULTI Ø3.2mm，孔心 (6,6)(174,6)(6,114)(174,114)）、
     4 个孔禁布圆 r=4.6mm、隔离带禁布 50..56×全高（MULTI 规则 [2,5,6,7,8]）、铣槽引导线 52..54×全高（机械层 14）；
     回读一致；DRC 仅把骑跨件 T1/U4/PS1 标为禁止区域器件（ECO-008 E8-04 例外未加）
"""
import glob
import io
import json
import os
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb')
PROJ_DIR = os.path.join(OUT, 'MainPower_PCB_probe')
SIGNED_PCB = os.path.join(ROOT, 'hardware', 'eda', 'main_power', 'MainPower_24V_Isolated', 'pcb', 'PCB1.epcb2')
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
        # 探针只动副本：已签核 v1.6 工程里的 PCB1.epcb2 仍是模板空占位（312 字节）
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


if __name__ == '__main__':
    unittest.main()
