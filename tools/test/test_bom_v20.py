# -*- coding: utf-8 -*-
"""
tools/test/test_bom_v20.py — BOM v2.0（ECO-012 全立创现货化）产物校验

只读文件（由 tools/bom/gen_bom_v20.py 生成）：
  hardware/bom/BOM_v2.0.csv、bom_v2.0_check.json、BOM_v2.0_summary.md、LCSC_MAP_v2.0.json
校验点：
  A. 生成器自检 PASS、21/21、problems 空；预算 ≤ ¥500
  B. 器件 88 位号 = MAP v1.8 140 − ECO-012 删除 53 + M1（逐位号），无重复、Qty=位号数、DNP 4 行 Qty=0
  C. 关键料号：M1=C5441760、L2=C51484194、L3=C52128410、F1=C2997153、C2/C3=C150382
  D. 0603 化：电阻 8 组 LCSC 与 ECO-012 §4 一致；电容 6 组一致；10µF/25V 用 C96446（勘误 E12-01，未用 C19702）
  E. 保留封装：C3D 0805 / C8 1206 / LED 0805 / 2512 功率电阻未动；无自绕料号残留
  F. LCSC_MAP_v2.0：88 项，逐位号 final_lcsc/mpn 与 BOM v2.0 行一致；non_eda_items 不含已删行
  G. 历史 BOM v1.2–v1.8 与 LCSC_MAP v1.5–v1.8 未被修改（git diff 为空，若 git 可用）
  H. 摘要包含 ECO-012 变更、E12-01 勘误、风险项；未产 Gerber/未采购声明
"""
import csv
import io
import json
import os
import subprocess
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
BOM = os.path.join(ROOT, 'hardware', 'bom')
BOM20 = os.path.join(BOM, 'BOM_v2.0.csv')
CHK20 = os.path.join(BOM, 'bom_v2.0_check.json')
SUM20 = os.path.join(BOM, 'BOM_v2.0_summary.md')
MAP18 = os.path.join(BOM, 'LCSC_MAP_v1.8.json')
MAP20 = os.path.join(BOM, 'LCSC_MAP_v2.0.json')

DELETE53 = [
    "Q1", "Q2", "Q3", "Q4", "U2", "U3", "T1", "D1", "D2", "D3", "D4", "C_DC1", "C_DC2", "R_DC", "C4", "C5",
    "D7", "D8", "RG1", "RG2", "RG3", "RG4", "RGS1", "RGS2", "RGS3", "RGS4", "RIN1", "RIN2", "RSD1", "RSD2",
    "TVS2", "TVS3", "TVS4", "TVS5", "NTC1", "Q8", "Q9", "D13", "RQ8GS", "RQ9G", "RQ9PD", "L1", "U9", "U10",
    "R9", "TVS6", "C_A1", "C_A2", "C_A3", "C_A4", "C_A5", "C_A6", "U4",
]
NON_EDA_ELEC = ('F1-SOCKET', 'J1P', 'J2P', 'H1', 'H2')
R0603 = {"C25804": 9, "C25803": 3, "C23186": 1, "C23159": 1, "C22848": 1, "C22775": 4, "C22859": 2, "C21190": 2}
C0603 = {"C14663": 12, "C15849": 1, "C57112": 3, "C1588": 1, "C14858": 1, "C96446": 3}


def _read_csv(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def _load_json(p):
    with io.open(p, encoding='utf-8') as f:
        return json.load(f)


def _load_text(p):
    with io.open(p, encoding='utf-8') as f:
        return f.read()


def _exp(s):
    out = []
    for tok in (s or '').replace(' ', '').split(','):
        if tok:
            out.append(tok)
    return out


class TestBomV20(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = _read_csv(BOM20)
        cls.chk = _load_json(CHK20)
        cls.map = _load_json(MAP20)
        cls.map18 = _load_json(MAP18)
        cls.sum = _load_text(SUM20)
        cls.by_first = {_exp(r['Designator'])[0]: r for r in cls.rows}
        cls.all_des = [d for r in cls.rows for d in _exp(r['Designator'])]

    def _row_of(self, des):
        for r in self.rows:
            if des in _exp(r['Designator']):
                return r
        return None

    # ---- A. 自检 ----
    def test_a1_check_pass(self):
        self.assertTrue(self.chk['pass'], self.chk.get('problems'))
        self.assertEqual(self.chk['problems'], [])
        self.assertTrue(all(self.chk['checks'].values()))
        self.assertGreaterEqual(len(self.chk['checks']), 20)

    def test_a2_budget(self):
        b = self.chk['budget']
        self.assertTrue(b['within_cap'])
        self.assertLessEqual(b['total_high'], 500)
        self.assertLess(b['total_low'], b['total_high'])
        # 删除 53 项 + 新增 M1（估 ¥35–55）后总价应低于 v1.8（¥222.27–363.70 上限）
        self.assertLess(b['total_high'], 363.70)
        cats = {x['category'] for x in b['rows']}
        self.assertNotIn('磁材/自绕辅材', cats)
        self.assertIn('磁元件', cats)

    # ---- B. 位号集合 ----
    def test_b1_device_count_88(self):
        dev = []
        for r in self.rows:
            if r['Order_Note'].startswith('DNP'):
                continue
            if r['Category'] in ('结构/绝缘', '结构/选配（不计入预算）', 'PCB（不计入预算）'):
                continue
            dev += _exp(r['Designator'])
        dev = [d for d in dev if d not in NON_EDA_ELEC]
        self.assertEqual(len(dev), 88)
        self.assertEqual(len(set(dev)), 88)

    def test_b2_set_equals_map18_minus_53_plus_m1(self):
        m18 = {it['designator'] for it in self.map18['items']}
        self.assertEqual(len(m18), 140)
        expect = (m18 - set(DELETE53)) | {'M1'}
        got = {d for d in self.all_des if d in m18 or d == 'M1'}
        self.assertEqual(got, expect)

    def test_b3_deleted_absent(self):
        for d in DELETE53:
            self.assertNotIn(d, self.all_des, d)
        self.assertNotIn('MAT1', self.all_des)  # ECO-012 §1：自绕辅材一并删除
        self.assertEqual(len(DELETE53), 53)

    def test_b4_qty_and_dup(self):
        self.assertEqual(len(self.all_des), len(set(self.all_des)))
        for r in self.rows:
            if r['Order_Note'].startswith('DNP'):
                self.assertEqual(r['Qty'], '0')
            else:
                self.assertEqual(int(r['Qty']), len(_exp(r['Designator'])), r['Designator'])

    def test_b5_dnp_rows(self):
        dnp = [r for r in self.rows if r['Order_Note'].startswith('DNP')]
        self.assertEqual(len(dnp), 4)
        self.assertEqual(len(_exp(self._row_of('TP1')['Designator'])), 20)

    def test_b6_merged_2pin_rows(self):
        self.assertEqual(_exp(self._row_of('Q7')['Designator']), ['Q7'])
        self.assertEqual(_exp(self._row_of('D9')['Designator']), ['D9'])
        self.assertEqual(_exp(self._row_of('D12')['Designator']), ['D12'])
        self.assertEqual(_exp(self._row_of('D14')['Designator']), ['D14'])
        self.assertEqual(_exp(self._row_of('U11')['Designator']), ['U11'])
        self.assertEqual(sorted(_exp(self._row_of('RG5')['Designator'])), ['RG5', 'RG6'])
        self.assertNotIn('R11', self.by_first)  # 并入 10k 组，不单独成行
        self.assertIn('R11', _exp(self._row_of('R7')['Designator']))
        self.assertEqual(int(self._row_of('R7')['Qty']), 9)

    # ---- C. 关键料号 ----
    def test_c1_key_parts(self):
        exp = {
            'M1': ('C5441760', 'TVRB2424YMD-30WR3', 'PWRM-TH_TDPOWER_TDK30-XXSXXWH'),
            'L2': ('C51484194', 'XR106125T102MV1L', 'IND-TH_L33.0-W15.6-P15.00-D1.5'),
            'L3': ('C52128410', 'XR106125T202MV1L-2S', 'IND-TH_L32.0-W28.0-P28.00-D1.1'),
            'F1': ('C2997153', 'SGT520-2A T2AL250V', None),
            'C2': ('C150382', 'PXB100V220UF16*25', 'CAP-TH_D16.0-H25.0-P7.50'),
        }
        for d, (lcsc, mpn, fp) in exp.items():
            r = self._row_of(d)
            self.assertIsNotNone(r, d)
            self.assertEqual(r['LCSC'], lcsc, d)
            self.assertIn(mpn, r['MPN'], d)
            if fp:
                self.assertIn(fp, r['Footprint'], d)

    def test_c2_m1_spec_and_placement(self):
        r = self._row_of('M1')
        self.assertEqual(int(r['Qty']), 1)
        self.assertEqual(r['Category'], 'IC/模块')
        txt = r['Value_or_Spec'] + r['Rating_Derating_Notes'] + r['Function']
        for kw in ('18–36V', '24V/1.25A', '30W', '1.5kVrms', '1000µF', 'VBUS', 'VIN_PROT'):
            self.assertIn(kw, txt, kw)
        self.assertIn('C1 470µF', r['Rating_Derating_Notes'])
        # M1 紧随 PS1 之后
        idx = [i for i, x in enumerate(self.rows) if x['Designator'] == 'M1'][0]
        self.assertEqual(self.rows[idx - 1]['Designator'], 'PS1')

    def test_c3_fuse_and_cap_replacement_notes(self):
        f1 = self._row_of('F1')
        self.assertIn('2A/250V', f1['Value_or_Spec'])
        self.assertIn('5×20', f1['Value_or_Spec'])
        self.assertIn('C142702', f1['Rating_Derating_Notes'])  # 原料号库缺说明
        c2 = self._row_of('C2')
        self.assertIn('220µF', c2['Value_or_Spec'])
        self.assertIn('D16×25', c2['Value_or_Spec'])
        self.assertIn('25mm', c2['Rating_Derating_Notes'].replace('高 25mm', '25mm'))
        self.assertIn('C5178523', c2['Rating_Derating_Notes'])

    def test_c4_l2_l3_notes(self):
        l2, l3 = self._row_of('L2'), self._row_of('L3')
        self.assertIn('1.0mH', l2['Value_or_Spec'])
        self.assertIn('7.8A', l2['Rating_Derating_Notes'])
        self.assertIn('2.0mH', l3['Value_or_Spec'])
        self.assertIn('145mΩ', l3['Rating_Derating_Notes'])
        self.assertIn('8A', l3['Rating_Derating_Notes'])
        self.assertIn('库存仅 20', l3['Order_Note'])
        self.assertNotIn('自绕', l2['LCSC'] + l3['LCSC'])

    # ---- D. 0603 化 ----
    def test_d1_0603_counts(self):
        got_r, got_c = {}, {}
        for r in self.rows:
            q = int(r['Qty'])
            if r['Footprint'] == 'R0603':
                got_r[r['LCSC']] = got_r.get(r['LCSC'], 0) + q
            if r['Footprint'] == 'C0603':
                got_c[r['LCSC']] = got_c.get(r['LCSC'], 0) + q
        self.assertEqual(got_r, R0603)
        self.assertEqual(got_c, C0603)

    def test_d2_e12_01_erratum(self):
        self.assertFalse(any(r['LCSC'] == 'C19702' for r in self.rows))
        c7 = self._row_of('C7')
        self.assertEqual(c7['LCSC'], 'C96446')
        self.assertEqual(c7['Footprint'], 'C0603')
        self.assertIn('E12-01', c7['Rating_Derating_Notes'])
        self.assertIn('10V', c7['Rating_Derating_Notes'])  # C19702 实测 10V 的勘误说明
        self.assertIn('25V', c7['Value_or_Spec'])

    def test_d3_0603_values_kept(self):
        # 阻值/容值不变
        want = {'R7': '10kΩ', 'R1': '100kΩ', 'R6': '5.1kΩ', 'R8': '4.3kΩ', 'R10': '1.74kΩ',
                'RS1': '100Ω', 'RG5': '10Ω', 'RL10': '1kΩ', 'C0B': '100nF', 'C6': '1µF',
                'C7': '10µF', 'C31': '10nF', 'C34': '1nF', 'C_BKIN': '100pF'}
        for d, v in want.items():
            self.assertIn(v, self._row_of(d)['Value_or_Spec'], d)

    # ---- E. 保留项 ----
    def test_e1_kept_packages(self):
        for d, lcsc, fp in (('C3D', 'C28233', 'C0805'), ('C8', 'C89632', 'C1206'), ('D10', 'C2295', None),
                            ('D11', 'C2297', None), ('Rsh', 'C5127854', 'R2512'), ('R4', 'C175352', 'R2512'),
                            ('R5', 'C175347', 'R2512'), ('C2B', 'C55565695', 'CAP-TH_BD5.0')):
            r = self._row_of(d)
            self.assertEqual(r['LCSC'], lcsc, d)
            if fp:
                self.assertTrue(r['Footprint'].startswith(fp), (d, r['Footprint']))

    def test_e2_no_self_wind_left(self):
        for r in self.rows:
            self.assertNotIn('自绕', r['LCSC'])
            self.assertNotEqual(r['LCSC'], '自绕（外购磁材）')

    def test_e3_untouched_parts(self):
        # 保留的核心电子料 LCSC 不变
        keep = {'U5': 'C2967', 'U6': 'C5804606', 'U7': 'C2060768', 'U8': 'C67470', 'U11': 'C2992579',
                'PS1': 'C970829', 'Q5': 'C2566', 'Q7': 'C400894', 'D5': 'C142454', 'D9': 'C7437620',
                'D12': 'C541639', 'D14': 'C52191496', 'TVS1': 'C178227', 'F2': 'C49326266', 'L4': 'C84608',
                'C0': 'C3291472', 'C1': 'C46550472', 'U1': 'C22396880', 'Rsh': 'C5127854', 'RP1': 'C48641779'}
        for d, lcsc in keep.items():
            self.assertEqual(self._row_of(d)['LCSC'], lcsc, d)

    # ---- F. MAP v2.0 ----
    def test_f1_map_items_88(self):
        items = self.map['items']
        self.assertEqual(len(items), 88)
        self.assertEqual(len({x['designator'] for x in items}), 88)
        self.assertEqual(self.map['meta']['count'], 88)
        self.assertEqual(self.map['meta']['self_wind_designators'], [])
        des = [x['designator'] for x in items]
        self.assertIn('M1', des)
        for d in DELETE53:
            self.assertNotIn(d, des)
        self.assertEqual(sorted(des), sorted({d for d in self.all_des if d in {i['designator'] for i in self.map18['items']}} | {'M1'}))

    def test_f2_map_matches_bom_rows(self):
        for it in self.map['items']:
            r = self._row_of(it['designator'])
            self.assertIsNotNone(r, it['designator'])
            self.assertEqual(it['final_lcsc'], r['LCSC'], it['designator'])
            self.assertEqual(it['mpn'], r['MPN'], it['designator'])
            self.assertEqual(it['value'], r['Value_or_Spec'], it['designator'])
            self.assertEqual(it['footprint_bom'], r['Footprint'], it['designator'])

    def test_f3_map_ec12_changes(self):
        by = {x['designator']: x for x in self.map['items']}
        for d in ('M1', 'L2', 'L3', 'F1', 'C2', 'C3', 'C7', 'R7', 'C0B', 'Q7', 'D9', 'D12', 'D14', 'U11', 'C0', 'C1', 'R11'):
            self.assertIn('ECO-012', by[d]['ec12_changes'], d)
        self.assertEqual(by['M1']['final_lcsc'], 'C5441760')
        self.assertIn('C96446', by['C7']['ec12_changes'])

    def test_f4_map_non_eda_no_deleted(self):
        nd = json.dumps(self.map['non_eda_items'], ensure_ascii=False)
        for kw in ('"MAT1"', '"U2,U3"', '"Q1', '"T1"', '"HS1"', '"TPAD1"'):
            self.assertNotIn(kw, nd)
        for kw in ('F1-SOCKET', 'J1P,J2P', 'PCB1', 'BASE1'):
            self.assertIn(kw, nd)

    # ---- G. 历史文件不变 ----
    def test_g1_history_untouched(self):
        try:
            r = subprocess.run(['git', '-C', ROOT, 'diff', '--name-only', 'HEAD', '--', 'hardware/bom'],
                               capture_output=True, text=True, timeout=30)
        except Exception as e:  # pragma: no cover
            self.skipTest('git unavailable: %s' % e)
        if r.returncode != 0:
            self.skipTest('git diff failed')
        changed = [x for x in r.stdout.split() if x]
        # 只允许新增/修改 v2.0 新文件与允许更新的生成器/测试/文档；历史 BOM v1.2–v1.8 与 MAP v1.5–v1.8 不得在列
        for rel in changed:
            base = os.path.basename(rel)
            if base.startswith(('BOM_v1.', 'BOM_v1.2', 'BOM_v1.3', 'BOM_v1.4', 'BOM_v1.5', 'BOM_v1.6', 'BOM_v1.7', 'BOM_v1.8',
                                'bom_check', 'bom_v1.', 'LCSC_MAP_v1.')):
                self.fail('historical BOM file modified: ' + rel)

    # ---- H. 摘要 ----
    def test_h1_summary_content(self):
        for kw in ('ECO-012', 'E12-01', 'C96446', 'C19702', '10V', 'C5441760', 'C2997153', 'C150382',
                   'C51484194', 'C52128410', 'D16×25', '库存仅 20', '未采购/未付款/未产 Gerber', '¥500'):
            self.assertIn(kw, self.sum, kw)
        self.assertIn('88', self.sum)
        self.assertIn('PASS', self.sum)


if __name__ == '__main__':
    unittest.main(verbosity=2)
