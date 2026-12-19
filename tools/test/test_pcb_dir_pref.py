# -*- coding: utf-8 -*-
"""
tools/test/test_pcb_dir_pref.py — PCB 探针 Step 2.10 产物校验（极速引擎 ULTRA_FAST：层方向偏好 layers[].dir / bias 量化）

只读文件（由 tools/eda/main_power/pcb_dir_probe.py 真实跑 EDA CLI 生成）：
  hardware/eda/main_power_pcb/dir_pref_summary.json、02g_dir_pref_{baseline_hvh,nodir,hvh_bias15}_report.json
校验点：
  A. 汇总：status PASS / problems [] / 未产 Gerber / 工程副本不复制回仓库
  B. 引擎配置：三组仅 layers[].dir / bias 不同，其余 engineConfig（pitch 5 / plane L15 GND / PWR_WIDE+SIG_DEFAULT classes / skipNets 8 难网）完全一致；
     叠层类型不改（15/16 仍 SIGNAL，仅 layers[] 声明 15=plane）
  C. 作业：三组均 completed / progress 100 / partial False / 真实耗时，日志含「极速引擎布线完成」「已写回」「routing layers 1,2,16」「width tiers 8/10/12/20/30」
  D. 回读：铜计数（lines/vias/pours）、层直方图（仅 L1/L2，L15/L16 0 段）、线宽分档、过孔全 Ø12/24、铺铜 = PROBE_GND_POUR + AUTO_GND_L15
  E. 取向：orient 段数逐项精确；长度占比方向性成立（baseline L1 水平 52.8% / L2 垂直 63.4%；nodir 各向同性；bias15 L1 水平 89.2% / L2 垂直 95.4%）；
     bias 为软偏好（bias15 仍有斜线 D）；单调 nodir < baseline < bias15；强偏好过孔更少、总铜长更长
  F. DRC：三组一致 Connection Error 72 网/358 叶 → 16 网/56 叶（残余 16 网同 Step 2.8/2.9）、Clearance 5→5 不新增
  G. 交叉复现：baseline_hvh 与 Step 2.9（plane_class_summary）逐项一致；仓库内无布线副本（MainPower_PCB_dir_*）与 Gerber；已签核工程 PCB 仍为空占位
"""
import io
import json
import os
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb')
# ECO-010 后基线 = v1.8（hardware/eda/main_power_v18，仅原理图，PCB1.epcb2 为 313B 空占位）；
# 旧 hardware/eda/main_power/ = v1.7 图纸 + 甲方 GUI 建的 PCB2（工作区副本，不再作签核占位断言）
SIGNED_PCB = os.path.join(ROOT, 'hardware', 'eda', 'main_power_v18', 'MainPower_24V_Isolated', 'pcb', 'PCB1.epcb2')
SKIP_NETS = ['BST_B', 'BST_A', 'LO_A', 'LO_B', 'SW_B', 'SEC_B', 'VOUT_F', '5V_SEC']
PWR_WIDE_NETS = ['VIN', 'VIN_F', 'SW_A', 'SEC_A', 'SEC_B', 'VOUT', 'VOUT_F', 'VOUT_TERM',
                 '12V_PRI', '12V_RAW', '5V_PRI', '5V_SEC']
VARIANTS = ('baseline_hvh', 'nodir', 'hvh_bias15')
LAYERS_EXPECT = {
    'baseline_hvh': [
        {'id': 1, 'use': 'signal', 'dir': 'H'},
        {'id': 2, 'use': 'signal', 'dir': 'V'},
        {'id': 15, 'use': 'plane', 'net': 'GND'},
        {'id': 16, 'use': 'signal', 'dir': 'H'},
    ],
    'nodir': [
        {'id': 1, 'use': 'signal'},
        {'id': 2, 'use': 'signal'},
        {'id': 15, 'use': 'plane', 'net': 'GND'},
        {'id': 16, 'use': 'signal'},
    ],
    'hvh_bias15': [
        {'id': 1, 'use': 'signal', 'dir': 'H', 'bias': 1.5},
        {'id': 2, 'use': 'signal', 'dir': 'V', 'bias': 1.5},
        {'id': 15, 'use': 'plane', 'net': 'GND'},
        {'id': 16, 'use': 'signal', 'dir': 'H', 'bias': 1.5},
    ],
}
COUNTS_AFTER = {
    'baseline_hvh': {'lines': 1475, 'vias': 383, 'pours': 2},
    'nodir': {'lines': 1555, 'vias': 372, 'pours': 2},
    'hvh_bias15': {'lines': 1200, 'vias': 341, 'pours': 2},
}
LAYER_HIST = {
    'baseline_hvh': {'L1': 996, 'L2': 479},
    'nodir': {'L1': 1031, 'L2': 524},
    'hvh_bias15': {'L1': 827, 'L2': 373},
}
WIDTH_HIST = {
    'baseline_hvh': {'8': 35, '12': 1254, '20': 21, '30': 165},
    'nodir': {'8': 32, '12': 1343, '20': 13, '30': 167},
    'hvh_bias15': {'8': 22, '12': 1005, '20': 20, '30': 153},
}
VIA_HIST = {
    'baseline_hvh': {'12/24': 383},
    'nodir': {'12/24': 372},
    'hvh_bias15': {'12/24': 341},
}
ORIENT_N = {
    'baseline_hvh': {'L1': {'H': 304, 'V': 121, 'D': 571}, 'L2': {'H': 52, 'V': 180, 'D': 247}},
    'nodir': {'L1': {'H': 228, 'V': 210, 'D': 593}, 'L2': {'H': 124, 'V': 131, 'D': 269}},
    'hvh_bias15': {'L1': {'H': 341, 'V': 66, 'D': 420}, 'L2': {'H': 12, 'V': 225, 'D': 136}},
}
ORIENT_SHARE = {
    'baseline_hvh': {'L1': {'H': 52.8, 'V': 3.6, 'D': 43.6}, 'L2': {'H': 2.5, 'V': 63.4, 'D': 34.1}},
    'nodir': {'L1': {'H': 21.8, 'V': 29.2, 'D': 49.0}, 'L2': {'H': 32.9, 'V': 29.9, 'D': 37.2}},
    'hvh_bias15': {'L1': {'H': 89.2, 'V': 1.7, 'D': 9.1}, 'L2': {'H': 0.2, 'V': 95.4, 'D': 4.4}},
}
WRITEBACK = {
    'baseline_hvh': '已写回：过孔 381、导线 1447、新建铺铜 1、重建铺铜 2',
    'nodir': '已写回：过孔 370、导线 1525、新建铺铜 1、重建铺铜 2',
    'hvh_bias15': '已写回：过孔 339、导线 1144、新建铺铜 1、重建铺铜 2',
}
POURS_AFTER = [
    {'layer': 2, 'net': 'GND', 'name': 'PROBE_GND_POUR', 'method': 'solid'},
    {'layer': 15, 'net': 'GND', 'name': 'AUTO_GND_L15', 'method': 'solid'},
]
OPEN_AFTER = {'GND': 2, 'PGND': 4, 'VOUT_F': 7, 'BST_A': 3, 'SW_B': 8, 'BST_B': 3, '5V_PRI': 2, '3V3': 2,
              '5V_SEC': 10, 'SEC_B': 3, 'LO_A': 2, 'LO_B': 2, 'PWM_A': 2, 'PWM_B': 2, 'PWM_A_MCU': 2, 'PWM_B_MCU': 2}


def load(path):
    with io.open(path, encoding='utf-8') as f:
        return json.load(f)


class TestPcbDirPref(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = load(os.path.join(OUT, 'dir_pref_summary.json'))
        cls.reps = {k: load(os.path.join(OUT, '02g_dir_pref_%s_report.json' % k)) for k in VARIANTS}
        cls.v = cls.summary['variants']

    # ---------------- A. 汇总 ----------------
    def test_a1_summary_pass(self):
        self.assertEqual(self.summary['status'], 'PASS', self.summary.get('problems'))
        self.assertEqual(self.summary['problems'], [])
        self.assertIs(self.summary['gerber_generated'], False)
        self.assertIs(self.summary['project_copy_in_repo'], False)
        self.assertEqual(self.summary['source_project'], 'hardware/eda/main_power_pcb/MainPower_PCB_probe')
        self.assertEqual(self.summary['schema'], 'ai_eda.pcb_dir_pref_probe_summary.v1')
        self.assertIn('不产 Gerber', self.summary['conclusion'])

    # ---------------- B. 引擎配置 ----------------
    def test_b1_only_dir_bias_differs(self):
        eng = self.summary['engine']
        self.assertIn('startAutoRouting', eng['api'])
        self.assertEqual(eng['optimization'], 'EPCB_AutoRoutingOptimization.ULTRA_FAST = 2')
        self.assertEqual(eng['existing_primitive_mode'], 'keep')
        self.assertEqual(eng['grid_pitch_mil'], 5.0)
        self.assertEqual(eng['skip_nets'], SKIP_NETS)
        self.assertEqual(eng['classes'], [
            {'name': 'PWR_WIDE', 'nets': PWR_WIDE_NETS, 'width': 30, 'neck': 12, 'widths': [30, 20, 12], 'priority': 30, 'layers': [1, 2]},
            {'name': 'SIG_DEFAULT', 'nets': ['*'], 'width': 12, 'neck': 8, 'priority': 10, 'layers': [1, 2]},
        ])
        for k in VARIANTS:
            self.assertEqual(self.v[k]['layers'], LAYERS_EXPECT[k], '%s layers 配置' % k)
            self.assertEqual(len(self.v[k]['layers']), 4)
        # 三组确实只在 dir/bias 上有差异：去掉 dir/bias 后 layers 几何完全一致
        def strip(ls):
            return [{kk: vv for kk, vv in x.items() if kk not in ('dir', 'bias')} for x in ls]
        base = strip(self.v['baseline_hvh']['layers'])
        self.assertEqual(strip(self.v['nodir']['layers']), base)
        self.assertEqual(strip(self.v['hvh_bias15']['layers']), base)
        self.assertIsNone(self.v['nodir']['layers'][0].get('dir'), 'nodir 组 signal 层不带 dir 键')
        self.assertEqual(self.v['hvh_bias15']['layers'][0].get('bias'), 1.5)

    def test_b2_stack_types_untouched(self):
        for k in VARIANTS:
            rep = self.reps[k]
            for key in ('layersBefore', 'layersAfterSave'):
                L = {x['id']: x for x in rep[key]}
                self.assertEqual(sorted(L), [1, 2, 15, 16])
                self.assertEqual((L[1]['type'], L[2]['type'], L[15]['type'], L[16]['type']),
                                 ('SIGNAL', 'SIGNAL', 'SIGNAL', 'SIGNAL'), '%s %s：15/16 叠层类型保持 SIGNAL' % (k, key))
            self.assertEqual(rep.get('countsBefore'), {'lines': 6, 'vias': 2, 'pours': 1}, '%s 从 Step 2.7 基线（6 线/2 孔/1 覆铜）起跑' % k)

    # ---------------- C. 作业终态与日志 ----------------
    def test_c1_jobs_completed(self):
        for k in VARIANTS:
            j = self.v[k]['job']
            self.assertEqual(j['state'], 'completed', k)
            self.assertEqual(j['progress'], 100, k)
            self.assertIs(j['partial'], False, k)
            self.assertGreater(j['duration_ms'], 1000, '%s 极速引擎应真实耗时' % k)
            self.assertLess(j['duration_ms'], 180000, k)
            self.assertTrue(str(j['job_id']).startswith('fe-auto'), k)
            self.assertGreaterEqual(j['log_n'], 20, k)
            rep = self.reps[k]
            self.assertEqual(rep['finalStatus']['state'], 'completed', k)
            self.assertEqual(rep['finalStatus'].get('partial'), False, k)
            self.assertIs(rep.get('saved'), True, k)

    def test_c2_logs_writeback(self):
        for k in VARIANTS:
            j = self.v[k]['job']
            self.assertEqual(j['writeback_log'], ['info:' + WRITEBACK[k]], k)
            txt = '\n'.join((self.reps[k].get('logSummary') or {}).get('lines') or [])
            self.assertIn('极速引擎布线完成', txt, k)
            self.assertIn(WRITEBACK[k], txt, k)
            key = '\n'.join(j['key_logs'])
            self.assertIn('routing layers 1,2,16', key, '%s：plane L15 被排除出 routing layers、16 仍 signal' % k)
            self.assertIn('width tiers 8/10/12/20/30', key, k)
            self.assertIn('plane net GND IC pins', key, k)
            self.assertIn('plane net GND fan-out', key, k)
            self.assertIn('violations 0', key, k)

    # ---------------- D. 铜几何回读 ----------------
    def test_d1_counts_layers_widths_vias(self):
        for k in VARIANTS:
            rb = self.v[k]['readback']
            self.assertEqual(self.v[k]['counts']['after'], COUNTS_AFTER[k], k)
            self.assertEqual(rb['layer_hist'], LAYER_HIST[k], k)
            self.assertEqual(rb['plane_layer_trace_lines'], 0, '%s：走线只在 L1/L2，L15 平面层/L16 无走线' % k)
            self.assertEqual(rb['width_hist'], WIDTH_HIST[k], k)
            self.assertNotIn('10', rb['width_hist'], '%s：classes 分档后不再出现默认 10mil' % k)
            self.assertEqual(rb['via_hist'], VIA_HIST[k], k)
            self.assertEqual(rb['pours_after'], POURS_AFTER, '%s：既有 PROBE_GND_POUR + 自动新建 AUTO_GND_L15' % k)

    def test_d2_drc_identical_across_variants(self):
        for k in VARIANTS:
            d = self.v[k]['drc']
            self.assertEqual((d['connection_nets_before'], d['connection_leafs_before']), (72, 358), k)
            self.assertEqual((d['connection_nets_after'], d['connection_leafs_after']), (16, 56), k)
            self.assertEqual({x['net']: x['leaves'] for x in d['open_nets_after']}, OPEN_AFTER, '%s：残余 16 网同 Step 2.8/2.9' % k)
            self.assertEqual((d['clearance_leafs_before'], d['clearance_leafs_after']), (5, 5), '%s：不得新增净空违规' % k)
            self.assertEqual(d['clearance_subs_after'], [{'name': 'Device to Prohibited Region', 'n': 3},
                                                         {'name': 'Board Outline to SMD Pad', 'n': 2}], k)

    # ---------------- E. 取向统计 ----------------
    def test_e1_orient_segment_counts(self):
        for k in VARIANTS:
            orient = self.v[k]['readback']['orient']
            for L, want in ORIENT_N[k].items():
                got = {o: orient[L][o]['n'] for o in ('H', 'V', 'D')}
                self.assertEqual(got, want, '%s %s 取向段数' % (k, L))

    def test_e2_orient_share_values(self):
        for k in VARIANTS:
            share = self.v[k]['readback']['orient_share_pct']
            for L, want in ORIENT_SHARE[k].items():
                for o in ('H', 'V', 'D'):
                    self.assertAlmostEqual(share[L][o], want[o], delta=0.15, msg='%s %s %s 长度占比' % (k, L, o))
            # 长度守恒：H+V+D 段长合计 = len_total
            for L in ('L1', 'L2'):
                orient = self.v[k]['readback']['orient']
                tot = sum(orient[L][o]['len'] for o in ('H', 'V', 'D'))
                self.assertAlmostEqual(share[L]['len_total'], tot, delta=1.0, msg='%s %s 总长一致' % (k, L))
                self.assertEqual(share[L]['len_total'], self.summary['comparison']['orient_share_pct'][k][L]['len_total'])

    def test_e3_dir_effective_and_bias_soft(self):
        sh = {k: self.v[k]['readback']['orient_share_pct'] for k in VARIANTS}
        # dir 生效：H/V 偏好下主方向占优
        self.assertGreater(sh['baseline_hvh']['L1']['H'], 50, 'baseline：L1(h=L1) 水平占优 >50%')
        self.assertLess(sh['baseline_hvh']['L1']['V'], 8)
        self.assertGreater(sh['baseline_hvh']['L2']['V'], 57, 'baseline：L2 垂直占优 >57%')
        self.assertLess(sh['baseline_hvh']['L2']['H'], 6)
        # 无 dir：近各向同性（H/V 均在 15–40% 区间，且两层都无单方向 >45%）
        for L in ('L1', 'L2'):
            for o in ('H', 'V'):
                self.assertGreaterEqual(sh['nodir'][L][o], 15, 'nodir %s %s' % (L, o))
                self.assertLessEqual(sh['nodir'][L][o], 40, 'nodir %s %s' % (L, o))
        # bias 1.5：方向性显著加强，但斜线 D 仍存在（软偏好而非硬约束）
        self.assertGreater(sh['hvh_bias15']['L1']['H'], 85)
        self.assertLess(sh['hvh_bias15']['L1']['V'], 5)
        self.assertGreater(sh['hvh_bias15']['L2']['V'], 90)
        self.assertLess(sh['hvh_bias15']['L2']['H'], 2)
        self.assertGreater(sh['hvh_bias15']['L1']['D'], 3, 'bias15 仍保留斜线 D（L1）')
        self.assertGreater(sh['hvh_bias15']['L2']['D'], 2, 'bias15 仍保留斜线 D（L2）')
        # 单调：nodir < baseline < bias15
        self.assertLess(sh['nodir']['L1']['H'], sh['baseline_hvh']['L1']['H'])
        self.assertLess(sh['baseline_hvh']['L1']['H'], sh['hvh_bias15']['L1']['H'])
        self.assertLess(sh['nodir']['L2']['V'], sh['baseline_hvh']['L2']['V'])
        self.assertLess(sh['baseline_hvh']['L2']['V'], sh['hvh_bias15']['L2']['V'])

    def test_e4_tradeoff_vias_vs_length(self):
        # 强偏好过孔最少、总铜长最长
        totals = {k: sum(self.v[k]['readback']['orient_share_pct'][L]['len_total'] for L in ('L1', 'L2')) for k in VARIANTS}
        self.assertAlmostEqual(totals['baseline_hvh'], 280037.7, delta=0.1, msg='baseline 总铜长 mil（L1 143902.7 + L2 136135.0）')
        self.assertAlmostEqual(totals['nodir'], 280379.8, delta=0.1)
        self.assertAlmostEqual(totals['hvh_bias15'], 306627.6, delta=0.1)
        self.assertGreater(totals['hvh_bias15'], 1.05 * totals['baseline_hvh'], '强偏好总铜长 > +5%')
        self.assertLess(COUNTS_AFTER['hvh_bias15']['vias'], COUNTS_AFTER['nodir']['vias'])
        self.assertLess(COUNTS_AFTER['nodir']['vias'], COUNTS_AFTER['baseline_hvh']['vias'])

    # ---------------- F. 交叉复现 / 边界 ----------------
    def test_f1_baseline_reproduces_step29(self):
        p29 = load(os.path.join(OUT, 'plane_class_summary.json'))
        b = self.v['baseline_hvh']
        self.assertEqual(b['counts']['after'], p29['counts']['after'], 'baseline_hvh（H/V/H 默认 bias）须与 Step 2.9 计数一致')
        self.assertEqual(b['readback']['layer_hist'], p29['readback']['layer_hist'])
        self.assertEqual(b['readback']['width_hist'], p29['readback']['width_hist'])
        self.assertEqual(b['readback']['via_hist'], p29['readback']['via_hist'])
        self.assertEqual(b['readback']['pours_after'], p29['readback']['pours_after'])
        self.assertEqual(b['drc']['open_nets_after'], p29['drc']['open_nets_after'])

    def test_f2_reports_consistent_and_no_copies_or_gerber(self):
        for k in VARIANTS:
            rep = self.reps[k]
            self.assertTrue(rep.get('pcbReady'))
            self.assertTrue(rep.get('activated'))
            self.assertIsNone(rep.get('error'))
            self.assertIsNone(rep.get('jobErr'))
            self.assertEqual(rep['countsAfter'], COUNTS_AFTER[k])
            after = {g['name']: g for g in rep['drcAfter']}
            self.assertEqual(after['Connection Error']['subCount'], 16)
            self.assertEqual(after['Clearance Error']['leafCount'], 5)
        # 仓库探针目录下不应残留布线后的工程副本（MainPower_PCB_dir_* 只存在于工作区并在脚本结束时删除）
        names = os.listdir(OUT)
        self.assertEqual([n for n in names if n.startswith('MainPower_PCB_dir_')], [])
        self.assertIn('MainPower_PCB_probe', names, '仅保留未布线的 Step 2.1–2.5 探针副本')
        # 无 Gerber/钻孔生产文件；已签核工程 PCB 仍为空占位
        exts = ('.gbr', '.gtl', '.gbl', '.gts', '.gbs', '.gto', '.gbo', '.gko', '.gm1', '.drl', '.zip')
        hits = []
        for base, _dirs, files in os.walk(OUT):
            for fn in files:
                if fn.lower().endswith(exts) and not fn.lower().endswith('.eprj3'):
                    hits.append(os.path.join(base, fn))
        self.assertEqual(hits, [])
        self.assertTrue(os.path.isfile(SIGNED_PCB))
        self.assertLess(os.path.getsize(SIGNED_PCB), 1000)


if __name__ == '__main__':
    unittest.main()
