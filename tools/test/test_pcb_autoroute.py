# -*- coding: utf-8 -*-
"""
tools/test/test_pcb_autoroute.py — PCB 探针 Step 2.8 产物校验（官方极速自动布线器 ULTRA_FAST 作业模型，真实 EDA CLI 运行）

只读文件（由 tools/eda/main_power/pcb_auto_probe.py 真实跑 EDA CLI 生成）：
  hardware/eda/main_power_pcb/02e_auto_route_report.json、auto_route_summary.json
校验点：
  A. 汇总：status PASS / problems [] / 未产 Gerber / 工程副本不复制回仓库
  B. 引擎配置：startAutoRouting 作业模型 + optimization=2(ULTRA_FAST) + keep + grid pitch 5mil + skipNets 8 个难网；
     启用信号层 1/2/15/16
  C. 作业：completed / progress 100 / partial=False / 日志含「极速引擎布线完成」与写回统计（过孔 186、导线 1231）
  D. 铜几何回读：走线 6→1261（+1255，线宽 10mil×1255 + 既有 12mil×6）、过孔 2→188（+186，全部 Ø12/24）、覆铜 1 块保留；
     4 层均有走线（L1 814 / L2 160 / L15 145 / L16 142，Inner1/Inner2 被当作普通布线层使用）
  E. DRC：Connection Error 72 网/358 叶 → 16 网/56 叶；Clearance Error 5→5 不新增（仍仅 Device to Prohibited Region×3 +
     Board Outline to SMD Pad×2）；残余 16 个未通网络清单（含 8 个 skipNets 必在列）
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
OPEN_AFTER = {'GND': 2, 'PGND': 4, 'VOUT_F': 7, 'BST_A': 3, 'SW_B': 8, 'BST_B': 3, '5V_PRI': 2, '3V3': 2,
              '5V_SEC': 10, 'SEC_B': 3, 'LO_A': 2, 'LO_B': 2, 'PWM_A': 2, 'PWM_B': 2, 'PWM_A_MCU': 2, 'PWM_B_MCU': 2}


def load(path):
    with io.open(path, encoding='utf-8') as f:
        return json.load(f)


class TestPcbAutoRoute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = load(os.path.join(OUT, 'auto_route_summary.json'))
        cls.rep = load(os.path.join(OUT, '02e_auto_route_report.json'))

    # ---------------- A. 汇总 ----------------
    def test_a1_summary_pass(self):
        self.assertEqual(self.summary['status'], 'PASS', self.summary.get('problems'))
        self.assertEqual(self.summary['problems'], [])
        self.assertIs(self.summary['gerber_generated'], False)
        self.assertIs(self.summary['project_copy_in_repo'], False)
        self.assertEqual(self.summary['source_project'], 'hardware/eda/main_power_pcb/MainPower_PCB_probe')

    # ---------------- B. 引擎配置 ----------------
    def test_b1_engine_config(self):
        eng = self.summary['engine']
        self.assertIn('startAutoRouting', eng['api'])
        self.assertEqual(eng['optimization'], 'EPCB_AutoRoutingOptimization.ULTRA_FAST = 2')
        self.assertEqual(eng['existing_primitive_mode'], 'keep')
        cfg = eng['engine_config']
        self.assertEqual(cfg['grid']['pitch'], 5.0)
        self.assertEqual(cfg['skipNets'], SKIP_NETS)
        self.assertEqual([l['id'] for l in eng['signal_layers']], [1, 2, 15, 16])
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

    def test_c2_writeback_log(self):
        j = self.summary['job']
        self.assertEqual(j['writeback_log'], ['info:已写回：过孔 186、导线 1231、新建铺铜 0、重建铺铜 1'])
        self.assertEqual(j['first_pass_open'], [], 'skipNets 后首轮无 open 网络（作业才能进终态）')
        txt = '\n'.join((self.rep.get('logSummary') or {}).get('lines') or [])
        self.assertIn('极速引擎布线完成', txt)
        self.assertIn('极速引擎', txt)

    # ---------------- D. 铜几何回读 ----------------
    def test_d1_counts_and_histograms(self):
        c = self.summary['counts']
        self.assertEqual(c['before'], {'lines': 6, 'vias': 2, 'pours': 1}, 'Step 2.7 结束基线')
        self.assertEqual(c['after'], {'lines': 1261, 'vias': 188, 'pours': 1}, '自动布线后铜图元')
        self.assertEqual((c['lines_added'], c['vias_added']), (1255, 186))
        self.assertEqual((c['nets_with_copper'], c['nets_total'], c['components']), (64, 74, 139))
        rb = self.summary['readback']
        self.assertEqual(rb['layer_hist'], {'L1': 814, 'L2': 160, 'L16': 142, 'L15': 145},
                         '4 层均参与布线（Inner1/Inner2 当普通信号层用）')
        self.assertEqual(rb['width_hist'], {'10': 1255, '12': 6}, '新布铜 10mil×1255 + 既有探针铜 12mil×6')
        self.assertEqual(rb['via_hist'], {'12/24': 188}, '全部 Ø12/24mil（含既有 GND/NRST 2 个）')

    # ---------------- E. DRC ----------------
    def test_e1_connection_errors_drop(self):
        d = self.summary['drc']
        self.assertEqual((d['connection_nets_before'], d['connection_leafs_before']), (72, 358))
        self.assertEqual((d['connection_nets_after'], d['connection_leafs_after']), (16, 56))
        got = {x['net']: x['leaves'] for x in d['open_nets_after']}
        self.assertEqual(got, OPEN_AFTER)
        self.assertEqual(len(d['open_nets_after']), 16)
        # 8 个 skipNets 必然仍在未通清单；已由探针铜布通的 LED10_A / NRST 不在
        self.assertEqual(set(SKIP_NETS) - set(got), set())
        self.assertNotIn('LED10_A', got)
        self.assertNotIn('NRST', got)

    def test_e2_clearance_not_increased(self):
        d = self.summary['drc']
        self.assertEqual((d['clearance_leafs_before'], d['clearance_leafs_after']), (5, 5), '自动布线不得新增净空违规')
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
