import sys, subprocess, time, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE)); import build_v42_full as B
OUT=HERE/'cir'/'r9'; OUT.mkdir(exist_ok=True)
LT='D:/tool/soft/LTspice/LTspice/LTspice.exe'; NET=str(HERE/'netlist_v43_u8fix.json')
common=dict(netjson=NET,save_set='gate',tboot_ms=2.0,maxstep='300n',reltol='5e-3',trtol=15,mode='cold',load_resistive=True,vin=24,vset=12.0,tstep=0.28,tstop=0.34)
cases={
 'e1_to0p95': dict(common,iset=1.0,iload=0.2,iload2=0.95),
 'e2_iset105': dict(common,iset=1.05,iload=0.2,iload2=1.0),
 'e3_to1p0_cckp': dict(common,iset=1.0,iload=0.2,iload2=1.0,cc_hyst=0.002),
}
def run(n):
    p=B.build_case(n,cases[n]); dst=OUT/p.name; shutil.copy(p,dst); t0=time.time()
    try: rc=subprocess.run([LT,'-b',str(dst)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=2400).returncode
    except subprocess.TimeoutExpired: rc=-9
    return n,rc,round(time.time()-t0,1)
with ThreadPoolExecutor(max_workers=3) as ex:
    for f in as_completed([ex.submit(run,n) for n in cases]): print('done',f.result(),flush=True)
print('R9_DONE',flush=True)
