"""Runner for POE40Q project-library device probes (JLCEDA Pro CLI, headless).

Usage:
  python poe40q_run.py <script.js> [--keep] [--session <sid>] [--out out.json] [--timeout ms]

Without --session: copies hardware/eda/main_power_v20/MainPower_24V_Isolated to
D:/work/YJ/Lceda_Pro/projects/PVPOE_<HHMMSS> (eprj3 renamed + "name" updated), opens it
headless, invokes the JS, prints the JSON value, closes the session (unless --keep).
"""
import subprocess, json, io, os, shutil, sys, time

CLI = 'D:/tool/soft/lceda/lceda-pro/lceda-pro.exe'
ROOT = 'D:/work/AI_EDA'
SRC = ROOT + '/hardware/eda/main_power_v20/MainPower_24V_Isolated'
PROJDIR = 'D:/work/YJ/Lceda_Pro/projects'
HERE = os.path.dirname(os.path.abspath(__file__))


def run(a, t=240):
    return subprocess.run([CLI] + a, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=t)


def parse(t):
    i = t.find('{"ok"')
    if i < 0:
        return None
    return json.loads(t[i:t.rfind('}') + 1])


def new_project(name=None):
    name = name or ('PVPOE_' + time.strftime('%H%M%S'))
    dst = PROJDIR + '/' + name
    if os.path.exists(dst):
        raise SystemExit('exists: ' + dst)
    shutil.copytree(SRC, dst)
    old = os.path.join(dst, 'MainPower_24V_Isolated.eprj3')
    new = os.path.join(dst, name + '.eprj3')
    pr = json.load(io.open(old, encoding='utf-8'))
    pr['name'] = name
    io.open(new, 'w', encoding='utf-8', newline='\n').write(json.dumps(pr, ensure_ascii=False, indent=2))
    os.remove(old)
    return name, new


def open_project(path, visible=False):
    args = ['open', '--path', path] + ([] if visible else ['--headless', 'true'])
    r = run(args, 180)
    j = parse(r.stdout)
    if not j:
        raise SystemExit('OPENFAIL ' + r.stdout[-800:])
    return j['value']['sessionId']


def invoke(sid, jsfile, timeout=300000, wall=480):
    r = run(['invoke', '--session', sid, '--code-file', jsfile, '--timeout', str(timeout)], wall)
    j = parse(r.stdout)
    if not j or not j.get('ok'):
        print('INVFAIL', r.stdout[-3000:])
        print('ERR', r.stderr[-800:])
        return None
    return j['value']


def main():
    args = sys.argv[1:]
    jsfile = args[0]
    keep = '--keep' in args
    out = None
    sid = None
    timeout = 300000
    for i, a in enumerate(args):
        if a == '--out':
            out = args[i + 1]
        if a == '--session':
            sid = args[i + 1]
        if a == '--timeout':
            timeout = int(args[i + 1])
    name = None
    visible = '--visible' in args
    for i, a in enumerate(args):
        if a == '--name':
            name = args[i + 1]
    if not sid:
        name, path = new_project(name)
        sid = open_project(path, visible)
        print('session', sid, name, flush=True)
    v = invoke(sid, jsfile, timeout)
    if v is not None:
        txt = json.dumps(v, ensure_ascii=False, indent=1)
        if out:
            p = out if os.path.isabs(out) else os.path.join(HERE, out)
            io.open(p, 'w', encoding='utf-8', newline='\n').write(txt)
            print('ok ->', p, 'len', len(txt))
        else:
            print(txt[:12000])
    if not keep and '--session' not in args:
        run(['session', 'close', sid], 60)


if __name__ == '__main__':
    main()
