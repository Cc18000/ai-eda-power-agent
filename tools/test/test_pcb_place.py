# -*- coding: utf-8 -*-
"""
tools/test/test_pcb_place.py — v1.6 PCB 前置产物的机器校验（封装锁实表 / 占位核算 / 1:1 摆位 / 骑跨审计）

只读文件：hardware/pcb/{eda_footprint_probe_v16,footprint_lock_v16,place_check_v16,placement_v16}.json
校验点：
  A. 锁表覆盖 BOM v1.6 的 EDA 139 件（+3 机械/伴随件），面积/高度齐全；eda_lib 件占位 = 库 fullBBox∪bodyBBox + 2×0.25mm（不许手改库尺寸）
  B. 分区占用率可由锁表独立复算（与 place_check_v16.json 一致到 0.05 个百分点）；门禁判定与报告一致
  C. 160×110 平面摆位超门禁（>85%）→ verdict FAIL；推荐方案（180×120）≤85% 且装箱 139/139、0 违规、0 重叠、0 越界、0 禁带侵入、0 安装孔禁布冲突
  D. 跨带三件：U4 铜距 3.46mm、PS1 3.28mm（真实焊盘坐标复算），均 <6.0mm → 记录为偏差
"""
import io
import json
import math
import os
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PCB = os.path.join(ROOT, 'hardware', 'pcb')
GUARD = 0.25
PI = math.pi


def load(name):
    with io.open(os.path.join(PCB, name), encoding='utf-8') as f:
        return json.load(f)


def overlap(a, b, tol=1e-4):
    return not (a[2] <= b[0] + tol or b[2] <= a[0] + tol or a[3] <= b[1] + tol or b[3] <= a[1] + tol)


class TestPcbPlace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probe = load('eda_footprint_probe_v16.json')
        cls.lock = load('footprint_lock_v16.json')
        cls.rep = load('place_check_v16.json')
        cls.pl = load('placement_v16.json')
        cls.scen = {s['scenario']: s for s in cls.rep['scenarios']}
        cls.items = [it for it in cls.lock['items'] if it.get('counted')]
        cls.by_des = {it['des']: it for it in cls.lock['items']}

    # ---------------- A. 锁表 ----------------
    def test_a1_counts(self):
        self.assertEqual(len(self.items), 139, 'EDA 139 件必须全部在锁表且 counted')
        self.assertEqual(len(set(it['des'] for it in self.items)), 139)
        merged = {m['des']: m['merged_into'] for m in self.lock['merged_items']}
        self.assertEqual(merged, {'F1-SOCKET': 'F1', 'H1': 'U1', 'H2': 'U1'})
        mech = [it['des'] for it in self.lock['items'] if it.get('src_type') == 'mech']
        self.assertEqual(mech, ['OLED', 'HS7', 'HS8'])
        self.assertEqual(len(self.lock['items']), 139 + 3)

    def test_a2_zones(self):
        z = {}
        for it in self.items:
            z[it['zone']] = z.get(it['zone'], 0) + 1
        self.assertEqual(z, {'PRI': 48, 'SEC': 88, 'BAND': 3})
        self.assertEqual(sorted(it['des'] for it in self.items if it['zone'] == 'BAND'), ['PS1', 'T1', 'U4'])

    def test_a3_env_matches_library(self):
        """eda_lib 件的占位必须等于库几何（fullBBox∪bodyBBox）+2×GUARD，误差 ≤0.01mm"""
        probe = {it['lcsc']: it for it in self.probe['items']}
        n = 0
        for it in self.items:
            if it.get('src') != 'eda_lib':
                continue
            p = probe[it['lcsc']]
            self.assertEqual(p['status'], 'ok')
            fb, bb = p['fullBBox_mm'], p['bodyBBox_mm']
            w = max(fb['maxX'], bb['maxX']) - min(fb['minX'], bb['minX']) + 2 * GUARD
            d = max(fb['maxY'], bb['maxY']) - min(fb['minY'], bb['minY']) + 2 * GUARD
            self.assertAlmostEqual(it['env_mm'][0], round(w, 3), delta=0.011, msg=it['des'])
            self.assertAlmostEqual(it['env_mm'][1], round(d, 3), delta=0.011, msg=it['des'])
            n += 1
        self.assertEqual(n, 123)

    def test_a4_overrides(self):
        ov = {it['des'] for it in self.items if it.get('src') == 'override'}
        self.assertEqual(ov, {'F1', 'C_DC1', 'C_DC2', 'C2', 'C3', 'T1', 'L1', 'L2', 'L3', 'Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'U1'})
        for it in self.items:
            if it.get('src') == 'override':
                self.assertTrue(it.get('src_note') and it.get('conf') in ('high', 'med', 'low'))

    def test_a5_heights(self):
        hmax = 0.0
        for it in self.items:
            self.assertGreater(it['h_mm'], 0, it['des'])
            self.assertTrue(it.get('h_src'), it['des'])
            hmax = max(hmax, it['h_mm'])
        self.assertAlmostEqual(hmax, 22.0, delta=0.01)  # F1 座（最高件）
        self.assertAlmostEqual(self.by_des['Q5']['h_mm'], 20.5)   # TO-220 立式 + HS
        self.assertAlmostEqual(self.by_des['C2']['h_mm'], 20.5)   # D16×20
        self.assertAlmostEqual(self.by_des['U1']['h_mm'], 10.1)   # 母座 8.5 + 板 1.6

    # ---------------- B. 占用率独立复算 ----------------
    def _recompute(self, board, stack=False, vertical=False):
        W, H = board
        A = {}
        A['PRI'] = (50.0 - 0.5) * (H - 1.0) - 2 * PI * 4.6 ** 2
        A['SEC'] = (W - 56.0 - 0.5) * (H - 1.0) - 2 * PI * 4.6 ** 2
        dem = {'PRI': 0.0, 'SEC': 0.0}
        for it in self.items:
            if it['zone'] == 'BAND':
                continue
            w, d = it['env_mm']
            if stack and it['des'] in ('R1', 'R2', 'R3', 'R6', 'R7', 'R8', 'RS1', 'RS2', 'RS3', 'RS4', 'C31', 'C32', 'C33', 'C34', 'C_D1', 'C_D2', 'C_D3'):
                continue
            if stack and it['des'] == 'U1':
                dem['SEC'] += 2 * 51.3 * 3.04  # 两排母座条带
                continue
            if vertical and it['des'] == 'L2':
                w, d = 46.5, 18.5
            if vertical and it['des'] == 'L3':
                w, d = 49.0, 20.0
            dem[it['zone']] += w * d
        # 跨带三件分摊（带中心 X=53）
        dem['PRI'] += (50.0 - 35.5) * 27.0 + (50.0 - (53.0 + 1.27 - 8.94)) * 7.81 + (50.0 - (53.0 - 3.94)) * 5.75
        dem['SEC'] += (70.5 - 56.0) * 27.0 + ((53.0 + 1.27 + 11.47) - 56.0) * 7.81 + ((53.0 + 3.94) - 56.0) * 5.75
        return A, dem

    def test_b1_flat_160(self):
        A, dem = self._recompute((160, 110))
        s = self.scen['S0_flat_160x110']
        self.assertAlmostEqual(dem['SEC'], s['demand']['SEC'], delta=1.0)
        self.assertAlmostEqual(dem['PRI'], s['demand']['PRI'], delta=1.0)
        self.assertAlmostEqual(dem['SEC'] / A['SEC'], s['occupancy']['SEC'], delta=0.0005)
        self.assertAlmostEqual(A['SEC'], s['A_zone']['SEC'], delta=0.5)
        self.assertGreater(s['occupancy']['SEC'], 0.85)
        self.assertFalse(s['gate_sec_le_85'])
        self.assertEqual(self.rep['verdict']['flat_160x110'], 'FAIL')
        self.assertLess(s['margin_sec_mm2'], 0)

    def test_b2_stack_160(self):
        A, dem = self._recompute((160, 110), stack=True)
        s = self.scen['S1_stack_160x110']
        self.assertAlmostEqual(dem['SEC'], s['demand']['SEC'], delta=1.0)
        self.assertAlmostEqual(dem['SEC'] / A['SEC'], s['occupancy']['SEC'], delta=0.0005)
        self.assertTrue(s['gate_sec_le_85'])
        self.assertLess(s['margin_sec_mm2'], 50.0, '叠装方案余量 <50mm²，属门禁边缘（文档须如实写明）')
        self.assertEqual(len(s['l1_items']), 17)
        self.assertLessEqual(s['l1_area_mm2'], s['l1_capacity_mm2'])

    def test_b3_boards(self):
        for sid, board, min_margin in (('S2_board_175x115', (175, 115), 500.0), ('S3_board_180x120', (180, 120), 1500.0)):
            A, dem = self._recompute(board)
            s = self.scen[sid]
            self.assertAlmostEqual(dem['SEC'], s['demand']['SEC'], delta=1.0)
            self.assertAlmostEqual(dem['SEC'] / A['SEC'], s['occupancy']['SEC'], delta=0.0005)
            self.assertTrue(s['gate_sec_le_85'])
            self.assertGreater(s['margin_sec_mm2'], min_margin)
            self.assertEqual(s['packing']['n_unplaced'], 0)
            self.assertEqual(s['packing']['violations_total'], 0)

    def test_b4_vertical(self):
        A, dem = self._recompute((160, 110), vertical=True)
        s = self.scen['S4_vert_160x110']
        self.assertAlmostEqual(dem['SEC'], s['demand']['SEC'], delta=1.0)
        self.assertTrue(s['gate_sec_le_85'])
        self.assertGreater(s['margin_sec_mm2'], 1000.0)
        self.assertEqual(s['packing']['n_unplaced'], 0)
        self.assertEqual(s['packing']['violations_total'], 0)

    # ---------------- C. 摆位文件硬校验 ----------------
    def test_c1_coverage(self):
        placed = self.pl['items'] + self.pl['fixed_straddle']
        des = [p['des'] for p in placed]
        self.assertEqual(len(des), 139)
        self.assertEqual(set(des), set(it['des'] for it in self.items))
        self.assertEqual(sorted(p['des'] for p in self.pl['fixed_straddle']), ['PS1', 'T1', 'U4'])
        self.assertEqual(self.pl['board'], [180, 120])
        self.assertEqual(self.pl['scenario'], 'S3_board_180x120')
        self.assertEqual(self.rep['verdict']['recommended'], 'S3_board_180x120')

    def test_c2_no_overlap_bounds_band_holes(self):
        W, H = self.pl['board']
        placed = self.pl['items'] + self.pl['fixed_straddle']
        fixed = set(p['des'] for p in self.pl['fixed_straddle'])
        for p in placed:
            r = p['rect']
            self.assertGreaterEqual(r[0], 0.5 - 1e-6, p['des'])
            self.assertGreaterEqual(r[1], 0.5 - 1e-6, p['des'])
            self.assertLessEqual(r[2], W - 0.5 + 1e-6, p['des'])
            self.assertLessEqual(r[3], H - 0.5 + 1e-6, p['des'])
            # 禁带 X∈[50,56]：除跨带三件外一律不得侵入
            if p['des'] not in fixed:
                self.assertTrue(r[2] <= 50.0 + 1e-6 or r[0] >= 56.0 - 1e-6, 'band intrusion: %s %s' % (p['des'], r))
            # 安装孔禁布 r=4.6
            for cx in (6.0, W - 6.0):
                for cy in (6.0, H - 6.0):
                    nx = min(max(cx, r[0]), r[2])
                    ny = min(max(cy, r[1]), r[3])
                    self.assertGreaterEqual(math.hypot(cx - nx, cy - ny), 4.6 - 1e-6, 'hole keepout: %s' % p['des'])
        # 两两不重叠（含跨带件）
        for i in range(len(placed)):
            for j in range(i + 1, len(placed)):
                a, b = placed[i]['rect'], placed[j]['rect']
                self.assertFalse(overlap(a, b), 'overlap: %s %s' % (placed[i]['des'], placed[j]['des']))

    def test_c3_area_conserved(self):
        """摆位矩形面积 = 锁表 env 面积（旋转不改变面积），±0.5% 容差"""
        for p in self.pl['items']:
            it = self.by_des[p['des']]
            a_pl = (p['rect'][2] - p['rect'][0]) * (p['rect'][3] - p['rect'][1])
            a_lock = it['env_mm'][0] * it['env_mm'][1]
            self.assertAlmostEqual(a_pl, a_lock, delta=max(0.02, a_lock * 0.001), msg=p['des'])

    # ---------------- D. 骑跨几何审计 ----------------
    def test_d1_straddle_gaps(self):
        sa = self.rep['straddle_audit']
        self.assertAlmostEqual(sa['U4']['cu_gap_mm'], 3.46, delta=0.011)
        self.assertAlmostEqual(sa['PS1']['cu_gap_mm'], 3.28, delta=0.011)
        self.assertFalse(sa['U4']['meets_6mm_rule'])
        self.assertFalse(sa['PS1']['meets_6mm_rule'])
        self.assertEqual(sa['U4']['rule_mm'], 6.0)
        # T1 自绕、无库几何：不得伪造铜距数字
        self.assertIsNone(sa['T1']['cu_gap_mm'])

    def test_d2_straddle_pads_stay_outside_opposite_zone(self):
        """U4 旋转 90° 骑带时：1–4 脚（次级）不得越过 50、5–8 脚（初级）不得越过 56"""
        u4 = [p for p in self.pl['fixed_straddle'] if p['des'] == 'U4'][0]['rect']
        cx = (u4[0] + u4[2]) / 2.0
        self.assertAlmostEqual(cx, 53.0, delta=0.05)
        # 焊盘行中心 = cx ± 2.705；焊盘沿 X 长 1.95
        for side, sgn in (('SEC', +1), ('PRI', -1)):
            row = cx + sgn * 2.705
            inner = row - sgn * 0.975
            if side == 'SEC':
                self.assertGreater(inner, 50.0 + 2.0, 'SEC pads must stay clear of band-left')
            else:
                self.assertLess(inner, 56.0 - 2.0, 'PRI pads must stay clear of band-right')


if __name__ == '__main__':
    unittest.main(verbosity=2)
