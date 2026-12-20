#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""annotate_demo_v43.py - annotated 'how to read the waveform' figure for hardware/sim_v43."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
from raw_read import read_raw  # noqa: E402

SIM = REPO / "hardware" / "sim_v43"
FIG = SIM / "figures"


def setup_font():
    for cand in [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\msyhbd.ttc"]:
        if Path(cand).exists():
            try:
                font_manager.fontManager.addfont(cand)
                plt.rcParams["font.family"] = font_manager.FontProperties(fname=cand).get_name()
                plt.rcParams["axes.unicode_minus"] = False
                return
            except Exception:
                pass
    plt.rcParams["axes.unicode_minus"] = False


def edges(t, v, th=0.5):
    b = (np.asarray(v) > th).astype(int)
    d = np.diff(b)
    rise = np.where(d == 1)[0]
    fall = np.where(d == -1)[0]
    return (t[rise + 1] if len(rise) else np.array([]),
            t[fall + 1] if len(fall) else np.array([]))


def main():
    setup_font()
    FIG.mkdir(exist_ok=True)
    rd = read_raw(str(SIM / "MainPower_v43_demo.raw"), max_points=900000)
    t = rd["t"]; tms = t * 1e3
    N = {n.lower(): i for i, n in enumerate(rd["names"])}

    def C(name):
        k = name.lower()
        return rd["V"][:, N[k] - 1].astype(float) if k in N else None

    tstop = t[-1]
    vbus, vbo, vin = C("V(vbus)"), C("V(vboost)"), C("V(vin_prot)")
    vo, vot = C("V(vout)"), C("V(vout_term)")
    d5, d6 = C("V(m_d5)"), C("V(m_d6)")
    bst, hoff, ben, run, flt = C("V(m_bst)"), C("V(m_hoff)"), C("V(m_ben)"), C("V(m_run)"), C("V(m_flt)")
    il2, il3, irsh = C("I(L2)"), C("I(L3)"), C("I(Rsh)")

    # event times
    t_bst = edges(t, bst)[0]
    t_hoff = edges(t, hoff)[0]
    t_ben = edges(t, ben)[0]
    t_run = edges(t, run)[0]
    t_90 = t[np.where(vo > 0.9 * 12.0)[0][0]]
    t_99 = t[np.where(vo > 0.99 * 12.0)[0][0]]
    t_b65 = t[np.where(vbo > 64.5)[0][0]]
    win = t > tstop - 0.01
    print("events ms: bst=%s hoff=%s ben=%s run=%s vout90=%.2f vout99=%.2f vboost64.5=%.2f" % (
        [round(x * 1e3, 1) for x in t_bst[:1]], [round(x * 1e3, 1) for x in t_hoff[:1]],
        [round(x * 1e3, 1) for x in t_ben[:1]], [round(x * 1e3, 1) for x in t_run[:1]],
        t_90 * 1e3, t_99 * 1e3, t_b65 * 1e3))
    print("steady: vout_term=%.4f vboost=%.3f vbus=%.3f irsh=%.4f il2_max=%.3f il3_max=%.3f" % (
        vot[win].mean(), vbo[win].mean(), vbus[win].mean(), irsh[win].mean(), il2.max(), il3.max()))

    fig, axes = plt.subplots(5, 1, figsize=(12.5, 13.5), sharex=True,
                             gridspec_kw={"height_ratios": [1.35, 1.35, 1.0, 1.0, 1.1]})
    markers = [(0.0, "① 反激软启\nVbus→21.2 V"), (t_bo := float(t_b65), "② Boost 软启\nVboost→65 V @ %.0f ms" % (t_b65 * 1e3)),
               (float(t_hoff[0]) if len(t_hoff) else 0, "③ 交接 %.0f ms" % ((t_hoff[0] if len(t_hoff) else 0) * 1e3)),
               (float(t_ben[0]) if len(t_ben) else 0, "④ Buck 软启\nVout→12 V @ %.0f ms" % (t_99 * 1e3)),
               (float(t_run[0]) if len(t_run) else 0, "⑤ RUN")]
    # panel 1: Vboost / Vbus / Vin
    ax = axes[0]
    ax.plot(tms, vbo, color="tab:orange", lw=1.4, label="V(vboost)  Boost 母线")
    ax.plot(tms, vbus, color="tab:blue", lw=1.2, label="V(vbus)  反激输出")
    ax.plot(tms, vin, color="tab:purple", lw=1.0, ls="--", label="V(vin_prot)  输入 24 V")
    ax.axhline(65, color="gray", ls=":", lw=.8); ax.axhline(21.5, color="gray", ls=":", lw=.8)
    ax.text(tstop * 1e3 * 0.985, 65.8, "Boost 目标 65 V", ha="right", fontsize=8, color="gray")
    ax.set_ylim(-2, 82); ax.set_ylabel("电压 (V)")
    ax.set_title("MainPower v4.3 整机仿真：24 V 输入 → 12 V / 0.98 A 冷启全过程（横轴 = 时间 ms）", fontsize=12)
    ax.legend(loc="center right", fontsize=8, ncol=1)
    ax.grid(alpha=.25)

    # panel 2: Vout
    ax = axes[1]
    ax.plot(tms, vo, color="tab:red", lw=1.3, label="V(vout)  F2 前（含 PTC 补偿 ≈12.1 V）")
    ax.plot(tms, vot, color="tab:green", lw=1.6, label="V(vout_term)  J2 输出端（目标 12 V）")
    ax.axhline(12, color="gray", ls=":", lw=.9)
    ax.set_ylim(-0.5, 13.8); ax.set_ylabel("电压 (V)")
    ax.legend(loc="center right", fontsize=8)
    ax.grid(alpha=.25)
    ax.annotate("90%% @ %.1f ms\n99%% @ %.1f ms" % (t_90 * 1e3, t_99 * 1e3), xy=(t_99 * 1e3, 12),
                xytext=(t_99 * 1e3 - 70, 7.0), fontsize=8, color="tab:green",
                arrowprops=dict(arrowstyle="->", color="tab:green", lw=.8))

    # panel 3: duties
    ax = axes[2]
    ax.plot(tms, d5, color="tab:orange", lw=1.2, label="m_d5  Boost 占空比（稳≈0.67）")
    ax.plot(tms, d6, color="tab:green", lw=1.2, label="m_d6  Buck 占空比（稳≈0.185）")
    ax.set_ylim(-0.03, 0.82); ax.set_ylabel("占空比 (V)")
    ax.legend(loc="upper left", fontsize=8); ax.grid(alpha=.25)

    # panel 4: state flags
    ax = axes[3]
    for v, c, lab in ((bst, "tab:red", "m_bst"), (hoff, "tab:purple", "m_hoff"), (ben, "tab:blue", "m_ben"),
                      (run, "tab:green", "m_run"), (flt, "black", "m_flt")):
        ax.plot(tms, v, lw=1.2 if lab != "m_flt" else 1.0, color=c, label=lab)
    ax.set_ylim(-0.15, 1.25); ax.set_ylabel("状态 (0/1)")
    ax.legend(loc="lower right", ncol=5, fontsize=8); ax.grid(alpha=.25)

    # panel 5: currents
    ax = axes[4]
    ax.plot(tms, il2, color="tab:orange", lw=.8, label="I(L2)  Boost 电感")
    ax.plot(tms, il3, color="tab:green", lw=.7, label="I(L3)  Buck 电感")
    ax.plot(tms, irsh, color="tab:red", lw=1.0, label="I(Rsh)  输出电流")
    ax.set_ylim(-0.1, 1.35); ax.set_ylabel("电流 (A)"); ax.set_xlabel("时间 (ms)")
    ax.legend(loc="upper left", ncol=3, fontsize=8); ax.grid(alpha=.25)

    # phase shading & markers across all axes
    spans = [(0, float(t_bst[0]) if len(t_bst) else 0.022, "#f2f2f2", "① 反激/辅源"),
             (float(t_bst[0]) if len(t_bst) else 0.022, t_bo, "#fff4e0", "② Boost 软启 0.4 V/ms"),
             (t_bo, float(t_hoff[0]), "#fff8ec", "②b 稳 65V/计时"),
             (float(t_hoff[0]), float(t_ben[0]), "#eef7ee", "③"),
             (float(t_ben[0]), float(t_run[0]), "#e8f0ff", "④ Buck 软启 0.5 V/ms"),
             (float(t_run[0]), tstop, "#f5f0ff", "⑤ RUN 稳态")]
    for ax in axes:
        for x0, x1, col, lab in spans:
            if x1 > x0:
                ax.axvspan(x0 * 1e3, x1 * 1e3, color=col, alpha=.55, zorder=0)
        for xt in [t_b65 * 1e3, t_hoff[0] * 1e3, t_ben[0] * 1e3, t_run[0] * 1e3]:
            ax.axvline(xt, color="gray", ls="--", lw=.6, alpha=.7)
    # phase labels on top axis
    ax = axes[0]
    for x0, x1, col, lab in spans:
        ax.text((x0 + x1) / 2 * 1e3, 77.5, lab, ha="center", va="center", fontsize=8, color="#333333")
    axes[-1].set_xlim(0, tstop * 1e3)
    for ax in axes:
        ax.set_xlim(0, min(300, tstop * 1e3))
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    out = FIG / "00_phases_annotated.png"
    fig.savefig(out, dpi=130); plt.close(fig)
    print("saved", out)


if __name__ == "__main__":
    main()
