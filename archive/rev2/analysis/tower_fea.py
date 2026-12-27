import json, sys
from fea import *
import pathlib; H=pathlib.Path(__file__).parent; O=str(H/'geo')+'/'; R={}   # run tower_geometry.py first; its STEP files are not committed
# PLA: Bambu TDS bending modulus 2750 MPa solid (XY). Effective printed 3 wall/20 % gyroid -> 0.6; density -> 0.55 (repo estimate)
Eb=2750*.6; rho=1.24e-9*.55; PLA=(Eb,.35,rho); ST=(200e3,.3,7.85e-9)
bolt=lambda x,y,z:(abs(abs(x)-30)<8)&((abs(y+142)<8)|(abs(y+190)<8))&(z<10.01)
CASE=[tuple(int(v) for v in sys.argv[1].split(','))]
for tie,el,h in CASE:
  if 1:
    if 1:
        fs=['chR','chL',f'arm{el}',f'cradle{el}','pivot',f'idx{el}',f'phone{el}']+(['tie0','tie1'] if tie else [])
        vp=162240.; ph=(9000,.3,300e-6/vp)
        m,mat,q=mesh_step([O+f+'.step' for f in fs],h); s=Model(m,mat,[PLA,PLA,PLA,PLA,ST,ST,ph]+[PLA,PLA]*tie); s.clamp(bolt).gravity((0,0,-G)).solve().stress()
        a=np.radians(el); 
        n=[15,75].index(el)
        # phone centre (elev-0 frame): y=-400+6.5, z=139+80
        dy,dz=-393.5+160,219-124; c=np.array([0,-160+dy*np.cos(a)+dz*np.sin(a),124-dy*np.sin(a)+dz*np.cos(a)]); u=s.at(c)
        pk={k:s.peak([i],away=lambda x,y,z:(z<18)&(np.abs(x)>19)) for k,i in (('cheek',0),('arm',2),('cradle',3),('bolts',4))}
        s.modes(4); key=f'tie{tie}_el{el}_h{h}'
        R[key]=dict(mesh=q,phone_sag=[round(float(x),4) for x in u],peaks=pk,freq=[round(float(f),2) for f in s.freq],part=s.part[:, :3].round(3).tolist(),Rz=float(s.R[2]),residual=s.residual,phone_c=c.tolist())
        print(key,json.dumps(R[key]),flush=True)
        if (el==15 and h==8): plot(s,s.vm,H/'plots'/'tower_vm.png',f'Scanner camera tower, 15 deg, 1 g: von Mises (deformation x50), {"with ties" if tie else "Rev 2 as designed"}','MPa',50,hide=[6],view=(18,-35))
        if (el==15 and h==8):
            U=s.V[:,0]; sc=12/np.abs(U).max(); s.nod=U[s.b.nodal_dofs]; plot(s,np.linalg.norm(U[s.b.nodal_dofs]*sc/12,axis=0)[m.t].mean(0),H/'plots'/'tower_mode1.png',f'Scanner tower mode 1: {s.freq[0]:.1f} Hz ({"with ties" if tie else "Rev 2 as designed"})','relative motion',sc,view=(18,-35))
open(H/'tower_fea_new.jsonl','a').write(json.dumps(R)+'\n')
