#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""plot_demo_v43.py - render key waveforms of hardware/sim_v43/MainPower_v43_demo.raw to PNG figures."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
from raw_read import read_raw  # noqa: E402

SIM = REPO / "hardware" / "sim_v43"
FIG = SIM / "figures"


def main():
    FIG.mkdir(exist_ok=True)
    rd = read_raw(str(SIM / "MainPower_v43_demo.raw"), max_points=800000)
    t_ms = rd["t"] * 1e3
    N = {n.lower(): i for i, n in enumerate(rd["names"])}

    def C(name):
        key = name.lower()
        if key not in N:
            return None
        return rd["V"][:, N[key] - 1].astype(float)

    # 1) startup overview
    fig, axes = plt.subplots(4, 1, figsize=(11, 11), sharex=True)
    ax = axes[0]
    for nm, lab in (("V(vin)", "VIN"), ("V(vbus)", "VBUS"), ("V(vboost)", "VBOOST")):
        v = C(nm)
        if v is not None:
            ax.plot(t_ms, v, label=lab, lw=1.2)
    ax.set_ylabel("V"); ax.legend(loc="upper left", ncol=3); ax.grid(alpha=.3)
    ax.set_title("MainPower_v43_demo  24V in -> 12V/1A cold start (whole-circuit LTspice)")
    ax = axes[1]
    for nm, lab in (("V(vout_term)", "VOUT_TERM"), ("V(vout)", "VOUT")):
        v = C(nm)
        if v is not None:
            ax.plot(t_ms, v, label=lab, lw=1.4)
    ax.axhline(12, color="gray", ls="--", lw=.8)
    ax.set_ylabel("V"); ax.legend(loc="lower right"); ax.grid(alpha=.3)
    ax = axes[2]
    for nm, lab in (("V(m_d5)", "Boost duty m_d5"), ("V(m_d6)", "Buck duty m_d6")):
        v = C(nm)
        if v is not None:
            ax.plot(t_ms, v, label=lab, lw=1.1)
    ax.set_ylabel("duty"); ax.legend(loc="upper left"); ax.grid(alpha=.3); ax.set_ylim(-0.02, 1.0)
    ax = axes[3]
    for nm, lab in (("V(m_bst)", "bst"), ("V(m_hoff)", "handoff"), ("V(m_ben)", "buck_en"), ("V(m_run)", "run"), ("V(m_flt)", "FLT")):
        v = C(nm)
        if v is not None:
            ax.plot(t_ms, v, label=lab, lw=1.0)
    ax.set_ylabel("logic"); ax.set_xlabel("time (ms)"); ax.legend(loc="lower right", ncol=5); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(FIG / "01_startup_overview.png", dpi=130); plt.close(fig)

    # 2) protections / sense
    fig, axes = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
    for ax, items, ttl in (
        (axes[0], (("V(bkin)", "BKIN"), ("V(ocp_th)", "OCP_TH"), ("V(ovp_ref)", "OVP_REF")), "protection comparator nodes"),
        (axes[1], (("V(iout_adc)", "IOUT_ADC"), ("V(vout_adc)", "VOUT_ADC"), ("V(vbus_adc)", "VBUS_ADC"), ("V(vboost_adc)", "VBOOST_ADC")), "ADC channels"),
        (axes[2], (("V(fb_ref)", "FB_REF"), ("V(opto_k)", "OPTO_K"), ("V(uc_comp)", "UC_COMP")), "flyback feedback"),
    ):
        for nm, lab in items:
            v = C(nm)
            if v is not None:
                ax.plot(t_ms, v, label=lab, lw=1.1)
        ax.set_title(ttl); ax.legend(loc="upper right", ncol=4); ax.grid(alpha=.3)
    axes[2].set_xlabel("time (ms)")
    fig.tight_layout(); fig.savefig(FIG / "02_sense_protection.png", dpi=130); plt.close(fig)

    # 3) switching detail in steady state (last 1 ms window ending at 0.4195 s? use 0.300-0.301)
    for t0, tag in ((0.2975, "steady"), (0.235, "startup")):
        if rd["t"][-1] < t0 + 0.002:
            continue
        m = (rd["t"] > t0) & (rd["t"] < t0 + 0.001)
        fig, axes = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
        for ax, items, ttl in (
            (axes[0], (("V(sw_fly)", "SW_FLY"), ("V(sw_boost)", "SW_BOOST"), ("V(sw_buck)", "SW_BUCK")), "switch nodes"),
            (axes[1], (("V(g5)", "G5"), ("V(g6)", "G6"), ("V(gate_fly)", "GATE_FLY")), "gates"),
            (axes[2], (("I(L2)", "I(L2)"), ("I(L3)", "I(L3)"), ("I(Rsh)", "I(Rsh)")), "inductor / output currents"),
        ):
            for nm, lab in items:
                v = C(nm)
                if v is not None:
                    ax.plot((rd["t"][m] - t0) * 1e6, v[m], label=lab, lw=.9)
            ax.set_title(ttl); ax.legend(loc="upper right", ncol=3); ax.grid(alpha=.3)
        axes[2].set_xlabel("time from %.0f ms (us)" % (t0 * 1e3))
        fig.tight_layout(); fig.savefig(FIG / ("03_switching_%s.png" % tag), dpi=130); plt.close(fig)

    print("figures written to", FIG)


if __name__ == "__main__":
    main()
