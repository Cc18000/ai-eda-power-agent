#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
tools/eda/main_power/pcb_auto_probe.py — PCB 探针 Step 2.8：官方极速自动布线器能力探针（嘉立创 EDA CLI，真实执行，不产 Gerber）

背景：Step 2.6/2.7 用手写离线 A* 验证了「走线/过孔/覆铜/跨层」API；EDA 4.1.128 同时提供官方自动布线器
`pcb_Document.startAutoRouting` 作业模型（`EPCB_AutoRoutingOptimization.ULTRA_FAST` 极速引擎，v4.1.106+）。
本脚本在 Step 1–2.7 之后的探针工程副本（139 件 / 74 网 / 4 层 / 180×120 草案板框 / 1:1 粗摆 / 机械要素 /
LED10_A+NRST 探针铜 + 底层 GND 覆铜）上，实际启动极速引擎做「整板未布网络」自动布线，量测布通效果。

流程（全部在工程副本 D:/work/YJ/Lceda_Pro/projects/MainPower_PCB_auto 上做，不改已签核 v1.6 工程）：
  1) 从仓库内的探针副本 hardware/eda/main_power_pcb/MainPower_PCB_probe 复制一份并改名为 MainPower_PCB_auto
  2) pcb_28_autoroute.tmpl.js 注入 CFG 后无头执行：
     - 读启用铜层（pcb_Layer.getAllLayers → SIGNAL 且 layerStatus=1）与 DRC 前摘要、铜图元计数
     - startAutoRouting({optimization:2(ULTRA_FAST), existingPrimitiveMode:'keep', engineConfig:{grid:{pitch:5}, skipNets:[8 个难网]}})
     - 轮询 getAutoJobStatus 到终态（completed / failed / canceled），读 getAutoJobLog（日志行 + progress）
     - 保存 → 回读铜走线/过孔/覆铜计数、按网络/层/线宽/过孔直方图 → DRC 后摘要
  3) 落 hardware/eda/main_power_pcb/02e_auto_route_report.json 与 auto_route_summary.json（工程副本不复制回仓库，约 5 MB 且可由本脚本 ~1 分钟复现）

为什么 skipNets 是这 8 个：全板 74 网直接跑极速引擎时（探索记录，docs/21 §11 踩坑 19），首轮（pitch=5mil 网格
1423×951）在 ~11 s 内布完 66 网，首轮未通 8 网 = BST_B/BST_A/LO_A/LO_B/SW_B/SEC_B/VOUT_F/5V_SEC；随后主协商 pass
到 pass 22 仍 best 8 open（"pf early stop"）且 10 分钟（623 s）未进终态 → 作业不提交几何。把该 8 网 skip 后，
极速引擎 ~13 s 正常 completed 并写回全部几何（过孔 186 / 导线 1231），用于量测官方布线器在粗摆基线上的真实成色。
skipNets 仅用于让「作业完成路径」可验证，不代表这 8 网不可布；正式布线仍需人工/迭代处理。

用法：python tools/eda/main_power/pcb_auto_probe.py [--cli <lceda-pro>] [--workdir D:/work/YJ/Lceda_Pro/projects]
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
PROJ = 'MainPower_PCB_auto'
SRC_PROBE = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb', 'MainPower_PCB_probe')
OUT_DIR = os.path.join(ROOT, 'hardware', 'eda', 'main_power_pcb')
VERIFY = os.path.join(ROOT, 'hardware', 'eda', 'main_power', 'verify_main.json')
TMP = os.path.join(ROOT, '.workbuddy', 'overnight', 'tmp_pcb', 'auto_probe')
JS_TPL = os.path.join(ROOT, 'tools', 'eda', 'main_power', 'pcb_28_autoroute.tmpl.js')

# 极速引擎配置：5 mil 网格（实测 1423×951 节点；默认 1.9685 mil 网格 3606×2407 单 pass 就要数十秒）
# skipNets = 全板首轮未通的 8 个网络（见模块 docstring；来自 docs/21 §11 踩坑 19 的探索记录）
AUTO = {
    'optimization': 2,                 # EPCB_AutoRoutingOptimization.ULTRA_FAST
    'existingPrimitiveMode': 'keep',   # 保留已有探针铜（LED10_A 2 段 + NRST 4 段 + GND 过孔 + 底层覆铜）
    'engineConfig': {
        'grid': {'pitch': 5.0},
        'skipNets': ['BST_B', 'BST_A', 'LO_A', 'LO_B', 'SW_B', 'SEC_B', 'VOUT_F', '5V_SEC'],
    },
    'wait_s': 180, 'poll_ms': 1000,
}
EXPECT_DRC_BEFORE = {'connection_nets': 72, 'connection_leafs': 358, 'clearance_leafs': 5}
EXPECT_COUNTS_BEFORE = {'lines': 6, 'vias': 2, 'pours': 1}

cli_global = CLI


def load_json(p):
    return json.loads(io.open(p, encoding='utf-8').read())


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
    norm = proj_path.replace('\\', '/')
    for s in list_sessions(cli):
        if s.get('status') == 'alive' and (s.get('path') or '').replace('\\', '/') == norm:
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


def prepare_project(workdir, cli):
    target = os.path.join(workdir, PROJ)
    if os.path.isdir(target):
        close_stale_sessions(cli, os.path.join(target, PROJ + '.eprj3'))
        _rmtree(target)
    if os.path.isdir(target):
        run_cli(cli, ['stop'], 60)
        time.sleep(3)
        _rmtree(target)
    if os.path.isdir(target):
        raise SystemExit('cannot clean old auto probe project: %s' % target)
    if not os.path.isdir(SRC_PROBE):
        raise SystemExit('probe project copy missing (run pcb_probe.py first): %s' % SRC_PROBE)
    shutil.copytree(SRC_PROBE, target)
    old = os.path.join(target, 'MainPower_PCB_probe.eprj3')
    new = os.path.join(target, PROJ + '.eprj3')
    if os.path.isfile(old):
        os.rename(old, new)
    p = load_json(new)
    p['name'] = PROJ
    with io.open(new, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(p, ensure_ascii=False, indent=2))
    return target, new


def _drc(d):
    """summarize 输出 [{name, subCount, leafCount, subs}] → dict by name"""
    return {g.get('name'): g for g in (d or [])}


def main():
    global cli_global
    ap = argparse.ArgumentParser()
    ap.add_argument('--cli', default=CLI)
    ap.add_argument('--workdir', default=WORKDIR)
    ap.add_argument('--keep-session', action='store_true')
    a = ap.parse_args()
    cli_global = a.cli
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    verify = load_json(VERIFY)
    exp_nets = int(verify.get('nets_total', 74))
    exp_comps = int(verify.get('components', 139))

    target, eprj = prepare_project(a.workdir, a.cli)
    close_stale_sessions(a.cli, eprj)
    sid = open_project(a.cli, eprj)
    print('[pcb_auto_probe] session:', sid)
    try:
        tpl = io.open(JS_TPL, encoding='utf-8').read()
        if '/*__CFG__*/null' not in tpl:
            raise RuntimeError('autoroute template placeholder missing')
        js = tpl.replace('/*__CFG__*/null', json.dumps(AUTO, ensure_ascii=False))
        js_path = os.path.join(TMP, 'pcb_28_autoroute_run.js')
        with io.open(js_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(js)
        rep = invoke_js(sid, js_path, (AUTO['wait_s'] + 90) * 1000)
    finally:
        if not a.keep_session:
            run_cli(a.cli, ['session', 'close', sid], 60)

    write_json(os.path.join(OUT_DIR, '02e_auto_route_report.json'), rep)
    fs = rep.get('finalStatus') or {}
    print('[pcb_auto_probe] job: state=%s progress=%s jobMs=%s err=%s' % (fs.get('state'), fs.get('progress'), rep.get('jobMs'), rep.get('jobErr')))
    print('[pcb_auto_probe] counts: %s -> %s' % (rep.get('countsBefore'), rep.get('countsAfter')))

    problems = []
    if rep.get('error'):
        problems.append('script error: %s' % rep.get('error'))
    if rep.get('pcbReady') is not True or rep.get('activated') is not True:
        problems.append('pcb doc not ready/activated')
    if rep.get('jobErr'):
        problems.append('startAutoRouting error: %s' % rep.get('jobErr'))
    if fs.get('state') != 'completed':
        problems.append('autoroute job state %r != completed (wait_s=%s)' % (fs.get('state'), AUTO['wait_s']))
    if fs.get('partial') is True:
        problems.append('job partial=true (geometry not committed)')
    if rep.get('saved') is not True:
        problems.append('save != true')
    if rep.get('countsBefore') != EXPECT_COUNTS_BEFORE:
        problems.append('countsBefore %s != %s' % (rep.get('countsBefore'), EXPECT_COUNTS_BEFORE))

    db = _drc(rep.get('drcBefore'))
    da = _drc(rep.get('drcAfter'))
    ce0, ce1 = db.get('Connection Error') or {}, da.get('Connection Error') or {}
    cl0, cl1 = db.get('Clearance Error') or {}, da.get('Clearance Error') or {}
    if (ce0.get('subCount'), ce0.get('leafCount')) != (EXPECT_DRC_BEFORE['connection_nets'], EXPECT_DRC_BEFORE['connection_leafs']):
        problems.append('drcBefore connection %s/%s != %s/%s' % (ce0.get('subCount'), ce0.get('leafCount'),
                                                                  EXPECT_DRC_BEFORE['connection_nets'], EXPECT_DRC_BEFORE['connection_leafs']))
    if (cl0.get('leafCount') != EXPECT_DRC_BEFORE['clearance_leafs']):
        problems.append('drcBefore clearance leafs %s != %s' % (cl0.get('leafCount'), EXPECT_DRC_BEFORE['clearance_leafs']))
    if fs.get('state') == 'completed':
        if not (ce1.get('subCount', 999) < ce0.get('subCount', 0)):
            problems.append('connection nets did not decrease: %s -> %s' % (ce0.get('subCount'), ce1.get('subCount')))
        if cl1.get('leafCount') != cl0.get('leafCount') or {s.get('name') for s in (cl1.get('subs') or [])} != {s.get('name') for s in (cl0.get('subs') or [])}:
            problems.append('autoroute introduced clearance errors: %s -> %s (%s -> %s)' % (
                cl0.get('leafCount'), cl1.get('leafCount'), [s.get('name') for s in (cl0.get('subs') or [])],
                [s.get('name') for s in (cl1.get('subs') or [])]))
        rb = rep.get('readback') or {}
        ca = rep.get('countsAfter') or {}
        if not (ca.get('lines', 0) > 100 and ca.get('vias', 0) > 50):
            problems.append('autoroute copper counts implausibly low: %s' % ca)
        if not rb.get('byNet'):
            problems.append('readback byNet empty')
        if ca.get('pours') != 1:
            problems.append('pour count %s != 1 (existing GND pour should survive rebuild)' % ca.get('pours'))
        lg = rep.get('logSummary') or {}
        txt = '\n'.join(lg.get('lines') or [])
        if '极速引擎布线完成' not in txt:
            problems.append('job log missing 极速引擎布线完成')
        if ('74 网络' not in txt) and ('%d 网络' % exp_nets not in txt):
            problems.append('job log board model nets != %d' % exp_nets)

    by_net = (rep.get('readback') or {}).get('byNet') or {}
    ce1_subs = ce1.get('subs') or []
    summary = {
        'schema': 'ai_eda.pcb_auto_probe_summary.v1',
        'version': 'v1.6',
        'status': 'PASS' if not problems else 'FAIL',
        'problems': problems,
        'board': {'w_mm': 180.0, 'h_mm': 120.0, 'copper_layers': 4, 'outline_layer': 11},
        'source_project': 'hardware/eda/main_power_pcb/MainPower_PCB_probe',
        'project_copy_in_repo': False,
        'project_copy_note': '自动布线后的工程副本不复制回仓库（~5 MB，可由本脚本约 1 分钟复现）；证据为 02e_auto_route_report.json',
        'engine': {
            'api': 'eda.pcb_Document.startAutoRouting(props) / getAutoJobStatus / getAutoJobLog / cancelAutoJob（作业模型，v4.1.79+）',
            'optimization': 'EPCB_AutoRoutingOptimization.ULTRA_FAST = %s' % AUTO['optimization'],
            'existing_primitive_mode': AUTO['existingPrimitiveMode'],
            'engine_config': AUTO['engineConfig'],
            'skip_nets_reason': ('全板 74 网直接跑极速引擎（探索记录，docs/21 §11 踩坑 19）：pitch=5mil 首轮 ~11 s 布完 66 网，'
                                 '首轮未通 8 网 = 本 skipNets；主协商 pass 到 pass 22 仍 best 8 open（pf early stop），623 s 未进终态、'
                                 '取消后不提交几何 → 用 skipNets 让「作业完成路径」可验证；skipNets 不代表这 8 网不可布'),
            'signal_layers': rep.get('signalLayers') or [],
        },
        'job': {
            'state': fs.get('state'), 'progress': fs.get('progress'), 'partial': fs.get('partial'),
            'duration_ms': rep.get('jobMs'), 'start_ms': rep.get('startMs'), 'job_id': (rep.get('job') or {}).get('jobId'),
            'log_n': (rep.get('logSummary') or {}).get('n'),
            'log_has_done': any('极速引擎布线完成' in x for x in ((rep.get('logSummary') or {}).get('lines') or [])),
            'writeback_log': [x for x in ((rep.get('logSummary') or {}).get('lines') or []) if '已写回' in x],
            'first_pass_open': [x.split('net ')[1].split(' open')[0] for x in ((rep.get('logSummary') or {}).get('lines') or []) if 'open after first pass' in x],
        },
        'counts': {
            'before': rep.get('countsBefore'), 'after': rep.get('countsAfter'),
            'lines_added': (rep.get('countsAfter') or {}).get('lines', 0) - (rep.get('countsBefore') or {}).get('lines', 0),
            'vias_added': (rep.get('countsAfter') or {}).get('vias', 0) - (rep.get('countsBefore') or {}).get('vias', 0),
            'nets_with_copper': len(by_net),
            'nets_total': exp_nets, 'components': exp_comps,
        },
        'readback': {
            'layer_hist': (rep.get('readback') or {}).get('layerHist'),
            'width_hist': (rep.get('readback') or {}).get('widthHist'),
            'via_hist': (rep.get('readback') or {}).get('viaHist'),
            'top_nets': sorted(by_net.items(), key=lambda kv: -(kv[1].get('lines', 0)))[:8],
        },
        'drc': {
            'connection_nets_before': ce0.get('subCount'), 'connection_nets_after': ce1.get('subCount'),
            'connection_leafs_before': ce0.get('leafCount'), 'connection_leafs_after': ce1.get('leafCount'),
            'clearance_leafs_before': cl0.get('leafCount'), 'clearance_leafs_after': cl1.get('leafCount'),
            'clearance_subs_after': [{'name': s.get('name'), 'n': s.get('n')} for s in (cl1.get('subs') or [])],
            'open_nets_after': [{'net': s.get('name'), 'leaves': s.get('n')} for s in ce1_subs],
        },
        'gerber_generated': False,
        'conclusion': ('官方极速自动布线器（ULTRA_FAST 作业模型，pitch=5mil，keep 已有铜，skipNets 8 个难网）在 180×120 粗摆基线上'
                       '约 %s s 完成并写回几何：铜走线 %s→%s、过孔 %s→%s（覆铜 1 块重建保留）；DRC Connection Error %s 网/%s 叶 → %s 网/%s 叶，'
                       'Clearance Error %s→%s 不新增（仍仅 Device to Prohibited Region×3 + Board Outline to SMD Pad×2）→ '
                       '官方引擎可在粗摆基线上完成大部分网络的自动布线，但残余 %s 网需人工/迭代处理；且 4 层中 Inner1(15)/Inner2(16) 被当作普通布线层使用。'
                       '仅能力探针，非正式布线，不产 Gerber。') % (
            round((rep.get('jobMs') or 0) / 1000.0, 1), (rep.get('countsBefore') or {}).get('lines'), (rep.get('countsAfter') or {}).get('lines'),
            (rep.get('countsBefore') or {}).get('vias'), (rep.get('countsAfter') or {}).get('vias'),
            ce0.get('subCount'), ce0.get('leafCount'), ce1.get('subCount'), ce1.get('leafCount'),
            cl0.get('leafCount'), cl1.get('leafCount'), ce1.get('subCount')),
        'executed_at': time.strftime('%Y-%m-%d %H:%M:%S'),
    }
    write_json(os.path.join(OUT_DIR, 'auto_route_summary.json'), summary)
    print('[pcb_auto_probe] summary:', json.dumps({'status': summary['status'], 'problems': problems, 'drc': summary['drc'],
                                                   'counts': summary['counts']}, ensure_ascii=False)[:1500])
    return 0 if not problems else 1


if __name__ == '__main__':
    sys.exit(main())
