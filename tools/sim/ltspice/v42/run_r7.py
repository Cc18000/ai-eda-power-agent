import sys, subprocess, time, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE)); import build_v42_full as B
OUT=HERE/'cir'/'r7'; OUT.mkdir(exist_ok=True)
LT='D:/tool/soft/LTspice/LTspice/LTspice.exe'; NET=str(HERE/'netlist_v43_u8fix.json')
common=dict(netjson=NET,save_set='gate',tboot_ms=2.0,maxstep='300n',reltol='5e-3',trtol=15,mode='cold',iset=1.0,load_resistive=True)
step=dict(common,vin=24,vset=12.0,iload=0.2,iload2=1.0,tstep=0.28,tstop=0.34)
cases={
 'r7_k125': dict(step,k_scale=1.25),
 'r7_k115': dict(step,k_scale=1.15),
 'r7_fz135': dict(step,fz_scale=1.35),
 'r7_ff': dict(step,ff_i=0.03),
 'w25_24v': dict(common,vin=24,vset=24.0,iload=1.0,pout_max=25.0,tstop=0.36),
 'w25_36v': dict(common,vin=24,vset=36.0,iload=0.69,pout_max=25.0,tstop=0.44),
 'w25_55v': dict(common,vin=24,vset=55.0,iload=0.45,pout_max=25.0,tstop=0.54),
}
def run(n):
    p=B.build_case(n,cases[n]); dst=OUT/p.name; shutil.copy(p,dst); t0=time.time()
    try: rc=subprocess.run([LT,'-b',str(dst)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=2400).returncode
    except subprocess.TimeoutExpired: rc=-9
    return n,rc,round(time.time()-t0,1)
with ThreadPoolExecutor(max_workers=7) as ex:
    for f in as_completed([ex.submit(run,n) for n in cases]): print('done',f.result(),flush=True)
print('R7_DONE',flush=True)
