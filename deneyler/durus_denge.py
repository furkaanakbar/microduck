"""Duruş için ayak açıklığı ve IMU geri beslemesi araması."""
import csv
from itertools import product
import json

import numpy as np

from toparlanma import CaptureDuck, DT, DIRECTIONS, ROOT, trial

FIT=953101
SELECT=953109
TEST=(953141,953149)


class StandDuck(CaptureDuck):
    def __init__(self):
        super().__init__()
        m=self.mj.model
        self.ids=np.array([[m.actuator(f"{side}_{name}").id for name in
                            ("hip_roll","hip_pitch","knee","ankle")]
                           for side in ("left","right")])
        self.par=np.zeros(8)

    def _policy_tick(self):
        previous=self.son_komut.copy()
        super()._policy_tick()
        stagger,pitch,width,crouch,side,kroll,kpitch,kgyro=self.par
        if not np.any(self.par):
            return
        m,d=self.mj.model,self.mj.data
        forward,left=self.eksenler()
        up=d.xmat[self.govde].reshape(3,3)[:,2]
        rotation=d.site_xmat[self.imu].reshape(3,3)
        gyro=rotation@d.sensor("gyro").data
        roll=-float(left@up)+kgyro*float(forward@gyro)
        sagittal=float(forward@up)+kgyro*float(left@gyro)
        dy=np.clip(roll*kroll,-.22,.22)
        dx=np.clip(sagittal*kpitch,-.22,.22)
        shifts=np.array([[-width+side+dy,stagger+pitch-.5*crouch,
                          crouch,-stagger-pitch-.5*crouch+dx],
                         [width+side+dy,stagger-pitch+.5*crouch,
                          crouch,stagger-pitch-.5*crouch+dx]])
        d.ctrl[self.ids]+=shifts
        lim=self.mj.max_motor_velocity*DT
        d.ctrl[:]=np.clip(np.clip(d.ctrl,previous-lim,previous+lim),*m.actuator_ctrlrange.T)
        self.son_komut=d.ctrl.copy()


def poses(sim,anchor,par,wait):
    sim.par=par
    states=[]
    for t in wait:
        sim.yukle(anchor)
        sim.run(float(t))
        states.append(sim.kaydet())
    return states


def score(sim,anchor,par,wait):
    states=poses(sim,anchor,par,wait)
    groups=[[trial(sim,s,0.,d,f) for s in states]
            for d,f in [("on",0.),*((d,4.) for d in DIRECTIONS)]]
    stats=[sum(r["toparlandi"] for r in group) for group in groups]
    safe=sum(r["ayakta"] for group in groups for r in group)
    time=sum(r["gozlem_s"] for group in groups for r in group)
    return (stats[0],min(stats[1:]),sum(stats[1:]),safe,time),stats


def main():
    sim=StandDuck();sim.run(1.)
    anchor=sim.kaydet()
    rng=np.random.default_rng(FIT)
    pool=[np.zeros(8),np.array([.12,.04,.04,0.,0.,.55,.70,.15])]
    center=np.zeros(8)
    scale=np.array([.18,.09,.09,.08,.12,.80,.80,.10])
    logs=[]
    for generation in range(6):
        candidates=[*pool[:2],*[(center+rng.normal(size=8)*scale) for _ in range(11)]]
        candidates=[np.clip(a,[-.26,-.16,-.14,-.20,-.23,-1.5,-1.5,0.],
                               [.26,.16,.20,.20,.23,1.8,1.8,.34]) for a in candidates]
        values=[(score(sim,anchor,a,(1.4,))[0],i) for i,a in enumerate(candidates)]
        values.sort(reverse=True)
        best=[candidates[i] for _,i in values[:3]]
        center=np.mean(best,axis=0)
        pool.extend(best)
        scale*=.81
        logs.append((generation+1,values[0][0]))
    sel=np.random.default_rng(SELECT).uniform(1.11,2.1,4)
    eligible=sorted([(score(sim,anchor,v,sel),i) for i,v in enumerate(pool)],reverse=True)
    winner=pool[eligible[0][1]]
    rows=[]
    print("DURUS SECIM",winner,eligible[0][0],flush=True)
    for seed in TEST:
        wait=np.random.default_rng(seed).uniform(1.1,3.1,27)
        for name,par in (("baz",np.zeros(8)),("durus_adaptif",winner)):
            for t,s in zip(wait,poses(sim,anchor,par,wait)):
                for d,f in [("on",0.),*((d,4.) for d in DIRECTIONS)]:
                    r=trial(sim,s,0.,d,f)
                    rows.append(dict(kontrol=name,seed=seed,bekleme_s=t,yon=d if f else "yok",kuvvet_N=f,**r))
    root=ROOT/"sonuclar"
    root.mkdir(exist_ok=True)
    (root/"durus_ayar.json").write_text(json.dumps(dict(parameter=winner.tolist(),select=eligible[0][0],
                                                     train=FIT,selection=SELECT,blind=TEST,log=logs),indent=2))
    with (root/"durus_toparlanma.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)


if __name__=="__main__":
    main()
