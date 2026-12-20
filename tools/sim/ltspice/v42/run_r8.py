import sys, subprocess, time, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE)); import build_v42_full as B
OUT=HERE/'cir'/'r8'; OUT.mkdir(exist_ok=True)
LT='D:/tool/soft/LTspice/LTspice/LTspice.exe'; NET=str(HERE/'netlist_v43_u8fix.json')
common=dict(netjson=NET,save_set='gate',tboot_ms=2.0,maxstep='300n',reltol='5e-3',trtol=15,mode='cold',iset=1.0,load_resistive=True)
stepup=dict(common,vin=24,vset=12.0,iload=0.2,iload2=1.0,tstep=0.28,tstop=0.34,cc_hyst=0.015)
cases={
 's1_hyst': dict(stepup),
 's2_hyst_k115': dict(stepup,k_scale=1.15),
 's3_down_hyst': dict(common,vin=24,vset=12.0,iload=1.0,iload2=0.2,tstep=0.28,tstop=0.34,cc_hyst=0.015),
 's4_cold12_hyst': dict(common,vin=24,vset=12.0,iload=0.98,tstop=0.32,cc_hyst=0.015),
 'w25_22v': dict(common,vin=22,vset=24.0,iload=1.0,pout_max=25.0,tstop=0.36),
 'w25_22v_cs': dict(common,vin=22,vset=24.0,iload=1.0,pout_max=25.0,tstop=0.36,rcs_scale=0.73),
 'w25_22v_cs40': dict(common,vin=22,vset=24.0,iload=1.0,pout_max=25.0,tstop=0.36,rcs_scale=0.73,lm_uH=40.0),
}
def run(n):
    p=B.build_case(n,cases[n]); dst=OUT/p.name; shutil.copy(p,dst); t0=time.time()
    try: rc=subprocess.run([LT,'-b',str(dst)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=2400).returncode
    except subprocess.TimeoutExpired: rc=-9
    return n,rc,round(time.time()-t0,1)
with ThreadPoolExecutor(max_workers=7) as ex:
    for f in as_completed([ex.submit(run,n) for n in cases]): print('done',f.result(),flush=True)
print('R8_DONE',flush=True)
