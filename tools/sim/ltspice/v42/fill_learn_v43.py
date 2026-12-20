#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fill_learn_v43.py - inject measured numbers (data.json) into docs/learn_v43/index.html tokens."""
from __future__ import annotations
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
OUT = REPO / "docs" / "learn_v43"


def main():
    d = json.loads((OUT / "data.json").read_text(encoding="utf-8"))
    dm = d["demo"]
    st = dm["steady"]
    pr = d.get("protection", {})

    tok = {}
    tok["VIN"] = "%.0f" % st["vin"]
    tok["VBUS"] = "%.2f" % st["vbus"]
    tok["VBOOST"] = "%.2f" % st["vboost"]
    tok["VBOOST_PP"] = "%.2f" % st["vboost_pp"]
    tok["VOUTT"] = "%.2f" % st["vout_term"]
    tok["VOUT_PP_MV"] = "%.0f" % (st["vout_term_pp"] * 1e3)
    tok["VOUT_MAX"] = "%.2f" % dm["vout_term_max"]
    tok["OVERSHOOT_MV"] = "%.0f" % dm["vout_term_overshoot_mv"]
    tok["IRSH"] = "%.3f" % st["irsh"]
    tok["EFF"] = "%.1f" % st["eff_pct"]
    tok["T_BST"] = "%.1f" % (dm["t_bst"] * 1e3)
    tok["T_VBO645"] = "%.1f" % (dm["t_vboost_64p5"] * 1e3)
    tok["T_HOFF"] = "%.1f" % (dm["t_hoff"] * 1e3)
    tok["T_BEN"] = "%.1f" % (dm["t_ben"] * 1e3)
    tok["T_VOUT90"] = "%.1f" % (dm["t_vout_90"] * 1e3)
    tok["T_RUN"] = "%.1f" % (dm["t_run"] * 1e3)
    tok["DUTY_BOOST"] = "%.3f" % st["duty_boost"]
    tok["OCP_TH"] = "%.2f" % st["ocp_th"]
    tok["OVP_REF"] = "%.2f" % st["ovp_ref"]

    ocp = pr.get("ocp")
    if ocp and ocp.get("delay_irsh_to_bkin_us") is not None:
        d_bkin = ocp["delay_irsh_to_bkin_us"]
        d_last = ocp.get("delay_irsh_to_lastpwm_us")
        tok["OCP_DELAY"] = "%.2f µs（I(Rsh) 越阈 → BKIN 拉低）" % d_bkin
        tok["OCP_DELAY_MS"] = "%.2f" % (d_bkin / 1000.0)
    sw = pr.get("swovp")
    if sw and sw.get("delay_ms") is not None:
        tok["SWOVP_DELAY_MS"] = "%.2f" % sw["delay_ms"]
    vbo = pr.get("vbo72")
    if vbo and vbo.get("delay_ms") is not None:
        tok["VBO72_DELAY_MS"] = "%.2f" % vbo["delay_ms"]

    p = OUT / "index.html"
    s = p.read_text(encoding="utf-8")
    for k, v in tok.items():
        s = re.sub(r"%%" + re.escape(k) + r"%%", lambda m, v=v: v, s)
    p.write_text(s, encoding="utf-8", newline="\n")
    left = sorted(set(re.findall(r"%%([A-Z0-9_]+)%%", s)))
    print("replaced", len(tok), "tokens; remaining placeholders:", left)
    print("sample:", {k: tok[k] for k in list(tok)[:8]})


if __name__ == "__main__":
    main()
