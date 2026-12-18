#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""opt_loop.py -- ECO-003 D3/D4 控制环路/Boost 系数优化辅助脚本（可复现）。

用法：
  python tools/sim/opt_loop.py buck [iter]   # 优化 Buck Type III 系数（容差矩阵 + sim_loops 判据）
  python tools/sim/opt_loop.py eval          # 评估当前 out/loop_params.json 在 D3 矩阵上的表现

输出：tools/sim/out/_opt_buck.json（最优参数与指标）；不直接改 loop_params.json。
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np
from scipy import signal, optimize

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim_loops as SL  # noqa: E402

OUT = os.path.join(HERE, "out")

CORNERS = [
    ("nom", 1.0, 1.0, 1.0, 1.0, 1.0),
    ("L-20,C-20,delay+30%", 0.8, 0.8, 1.0, 1.0, 1.3),
    ("L-20,C+20", 0.8, 1.2, 1.0, 1.0, 1.0),
    ("L+20,C-20", 1.2, 0.8, 1.0, 1.0, 1.0),
    ("L+20,C+20,delay+30%", 1.2, 1.2, 1.0, 1.0, 1.3),
    ("ESR+50%", 1.0, 1.0, 1.5, 1.0, 1.0),
    ("RL+50%", 1.0, 1.0, 1.0, 1.5, 1.0),
    ("all worst (L-20,C-20,ESR+50,RL+50,delay+30%)", 0.8, 0.8, 1.5, 1.5, 1.3),
]


def make_grid(n=600, fmin=1.0, fmax=4200.0):
    f = np.logspace(np.log10(fmin), np.log10(fmax), n)
    w = 2 * np.pi * f
    wa = (2.0 / SL.Ts) * np.tan(w * SL.Ts / 2.0)
    return f, w, wa


def plant_matrix(kind, cases, grid, L, C, Rc, RL, Vg_buck=65.0):
    f, w, wa = grid
    z = np.exp(1j * w * SL.Ts)
    rows = []
    for c in cases:
        if kind == "buck":
            A, B, Cc, D = SL.buck_plant_ss(Vg_buck, c["R"], L=L * c["ls"], C=C * c["cs"],
                                           Rc=Rc * c["es"], RL=RL * c["rls"])
        else:
            A, B, Cc, D = SL.boost_plant_ss(c["Vout"], c["Vin"], c["R"], L=L * c["ls"], C=C * c["cs"],
                                            Rc=Rc * c["es"], RL=RL * c["rls"])
        Ad, Bd, Cd, Dd, _ = signal.cont2discrete((A, B, Cc, D), SL.Ts, method="zoh")
        I = np.eye(Ad.shape[0])
        H = np.array([(Cd @ np.linalg.solve(zi * I - Ad, Bd) + Dd)[0, 0] for zi in z])
        rows.append(H * np.exp(-1j * w * SL.Ts * c["dl"]))
    return np.array(rows)


def metrics_from_H(H, f):
    mag = 20 * np.log10(np.abs(H) + 1e-15)
    ph = np.rad2deg(np.unwrap(np.angle(H), axis=-1))
    out = []
    nf = len(f)
    for k in range(H.shape[0]):
        m, p = mag[k], ph[k]
        idx = np.where(np.diff(np.sign(m)) != 0)[0]
        cr = []
        for i in idx:
            t = -m[i] / (m[i + 1] - m[i])
            fc = math.exp(math.log(f[i]) + t * (math.log(f[i + 1]) - math.log(f[i])))
            phc = p[i] + t * (p[i + 1] - p[i])
            cr.append((fc, 180.0 + phc))
        gm = None
        for i in range(nf - 1):
            if (p[i] + 180) * (p[i + 1] + 180) <= 0 and abs(p[i + 1] - p[i]) < 120:
                t = (-180 - p[i]) / (p[i + 1] - p[i])
                gm = -(m[i] + t * (m[i + 1] - m[i]))
                break
        out.append((cr, gm))
    return out


def comp_freq(params, wa):
    wz1, wz2, wp1, wp2 = 2 * np.pi * np.array([params["fz1"], params["fz2"], params["fp1"], params["fp2"]])
    s = 1j * wa
    return params["K"] * ((s + wz1) * (s + wz2) * wp1 * wp2 / (wz1 * wz2)) / (s * (s + wp1) * (s + wp2))


def build_cases_buck():
    cases, tags = [], []
    for R in (0.5, 5.0, 12.0, 25.0, 60.0, 121.0):
        cases.append(dict(R=R, ls=1.0, cs=1.0, es=1.0, rls=1.0, dl=1.0))
        tags.append(("SL", R, "nom"))
    for R in (5.0, 25.0, 121.0):
        for nm, ls, cs, es, rls, dl in CORNERS:
            cases.append(dict(R=R, ls=ls, cs=cs, es=es, rls=rls, dl=dl))
            tags.append(("TOL", R, nm))
    return cases, tags


def vec_to_params(vec):
    fz1 = math.exp(vec[0]); fz2 = fz1 * math.exp(vec[1])
    fp1 = math.exp(vec[2]); fp2 = fp1 * math.exp(vec[3])
    return dict(fz1=fz1, fz2=fz2, fp1=fp1, fp2=fp2, K=math.exp(vec[4]))


def params_to_vec(p):
    return np.array([math.log(p["fz1"]), math.log(p["fz2"] / p["fz1"]), math.log(p["fp1"]),
                     math.log(p["fp2"] / p["fp1"]), math.log(p["K"])])


def eval_buck(vec, grid, plants, tags, strict=True, detail=False):
    f, w, wa = grid
    p = vec_to_params(vec)
    H = plants * comp_freq(p, wa)
    ms = metrics_from_H(H, f)
    # 目标（含裕量）：SL PM>=46 GM>=9; TOL PM>=42 GM>=7 fc 160-440; nom 210-340; 单穿越
    pen = 0.0
    rows = []
    for (kind, R, nm), (cr, gm) in zip(tags, ms):
        pms = [x[1] for x in cr]
        fcs = [x[0] for x in cr]
        gm_ = gm if gm is not None else -20.0
        if kind == "SL":
            if len(cr) == 0:
                pen += 200.0
            if len(cr) > 1:
                pen += 80.0 * (len(cr) - 1)
            if pms:
                pen += 8.0 * max(0.0, 46.0 - min(pms)) ** 1.2
            pen += 8.0 * max(0.0, 9.0 - gm_) ** 1.2
        else:
            if len(cr) == 0:
                pen += 300.0
            if len(cr) > 1:
                pen += 60.0 * (len(cr) - 1)
            if pms:
                pen += 12.0 * max(0.0, 42.0 - min(pms)) ** 1.2
            pen += 12.0 * max(0.0, 7.0 - gm_) ** 1.2
            for fc in fcs:
                if fc < 160 or fc > 440:
                    pen += 30.0 + 0.2 * (160 - fc if fc < 160 else fc - 440)
            if nm == "nom" and R == 25.0 and fcs:
                fc0 = fcs[0]
                if fc0 < 210 or fc0 > 340:
                    pen += 10.0 + 0.15 * (210 - fc0 if fc0 < 210 else fc0 - 340)
        rows.append(dict(kind=kind, R=R, corner=nm, n_cross=len(cr),
                         fc=[round(x[0], 2) for x in cr], pm=[round(x[1], 2) for x in cr],
                         gm=None if gm is None else round(gm, 2)))
    if detail:
        return pen, p, rows
    return pen


def print_best(p, rows):
    print("params", json.dumps(p, ensure_ascii=False))
    for r in rows:
        print(r)


def opt_buck(iters=260, pop=24, seed=20261219):
    L, C, Rc, RL = SL.BUCK["L"], SL.BUCK["C"], SL.BUCK["Rc"], SL.BUCK["RL"]
    cases, tags = build_cases_buck()
    grid = make_grid(520)
    plants = plant_matrix("buck", cases, grid, L, C, Rc, RL)
    bounds = [(math.log(20), math.log(240)),
              (0.005, math.log(5.0)),
              (math.log(1200), math.log(12000)),
              (0.005, math.log(8.0)),
              (math.log(0.5), math.log(600.0))]
    # 热启动（ECO-003 前一版最优）
    seeds = {k: j / len(tags) for j, k in enumerate([])}
    init_pop = None
    grid2 = make_grid(1800, 1.0, 4500.0)
    plants2 = plant_matrix("buck", cases, grid2, L, C, Rc, RL)
    t0 = time.time()

    def obj(vec):
        v = eval_buck(vec, grid, plants, tags)
        if v < 1e-9:
            pen, p, rows = eval_buck(vec, grid2, plants2, tags, detail=True)
            v += 0.001 * pen + 0.0001 * sum(1 for r in rows if r["n_cross"] == 1)
        return v

    res = optimize.differential_evolution(obj, bounds, maxiter=iters, popsize=pop, tol=1e-7,
                                          mutation=(0.4, 1.0), recombination=0.85, seed=seed,
                                          polish=False, workers=1, disp=True)
    best = res.x
    # Nelder-Mead 精修（惩罚函数）
    nm = optimize.minimize(lambda v: obj(np.clip(v, [b[0] for b in bounds], [b[1] for b in bounds])),
                           best, method="Nelder-Mead",
                           options=dict(maxiter=2500, xatol=1e-4, fatol=1e-4, adaptive=True))
    if nm.fun < obj(best):
        best = np.clip(nm.x, [b[0] for b in bounds], [b[1] for b in bounds])
    pen0, p, rows = eval_buck(best, grid2, plants2, tags, detail=True)
    out = dict(params=p, penalty=pen0, rows=rows, elapsed_s=time.time() - t0)
    json.dump(out, open(os.path.join(OUT, "_opt_buck.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("DONE pen", pen0, "params", json.dumps(p, ensure_ascii=False), "elapsed", time.time() - t0)
    return 0


def evaluate_current():
    L, C, Rc, RL = SL.BUCK["L"], SL.BUCK["C"], SL.BUCK["Rc"], SL.BUCK["RL"]
    p = json.load(open(os.path.join(OUT, "loop_params.json"), encoding="utf-8"))["buck"]
    cases, tags = build_cases_buck()
    grid = make_grid(1800, 1.0, 4500.0)
    plants = plant_matrix("buck", cases, grid, L, C, Rc, RL)
    vec = params_to_vec(p)
    pen, pp, rows = eval_buck(vec, grid, plants, tags, detail=True)
    print("penalty", pen, pp)
    for r in rows:
        print(r)
    return 0


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "eval"
    if mode == "buck":
        it = int(sys.argv[2]) if len(sys.argv) > 2 else 260
        raise SystemExit(opt_buck(iters=it))
    raise SystemExit(evaluate_current())
