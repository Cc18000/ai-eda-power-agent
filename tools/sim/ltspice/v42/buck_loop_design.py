"""Linear (state-space) closed-loop step test of Buck Type-III + ADC filter + PWM delay.
Matches the LTspice behavioural controller (K, fz1/2, fp1/2, K=5.2811407*65/Vboost, ADC 2x RC tau=30us, delay ~150us).
Plant: L=2mH, rL=0.3, C=231uF, rc=0.14, Vb=65V, output load R; disturbance = load current step.
"""
import numpy as np, warnings
warnings.filterwarnings('ignore')
from scipy import signal
L=2e-3; C=231e-6; rL=0.3; rc=0.14; Vb=65.0
wa=2*np.pi*5300.0
def comp_numden(K,fz1,fz2,fp1,fp2):
    wz1,wz2,wp1,wp2=[2*np.pi*v for v in (fz1,fz2,fp1,fp2)]
    num=K*np.polymul([1/wz1,1],[1/wz2,1])
    den=np.polymul([1,0],[1/wp1,1]); den=np.polymul(den,[1/wp2,1])
    return num, den
def closed_ss(K,fz1,fz2,fp1,fp2,R,td=150e-6):
    # plant: states ip, vc ; inputs d, I
    k=1.0+rc/R
    # vout = (vc + rc*ip - rc*I)/k
    # dip/dt = (Vb*d - rL*ip - vout)/L
    # dvc/dt = (ip - vout/R - I)/C
    # write A p (2x2), Bd (2x1), BI (2x1), Cv (1x2), Dvd, DvI
    Ap=np.array([[-rL/L - rc/(k*L), -1/(k*L)],
                 [1/C - rc/(k*R*C), -1/(k*R*C)]])
    Bpd=np.array([[Vb/L],[0.0]])
    BpI=np.array([[-rc/(k*L)],[-1/C + rc/(k*R*C)]])
    Cv=np.array([[rc/k, 1/k]])
    Dvd=np.array([[0.0]])
    DvI=np.array([[-rc/k]])
    cn,cd=comp_numden(K,fz1,fz2,fp1,fp2)
    Ac,Bc,Cc,Dc=signal.tf2ss(cn,cd); Dc=float(np.asarray(Dc).ravel()[0])
    Ag,Bg,Cg,Dg=signal.tf2ss([1.0],[1/wa**2, 2/wa, 1.0]); Dg=float(np.asarray(Dg).ravel()[0])
    Ad,Bd,Cd,Dd=signal.tf2ss([td**2/12,-td/2,1],[td**2/12,td/2,1]); Dd=float(np.asarray(Dd).ravel()[0])
    nP=2; nC=Ac.shape[0]; nG=Ag.shape[0]; nD=Ad.shape[0]; N=nP+nC+nG+nD
    # signal relations:
    # vout = Cv xp + Dvd*d + DvI*I
    # vd = Cd xd + Dd*vout
    # err = vref - vd  (vref input)
    # d = Cc xc + Dc*err = Cc xc - Dc*vd + Dc*vref
    # => d = Cc xc - Dc*(Cd xd + Dd*(Cv xp + Dvd*d + DvI*I)) + Dc*vref
    den=1.0 + Dc*Dd*Dvd
    KxP=(-Dc*Dd/den)*Cv; KxC=Cc/den; KxD=(-Dc*Dd/den)*Cd
    Kx=np.hstack([KxP,KxC,np.zeros((1,nG)),KxD])
    du_vref=Dc/den; du_I=(-Dc*Dd/den)*DvI
    # vout
    vx=np.hstack([Cv,np.zeros((1,nC)),np.zeros((1,nG)),np.zeros((1,nD))])+Dvd*Kx
    u_vref_v=Dvd*du_vref; u_I_v=DvI+Dvd*du_I
    # vd
    vdx=np.hstack([np.zeros((1,nP)),np.zeros((1,nC)),np.zeros((1,nG)),Cd])+Dd*vx
    u_vref_vd=Dd*u_vref_v; u_I_vd=Dd*u_I_v
    # err = vref - vd
    errx=-vdx; u_vref_err=1-u_vref_vd; u_I_err=-u_I_vd
    A=np.zeros((N,N)); B=np.zeros((N,2))
    # dip = Ap xp + Bpd*d + BpI*I
    A[0:nP,:]=Bpd@Kx; A[0:nP,0:nP]+=Ap; B[0:nP,0]=Bpd[:,0]*du_vref; B[0:nP,1]=Bpd[:,0]*du_I+BpI[:,0]
    iC=nP
    A[iC:iC+nC,:]=Bc@errx; A[iC:iC+nC,iC:iC+nC]+=Ac
    B[iC:iC+nC,0]=Bc[:,0]*u_vref_err; B[iC:iC+nC,1]=Bc[:,0]*u_I_err
    iG=nP+nC; iD=iG+nG
    # vd = (vd in terms) -> xg' = Ag xg + Bg*vd
    A[iG:iG+nG,:]=Bg@vdx; A[iG:iG+nG,iG:iG+nG]+=Ag
    B[iG:iG+nG,0]=Bg[:,0]*u_vref_vd; B[iG:iG+nG,1]=Bg[:,0]*u_I_vd
    # xd' = Ad xd + Bd*vout
    A[iD:iD+nD,:]=Bd@vx; A[iD:iD+nD,iD:iD+nD]+=Ad
    B[iD:iD+nD,0]=Bd[:,0]*u_vref_v; B[iD:iD+nD,1]=Bd[:,0]*u_I_v
    Cx=vx; Dxv=np.array([u_vref_v,u_I_v]).ravel()
    return A,B,Cx,Dxv
def run(K,fz1,fz2,fp1,fp2,R,dI=0.8,dVref=0.08,T=0.03,n=6001):
    A,B,Cx,Dx=closed_ss(K,fz1,fz2,fp1,fp2,R)
    dt=T/(n-1); x=np.zeros(A.shape[0]); v=np.zeros(n); t=np.linspace(0,T,n)
    # pre-step equilibrium at I=0.2A : approximate by starting from steady state computed via linear solve
    u0=np.array([12.0,0.2]); u1=np.array([12.0+dVref,0.2+dI])
    # equilibrium: x_eq = -A^{-1} B u
    x0=np.linalg.solve(A,-B@u0); v0_eq=(Cx@x0+Dx@u0)[0]
    x=x0.copy()
    for k in range(n):
        v[k]=(Cx@x+Dx@u1)[0]-v0_eq   # deviation from initial vout
        k1=A@x+B@u1; k2=A@(x+dt/2*k1)+B@u1; k3=A@(x+dt/2*k2)+B@u1; k4=A@(x+dt*k3)+B@u1
        x=x+dt/6*(k1+2*k2+2*k3+k4)
    m=np.abs(v)>0.2; rec=t[m][-1] if m.any() else 0
    return t,v,rec
def pmres(K,fz1,fz2,fp1,fp2,R):
    bn=np.array([Vb*rc*R*C, Vb*R]); ad=np.array([L*(R+rc)*C, L + rL*(R+rc)*C + R*rc*C, rL + R])
    cn,cd=comp_numden(K,fz1,fz2,fp1,fp2)
    f=np.logspace(0,4.6,5000); w=2*np.pi*f; s=1j*w
    Ls=np.polyval(cn,s)*np.polyval(bn,s)/np.polyval(cd,s)/np.polyval(ad,s)/(1+s/wa)**2*np.exp(-s*150e-6)
    mag=20*np.log10(np.abs(Ls)); ph=np.unwrap(np.angle(Ls))*180/np.pi
    idx=np.where(np.diff(np.sign(mag))!=0)[0]
    return [(round(float(f[i]),0), round(float(180+ph[i]),1)) for i in idx]
if __name__=='__main__':
    cands=[(5.281,100.7,149.9,25000,80000,'baseline'),
           (5.281,100.7,149.9,15000,40000,'lp15/40'),
           (4.8,100.7,149.9,25000,80000,'K4.8'),
           (4.4,100.7,149.9,25000,80000,'K4.4'),
           (5.281,115,175,12000,30000,'z115/175 lp12/30'),
           (6.0,120,200,12000,30000,'K6 z120/200 lp12/30'),
           (5.6,105,160,10000,25000,'K5.6 z105/160 lp10/25'),
           (6.2,100,150,8000,20000,'K6.2 lp8/20')]
    for K,fz1,fz2,fp1,fp2,tag in cands:
        res=[]
        for R_ in [12.0,43.6,157.0]:
            t,v,rec=run(K,fz1,fz2,fp1,fp2,R_)
            res.append(f"R{R_:<5g} d={v.min():6.3f} o={v.max():5.3f} rec={rec*1e3:5.2f}ms PM={pmres(K,fz1,fz2,fp1,fp2,R_)}")
        print(f"{tag:20s} | "+" | ".join(res))
