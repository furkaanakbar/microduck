"""Temastan tetiklenen sıkışma, itiş, toparlama ve yeniden kurulum."""
import json
from itertools import product
import mujoco
import numpy as np

import faz_denge
from faz_denge import ROOT
from hareketler import Profile, ProfileDuck, Yuruyus, measure

OUT=ROOT/"sonuclar"/"ucuncu"
PROFILE=Profile(1.3,.022,.020)


class HybridDuck(ProfileDuck):
    def __init__(self,extension,tuck,wait):
        super().__init__(PROFILE)
        self.extension=extension
        self.tuck=tuck
        self.wait=wait
        self.event="hazir"
        self.age=0.
        self.support=0
        self.lifted=False

    def _policy_tick(self):
        d,m=self.mj.data,self.mj.model
        prev=d.ctrl.copy()
        Yuruyus._policy_tick(self)
        if not self.yuruyor:
            return
        left_right=self.mj.get_feet_contacts(d)
        count=sum(left_right)
        self.age += .02
        if self.event=="hazir" and self.age>=self.wait and left_right[self.support]:
            self.event,self.age="sikis",0.
            self.lifted=False
        elif self.event=="sikis" and self.age>=.04:
            self.event,self.age="itis",0.
        elif self.event=="itis" and (count==0 or self.age>=.12):
            self.event,self.age="salinim",0.
        elif self.event=="salinim" and (self.age>=.14 or self.lifted and count and self.age>=.04):
            self.event,self.age="hazir",0.
            self.support=1-self.support
        if self.event=="hazir":
            return
        self.lifted|=count==0
        forward,left=self.eksenler()
        up=d.xmat[self.govde].reshape(3,3)[:,2]
        for i,(geom,_,dofs,motors) in enumerate(self.tabanlar):
            main=i==self.support
            if self.event=="sikis":
                dz=.026 if main else .014
                dx=0.
            elif self.event=="itis":
                dz=-self.extension if main else self.tuck
                dx=-.25*self.extension if main else .042
            else:
                envelope=np.clip(1-self.age/.14,0,1)
                dz=self.tuck*envelope*(1. if not main else .55)
                dx=.034*envelope
            mujoco.mj_jacGeom(m,d,self.jac,self.jac_aci,geom)
            j=np.vstack((forward@self.jac[:,dofs],left@self.jac[:,dofs],self.jac[2,dofs],
                         .04*left@self.jac_aci[:,dofs]))
            task=[dx+.018*(forward@up),.028*(left@up),dz,-.033*self.taban_egimi(i,forward)]
            d.ctrl[motors]+=np.clip(j.T@np.linalg.solve(j@j.T+.0006*np.eye(4),task),-.70,.70)
        cap=self.mj.max_motor_velocity*.02
        d.ctrl[:]=np.clip(np.clip(d.ctrl,prev-cap,prev+cap),*m.actuator_ctrlrange.T)


def main():
    OUT.mkdir(exist_ok=True)
    faz_denge.OUT=OUT
    pool=list(product((.07,.11,.15),(.034,.058),(.14,.23)))
    def eval_one(i,wait):
        return measure("kosma",wait,PROFILE,simulator=HybridDuck(*pool[i]))
    def key(rows):
        return (sum(r["kosma"] for r in rows),sum(r["ayakta"] for r in rows),
                sum(r["ucus_ge_20ms"] for r in rows),sum(r["sure_s"] for r in rows),
                -sum(r["egim_deg"] for r in rows))
    fit={i:eval_one(i,1.15) for i in range(len(pool))}
    top=sorted(fit,key=lambda i:key([fit[i]]),reverse=True)[:4]
    select={i:[eval_one(i,w) for w in (1.07,1.34)] for i in top}
    i=max(top,key=lambda j:key(select[j]))
    (OUT/"kosma_hibrit_checkpoint.json").write_text(json.dumps(dict(
        options=pool,fit=fit,selection=select,winner=i),indent=2))
    result=[eval_one(i,w) for w in (1.03,1.24,1.41,1.57)]
    faz_denge.write("kosma_hibrit_test.csv",result)
    print(i,[(r["ayakta"],r["kosma"],r["max_ucus_s"],r["ucus_ge_20ms"]) for r in result],flush=True)


if __name__=="__main__":
    main()
