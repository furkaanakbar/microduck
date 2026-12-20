"""Faza bağlı komut yönlendirme. Hazır ONNX ve motor limitleri korunur."""
import json
from itertools import product

import numpy as np

from faz_denge import BLIND, FIT, OUT, SELECT, posture, score, starts, write, PhaseDuck
from toparlanma import DIRECTIONS, DT, trial, old_parameters
from yone_duyarli import DirectionalDuck


class CommandDuck(PhaseDuck):
    def __init__(self):
        super().__init__()
        self.routing=None

    def yukle(self,state):
        super().yukle(state)
        self.mj.phase_frequency_factor=1.
        self.filtered=np.zeros(2)
        self.timer=0.

    def step(self, vx=0., vy=0., **kwargs):
        if self.routing is None:
            return super().step(vx=vx,vy=vy,**kwargs)
        gain,side,trigger,omega,minimum,hold=self.routing
        b,_,v,_=posture(self)
        data=self.mj.data
        up=data.xmat[self.govde].reshape(3,3)[:,2]
        gyro=data.site_xmat[self.imu].reshape(3,3)@data.sensor("gyro").data
        indication=(v-[.60*vx,0.])+1.15*(b@(up+.09*np.cross(gyro,up)))
        self.filtered=.45*self.filtered+.55*indication
        risk=np.linalg.norm(self.filtered)
        if not vx:
            risk=max(0.,abs(self.filtered[0])-2.2*abs(self.filtered[1]))
        self.timer=max(self.timer-DT,0.)
        if risk>trigger:
            self.timer=hold
        active=np.clip((risk-trigger+.035)/.13,0.,1.) if self.timer else 0.
        contact=self.mj.get_feet_contacts(data)
        rate=1.+active*(omega-1.)*(1. if sum(contact)==1 else .6)
        self.mj.phase_frequency_factor=rate
        x=np.clip(vx*(1-active)+active*(minimum+gain*self.filtered[0]),-.15,.15)
        y=np.clip(vy+active*side*self.filtered[1],-.20,.20)
        return super().step(vx=float(x),vy=float(y),**kwargs)


def evaluate(model,states,vx,seed,label,force_set=(4.,)):
    rows=[]
    for i,state in enumerate(states):
        sequence=[("on",0.),*((d,f) for f in force_set for d in
                    (DIRECTIONS if f==4 else ("sol","sag")))]
        for d,f in sequence:
            row=trial(model,state,vx,d,f)
            rows.append(dict(vx_komut=vx,seed=seed,kosu=i,kontrol=label,
                             yon=d if f else "yok",kuvvet_N=f,**row))
    return rows


def main():
    OUT.mkdir(exist_ok=True)
    rng=np.random.default_rng(FIT+213)
    selected={}
    rows=[]
    for vx in (.15,0.):
        sim=CommandDuck()
        prior=json.loads((OUT.parent/"durus_ayar.json").read_text())
        if not vx:
            sim.par=np.asarray(prior["parameter"])
        pool=[None,*( (gain,side,.15,1.55,bias,.28) for gain,side,bias in product((.9,-.9),(.9,-.9),(0.,.07)))]
        pool.extend(tuple(rng.uniform([-2.,-2.,.11,.75,-.05,.12],[2.,2.,.24,2.5,.11,.46]))
                    for _ in range(18))
        def assess(x, states, seed):
            sim.routing=x
            return score(evaluate(sim,states,vx,seed,"cal"),vx)
        fit,selection=[starts(PhaseDuck(),vx,seed,5) for seed in (FIT+213,SELECT+213)]
        ranks=sorted(((assess(x,fit,FIT+213),i) for i,x in enumerate(pool)),reverse=True)
        finalists=sorted({0,*(i for _,i in ranks[:5])})
        picked=sorted(((assess(pool[i],selection,SELECT+213),i) for i in finalists),reverse=True)
        index=picked[0][1]
        selected[str(vx)]=dict(index=index,selection=picked,rank=ranks,settings=pool)
        (OUT/"komut_checkpoint.json").write_text(json.dumps(selected,indent=2))
        print("SELECT",vx,index,picked[:2],flush=True)
        for seed in BLIND:
            states=starts(PhaseDuck(),vx,seed,27)
            if vx:
                prior_control=DirectionalDuck()
                prior_control.set_legacy(old_parameters(vx))
                prior_control.params=np.array(json.loads((OUT.parent/"yon_ayar.json").read_text())["results"][str(vx)]["settings"])
            else:
                prior_control=CommandDuck()
                prior_control.par=sim.par.copy()
            sim.routing=pool[index]
            rows.extend(evaluate(prior_control,states,vx,seed,"79_5",force_set=(4.,2.,3.)))
            rows.extend(evaluate(sim,states,vx,seed,"acil_komut",force_set=(4.,2.,3.)))
            print("TEST",vx,seed,flush=True)
        write("komut_test.csv",rows)


if __name__=="__main__":
    main()
