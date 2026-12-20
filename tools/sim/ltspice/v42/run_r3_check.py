import os, sys, subprocess, time, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import build_v42_full as B
OUT=HERE/'cir'/'check_r3'; OUT.mkdir(exist_ok=True)
LT='D:/tool/soft/LTspice/LTspice/LTspice.exe'
NET=str(HERE/'netlist_v43_u8fix.json')
common=dict(netjson=NET,save_set='gate',tboot_ms=2.0,maxstep='300n',reltol='5e-3',trtol=15,mode='cold',iset=1.0,load_resistive=True)
cases={
 'noload_12v': dict(common,vin=24,vset=12.0,iload=0.0,tstop=0.50),
 'step_up_12v_0p1_1p0': dict(common,vin=24,vset=12.0,iload=0.1,iload2=1.0,tstep=0.28,tstop=0.34),
 'step_down_12v_1p0_0p1': dict(common,vin=24,vset=12.0,iload=1.0,iload2=0.1,tstep=0.28,tstop=0.34),
 'step_up_12v_0_1': dict(common,vin=24,vset=12.0,iload=0.0,iload2=1.0,tstep=0.30,tstop=0.36),
 'cold_55v_R': dict(common,vin=24,vset=55.0,iload=0.235,tstop=0.52),
 'cold_12v_R': dict(common,vin=24,vset=12.0,iload=0.98,tstop=0.32),
 'cc_55v_env': dict(common,vin=24,vset=55.0,iset=1.0,iload=0.35,tstop=0.65),
 'swovp_12v': dict(common,vin=24,vset=12.0,iload=0.2,inj=(0.5,0.30,0.0022,'VOUT_TERM'),tstop=0.33),
}
def run(n):
    p=B.build_case(n,cases[n]); dst=OUT/p.name; shutil.copy(p,dst)
    t0=time.time()
    try: rc=subprocess.run([LT,'-b',str(dst)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=1800).returncode
    except subprocess.TimeoutExpired: rc=-9
    return n,rc,round(time.time()-t0,1)
with ThreadPoolExecutor(max_workers=8) as ex:
    futs=[ex.submit(run,n) for n in cases]
    for f in as_completed(futs): print('done',f.result(),flush=True)
print('R3_DONE',flush=True)
