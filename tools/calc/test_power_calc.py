#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""power_calc.py 的单元测试（对照 docs/14 详细设计计算书的关键数值）。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from power_calc import Calc, SPEC  # noqa: E402


class TestPowerCalc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = Calc(SPEC)

    def test_duty_deadtime(self):
        self.assertAlmostEqual(self.c.value("D_eff"), 0.948, places=6)

    def test_vbus(self):
        self.assertAlmostEqual(self.c.value("Vbus_noload_nom_V"), 21.65, delta=0.05)
        self.assertAlmostEqual(self.c.value("Vbus_noload_min_V"), 19.76, delta=0.05)
        self.assertLess(self.c.value("Vbus_noload_max_V"), 25.5)

    def test_transformer(self):
        self.assertAlmostEqual(self.c.value("T1_dB_T"), 0.205, delta=0.003)
        self.assertGreater(self.c.value("T1_sat_margin"), 3.0)
        self.assertAlmostEqual(self.c.value("T1_Lm_mH"), 1.2, delta=0.01)
        self.assertAlmostEqual(self.c.value("T1_Im_pk_A"), 0.205, delta=0.01)

    def test_boost(self):
        self.assertAlmostEqual(self.c.value("Boost_D_max"), 0.696, delta=0.003)
        self.assertAlmostEqual(self.c.value("Boost_dIL_A"), 0.275, delta=0.005)
        self.assertAlmostEqual(self.c.value("Boost_IL_pk_A"), 1.5, delta=0.03)
        self.assertAlmostEqual(self.c.value("Boost_RHPZ_Hz"), 2500, delta=120)
        self.assertAlmostEqual(self.c.value("Boost_f0_Hz"), 332, delta=6)

    def test_buck(self):
        self.assertAlmostEqual(self.c.value("Buck_D_max"), 0.846, delta=0.002)
        self.assertAlmostEqual(self.c.value("Buck_dIL_max_A"), 0.148, delta=0.003)
        self.assertAlmostEqual(self.c.value("Buck_f0_Hz"), 219, delta=3)
        self.assertAlmostEqual(self.c.value("Buck_fz_esr_Hz"), 2210, delta=60)
        self.assertLess(self.c.value("Buck_ripple_esr_mV"), 50)

    def test_sampling(self):
        self.assertAlmostEqual(self.c.value("Vout_div_ratio"), 20.608, delta=0.01)
        self.assertAlmostEqual(self.c.value("Vout_lsb_mV"), 16.6, delta=0.1)
        self.assertAlmostEqual(self.c.value("Vboost_fullscale_V"), 73.5, delta=0.2)
        self.assertAlmostEqual(self.c.value("Iout_V_per_A"), 2.5, delta=1e-6)
        self.assertAlmostEqual(self.c.value("Iout_lsb_mA"), 0.322, delta=0.003)
        self.assertAlmostEqual(self.c.value("OCP_threshold_A"), 1.16, delta=0.005)

    def test_loss_efficiency(self):
        self.assertAlmostEqual(self.c.value("P_loss_total_W"), 6.64, delta=0.25)
        self.assertAlmostEqual(self.c.value("efficiency_est"), 0.79, delta=0.02)
        self.assertLess(self.c.value("Iin_calc_max_A"), 1.5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
