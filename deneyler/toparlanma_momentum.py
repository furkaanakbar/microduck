"""Kütle merkezi itkisi ve destek değiştiren adım adayı."""
import argparse
from collections import deque
from dataclasses import dataclass,asdict
import json
from itertools import product
import numpy as np
import mujoco

import faz_denge
from faz_denge import PhaseDuck, contacts, starts
from toparlanma import ROOT,DIRECTIONS,DT,trial,old_parameters
from yone_duyarli import DirectionalDuck

OUT=ROOT/"sonuclar"/"ucuncu"
FIT,SELECT,BLIND=272101,272109,(272141,272149)


@dataclass
class Config:
    forward: float
    radius: float
    height: float
    duration: float
    counterlean: float


class MomentumDuck(PhaseDuck):
    config=None
    robust=False

    def yukle(self,state):
        super().yukle(state)
        self.raw_history=deque(maxlen=5)
        self.estimate=np.zeros(2)
        self.leg=None
        self.clock=0.
        self.remaining=0.
        self.request=0.
        self.origin=np.zeros(3)
        self.target=np.zeros(2)
        self.stance=None

    def momentum(self):
        mujoco.mj_subtreeVel(self.mj.model,self.mj.data)
        return self.mj.model.body_subtreemass[self.govde]*self.mj.data.subtree_linvel[self.govde].copy()

    def step(self,vx=0.,vy=0.,seconds=DT,**kwargs):
        if self.config is None:
            return super().step(vx=vx,vy=vy,seconds=seconds,**kwargs)
        if self.robust:
            self.request=vx
        initial=self.momentum()
        impulse=np.zeros(3)
        count=round(seconds/self.mj.sim_dt)
        for _ in range(count):
            super().step(vx=vx,vy=vy,seconds=self.mj.sim_dt,**kwargs)
            impulse+=contacts(self)[1].sum(axis=0)*self.mj.sim_dt
        linear=self.momentum()-initial
        basis=np.stack(self.eksenler())
        raw=basis@(linear-impulse)/seconds
        if self.robust:
            self.raw_history.append(raw)
            raw=np.median(np.asarray(self.raw_history),axis=0)
        self.estimate=.45*self.estimate+.55*raw
        self.request=vx

    def _policy_tick(self):
        prev=self.son_komut.copy()
        super()._policy_tick()
        if self.config is None:
            return
        a=self.config
        d,m=self.mj.data,self.mj.model
        axes=np.stack(self.eksenler())
        foot_contacts=np.asarray(self.mj.get_feet_contacts(d),dtype=bool)
        active=np.linalg.norm(self.estimate)>(2.9 if self.robust else 2.5)
        # Preserve the certified lateral postural controller in stationary demos.
        if not self.request:
            active=active and abs(self.estimate[0])>2.8*abs(self.estimate[1])
        if self.leg is None:
            if not active:
                return
            geom=np.array([d.geom_xpos[g] for g,_,_ in self.ayaklar])
            unsigned=self.estimate/max(np.linalg.norm(self.estimate),1.)
            if foot_contacts[0]!=foot_contacts[1]:
                self.leg=int(foot_contacts[0])
            else:
                self.leg=int(np.argmin((geom@axes.T)@unsigned))
            self.clock=0.
            self.origin=geom[self.leg].copy()
            self.stance=geom[1-self.leg].copy()
            extension=axes@d.subtree_com[self.govde]+unsigned*a.radius
            self.target=extension-axes@self.origin
            self.target*=min(1.,.14/max(np.linalg.norm(self.target),.01))
        self.clock+=DT
        progress=min(self.clock/a.duration,1.)
        if progress>=1.:
            self.leg=None
            return
        for i,(g,dofs,ids) in enumerate(self.ayaklar):
            mujoco.mj_jacGeom(m,d,self.jac,self.jac_rot,g)
            j=np.vstack((axes@self.jac[:,dofs],self.jac[2,dofs]))
            position=d.geom_xpos[g]
            if i==self.leg:
                blend=progress**2*(3-2*progress)
                delta=np.r_[axes@(self.origin-position)+blend*self.target,
                            self.origin[2]+a.height*np.sin(np.pi*progress)-position[2]]
            else:
                delta=np.r_[axes@(self.stance-position)+a.counterlean*self.estimate,
                            np.clip(self.stance[2]-position[2],-.017,.017)]
            change=j.T@np.linalg.solve(j@j.T+.00065*np.eye(3),delta)
            neutral=d.ctrl[ids].copy()
            d.ctrl[ids]=(1-a.forward)*neutral+a.forward*(d.qpos[m.jnt_qposadr[m.actuator_trnid[ids,0]]]+change)
        cap=self.mj.max_motor_velocity*DT
        d.ctrl[:]=np.clip(np.clip(d.ctrl,prev-cap,prev+cap),*m.actuator_ctrlrange.T)
        self.son_komut=d.ctrl.copy()


def evaluate(sim,states,vx,conditions,tag,seed):
    return [dict(vx=vx,seed=seed,case=i,model=tag,yon=direction if force else "yok",N=force,
                 **trial(sim,state,vx,direction,force))
            for i,state in enumerate(states) for direction,force in conditions]


def summarize(rows,vx):
    d={k:sum(r["toparlandi"] for r in rows if r["yon"]==k) for k in [*DIRECTIONS,"yok"]}
    nominal=(d["yok"],)
    if not vx:
        nominal+=d["sol"],d["sag"]
    return (*nominal,min(d[k] for k in DIRECTIONS),sum(d[k] for k in DIRECTIONS),
            round(sum(r["uygulanan_s"] for r in rows if r["N"]),3))


def main():
    global OUT,FIT,SELECT,BLIND
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--darbe-suz",action="store_true")
    robust=parser.parse_args().darbe_suz
    if robust:
        OUT=OUT/"denge_darbe_suz"
        FIT,SELECT,BLIND=272401,272409,(272441,272449)
    OUT.mkdir(parents=True,exist_ok=True)
    faz_denge.OUT=OUT
    old=json.loads((ROOT/"sonuclar/durus_ayar.json").read_text())["parameter"]
    conditions=[("on",0.),*((d,4.) for d in DIRECTIONS)]
    guards=[(d,f) for d,f in product(("sag","sol"),(2.,3.))]
    candidates=[Config(mix,rise,height,t,lean) for mix,rise,height,t,lean in
        ((.80,.09,.065,.26,.009),(.65,.07,.052,.29,.005),(.9,.12,.070,.30,-.008),
         (.85,.11,.052,.33,.006),(.65,.09,.038,.26,-.005),(.90,.095,.06,.24,-.01),
         (.95,.13,.062,.25,.007),(.70,.11,.06,.22,.01),(.95,.09,.044,.30,.004),
         (.80,.13,.052,.33,-.006),(.86,.08,.051,.30,.016),(.68,.07,.067,.27,-.013))]
    if robust:
        candidates=[Config(mix,rise,.045,t,lean) for mix,rise,t,lean in (
            (.3,.075,.26,.008),(.5,.085,.23,.01),(.68,.11,.24,-.005),
            (.36,.10,.27,-.01),(.50,.12,.22,.006),(.70,.13,.26,-.006))]
    records=[]
    chosen={}
    for vx in (0.,.15):
        sim=MomentumDuck()
        sim.robust=robust
        sim.par=np.array(old) if not vx else np.zeros(8)
        fit=starts(PhaseDuck(),vx,FIT,4)
        validation=starts(PhaseDuck(),vx,SELECT,5)
        def assess(c,states,seed):
            sim.config=c
            return summarize(evaluate(sim,states,vx,conditions,"aday",seed),vx)
        fit_results=[assess(a,fit,FIT) for a in candidates]
        top=sorted(range(len(candidates)),key=fit_results.__getitem__,reverse=True)[:4]
        selected=[(assess(candidates[i],validation,SELECT),i) for i in top]
        selected.sort(reverse=True)
        winner=selected[0][1]
        chosen[str(vx)]=dict(fit=fit_results,selection=selected,winner=winner,**asdict(candidates[winner]))
        (OUT/"denge_checkpoint.json").write_text(json.dumps(dict(fit=FIT,selection=SELECT,blind=BLIND,
            candidates=[asdict(c) for c in candidates],selected=chosen),indent=2))
        print("SECIM",vx,winner,selected,flush=True)
        baseline=DirectionalDuck() if vx else MomentumDuck()
        if vx:
            baseline.set_legacy(old_parameters(vx))
            baseline.params=np.array(json.loads((ROOT/"sonuclar/yon_ayar.json").read_text())["results"][str(vx)]["settings"])
        else:
            baseline.par=np.array(old)
        for seed in BLIND:
            states=starts(PhaseDuck(),vx,seed,27)
            sim.config=candidates[winner]
            for controller,name in ((baseline,"referans"),(sim,"momentum")):
                records.extend(evaluate(controller,states,vx,conditions+guards,name,seed))
            faz_denge.write("denge_ucuncu.csv",records)
            print("TEST",vx,seed,flush=True)


if __name__=="__main__":
    main()
