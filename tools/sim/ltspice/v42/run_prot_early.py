import sys, subprocess, time, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
import build_v42_full as B
import run_final_v43 as RF
OUT=HERE/'cir'/'prot_early'; OUT.mkdir(exist_ok=True)
LT='D:/tool/soft/LTspice/LTspice/LTspice.exe'
names=['ocp_5v_2ohm','short_12v','swovp_12v','ovp_59v_hw','vbo72_ovp']
def run_one(n):
    p=B.build_case(n, dict(RF.cases[n])); dst=OUT/p.name; shutil.copy(p,dst)
    t0=time.time()
    try: rc=subprocess.run([LT,'-b',str(dst)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=2400).returncode
    except subprocess.TimeoutExpired: rc=-9
    return n, rc, round(time.time()-t0,1)
print('start', names, flush=True)
with ThreadPoolExecutor(max_workers=5) as ex:
    for f in as_completed([ex.submit(run_one,n) for n in names]):
        print('done', f.result(), flush=True)
print('PROT_EARLY_DONE', flush=True)
