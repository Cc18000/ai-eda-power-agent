import os, sys, subprocess, time, shutil, json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
import build_v42_full as B
import run_final_v43 as RF
OUT=HERE/'cir'/'final_v43'
LT='D:/tool/soft/LTspice/LTspice/LTspice.exe'
TIMEOUT=int(os.environ.get('V43_TIMEOUT','4800'))
MAXW=int(os.environ.get('V43_MAXW','2'))
def run_one(n):
    p=B.build_case(n,dict(RF.cases[n])); dst=OUT/p.name; shutil.copy(p,dst)
    logp=OUT/(n+'.log'); t0=time.time()
    try: rc=subprocess.run([LT,'-b',str(dst)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=TIMEOUT).returncode
    except subprocess.TimeoutExpired: rc=-9
    done=logp.exists() and 'Total elapsed time' in logp.read_text(errors='replace')
    return n,{'rc':rc,'wall_s':round(time.time()-t0,1),'done':done}
names=sys.argv[1:]
print('retry',names,'maxw',MAXW,flush=True)
with ThreadPoolExecutor(max_workers=MAXW) as ex:
    futs={ex.submit(run_one,n):n for n in names}
    for f in as_completed(futs):
        print('retry_done', f.result(), flush=True)
print('RETRY_DONE', flush=True)
