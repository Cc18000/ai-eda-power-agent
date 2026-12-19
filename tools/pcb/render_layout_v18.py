#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""render_layout_v18.py — 绘制 v1.8 100×100 双面布局图（Top / Bottom；顶视坐标，Bottom 为透视到底面）"""
import json, os, math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
for _f in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/msyhbd.ttc"):
    if os.path.exists(_f):
        try:
            font_manager.fontManager.addfont(_f)
            plt.rcParams["font.sans-serif"] = [font_manager.FontProperties(fname=_f).get_name()]
            break
        except Exception:
            pass
plt.rcParams["axes.unicode_minus"] = False
import matplotlib.patches as mp
from matplotlib.patches import FancyBboxPatch

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'hardware', 'pcb')
P = json.load(open(os.path.join(OUT, 'placement_v18.json'), encoding='utf-8'))
B = P['board']; W, H = B['w_mm'], B['h_mm']
band = P['isolation_band_x_mm']; slot = P['milling_slot_x_mm']; holes = P['holes_mm']; R = P['hole_keepout_r_mm']
ZCOL = {'PRI': '#bed7f5', 'SEC': '#c6e8c8', 'BAND': '#f8d9a8'}

def draw(side):
    fig = plt.figure(figsize=(10.5, 10.8), dpi=170)
    ax = fig.add_axes([0.04, 0.05, 0.92, 0.90])
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.set_aspect('equal'); ax.axis('off')
    # board
    ax.add_patch(mp.Rectangle((0, 0), W, H, fill=False, lw=2.2, ec='#111'))
    ax.add_patch(mp.Rectangle((0.5, 0.5), W - 1, H - 1, fill=False, lw=0.6, ec='#888', ls=(0, (2, 2))))
    # band & slot
    ax.add_patch(mp.Rectangle((band[0], 0), band[1] - band[0], H, fc='#f2f2f2', ec='#999', lw=0.6, hatch='///', alpha=0.85, zorder=0))
    ax.axvline(slot[0], color='#d00', lw=1.0, ls='--'); ax.axvline(slot[1], color='#d00', lw=1.0, ls='--')
    ax.text((slot[0] + slot[1]) / 2, 97.5, 'SLOT', rotation=90, ha='center', va='top', fontsize=6, color='#d00')
    # holes
    for (hx, hy) in holes:
        ax.add_patch(mp.Circle((hx, hy), R, fill=False, ec='#c33', lw=0.9, ls=':'))
        ax.add_patch(mp.Circle((hx, hy), 1.6, fill=False, ec='#111', lw=1.2))
        ax.plot([hx - 2.2, hx + 2.2], [hy, hy], color='#111', lw=0.6); ax.plot([hx, hx], [hy - 2.2, hy + 2.2], color='#111', lw=0.6)
    # items on this side
    items = [it for it in P['items'] if it['side'] == side]
    for it in sorted(items, key=lambda a: (0 if a['des'] == 'U1' else 1, 0)):
        x0, y0, x1, y1 = it['rect']; z = 'BAND' if it['des'] in ('T1', 'PS1', 'U4') else ('PRI' if x1 <= band[0] + 0.01 else 'SEC')
        col = ZCOL[z]
        if side == 'bottom':
            col = {'PRI': '#f7c8d0', 'SEC': '#f6d7b8', 'BAND': '#e8d6f2'}.get(z, '#eee')
        ax.add_patch(mp.Rectangle((x0, y0), x1 - x0, y1 - y0, fc=col, ec='#334', lw=0.8, alpha=0.95, zorder=2))
        # label
        des = it['des']
        fs = 6.2 if (x1 - x0) > 10 and (y1 - y0) > 6 else 4.5
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, des, ha='center', va='center', fontsize=fs, color='#111', zorder=4, clip_on=True)
        if des == 'U1':
            # U1 rot180: strips rows at cy ± 7.62 (horizontal)
            cx, cy = it['x_mm'], it['y_mm']
            ax.add_patch(mp.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec='#0a6', lw=1.2, ls=(0, (3, 2)), zorder=3))
            for sy in (cy - 7.62, cy + 7.62):
                ax.add_patch(mp.Rectangle((cx - 51.31 / 2, sy - 1.52), 51.31, 3.04, fc='#0a6', ec='#063', lw=0.6, alpha=0.75, zorder=3))
            ax.text(cx, cy - 11.0, 'U1: Blue Pill 插座  USB→', ha='center', va='top', fontsize=6.5, color='#063', zorder=5)
        if des == 'T1':
            ax.text((x0 + x1) / 2, y0 + 1.2, 'T1 EE30 (跨隔离带)', ha='center', va='bottom', fontsize=5, color='#643', zorder=5)
        if des in ('PS1', 'U4'):
            ax.text((x0 + x1) / 2, y1 + 0.6, des + ' 跨带', ha='center', va='bottom', fontsize=4.8, color='#643', zorder=5)
    ax.text(2, 101.2, f'100×100 mm 4-layer · {side.upper()} side placement (v1.8 / ECO-010) · 140 parts total (top {sum(1 for i in P["items"] if i["side"]=="top")} / bottom {sum(1 for i in P["items"] if i["side"]=="bottom")})', fontsize=8.5, color='#222', va='bottom')
    ax.text(2, -2.2, ('Top (label side) — coordinates x→right / y→up, mm; red dotted = hole keepout r=4.6; hatch = isolation band X=37.5–43.5, slot 39.5–41.5 (all layers).'
                      if side == 'top' else
                      'Bottom side shown in board XY (looking through from top; EDA bottom is mirrored). Bottom components: L1/L3/C2/C3 vertical stack + left strip + right strip + U1 window 0805.'), fontsize=7.2, color='#444', va='top')
    fig.savefig(os.path.join(OUT, f'layout_v18_{side}.png'), dpi=170, facecolor='white')
    fig.savefig(os.path.join(OUT, f'layout_v18_{side}.svg'), facecolor='white')
    plt.close(fig)

if __name__ == '__main__':
    draw('top'); draw('bottom')
    print('rendered layout_v18_top/bottom .png/.svg')
