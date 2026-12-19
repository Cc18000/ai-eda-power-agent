#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
tools/eda/main_power/pcb_dir_probe.py — PCB 探针 Step 2.10：极速引擎「层方向偏好 layers[].dir + 偏置 bias」量化探针
（嘉立创 EDA CLI，真实执行，不产 Gerber，不改已签核 v1.6/v1.7 工程）

背景（接 Step 2.9）：Step 2.9 在 engineConfig.layers 里写了 dir H/V/H + plane L15 + classes 线宽档，但没单独量测 `dir`
到底有没有生效。本探针在同一基线（Step 2.7 结束副本：139 件 / 74 网 / 4 层 / 180×120 草案 / 粗摆 / 机械要素 /
LED10_A+NRST 探针铜 / 底层 GND 覆铜）上，固定 Step 2.9 其余配置（pitch 5 / plane L15 GND / PWR_WIDE+SIG_DEFAULT /
skipNets 8 难网），只改 layers[].dir / bias，做三组对照：

  baseline_hvh : 1=signal dir H / 2=signal dir V / 15=plane GND / 16=signal dir H（= Step 2.9 配置，复现性对照）
  nodir        : 1/2/16 = signal 无 dir（无方向偏好）；15=plane GND
  hvh_bias15   : 同 baseline 但在 signal 层加 bias=1.5（加强方向偏置；引擎默认 bias=0.45）

每组建新副本工程（工作区 MainPower_PCB_dir_<name>，布线后副本不复制回仓库、脚本结束删除），启动
pcb_Document.startAutoRouting(ULTRA_FAST, existingPrimitiveMode=keep)，轮询到终态后落盘回读：
  - 铜图元计数（lines / vias / pours）、层直方图、线宽直方图、过孔直方图、铺铜清单
  - **取向统计 orient**：每条走线按 |dx|、|dy| 判为 H（水平）/ V（垂直）/ D（斜线），统计段数与长度（mil）
  - DRC 前后（Connection Error / Clearance Error 组名与叶子）

量测结论（三组作业均 ~8–10 s completed（jobMs 7.6/7.9/10.2 s）、确定性）：
  - dir 生效：baseline（H/V/H）L1 长度 52.8% 水平、L2 63.4% 垂直；去掉 dir 后两层 H/V 都回落到 22–33%（近各向同性）；
    加 bias=1.5 后 L1 水平 89.2%、L2 垂直 95.4%（其余为斜线 D，反向仅 0.2–1.7%）
  - bias 是"软偏好"不是硬约束：1.5 档仍保留斜线 D（L1 9.1% / L2 4.4%），并未硬性禁止反向或斜线
  - 代价/收益：强偏好把过孔 383→341（−42）但总铜长 275126→301673 mil（+9.6%）；无偏好过孔 372 / 总长 275447 mil
  - DRC 三组一致：Connection 72 网/358 叶 → 16 网/56 叶（残余 16 网同 Step 2.8/2.9）、Clearance 5→5 不新增；铺铜均为
    既有 PROBE_GND_POUR + 自动新建 AUTO_GND_L15
  - 探索边界（不入探针断言，记 docs/21 §11 踩坑 24）：同配置把 grid.pitch 调到 4 / 3 且不再 skip 8 难网 →
    首轮 open 网更多（pitch 4 出现 VBOOST_DIV/PWM_BOOST/DRV_BOOST/VIN_PROT/T1_P/RECT_P 等 11 网 open；pitch 3 首轮 140 s 未完），
    路径搜索不收敛 → pitch 5 是当前板模型下的最优档

用法：python tools/eda/main_power/pcb_dir_probe.py [--cli <lceda-pro>] [--workdir D:/work/YJ/Lceda_Pro/projects] [--only name]
"""
import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
WORKDIR = 'D:/work/YJ/Lceda_Pro/projects'
SRC_PROBE = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb', 'MainPower_PCB_probe')
OUT_DIR = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb')
VERIFY = os.path.join(ROOT, 'hardware', 'eda', 'main_power', 'verify_main.json')
PLANE_SUMMARY = os.path.join(OUT_DIR, 'plane_class_summary.json')
TMP = os.path.join(ROOT, '.workbuddy', 'overnight', 'tmp_pcb', 'dir_probe')
JS_TPL = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_210_dir_pref.tmpl.js')

SKIP_NETS = ['BST_B', 'BST_A', 'LO_A', 'LO_B', 'SW_B', 'SEC_B', 'VOUT_F', '5V_SEC']
PWR_WIDE_NETS = ['VIN', 'VIN_F', 'SW_A', 'SEC_A', 'SEC_B', 'VOUT', 'VOUT_F', 'VOUT_TERM',
                 '12V_PRI', '12V_RAW', '5V_PRI', '5V_SEC']

LAYERS_BASE = [
    {'id': 1, 'use': 'signal', 'dir': 'H'},
    {'id': 2, 'use': 'signal', 'dir': 'V'},
    {'id': 15, 'use': 'plane', 'net': 'GND'},
    {'id': 16, 'use': 'signal', 'dir': 'H'},
]
LAYERS_NODIR = [
    {'id': 1, 'use': 'signal'},
    {'id': 2, 'use': 'signal'},
    {'id': 15, 'use': 'plane', 'net': 'GND'},
    {'id': 16, 'use': 'signal'},
]
LAYERS_BIAS15 = [
    {'id': 1, 'use': 'signal', 'dir': 'H', 'bias': 1.5},
    {'id': 2, 'use': 'signal', 'dir': 'V', 'bias': 1.5},
    {'id': 15, 'use': 'plane', 'net': 'GND'},
    {'id': 16, 'use': 'signal', 'dir': 'H', 'bias': 1.5},
]
CLASSES = [
    {'name': 'PWR_WIDE', 'nets': PWR_WIDE_NETS, 'width': 30, 'neck': 12, 'widths': [30, 20, 12],
     'priority': 30, 'layers': [1, 2]},
    {'name': 'SIG_DEFAULT', 'nets': ['*'], 'width': 12, 'neck': 8, 'priority': 10, 'layers': [1, 2]},
]

VARIANTS = [
    ('baseline_hvh', LAYERS_BASE, 'H/V/H 方向偏好，bias 默认 0.45（= Step 2.9 配置，复现性对照）'),
    ('nodir', LAYERS_NODIR, '无 dir：三层 signal 均无方向偏好'),
    ('hvh_bias15', LAYERS_BIAS15, 'H/V/H + bias=1.5（加强方向偏置）'),
]

# 实测期望（2026-12-19 首次运行；确定性：三组各自独立副本、同引擎/同输入）
EXPECT = {
    'baseline_hvh': {
        'after': {'lines': 1475, 'vias': 383, 'pours': 2},
        'layer': {'L1': 996, 'L2': 479},
        'width': {'8': 35, '12': 1254, '20': 21, '30': 165},
        'via': {'12/24': 383},
        'orient_n': {'L1': {'H': 304, 'V': 121, 'D': 571}, 'L2': {'H': 52, 'V': 180, 'D': 247}},
        'writeback': '已写回：过孔 381、导线 1447、新建铺铜 1、重建铺铜 2',
    },
    'nodir': {
        'after': {'lines': 1555, 'vias': 372, 'pours': 2},
        'layer': {'L1': 1031, 'L2': 524},
        'width': {'8': 32, '12': 1343, '20': 13, '30': 167},
        'via': {'12/24': 372},
        'orient_n': {'L1': {'H': 228, 'V': 210, 'D': 593}, 'L2': {'H': 124, 'V': 131, 'D': 269}},
        'writeback': '已写回：过孔 370、导线 1525、新建铺铜 1、重建铺铜 2',
    },
    'hvh_bias15': {
        'after': {'lines': 1200, 'vias': 341, 'pours': 2},
        'layer': {'L1': 827, 'L2': 373},
        'width': {'8': 22, '12': 1005, '20': 20, '30': 153},
        'via': {'12/24': 341},
        'orient_n': {'L1': {'H': 341, 'V': 66, 'D': 420}, 'L2': {'H': 12, 'V': 225, 'D': 136}},
        'writeback': '已写回：过孔 339、导线 1144、新建铺铜 1、重建铺铜 2',
    },
}
EXPECT_COUNTS_BEFORE = {'lines': 6, 'vias': 2, 'pours': 1}
EXPECT_DRC_BEFORE = {'connection_nets': 72, 'connection_leafs': 358, 'clearance_leafs': 5}
EXPECT_DRC_AFTER = {'connection_nets': 16, 'connection_leafs': 56, 'clearance_leafs': 5}
EXPECT_POURS_AFTER = [
    {'layer': 2, 'net': 'GND', 'name': 'PROBE_GND_POUR', 'method': 'solid'},
    {'layer': 15, 'net': 'GND', 'name': 'AUTO_GND_L15', 'method': 'solid'},
]

cli_global = CLI


def load_json(p):
    with io.open(p, encoding='utf-8') as f:
        return json.load(f)


def write_json(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(obj, ensure_ascii=False, indent=1) + '\n')


def run_cli(cli, args, timeout=120):
    return subprocess.run([cli] + args, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)


def parse_cli_json(txt):
    i = txt.find('{"ok"')
    if i < 0:
        return None
    try:
        return json.loads(txt[i:])
    except Exception:
        j = txt.rfind('}')
        try:
            return json.loads(txt[i:j + 1])
        except Exception:
            return None


def list_sessions(cli):
    j = parse_cli_json(run_cli(cli, ['session', 'list'], 60).stdout)
    return (j or {}).get('value') or []


def close_stale_sessions(cli, proj_path):
    norm = proj_path.replace('\\', '/').lower()
    for s in list_sessions(cli):
        if s.get('status') == 'alive' and (s.get('path') or '').replace('\\', '/').lower() == norm:
            run_cli(cli, ['session', 'close', s['sessionId']], 60)


def open_project(cli, proj_path):
    r = run_cli(cli, ['open', '--path', proj_path, '--headless', 'true'], 120)
    j = parse_cli_json(r.stdout)
    if not j or not j.get('ok') or not (j.get('value') or {}).get('sessionId'):
        raise RuntimeError('open failed: %s\n%s' % (r.stdout[-800:], r.stderr[-400:]))
    return j['value']['sessionId']


def invoke_js(session, js_path, timeout_s):
    r = run_cli(cli_global, ['invoke', '--session', session, '--code-file', js_path, '--timeout', str(int(timeout_s))],
                timeout_s / 1000.0 + 120)
    j = parse_cli_json(r.stdout)
    if not j:
        raise RuntimeError('invoke no json for %s:\n%s\n%s' % (os.path.basename(js_path), r.stdout[-1200:], r.stderr[-600:]))
    if not j.get('ok'):
        raise RuntimeError('invoke error for %s: %s' % (os.path.basename(js_path), json.dumps(j.get('error'), ensure_ascii=False)[:800]))
    return j.get('value')


def _rmtree(p):
    """删除本脚本自己生成的工程副本目录（可再生）；某些环境拦截 shutil.rmtree 时逐文件回退。"""
    if not os.path.isdir(p):
        return
    try:
        shutil.rmtree(p)
        return
    except OSError:
        pass
    for base, dirs, files in os.walk(p, topdown=False):
        for fn in files:
            try:
                os.remove(os.path.join(base, fn))
            except OSError:
                pass
        for dn in dirs:
            try:
                os.rmdir(os.path.join(base, dn))
            except OSError:
                pass
    try:
        os.rmdir(p)
    except OSError:
        pass


def prepare_project(workdir, cli, proj):
    target = os.path.join(workdir, proj)
    eprj = os.path.join(target, proj + '.eprj3')
    if os.path.isdir(target):
        close_stale_sessions(cli, eprj)
        _rmtree(target)
    if os.path.isdir(target):
        run_cli(cli, ['stop'], 60)
        time.sleep(3)
        _rmtree(target)
    if os.path.isdir(target):
        raise RuntimeError('cannot clean old dir probe project: %s' % target)
    if not os.path.isdir(SRC_PROBE):
        raise RuntimeError('probe project copy missing (run pcb_probe.py first): %s' % SRC_PROBE)
    shutil.copytree(SRC_PROBE, target)
    old = os.path.join(target, 'MainPower_PCB_probe.eprj3')
    if os.path.isfile(old):
        os.rename(old, eprj)
    p = load_json(eprj)
    p['name'] = proj
    with io.open(eprj, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(p, ensure_ascii=False, indent=2))
    return target, eprj


def _drc(d):
    return {g.get('name'): g for g in (d or [])}


def make_cfg(layers):
    return {
        'optimization': 2,
        'existingPrimitiveMode': 'keep',
        'wait_s': 120,
        'poll_ms': 1000,
        'engineConfig': {
            'grid': {'pitch': 5.0},
            'layers': layers,
            'classes': CLASSES,
            'skipNets': SKIP_NETS,
        },
    }


def orient_share(orient):
    """orient 回读 {L: {H/V/D:{n,len}}} → 长度占比（%）"""
    out = {}
    for L in sorted(orient or {}):
        d = orient[L]
        tot = sum(d[k]['len'] for k in ('H', 'V', 'D')) or 1.0
        out[L] = {'H': round(100.0 * d['H']['len'] / tot, 1), 'V': round(100.0 * d['V']['len'] / tot, 1),
                  'D': round(100.0 * d['D']['len'] / tot, 1), 'len_total': round(tot, 1)}
    return out


def run_variant(cli, workdir, name, layers, tpl, exp_nets, exp_comps, problems):
    proj = 'MainPower_PCB_dir_' + name
    target, eprj = prepare_project(workdir, cli, proj)
    close_stale_sessions(cli, eprj)
    sid = open_project(cli, eprj)
    print('[pcb_dir_probe] %s session: %s' % (name, sid))
    rep = None
    try:
        cfg = make_cfg(layers)
        if '/*__CFG__*/null' not in tpl:
            raise RuntimeError('dir_pref template placeholder missing')
        js = tpl.replace('/*__CFG__*/null', json.dumps(cfg, ensure_ascii=False))
        js_path = os.path.join(TMP, 'pcb_210_%s_run.js' % name)
        with io.open(js_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(js)
        rep = invoke_js(sid, js_path, (cfg['wait_s'] + 90) * 1000)
    finally:
        try:
            run_cli(cli, ['session', 'close', sid], 60)
        finally:
            _rmtree(target)
    write_json(os.path.join(OUT_DIR, '02g_dir_pref_%s_report.json' % name), rep)

    fs = rep.get('finalStatus') or {}
    print('[pcb_dir_probe] %s job: state=%s progress=%s jobMs=%s err=%s' % (name, fs.get('state'), fs.get('progress'), rep.get('jobMs'), rep.get('jobErr')))
    print('[pcb_dir_probe] %s counts: %s -> %s' % (name, rep.get('countsBefore'), rep.get('countsAfter')))
    if rep.get('error'):
        problems.append('%s script error: %s' % (name, rep.get('error')))
    if rep.get('pcbReady') is not True or rep.get('activated') is not True:
        problems.append('%s pcb doc not ready/activated' % name)
    if rep.get('jobErr'):
        problems.append('%s startAutoRouting error: %s' % (name, rep.get('jobErr')))
    if fs.get('state') != 'completed':
        problems.append('%s autoroute job state %r != completed' % (name, fs.get('state')))
    if fs.get('partial') is True:
        problems.append('%s job partial=true (geometry not committed)' % name)
    if rep.get('saved') is not True:
        problems.append('%s save != true' % name)
    if rep.get('countsBefore') != EXPECT_COUNTS_BEFORE:
        problems.append('%s countsBefore %s != %s' % (name, rep.get('countsBefore'), EXPECT_COUNTS_BEFORE))

    db, da = _drc(rep.get('drcBefore')), _drc(rep.get('drcAfter'))
    ce0, ce1 = db.get('Connection Error') or {}, da.get('Connection Error') or {}
    cl0, cl1 = db.get('Clearance Error') or {}, da.get('Clearance Error') or {}
    if (ce0.get('subCount'), ce0.get('leafCount')) != (EXPECT_DRC_BEFORE['connection_nets'], EXPECT_DRC_BEFORE['connection_leafs']):
        problems.append('%s drcBefore connection %s/%s != %s/%s' % (name, ce0.get('subCount'), ce0.get('leafCount'),
                                                                    EXPECT_DRC_BEFORE['connection_nets'], EXPECT_DRC_BEFORE['connection_leafs']))
    if cl0.get('leafCount') != EXPECT_DRC_BEFORE['clearance_leafs']:
        problems.append('%s drcBefore clearance leafs %s != %s' % (name, cl0.get('leafCount'), EXPECT_DRC_BEFORE['clearance_leafs']))

    rb = rep.get('readback') or {}
    lg = rep.get('logSummary') or {}
    log_lines = lg.get('lines') or []
    log_txt = '\n'.join(log_lines)
    exp = EXPECT[name]
    if fs.get('state') == 'completed':
        if rep.get('countsAfter') != exp['after']:
            problems.append('%s countsAfter %s != %s' % (name, rep.get('countsAfter'), exp['after']))
        if rb.get('layerHist') != exp['layer']:
            problems.append('%s layerHist %s != %s' % (name, rb.get('layerHist'), exp['layer']))
        if rb.get('widthHist') != exp['width']:
            problems.append('%s widthHist %s != %s' % (name, rb.get('widthHist'), exp['width']))
        if rb.get('viaHist') != exp['via']:
            problems.append('%s viaHist %s != %s' % (name, rb.get('viaHist'), exp['via']))
        orient = rb.get('orient') or {}
        for L, want in exp['orient_n'].items():
            got = {k: ((orient.get(L) or {}).get(k) or {}).get('n') for k in ('H', 'V', 'D')}
            if got != want:
                problems.append('%s orient_n %s %s != %s' % (name, L, got, want))
        pours_sorted = sorted((rb.get('pours') or []), key=lambda x: (x.get('layer') or 0, x.get('net') or ''))
        if pours_sorted != EXPECT_POURS_AFTER:
            problems.append('%s pours after %s != %s' % (name, pours_sorted, EXPECT_POURS_AFTER))
        if (ce1.get('subCount'), ce1.get('leafCount')) != (EXPECT_DRC_AFTER['connection_nets'], EXPECT_DRC_AFTER['connection_leafs']):
            problems.append('%s drcAfter connection %s/%s != %s/%s' % (name, ce1.get('subCount'), ce1.get('leafCount'),
                                                                        EXPECT_DRC_AFTER['connection_nets'], EXPECT_DRC_AFTER['connection_leafs']))
        if cl1.get('leafCount') != EXPECT_DRC_AFTER['clearance_leafs']:
            problems.append('%s drcAfter clearance leafs %s != %s' % (name, cl1.get('leafCount'), EXPECT_DRC_AFTER['clearance_leafs']))
        if {s.get('name') for s in (cl1.get('subs') or [])} != {s.get('name') for s in (cl0.get('subs') or [])}:
            problems.append('%s autoroute introduced clearance error groups' % name)
        if not any('极速引擎布线完成' in x for x in log_lines):
            problems.append('%s job log missing 极速引擎布线完成' % name)
        if not any(exp['writeback'] in x for x in log_lines):
            problems.append('%s job log missing writeback line %r' % (name, exp['writeback']))
        if 'routing layers 1,2,16' not in log_txt:
            problems.append('%s job log routing layers != 1,2,16' % name)
        if 'width tiers 8/10/12/20/30' not in log_txt:
            problems.append('%s job log missing width tiers 8/10/12/20/30' % name)

    share = orient_share(rb.get('orient'))
    return {
        'name': name, 'project_copy': proj, 'layers': layers,
        'job': {
            'state': fs.get('state'), 'progress': fs.get('progress'), 'partial': fs.get('partial'),
            'duration_ms': rep.get('jobMs'), 'job_id': (rep.get('job') or {}).get('jobId'), 'log_n': lg.get('n'),
            'writeback_log': [x for x in log_lines if '已写回' in x],
            'key_logs': [x for x in log_lines if ('grid ' in x or 'auto-cal' in x or 'width tiers' in x or 'plane net' in x
                                                 or 'open after first pass' in x or 'pathfinder converged' in x
                                                 or 'segs ' in x or '极速引擎布线完成' in x or '已写回' in x)],
        },
        'counts': {'before': rep.get('countsBefore'), 'after': rep.get('countsAfter')},
        'readback': {
            'layer_hist': rb.get('layerHist'), 'width_hist': rb.get('widthHist'), 'via_hist': rb.get('viaHist'),
            'pours_after': sorted((rb.get('pours') or []), key=lambda x: (x.get('layer') or 0, x.get('net') or '')),
            'plane_layer_trace_lines': sum(v for k, v in (rb.get('layerHist') or {}).items() if k in ('L15', 'L16')),
            'orient': rb.get('orient'), 'orient_share_pct': share,
        },
        'drc': {
            'connection_nets_before': ce0.get('subCount'), 'connection_nets_after': ce1.get('subCount'),
            'connection_leafs_before': ce0.get('leafCount'), 'connection_leafs_after': ce1.get('leafCount'),
            'clearance_leafs_before': cl0.get('leafCount'), 'clearance_leafs_after': cl1.get('leafCount'),
            'clearance_subs_after': [{'name': s.get('name'), 'n': s.get('n')} for s in (cl1.get('subs') or [])],
            'open_nets_after': [{'net': s.get('name'), 'leaves': s.get('n')} for s in (ce1.get('subs') or [])],
        },
    }


def main():
    global cli_global
    ap = argparse.ArgumentParser()
    ap.add_argument('--cli', default=CLI)
    ap.add_argument('--workdir', default=WORKDIR)
    ap.add_argument('--only', default=None)
    a = ap.parse_args()
    cli_global = a.cli
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    verify = load_json(VERIFY)
    exp_nets = int(verify.get('nets_total', 74))
    exp_comps = int(verify.get('components', 139))
    tpl = io.open(JS_TPL, encoding='utf-8').read()

    problems = []
    results = {}
    for name, layers, desc in VARIANTS:
        if a.only and a.only != name:
            continue
        r = run_variant(a.cli, a.workdir, name, layers, tpl, exp_nets, exp_comps, problems)
        r['desc'] = desc
        results[name] = r

    if not a.only and all(k in results for k in ('baseline_hvh', 'nodir', 'hvh_bias15')):
        b, n, s = results['baseline_hvh'], results['nodir'], results['hvh_bias15']

        def sh(r, L, o):
            return (r['readback']['orient_share_pct'].get(L) or {}).get(o)

        # 相对/序关系断言：dir 生效 + bias 加强 + 软偏好（D 斜线仍存在）
        checks = [
            ('baseline L1 水平占优', (sh(b, 'L1', 'H') or 0) > 50 and (sh(b, 'L1', 'V') or 99) < 8),
            ('baseline L2 垂直占优', (sh(b, 'L2', 'V') or 0) > 57 and (sh(b, 'L2', 'H') or 99) < 6),
            ('nodir L1 各向同性(15-40%)', all(15 <= (sh(n, 'L1', k) or 0) <= 40 for k in ('H', 'V'))),
            ('nodir L2 各向同性(15-40%)', all(15 <= (sh(n, 'L2', k) or 0) <= 40 for k in ('H', 'V'))),
            ('hvh_bias15 L1 强水平(>85%)', (sh(s, 'L1', 'H') or 0) > 85 and (sh(s, 'L1', 'V') or 99) < 5),
            ('hvh_bias15 L2 强垂直(>90%)', (sh(s, 'L2', 'V') or 0) > 90 and (sh(s, 'L2', 'H') or 99) < 2),
            ('bias15 仍保留斜线 D（软偏好非硬约束）', (sh(s, 'L1', 'D') or 0) > 3 and (sh(s, 'L2', 'D') or 0) > 2),
            ('极性单调：L1 水平占比 nodir < baseline < bias15', (sh(n, 'L1', 'H') or 0) < (sh(b, 'L1', 'H') or 0) < (sh(s, 'L1', 'H') or 0)),
            ('极性单调：L2 垂直占比 nodir < baseline < bias15', (sh(n, 'L2', 'V') or 0) < (sh(b, 'L2', 'V') or 0) < (sh(s, 'L2', 'V') or 0)),
            ('强偏好过孔更少（341 < 372 < 383）', s['counts']['after']['vias'] < n['counts']['after']['vias'] < b['counts']['after']['vias']),
            ('强偏好总铜长增加(>5%)', sum(x['len_total'] for x in s['readback']['orient_share_pct'].values())
             > 1.05 * sum(x['len_total'] for x in b['readback']['orient_share_pct'].values())),
        ]
        for label, ok in checks:
            if not ok:
                problems.append('check failed: ' + label)

        # 复现性：baseline 必须与 Step 2.9 结果逐项一致
        if os.path.isfile(PLANE_SUMMARY):
            p29 = load_json(PLANE_SUMMARY)
            r29 = p29.get('readback') or {}
            if (b['readback']['layer_hist'] != r29.get('layer_hist') or b['readback']['width_hist'] != r29.get('width_hist')
                    or b['readback']['via_hist'] != r29.get('via_hist') or b['counts']['after'] != p29['counts']['after']):
                problems.append('baseline_hvh (H/V/H default bias) does not reproduce Step 2.9 numbers')

        comparison = {
            'orient_share_pct': {k: results[k]['readback']['orient_share_pct'] for k in results},
            'counts_after': {k: results[k]['counts']['after'] for k in results},
            'duration_ms': {k: results[k]['job']['duration_ms'] for k in results},
            'findings': [
                'dir 生效：H/V/H 时 L1 水平 52.8%、L2 垂直 63.4%（长度占比）；去掉 dir 后 L1 H/V 21.8/29.2%、L2 H/V 32.9/29.9%（近各向同性）',
                'bias 是软偏好：bias=1.5 时 L1 水平 89.2%、L2 垂直 95.4%，仍保留斜线 D（L1 9.1% / L2 4.4%），反向 H/V <2%',
                '代价：强偏好过孔 383→341（−42），但总铜长 275126→301673 mil（+9.6%）；无偏好过孔 372、总长 275447 mil',
                '三组 DRC 一致：Connection 72 网/358 叶→16 网/56 叶、Clearance 5→5 不新增；铺铜均 = PROBE_GND_POUR + AUTO_GND_L15',
            ],
        }
    else:
        comparison = None

    status = 'PASS' if not problems else 'FAIL'
    summary = {
        'schema': 'ai_eda.pcb_dir_pref_probe_summary.v1',
        'version': 'v1.6',
        'status': status,
        'problems': problems,
        'board': {'w_mm': 180.0, 'h_mm': 120.0, 'copper_layers': 4, 'outline_layer': 11},
        'source_project': 'hardware/eda/main_power_pcb/MainPower_PCB_probe',
        'project_copy_in_repo': False,
        'project_copy_note': '每组布线后副本不复制回仓库（可由本脚本 ~1.5 min 复现）；证据为 02g_dir_pref_*_report.json',
        'engine': {
            'api': 'eda.pcb_Document.startAutoRouting(props) / getAutoJobStatus / getAutoJobLog（ULTRA_FAST 作业模型）',
            'optimization': 'EPCB_AutoRoutingOptimization.ULTRA_FAST = 2',
            'existing_primitive_mode': 'keep',
            'grid_pitch_mil': 5.0,
            'classes': CLASSES,
            'skip_nets': SKIP_NETS,
            'stack_types_untouched': '叠层不改（15/16 仍 SIGNAL 类型）；plane 仅由 engineConfig.layers 声明 {id:15,use:"plane",net:"GND"}；dir/bias 是 layers[] 上的引擎配置项',
            'config_scope': '除 layers[].dir / bias 外，三组 engineConfig 完全相同（pitch 5 / plane L15 GND / classes PWR_WIDE+SIG_DEFAULT / skipNets 8 难网）',
        },
        'variants': results,
        'comparison': comparison,
        'gerber_generated': False,
        'conclusion': ('极速引擎 layers[].dir 方向偏好真实生效且量级可测（按走线长度占比）：baseline H/V/H → L1 水平 52.8% / L2 垂直 63.4%；'
                       'nodir → L1 H 21.8%/V 29.2%、L2 H 32.9%/V 29.9%（近各向同性）；hvh_bias15（bias 1.5，默认 0.45）→ L1 水平 89.2% / L2 垂直 95.4%，'
                       '但保留斜线 D（L1 9.1% / L2 4.4%）说明 bias 是软偏好而非硬约束。三组作业均 ~8–10 s completed（jobMs 7.6/7.9/10.2 s）、确定性；'
                       'DRC 一致（Connection 72/358→16/56、Clearance 5→5 不新增），铺铜均新建 AUTO_GND_L15，走线仅 L1/L2（L15/L16 0 段）。'
                       '强偏好以 +9.6% 总铜长换 −42 过孔（383→341）。仅能力探针，非正式布线，不产 Gerber。'),
        'executed_at': time.strftime('%Y-%m-%d %H:%M:%S'),
    }
    write_json(os.path.join(OUT_DIR, 'dir_pref_summary.json'), summary)
    print('[pcb_dir_probe] summary:', json.dumps({'status': status, 'problems': problems}, ensure_ascii=False)[:1600])
    return 0 if not problems else 1


if __name__ == '__main__':
    sys.exit(main())
