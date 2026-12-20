import os, sys, subprocess, time, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE)); import build_v42_full as B
OUT=HERE/'cir'/'check_r5'; OUT.mkdir(exist_ok=True)
LT='D:/tool/soft/LTspice/LTspice/LTspice.exe'; NET=str(HERE/'netlist_v43_u8fix.json')
common=dict(netjson=NET,save_set='gate',tboot_ms=2.0,maxstep='300n',reltol='5e-3',trtol=15,mode='cold',iset=1.0,load_resistive=True)
cases={
 'noload_12v': dict(common,vin=24,vset=12.0,iload=0.0,tstop=0.50),
 'steady_0p2a': dict(common,vin=24,vset=12.0,iload=0.2,tstop=0.32),
 'steady_0p2a_noovs': dict(common,vin=24,vset=12.0,iload=0.2,tstop=0.32,ovs_en=0),
 'step_down_12v_1p0_0p2': dict(common,vin=24,vset=12.0,iload=1.0,iload2=0.2,tstep=0.28,tstop=0.34),
 'steady_0p1a_noovs': dict(common,vin=24,vset=12.0,iload=0.1,tstop=0.32,ovs_en=0),
}
def run(n):
    p=B.build_case(n,cases[n]); dst=OUT/p.name; shutil.copy(p,dst)
    t0=time.time()
    try: rc=subprocess.run([LT,'-b',str(dst)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=1800).returncode
    except subprocess.TimeoutExpired: rc=-9
    return n,rc,round(time.time()-t0,1)
with ThreadPoolExecutor(max_workers=5) as ex:
    for f in as_completed([ex.submit(run,n) for n in cases]): print('done',f.result(),flush=True)
print('R5_DONE',flush=True)
