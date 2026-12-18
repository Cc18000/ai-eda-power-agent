#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Skill v0.5 单元测试（版本断言 0.5.0 / Skill（v0.5））：规则校验（基线 + 违例注入）、改规格影响面、spec 约束校验、规则回归、SKILL 版本。"""
from __future__ import annotations
import copy, importlib.util, json, re, sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
REPO = SKILL.parents[2]
sys.path.insert(0, str(SKILL / "scripts"))
import rule_check as RC  # noqa: E402
import change_spec as CS  # noqa: E402


def load_params():
    return json.loads((REPO / "tools/calc/out/params.json").read_text(encoding="utf-8"))


class TestSkillMeta(unittest.TestCase):
    def test_rule_count_23_and_skill_version(self):
        p = load_params()
        res = RC.summarize(RC.run_rules(p))
        self.assertEqual(res["total"], 23, "rule_check 应为 23 条规则")
        self.assertEqual(res["passed"], 23)
        md = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertRegex(md, r'(?m)^version:\s*"0\.5\.0"\s*$', "SKILL.md frontmatter 版本应为 0.5.0")
        self.assertIn("Skill（v0.5）", md)
        self.assertNotIn("Skill（v0.2）", md)
        self.assertNotIn("规则（18 项）", (SKILL / "scripts/rule_check.py").read_text(encoding="utf-8"))


class TestRules(unittest.TestCase):
    def setUp(self):
        self.p = load_params()

    def test_baseline_all_pass(self):
        res = RC.summarize(RC.run_rules(self.p))
        self.assertEqual(res["failed"], 0, res["failed_rules"])
        self.assertEqual(res["total"], 23)
        self.assertGreaterEqual(res["total"], 15)

    def test_rule_count_and_mutations_detected(self):
        """对每条易注入规则做一次违例注入，必须被检出（≥10 种不同违例）。"""
        cases = [
            ("T1_dB<=0.25T", "T1_dB_T", 0.40),
            ("T1_sat_margin>=2.0", "T1_sat_margin", 1.2),
            ("Rect_PIV<=0.8*60V", "D_rect_PIV_V", 60.0),
            ("Vbus_max<=C1/1.3", "Vbus_noload_max_V", 30.0),
            ("D5_PIV<=0.7*100V", "Vboost_default", 80.0),
            ("Boost_Dmax<=0.85", "Boost_D_max", 0.92),
            ("Boost_IL_pk<=0.8*L2_Isat", "Boost_IL_pk_A", 2.4),
            ("Buck_Dmax<=0.90", "Buck_D_max", 0.95),
            ("Buck_dIL_max<=0.3*Iout", "Buck_dIL_max_A", 0.45),
            ("OCP in [1.05,1.35]*Iout", "OCP_threshold_A", 0.70),
            ("Vout_FS>=1.15*Vout_max", "Vout_fullscale_V", 50.0),
            ("Iout_FS>=1.05*OCP", "Iout_fullscale_A", 1.10),
            ("Vout_LSB<=20mV", "Vout_lsb_mV", 30.0),
            ("Iout_LSB<=1mA", "Iout_lsb_mA", 2.5),
            ("Buck_ripple<=100mV", "Buck_ripple_esr_mV", 150.0),
            ("eff>=0.70", "efficiency_est", 0.60),
            ("Iin_max<=1.5A", "Iin_calc_max_A", 1.9),
            ("L1_dIL<=1.0A", "L1_dIL_A", 1.3),
        ]
        for rule_name, node, bad in cases:
            q = copy.deepcopy(self.p)
            if node == "Vboost_default":
                q["spec"]["Vboost_default"] = bad
            else:
                q["nodes"][node]["value"] = bad
            rr = {x["rule"]: x for x in RC.run_rules(q)}
            self.assertIn(rule_name, rr)
            self.assertFalse(rr[rule_name]["pass"], f"{rule_name} should fail with {node}={bad}")

    def test_spec_based_rules(self):
        q = copy.deepcopy(self.p)
        q["spec"]["Voutput_max"] = 55.0
        q["spec"]["Vboost_max"] = 90.0
        rr = {x["rule"]: x for x in RC.run_rules(q)}
        self.assertFalse(rr["Vboost_max<=C2/1.3"]["pass"])
        self.assertFalse(rr["Vboost_max<=0.8*100V(MOS)"]["pass"])


class TestChangeSpec(unittest.TestCase):
    def test_vout_36(self):
        base_spec = copy.deepcopy(CS.BASE_SPEC)
        res = CS.run_case({"Vout_max": 36.0}, "ut_vout_36")
        self.assertEqual(res["constraint_errors"], [])
        changed = {r["node"]: r for r in res["changed_nodes"]}
        self.assertIn("Buck_D_max", changed)
        self.assertAlmostEqual(changed["Buck_D_max"]["old"], 0.846154, places=4)
        self.assertAlmostEqual(changed["Buck_D_max"]["new"], 0.553846, places=4)
        self.assertEqual(CS.BASE_SPEC, base_spec, "BASE_SPEC 不得被修改")
        self.assertTrue(res["impacts"]["must"])
        # 规则回归：vout 变体 23/23、无失败项（ECO-005 E5-39 / R2-07）
        self.assertEqual(res["rule_total"], 23)
        self.assertEqual(res["rule_pass"], "23/23")
        self.assertEqual(res["rule_failures"], [])

    def test_iout_05(self):
        res = CS.run_case({"Iout_max": 0.5}, "ut_iout_05")
        self.assertEqual(res["constraint_errors"], [])
        # 包络：12V 仍为 0.5A（Iout 限制），36V 变为 0.5A（原 0.694A）
        env = {e["Vout_V"]: e for e in res["envelope_new"]}
        self.assertAlmostEqual(env[12.0]["I_limit_A"], 0.5, places=6)
        self.assertAlmostEqual(env[36.0]["I_limit_A"], 0.5, places=6)
        self.assertAlmostEqual(env[24.0]["P_max_W"], 12.0, places=3)
        self.assertTrue(res["impacts"]["must"])
        self.assertTrue(res["impacts"]["unchanged"])
        # 规则回归：iout 变体必须显式列出 OCP 窗口失败（1.16A 不在 [0.525,0.675]A）
        self.assertEqual(res["rule_total"], 23)
        self.assertEqual(res["rule_pass"], "22/23")
        self.assertTrue(res["rule_failures"], "iout 变体 rule_failures 必须非空")
        names = [f["rule"] for f in res["rule_failures"]]
        self.assertEqual(names, ["OCP in [1.05,1.35]*Iout"])
        self.assertAlmostEqual(res["rule_failures"][0]["value"], 1.16, places=6)
        # 失败项必须出现在 must 与复验清单中
        self.assertTrue(any("OCP" in m and ("豁免" in m or "ECO" in m) for m in res["impacts"]["must"]))
        self.assertTrue(any("规则回归" in v and "OCP" in v for v in res["verification"]))
        md = (SKILL / "cases/ut_iout_05/impact.md").read_text(encoding="utf-8")
        self.assertIn("规则回归", md)
        self.assertIn("OCP in [1.05,1.35]*Iout", md)
        self.assertIn("必须修复或 ECO 豁免", md)

    def test_constraints(self):
        r1 = CS.run_case({"Vout_max": 70.0}, "ut_bad_vout")
        self.assertTrue(any("Vboost" in e for e in r1["constraint_errors"]))
        r2 = CS.run_case({"Iout_max": 1.5}, "ut_bad_iout")
        self.assertTrue(any("Iout_max" in e for e in r2["constraint_errors"]))
        r3 = CS.run_case({"Vout_min": 0.1}, "ut_bad_vmin")
        self.assertTrue(any("0.5V" in e for e in r3["constraint_errors"]))

    def test_multiple_changes(self):
        res = CS.run_case({"Vout_max": 36.0, "Iout_max": 0.5}, "ut_multi")
        self.assertEqual(res["constraint_errors"], [])
        names = [r["node"] for r in res["changed_nodes"]]
        self.assertIn("Buck_D_max", names)
        # 多变更含 Iout_max 0.5 → OCP 规则仍失败并被列出
        self.assertEqual(res["rule_pass"], "22/23")
        self.assertEqual([f["rule"] for f in res["rule_failures"]], ["OCP in [1.05,1.35]*Iout"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
