"""Fiziksel itiş, gövde yükselmesi ve yumuşak temas geçişi adayı."""
from dataclasses import asdict
from itertools import product
import json
import mujoco
import numpy as np

import faz_denge
from faz_denge import ROOT
from hareketler import Profile, ProfileDuck, Yuruyus, measure
from kosma_faz import timeline

OUT=ROOT/"sonuclar"/"ucuncu"


class FlightDuck(ProfileDuck):
    def __init__(self,profile,window,unload):
        super().__init__(profile)
        self.window=window
        self.unload=unload
        self.air=0.

    def _policy_tick(self):
        d,m=self.mj.data,self.mj.model
        previous=d.ctrl.copy()
        Yuruyus._policy_tick(self)
        if not self.yuruyor:
            return
        contacts_now=np.asarray(self.mj.get_feet_contacts(d),dtype=bool)
        self.contact_age=np.where(contacts_now,self.contact_age+.02,0.)
        self.swing_age=np.where(contacts_now,0.,self.swing_age+.02)
        self.air=0. if contacts_now.any() else self.air+.02
        forward,left=self.eksenler()
        up=d.xmat[self.govde].reshape(3,3)[:,2]
        gyro=d.site_xmat[m.site("imu").id].reshape(3,3)@d.sensor("gyro").data
        lean=up+.05*np.cross(gyro,up)
        root_dof=m.joint(self.mj.floating_base_name).dofadr[0]
        vz=d.qvel[root_dof+2]
        for i,(geom,_,dofs,motors) in enumerate(self.tabanlar):
            if contacts_now[i]:
                opposite=self.swing_age[1-i]
                stage=np.clip((opposite-self.window)/self.profile.push_duration,0.,1.)
                launch=self.profile.push_off*np.sin(np.pi*stage)**2
                load=0. if opposite>.02 else self.unload
                target=[-.20*launch,.024*(left@lean),load-launch,
                         -.05*(left@lean),-.05*(forward@lean)]
            else:
                stage=np.clip(self.swing_age[i]/(.19/self.profile.tempo),0.,1.)
                arch=np.sin(np.pi*stage)**2
                tuck=self.unload*np.clip((vz+.15)/.28,0.,1.) if self.air else 0.
                target=[arch*self.profile.forward+.022*stage*(forward@lean),
                        .043*stage*(left@lean),arch*self.profile.raise_foot+tuck,
                        0.,-.05*stage*self.taban_egimi(i,forward)]
            mujoco.mj_jacGeom(m,d,self.jac,self.jac_aci,geom)
            j=np.vstack((forward@self.jac[:,dofs],left@self.jac[:,dofs],self.jac[2,dofs],
                         .05*forward@self.jac_aci[:,dofs],.05*left@self.jac_aci[:,dofs]))
            d.ctrl[motors]+=np.clip(j.T@np.linalg.solve(j@j.T+.0005*np.eye(5),target),-.6,.6)
        cap=self.mj.max_motor_velocity*.02
        d.ctrl[:]=np.clip(np.clip(d.ctrl,previous-cap,previous+cap),*m.actuator_ctrlrange.T)


def main():
    OUT.mkdir(exist_ok=True)
    faz_denge.OUT=OUT
    pool=[(Profile(tempo,.030,.026,0.,launch,.11),window,tuck)
        for tempo,launch,window,tuck in product((1.05,1.32,1.60),(.065,.11),(.025,.06),(.018,.035))]
    def assess(params,wait):
        return measure("kosma",wait,params[0],simulator=FlightDuck(*params))
    def rank(rows):
        return (sum(r["kosma"] for r in rows),sum(r["ayakta"] for r in rows),
                sum(r["ucus_ge_20ms"] for r in rows),sum(r["sure_s"] for r in rows),
                -sum(r["egim_deg"] for r in rows))
    def checkpoint(**parts):
        (OUT/"kosma_ucus_checkpoint.json").write_text(json.dumps(dict(
            pool=[(asdict(p),w,h) for p,w,h in pool],**parts),indent=2))
    fit=[assess(p,1.17) for p in pool]
    checkpoint(fit=fit)
    chosen=sorted(range(len(pool)),key=lambda i:rank([fit[i]]),reverse=True)[:5]
    select={i:[assess(pool[i],w) for w in (1.09,1.32)] for i in chosen}
    winner=max(chosen,key=lambda i:rank(select[i]))
    checkpoint(fit=fit,selection=select,winner=winner)
    old=Profile(**json.loads((ROOT/"sonuclar/hareket_ayar.json").read_text())["kosma"])
    rows=[]
    for wait in (1.05,1.25,1.39,1.53):
        base=measure("kosma",wait,old)
        rows.extend((dict(model="onceki",**base),dict(model="ucus_adayi",**assess(pool[winner],wait))))
    faz_denge.write("kosma_ucuncu.csv",rows)
    faz_denge.write("kosma_ucus_izi.csv",timeline(FlightDuck(*pool[winner]),pool[winner][0],1.39,"ucus_adayi"))
    print(winner,[(r["model"],r["ayakta"],r["kosma"],r["max_ucus_s"]) for r in rows],flush=True)


if __name__=="__main__":
    main()
