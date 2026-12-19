# -*- coding: utf-8 -*-
"""
tools/test/test_pcb_plane_class.py — PCB 探针 Step 2.9 产物校验（极速引擎 ULTRA_FAST：网络类线宽 classes + 内电层平面 use='plane'）

只读文件（由 tools/eda/main_power/pcb_plane_probe.py 真实跑 EDA CLI 生成）：
  hardware/eda/main_power_pcb/02f_plane_class_report.json、plane_class_summary.json
校验点：
  A. 汇总：status PASS / problems [] / 未产 Gerber / 工程副本不复制回仓库
  B. 引擎配置：ULTRA_FAST 作业模型 + keep + grid pitch 5mil + skipNets 8 难网；
     layers 数组 1=signal(H)/2=signal(V)/15=plane(GND)/16=signal(H)；叠层类型不改（15/16 仍 SIGNAL）；
     classes = PWR_WIDE（12 个功率网 width 30 / widths [30,20,12] / neck 12 / layers [1,2]）+ SIG_DEFAULT（* 12mil / neck 8 / layers [1,2]）
  C. 作业：completed / progress 100 / partial=False / 日志含「极速引擎布线完成」「已写回：过孔 381、导线 1447、新建铺铜 1、重建铺铜 2」、
     「routing layers 1,2,16」「width tiers 8/10/12/20/30」「plane net GND IC pins / fan-out」「planeOpen .4」「violations 0」
  D. 回读：走线 6→1475（+1469）、过孔 2→383（+381 全 Ø12/24）、覆铜 1→2（既有底层 PROBE_GND_POUR 保留 + 新建 L15 GND 实心平面铺铜 AUTO_GND_L15）；
     走线只在 L1/L2（L15 平面层无走线、L16 未用）；线宽直方图 8×35 / 12×1254 / 20×21 / 30×165（classes 分档生效）；
     30mil 出现在 9 个功率网（SW_A 45 段、12V_PRI 41、VOUT 36…），8mil neck 出现在信号网
  E. DRC：Connection Error 72 网/358 叶 → 16 网/56 叶（残余 16 网与 Step 2.8 同集，含 GND 2 叶——DRC 叶子计数未因 L15 平面铺铜把 GND 归零）；
     Clearance Error 5→5 不新增（仍仅 Device to Prohibited Region×3 + Board Outline to SMD Pad×2）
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
OPEN_AFTER = {'GND': 2, 'PGND': 4, 'VOUT_F': 7, 'BST_A': 3, 'SW_B': 8, 'BST_B': 3, '5V_PRI': 2, '3V3': 2,
              '5V_SEC': 10, 'SEC_B': 3, 'LO_A': 2, 'LO_B': 2, 'PWM_A': 2, 'PWM_B': 2, 'PWM_A_MCU': 2, 'PWM_B_MCU': 2}


def load(path):
    with io.open(path, encoding='utf-8') as f:
        return json.load(f)


class TestPcbPlaneClass(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = load(os.path.join(OUT, 'plane_class_summary.json'))
        cls.rep = load(os.path.join(OUT, '02f_plane_class_report.json'))

    # ---------------- A. 汇总 ----------------
    def test_a1_summary_pass(self):
        self.assertEqual(self.summary['status'], 'PASS', self.summary.get('problems'))
        self.assertEqual(self.summary['problems'], [])
        self.assertIs(self.summary['gerber_generated'], False)
        self.assertIs(self.summary['project_copy_in_repo'], False)
        self.assertEqual(self.summary['source_project'], 'hardware/eda/main_power_pcb/MainPower_PCB_probe')

    # ---------------- B. 引擎配置 ----------------
    def test_b1_engine_config_layers_and_classes(self):
        eng = self.summary['engine']
        self.assertIn('startAutoRouting', eng['api'])
        self.assertEqual(eng['optimization'], 'EPCB_AutoRoutingOptimization.ULTRA_FAST = 2')
        self.assertEqual(eng['existing_primitive_mode'], 'keep')
        cfg = eng['engine_config']
        self.assertEqual(cfg['grid']['pitch'], 5.0)
        self.assertEqual(cfg['skipNets'], SKIP_NETS)
        self.assertEqual(cfg['layers'], [
            {'id': 1, 'use': 'signal', 'dir': 'H'},
            {'id': 2, 'use': 'signal', 'dir': 'V'},
            {'id': 15, 'use': 'plane', 'net': 'GND'},
            {'id': 16, 'use': 'signal', 'dir': 'H'},
        ], 'planes 仅通过 engineConfig.layers 声明（15=plane GND），不改叠层类型')
        self.assertEqual(cfg['classes'][0], {'name': 'PWR_WIDE', 'nets': PWR_WIDE_NETS, 'width': 30, 'neck': 12,
                                             'widths': [30, 20, 12], 'priority': 30, 'layers': [1, 2]})
        self.assertEqual(cfg['classes'][1], {'name': 'SIG_DEFAULT', 'nets': ['*'], 'width': 12, 'neck': 8,
                                             'priority': 10, 'layers': [1, 2]})
        self.assertEqual(len(cfg['classes']), 2)

    def test_b2_stack_types_untouched(self):
        eng = self.summary['engine']
        for key in ('layers_before', 'layers_after_save'):
            L = {x['id']: x for x in eng[key]}
            self.assertEqual(sorted(L), [1, 2, 15, 16], '%s 仅 4 个启用铜层' % key)
            self.assertEqual((L[1]['type'], L[2]['type'], L[15]['type'], L[16]['type']),
                             ('SIGNAL', 'SIGNAL', 'SIGNAL', 'SIGNAL'), '%s：15/16 叠层类型保持 SIGNAL（未用 modifyLayer 改 PLANE）' % key)
            self.assertTrue(all(x['layerStatus'] == 1 for x in eng[key]))
        self.assertIn('AUTO_GND_L15', eng['plane_mode'])
        self.assertIn('AUTOROUTE_WORKER_FAILED', eng['exploration_boundary'])
        self.assertIn('top and bottom layer must be signal layers', eng['exploration_boundary'])
        self.assertIn('不产 Gerber', self.summary['conclusion'])

    # ---------------- C. 作业终态与日志 ----------------
    def test_c1_job_completed(self):
        j = self.summary['job']
        self.assertEqual(j['state'], 'completed')
        self.assertEqual(j['progress'], 100)
        self.assertIs(j['partial'], False)
        self.assertGreater(j['duration_ms'], 1000, '极速引擎应真实耗时（非 0ms 假成功）')
        self.assertLess(j['duration_ms'], 180000)
        self.assertTrue(j['log_has_done'])
        self.assertGreaterEqual(j['log_n'], 20)
        self.assertTrue(str(j['job_id']).startswith('fe-auto'))
        self.assertEqual(self.rep['finalStatus']['state'], 'completed')
        self.assertEqual(self.rep['timeline'][-1]['state'], 'completed')
        self.assertEqual(self.rep['timeline'][0]['state'], 'running')

    def test_c2_logs_writeback_plane_and_tiers(self):
        j = self.summary['job']
        self.assertEqual(j['writeback_log'], ['info:已写回：过孔 381、导线 1447、新建铺铜 1、重建铺铜 2'])
        key = '\n'.join(j['key_logs'])
        self.assertIn('routing layers 1,2,16', key, '层 15 作为 plane 被排除出 routing layers，层 16 仍为 signal')
        self.assertIn('width tiers 8/10/12/20/30', key, 'classes widths/neck 进入引擎线宽档')
        self.assertIn('plane net GND IC pins', key)
        self.assertIn('plane net GND fan-out', key)
        self.assertIn('planeOpen .4', key)
        self.assertIn('violations 0', key)
        self.assertIn('极速引擎布线完成', key)
        txt = '\n'.join((self.rep.get('logSummary') or {}).get('lines') or [])
        self.assertIn('极速引擎布线完成', txt)
        self.assertIn('已写回：过孔 381、导线 1447、新建铺铜 1、重建铺铜 2', txt)

    # ---------------- D. 铜几何回读 ----------------
    def test_d1_counts_and_plane_pour(self):
        c = self.summary['counts']
        self.assertEqual(c['before'], {'lines': 6, 'vias': 2, 'pours': 1}, 'Step 2.7 结束基线')
        self.assertEqual(c['after'], {'lines': 1475, 'vias': 383, 'pours': 2}, '自动布线后铜图元（含新建 L15 平面铺铜）')
        self.assertEqual((c['lines_added'], c['vias_added'], c['pours_added']), (1469, 381, 1))
        self.assertEqual((c['nets_with_copper'], c['nets_total'], c['components']), (64, 74, 139))
        rb = self.summary['readback']
        self.assertEqual(rb['pours_before'], [{'layer': 2, 'net': 'GND', 'name': 'PROBE_GND_POUR', 'method': 'solid'}])
        self.assertEqual(rb['pours_after'], [
            {'layer': 2, 'net': 'GND', 'name': 'PROBE_GND_POUR', 'method': 'solid'},
            {'layer': 15, 'net': 'GND', 'name': 'AUTO_GND_L15', 'method': 'solid'},
        ], '既有底层探针 GND 覆铜保留；引擎自动在内层 15 新建整层实心 GND 平面铺铜 AUTO_GND_L15')
        self.assertEqual(rb['new_pours'], [{'layer': 15, 'net': 'GND', 'name': 'AUTO_GND_L15', 'method': 'solid'}])

    def test_d2_layers_restricted_to_outer(self):
        rb = self.summary['readback']
        self.assertEqual(rb['layer_hist'], {'L1': 996, 'L2': 479}, 'classes[].layers=[1,2]：走线仅顶层/底层')
        self.assertEqual(rb['plane_layer_trace_lines'], 0, 'L15 为平面层无走线、L16 未使用（0 段）')
        self.assertEqual(rb['via_hist'], {'12/24': 383}, '全部 Ø12/24mil（含既有 GND/NRST 2 个）')

    def test_d3_width_tiers_respected(self):
        rb = self.summary['readback']
        self.assertEqual(rb['width_hist'], {'8': 35, '12': 1254, '20': 21, '30': 165},
                         'classes 分档生效：30/20/12 三档 + 8mil neck；不再是 Step 2.8 的全 10mil')
        self.assertNotIn('10', rb['width_hist'])
        self.assertEqual(rb['nets_with_30mil'], ['12V_PRI', '12V_RAW', '5V_PRI', 'SEC_A', 'SW_A', 'VIN', 'VIN_F', 'VOUT', 'VOUT_TERM'],
                         '30mil 只落在 PWR_WIDE 功率网（VIN/VIN_F/SW_A/VOUT/SEC_A 等 9 网）')
        self.assertTrue(set(rb['nets_with_30mil']).issubset(set(PWR_WIDE_NETS)))
        self.assertEqual(rb['net_widths_selected'], {
            'SW_A': {'12': 2, '20': 7, '30': 45},
            '12V_PRI': {'20': 9, '30': 41},
            'VOUT': {'20': 3, '30': 36},
            'GND': {'12': 91},
            '3V3': {'8': 6, '12': 86},
        }, '功率网用 30/20 宽档 + 12 neck；非功率网 GND 12mil；3V3 主体 12mil + 6 段 8mil neck')
        self.assertTrue(len(rb['nets_with_8mil_neck']) >= 5, '8mil neck 出现在多个信号网')

    # ---------------- E. DRC ----------------
    def test_e1_connection_and_clearance(self):
        d = self.summary['drc']
        self.assertEqual((d['connection_nets_before'], d['connection_leafs_before']), (72, 358))
        self.assertEqual((d['connection_nets_after'], d['connection_leafs_after']), (16, 56))
        got = {x['net']: x['leaves'] for x in d['open_nets_after']}
        self.assertEqual(got, OPEN_AFTER, '残余 16 网与 Step 2.8 同集（8 skipNets + 8 sealed/半通网）')
        self.assertEqual(len(d['open_nets_after']), 16)
        self.assertEqual(got['GND'], 2, 'GND 已新建 L15 平面铺铜，DRC 仍报 2 叶（叶子计数不因平面铺铜归零，与踩坑 15/16/18 一致）')
        self.assertEqual((d['clearance_leafs_before'], d['clearance_leafs_after']), (5, 5), '不得新增净空违规')
        self.assertEqual(d['clearance_subs_after'], [{'name': 'Device to Prohibited Region', 'n': 3},
                                                     {'name': 'Board Outline to SMD Pad', 'n': 2}])
        names = {x['name'] for x in d['clearance_subs_after']}
        self.assertNotIn('SMD Pad to Track', names)
        self.assertNotIn('Track to Track', names)

    # ---------------- F. 报告一致性 / 边界 ----------------
    def test_f1_report_matches_summary_and_boundaries(self):
        self.assertTrue(self.rep.get('pcbReady'))
        self.assertTrue(self.rep.get('activated'))
        self.assertIs(self.rep.get('saved'), True)
        after = {g['name']: g for g in self.rep['drcAfter']}
        self.assertEqual(after['Connection Error']['subCount'], 16)
        self.assertEqual(after['Clearance Error']['leafCount'], 5)
        before = {g['name']: g for g in self.rep['drcBefore']}
        self.assertEqual(before['Connection Error']['subCount'], 72)
        self.assertEqual(self.rep['countsAfter'], {'lines': 1475, 'vias': 383, 'pours': 2})
        rb = self.rep.get('readback') or {}
        self.assertEqual(rb.get('pours'), self.summary['readback']['pours_after'])
        # 已签核基线 v1.8 工程（ECO-010）PCB 仍为空占位；探针目录无 Gerber/钻孔文件
        self.assertTrue(os.path.isfile(SIGNED_PCB))
        self.assertLess(os.path.getsize(SIGNED_PCB), 1000)
        exts = ('.gbr', '.gtl', '.gbl', '.gts', '.gbs', '.gto', '.gbo', '.gko', '.gm1', '.drl', '.zip')
        hits = []
        for base, _dirs, files in os.walk(OUT):
            for fn in files:
                if fn.lower().endswith(exts) and not fn.lower().endswith('.eprj3'):
                    hits.append(os.path.join(base, fn))
        self.assertEqual(hits, [], '探针目录不得出现 Gerber/钻孔等生产文件: %r' % hits)


if __name__ == '__main__':
    unittest.main()
