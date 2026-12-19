#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""render_layout_v51.py — 绘制 v5.1（原理图 v4.2，129 件，隔离域纠正版）100×100 双面布局图（Top / Bottom；顶视坐标，Bottom 为透视到底面）"""
import json, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
for _f in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/msyhbd.ttc"):
    if os.path.exists(_f):
        try:
            font_manager.fontManager.addfont(_f); plt.rcParams["font.sans-serif"] = [font_manager.FontProperties(fname=_f).get_name()]; break
        except Exception: pass
plt.rcParams["axes.unicode_minus"] = False
import matplotlib.patches as mp
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'hardware', 'pcb')
P = json.load(open(os.path.join(OUT, 'placement_v51.json'), encoding='utf-8'))
B = P['board']; W, H = B['w_mm'], B['h_mm']
band = P['isolation_band_x_mm']; holes = P['holes_mm']; R = P['hole_keepout_r_mm']
CROSS = set(P.get('crossers') or ['T1', 'PS1', 'U4'])
MOVED = set((P.get('exceptions') or {}).get('moved_to_bottom') or [])
ZCOL = {'PRI': '#bed7f5', 'SEC': '#c6e8c8', 'BAND': '#f8d9a8'}

def draw(side):
    fig = plt.figure(figsize=(10.5, 10.8), dpi=170)
    ax = fig.add_axes([0.04, 0.05, 0.92, 0.90])
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.set_aspect('equal'); ax.axis('off')
    ax.add_patch(mp.Rectangle((0, 0), W, H, fill=False, lw=2.2, ec='#111'))
    ax.add_patch(mp.Rectangle((0.5, 0.5), W - 1, H - 1, fill=False, lw=0.6, ec='#888', ls=(0, (2, 2))))
    ax.add_patch(mp.Rectangle((band[0], 0), band[1] - band[0], H, fc='#f2f2f2', ec='#999', lw=0.6, hatch='///', alpha=0.85, zorder=0))
    ax.text((band[0] + band[1]) / 2, 97.6, '6mm ISO BAND X37.5-43.5 (no copper, all layers, no slot)', rotation=90, ha='center', va='top', fontsize=5.2, color='#666')
    for (hx, hy) in holes:
        ax.add_patch(mp.Circle((hx, hy), R, fill=False, ec='#c33', lw=0.9, ls=':'))
        ax.add_patch(mp.Circle((hx, hy), 1.6, fill=False, ec='#111', lw=1.2))
        ax.plot([hx - 2.2, hx + 2.2], [hy, hy], color='#111', lw=0.6); ax.plot([hx, hx], [hy - 2.2, hy + 2.2], color='#111', lw=0.6)
    items = [it for it in P['items'] if it['side'] == side]
    for it in sorted(items, key=lambda a: (0 if a['des'] in CROSS else (1 if a.get('role') == 'bottom-exception' else 2))):
        x0, y0, x1, y1 = it['rect']; des = it['des']
        if side == 'bottom':
            col = {'PRI': '#f7c8d0', 'SEC': '#f6d7b8'}.get('PRI' if it['x_mm'] < 40.5 else 'SEC', '#eee')
            if des in MOVED: col = '#d9c2f0'
            if des in CROSS: col = '#e8d6f2'
        else:
            z = 'BAND' if des in CROSS else ('PRI' if x1 <= band[0] + 0.01 else 'SEC')
            col = ZCOL[z]
        ax.add_patch(mp.Rectangle((x0, y0), x1 - x0, y1 - y0, fc=col, ec='#334', lw=0.8, alpha=0.95, zorder=2))
        fs = 6.0 if (x1 - x0) > 9 and (y1 - y0) > 4.5 else 4.2
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, des, ha='center', va='center', fontsize=fs, color='#111', zorder=4, clip_on=True)
        if des in CROSS:
            ax.text((x0 + x1) / 2, y1 + 0.5, des + ' 跨带', ha='center', va='bottom', fontsize=4.6, color='#643', zorder=5)
    n_t = sum(1 for i in P['items'] if i['side'] == 'top'); n_b = len(P['items']) - n_t
    ax.text(2, 101.2, f'100×100 mm 4-layer · {side.upper()} side placement (v5.1 / schematic v4.2, 129 parts: top {n_t} / bottom {n_b})', fontsize=8.4, color='#222', va='bottom')
    if side == 'top':
        note = ('Top = all non-0603 parts except 22 small SMD on bottom; crossers T1 / PS1 / U4 (opto) bridge the 6mm band; red dotted = hole keepout r=4.6; '
                'hatch = isolation band X=37.5–43.5 (rules 5/6/7/8, no slot). U1 Blue Pill rot180 (USB→right). T1 pads 29.3–30.9 / 44.4–45.9; PS1 pin4 in band (unavoidable, pitch 5.08).')
    else:
        note = ('Bottom side shown in board XY (looking through from top; EDA bottom is mirrored); PRI-parts left / SEC-parts right of band. Bottom = 64× 0603 R/C + 22× small SMD (E1 exception, purple: U11 U8 U7 U6 U3 R_BIAS C3D D10 D11 D1 D2 D5 D6 D14 R4 R5 Rsh L4 F2 C1 C_RECP L1). '
                'All bottom pads avoid top THT/SMD pads & holes (real pad clearance ≥0.4mm, actual min 0.60mm).')
    ax.text(2, -2.0, note, fontsize=6.6, color='#444', va='top', wrap=True)
    fig.savefig(os.path.join(OUT, f'layout_v51_{side}.png'), dpi=170, facecolor='white')
    fig.savefig(os.path.join(OUT, f'layout_v51_{side}.svg'), facecolor='white')
    plt.close(fig)

if __name__ == '__main__':
    draw('top'); draw('bottom'); print('rendered layout_v51_top/bottom .png/.svg')
