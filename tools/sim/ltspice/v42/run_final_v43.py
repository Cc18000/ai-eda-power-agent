#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_final_v43.py - final v4.3 26-case whole-circuit verification matrix (ECO-021 baseline)."""
import os, subprocess, sys, time, json, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE)); import build_v42_full as B
OUT=HERE/'cir'/'final_v43'; OUT.mkdir(exist_ok=True)
LT='D:/tool/soft/LTspice/LTspice/LTspice.exe'; NET=str(HERE/'netlist_v43_u8fix.json')
MAXW=int(os.environ.get('V43_MAXW','8')); TIMEOUT=int(os.environ.get('V43_TIMEOUT','2400'))
common=dict(netjson=NET,save_set='gate',tboot_ms=2.0,maxstep='300n',reltol='5e-3',trtol=15,mode='cold',iset=1.0,load_resistive=True)
cases={
 'cold_0p5v_R': dict(common,vin=24,vset=0.5,iload=0.95,tstop=0.28),
 'cold_1v_R': dict(common,vin=24,vset=1.0,iload=0.95,tstop=0.28),
 'cold_5v_R': dict(common,vin=24,vset=5.0,iload=0.95,tstop=0.28),
 'cold_12v_R': dict(common,vin=24,vset=12.0,iload=0.98,tstop=0.32),
 'cold_24v_R': dict(common,vin=24,vset=24.0,iload=0.55,tstop=0.36),
 'cold_36v_R': dict(common,vin=24,vset=36.0,iload=0.36,tstop=0.42),
 'cold_48v_R': dict(common,vin=24,vset=48.0,iload=0.27,tstop=0.47),
 'cold_55v_R': dict(common,vin=24,vset=55.0,iload=0.235,tstop=0.52),
 'cold_22v_24v_R': dict(common,vin=22,vset=24.0,iload=0.55,tstop=0.36),
 'cold_26v_24v_R': dict(common,vin=26,vset=24.0,iload=0.55,tstop=0.36),
 'boost30_12v': dict(common,vin=24,vset=12.0,iload=0.95,vbset=30.0,tstop=0.30),
 'boost45_12v': dict(common,vin=24,vset=12.0,iload=0.95,vbset=45.0,tstop=0.30),
 'boost60_12v': dict(common,vin=24,vset=12.0,iload=0.95,vbset=60.0,tstop=0.30),
 'cc_5v_0p2a': dict(common,vin=24,vset=5.0,iset=0.2,iload=0.60,tstop=0.30),
 'cc_12v_0p5a': dict(common,vin=24,vset=12.0,iset=0.5,iload=1.00,tstop=0.30),
 'cc_24v_env': dict(common,vin=24,vset=24.0,iset=1.0,iload=0.75,tstop=0.38),
 'cc_55v_env': dict(common,vin=24,vset=55.0,iset=1.0,iload=0.35,tstop=0.68),
 'noload_12v': dict(common,vin=24,vset=12.0,iload=0.0,tstop=0.50),
 'step_up_12v_0p2_1p0': dict(common,vin=24,vset=12.0,iload=0.2,iload2=1.0,tstep=0.28,tstop=0.34),
 'step_down_12v_1p0_0p2': dict(common,vin=24,vset=12.0,iload=1.0,iload2=0.2,tstep=0.28,tstop=0.34),
 'line_step_22_26': dict(common,vin=22.0,vin2=26.0,t_vin=0.34,vset=24.0,iload=0.55,tstop=0.40),
 'ocp_5v_2ohm': dict(common,vin=24,vset=5.0,iset=3.0,iload=2.5,ilim_cap=99.0,tstop=0.27),
 'ovp_59v_hw': dict(common,vin=24,vset=59.0,iset=0.1,iload=0.09,swovp_en=0,tstop=0.48),
 'swovp_12v': dict(common,vin=24,vset=12.0,iload=0.2,inj=(0.5,0.30,0.0022,'VOUT_TERM'),tstop=0.33),
 'vbo72_ovp': dict(common,vin=24,vset=12.0,iload=0.98,inj=(1.0,0.30,0.0025,'VBOOST'),tstop=0.33),
 'short_12v': dict(common,vin=24,vset=12.0,iload=30.0,tstop=0.30),
}
def run_one(n):
    p=B.build_case(n,dict(cases[n])); dst=OUT/p.name; shutil.copy(p,dst)
    logp=OUT/(n+'.log'); t0=time.time()
    try: rc=subprocess.run([LT,'-b',str(dst)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=TIMEOUT).returncode
    except subprocess.TimeoutExpired: rc=-9
    done=logp.exists() and 'Total elapsed time' in logp.read_text(errors='replace')
    return n,{'rc':rc,'wall_s':round(time.time()-t0,1),'done':done}
def main():
    only=sys.argv[1:] if len(sys.argv)>1 else list(cases)
    print('running',len(only),'cases maxw',MAXW,flush=True)
    status={}
    with ThreadPoolExecutor(max_workers=MAXW) as ex:
        futs={ex.submit(run_one,n):n for n in only}
        for f in as_completed(futs):
            n=futs[f]
            try: _,st=f.result()
            except Exception as e: st={'rc':-1,'error':repr(e),'done':False}
            status[n]=st; print('finished %-24s %s'%(n,st),flush=True)
            (OUT/'run_status.json').write_text(json.dumps(status,indent=1),encoding='utf-8')
    print('FINAL_DONE',flush=True)
if __name__=='__main__': main()
