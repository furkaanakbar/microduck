"""Temas kuvvetlerini kullanan deneysel gövde denge kontrolü."""
import argparse
import csv
from dataclasses import asdict,dataclass
from itertools import product
import json
from pathlib import Path

import mujoco
import numpy as np

from toparlanma import CaptureDuck, DT, DIRECTIONS, ROOT, TRAIN, VALIDATE, TEST, initial_states, trial


@dataclass(frozen=True)
class Support:
    blend: float
    attitude: float
    settle: float
    feedforward: float
    stride: float


class WrenchDuck(CaptureDuck):
    """Disturbance observer and bounded support-wrench allocation."""

    def __init__(self):
        super().__init__()
        m=self.mj.model
        self.floor=m.geom("floor").id
        self.mass=float(m.body_subtreemass[self.govde])
        self.govde_parent=m.jnt_bodyid[m.joint(self.mj.floating_base_name).id]
        self.options=None
        self.last_velocity=None
        self.external=np.zeros(3)
        self.anchor=None
        self.timer=0.
        self.command=0.
        self.alpha=0.
        self.last_active=False

    def yukle(self,record):
        super().yukle(record)
        self.last_velocity=None
        self.external[:]=0.
        self.anchor=None
        self.timer=0.
        self.alpha=0.
        self.last_active=False

    def step(self,vx=0.,vy=0.,wz=0.,**kwargs):
        self.command=vx
        if self.timer>0. and self.options is not None:
            vx*=self.options.stride if self.last_active else 1.
        return super().step(vx,vy,wz,**kwargs)

    def _observe(self):
        m,d=self.mj.model,self.mj.data
        mujoco.mj_subtreeVel(m,d)
        velocity=d.subtree_linvel[self.govde].copy()
        points=[];ground=np.zeros(3)
        raw=np.empty(6)
        for i,c in enumerate(d.contact):
            if self.floor not in (c.geom1,c.geom2):
                continue
            other=c.geom2 if c.geom1==self.floor else c.geom1
            foot=next((i for i,(geom,_,_) in enumerate(self.ayaklar) if other==geom),None)
            mujoco.mj_contactForce(m,d,i,raw)
            force=c.frame.reshape(3,3).T@raw[:3]
            ground+=force if c.geom1==self.floor else -force
            if foot is not None:
                points.append((c.pos.copy(),foot,float(c.friction[0])))
        if self.last_velocity is not None:
            ext=self.mass*(velocity-self.last_velocity)/DT-ground-self.mass*m.opt.gravity
            # Vertical dynamics can be dominated by contact impulses.
            self.external[:2]=.72*self.external[:2]+.28*np.clip(ext[:2],-10.,10.)
        self.last_velocity=velocity
        return velocity,points

    def _policy_tick(self):
        previous=self.son_komut.copy()
        super()._policy_tick()
        if self.options is None:
            return
        mj=self.mj
        m,d=mj.model,mj.data
        a=self.options
        u,points=self._observe()
        # Filtered feet/COM balance estimate, independent of the applied force input.
        active=np.linalg.norm(self.external[:2])>=1.9
        self.last_active=active
        if active:
            self.timer=.24
        else:
            self.timer=max(0.,self.timer-DT)
        self.alpha=.65*self.alpha+.35*float(self.timer>0.)
        com=d.subtree_com[self.govde].copy()
        if self.timer==0.:
            self.anchor=com.copy()
        if not points or self.alpha<.015 or self.anchor is None:
            return
        forward,_=self.eksenler()
        up=d.xmat[self.govde].reshape(3,3)[:,2]
        omega=d.site_xmat[self.imu].reshape(3,3)@d.sensor("gyro").data
        # Requested mass-center force and rotational alignment moment.
        f=self.mass*(a.settle*(self.anchor-com)-4.5*u)
        f[:2]-=a.feedforward*self.external[:2]
        f[2]=np.clip(f[2]-self.mass*m.opt.gravity[2],.65*self.mass*9.81,1.35*self.mass*9.81)
        if not active:
            f[:2]+=self.mass*4.5*self.command*.62*forward[:2]
        torque=a.attitude*np.cross(up,np.array([0.,0.,1.]))-.095*omega
        n=len(points)
        A=np.zeros((6,3*n))
        for i,(pt,_,_) in enumerate(points):
            x,y,z=pt-com
            A[:3,3*i:3*i+3]=np.eye(3)
            A[3:,3*i:3*i+3]=((0.,-z,y),(z,0.,-x),(-y,x,0.))
        weights=np.array([1.,1.,1.,7.,7.,2.])
        A*=weights[:,None]
        want=np.r_[f,torque]*weights
        forces=A.T@np.linalg.solve(A@A.T+.04*np.eye(6),want)
        scale=1./(np.sum(A*A)+.04)
        for _ in range(10):
            forces+=scale*(A.T@(want-A@forces)-.04*forces)
            view=forces.reshape(n,3)
            view[:,2]=np.maximum(view[:,2],0.)
            friction=np.array([p[2] for p in points])
            lim=friction*view[:,2]
            view[:,:2]*=np.minimum(1.,lim/np.maximum(np.linalg.norm(view[:,:2],axis=1),1e-9))[:,None]
        joint_target=d.ctrl.copy()
        for side,(geom,dofs,motors) in enumerate(self.ayaklar):
            ids=[i for i,p in enumerate(points) if p[1]==side]
            if not ids:
                continue
            tau=d.qfrc_bias[dofs].copy()-.07*d.qvel[dofs]
            for i in ids:
                mujoco.mj_jac(m,d,self.jac,None,points[i][0],m.geom_bodyid[geom])
                tau-=self.jac[:,dofs].T@forces.reshape(n,3)[i]
            ranges=m.actuator_forcerange[motors]
            tau=np.clip(tau,ranges[:,0],ranges[:,1])
            q=d.qpos[m.jnt_qposadr[m.actuator_trnid[motors,0]]]
            goal=q+tau/m.actuator_gainprm[motors,0]
            blend=a.blend*self.alpha
            joint_target[motors]=(1.-blend)*joint_target[motors]+blend*goal
        lim=mj.max_motor_velocity*DT
        d.ctrl[:]=np.clip(np.clip(joint_target,previous-lim,previous+lim),*m.actuator_ctrlrange.T)
        self.son_komut=d.ctrl.copy()


def score(sim, states, values, vx):
    result=[]
    for d in DIRECTIONS:
        trials=[]
        for state in states.values():
            sim.options=values
            trials.append(trial(sim,state,vx,d))
        result.append(trials)
    success=[sum(t["toparlandi"] for t in r) for r in result]
    return (min(success),sum(success),sum(t["ayakta"] for r in result for t in r),
            sum(t["gozlem_s"] for r in result for t in r)),success


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=ROOT/"sonuclar")
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    rng=np.random.default_rng(927161)
    params=[Support(.7,4.,8.,1.,0.),Support(.35,3.0,6.,.8,.25)]
    for _ in range(24):
        params.append(Support(*map(float,[rng.uniform(.15,1.),rng.uniform(1.5,8.),
                                        rng.uniform(0.,14.),rng.uniform(.5,1.4),rng.uniform(0.,1.)])))
    rows=[];charts={}
    for vx in (0.,.15):
        sim=WrenchDuck()
        train=initial_states(sim,vx,TRAIN,5)
        val=initial_states(sim,vx,VALIDATE,8)
        tests=sorted([(score(sim,train,g,vx),i) for i,g in enumerate(params)],reverse=True)
        chosen=sorted([(score(sim,val,params[i],vx),i) for _,i in tests[:5]],reverse=True)
        best=params[chosen[0][1]]
        charts[str(vx)]=dict(settings=asdict(best),fit=tests,validation=chosen,pool=[asdict(g) for g in params])
        print("DESTEK",vx,best,chosen[0][0],flush=True)
        for seed in TEST:
            sim.options=None
            states=initial_states(sim,vx,seed,27)
            for k,s in states.items():
                for direction in DIRECTIONS:
                    sim.options=best
                    r=trial(sim,s,vx,direction)
                    rows.append(dict(vx=vx,seed=seed,kosu=k[1],yon=direction,kuvvet_N=4.,**r))
                sim.options=best
                r=trial(sim,s,vx,"on",0.)
                rows.append(dict(vx=vx,seed=seed,kosu=k[1],yon="yok",kuvvet_N=0.,**r))
    (a.output/"temas_ayar.json").write_text(json.dumps(charts,indent=2))
    with (a.output/"temas_toparlanma.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)


if __name__=="__main__":
    main()
