"""Yön-duyarlı artık kontrolü eğit ve ayrık başlangıçlarda ölç."""
import argparse
import csv
import json
from itertools import product
from pathlib import Path

import numpy as np

from toparlanma import DIRECTIONS, ROOT, YanAdim, initial_states, old_parameters, trial
from aynalama import SIGNS

FIT=951101
SELECT=951109
BLIND=(951141,951149)


class DirectionalDuck(YanAdim):
    """Blend two residual matrices according to measured lateral instability."""

    def __init__(self):
        super().__init__()
        self.params=None
        self.legacy=None
        self.features_sign=np.array([-1.,-1.,-1.,-1.,1.,1.,-1.])
        names=[self.mj.actuator_names[i] for i in self.bacak_motorlari]
        self.perm=np.array([names.index(("left" if n.startswith("right") else "right")
                                       +"_"+n.split("_",1)[1]) for n in names])
        self.output_sign=np.array([SIGNS[n.split("_",1)[1]] for n in names]+[-1.,1.])

    def set_legacy(self,legacy):
        self.legacy=legacy[0].copy()
        self.param=legacy[1].copy()
        reflected=self.legacy[np.r_[self.perm,10,11]]
        self.reflected=reflected*self.output_sign[:,None]*self.features_sign

    def step(self,*args,**kwargs):
        if self.params is not None:
            x=self.hareket()
            indication=np.clip(.45*x[0]+x[1]+.85*x[3],-.8,.8)
            magnitude=min(1.,abs(indication)/.4)
            fraction=np.clip(.5+.5*indication/.4,0.,1.)
            left=self.params[0]*self.legacy+self.params[1]*self.reflected
            right=self.params[2]*self.legacy+self.params[3]*self.reflected
            blend=fraction*left+(1.-fraction)*right
            self.agirliklar=(1.-magnitude)*self.legacy+magnitude*blend
            self.agirliklar[11]+=magnitude*self.params[4]*np.array([0.,0.,0.,0.,0.,0.,abs(x[6])])
        return super().step(*args,**kwargs)


def learn(vx):
    sim=DirectionalDuck()
    train=initial_states(sim,vx,FIT,11)
    selection=initial_states(sim,vx,SELECT,9)
    legacy=old_parameters(vx)
    rng=np.random.default_rng(FIT+int(vx*100))
    center=np.array([1.,0.,.25,.75,0.])
    original=np.array([1.,0.,1.,0.,0.])
    scale=np.array([.50,.45,.52,.50,.10])
    low=np.array([-.5,-.8,-.5,-.8,-.25])
    high=np.array([1.8,1.8,1.8,1.8,.25])
    log=[]

    def assess(params,states):
        sim.set_legacy(legacy)
        sim.params=params
        rows={}
        for d,f in [("sag",4.),("sol",4.),("on",4.),("arka",4.),
                    ("sag",2.),("sol",2.),("on",0.)]:
            rows[d,f]=[trial(sim,s,vx,d,f) for s in states.values()]
        counts=[sum(r["toparlandi"] for r in group) for group in rows.values()]
        alive=sum(r["ayakta"] for group in rows.values() for r in group)
        time=sum(r["gozlem_s"] for group in rows.values() for r in group)
        return (sum(counts[4:]),min(counts[:2]),sum(counts[:4]),alive,time),counts

    cache=[]
    for generation in range(4):
        ids=rng.choice(len(train),5,replace=False)
        slice_={list(train)[int(i)]:list(train.values())[int(i)] for i in ids}
        population=[original,center,*[np.clip(center+rng.normal(size=5)*scale,low,high) for _ in range(10)]]
        ranked=sorted([(assess(x,slice_),i) for i,x in enumerate(population)],reverse=True)
        top=[population[i] for _,i in ranked[:3]]
        center=np.mean(top,axis=0)
        scale*=.73
        cache.extend(top)
        log.append(dict(gen=generation+1,top=ranked[0][0],center=center.tolist()))
    ranked=sorted([(assess(x,selection),i) for i,x in enumerate([original,*cache])],reverse=True)
    best=[original,*cache][ranked[0][1]]
    return best,dict(hypothesis=log,select=ranked[0][0])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=ROOT/"sonuclar")
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    scores={}
    for vx in (0.,.15):
        p,log=learn(vx)
        scores[str(vx)]=dict(settings=p.tolist(),log=log)
        print("YON SECIM",vx,p,log["select"],flush=True)
    (args.output/"yon_ayar.json").write_text(json.dumps(dict(train=FIT,selection=SELECT,
                                                    blind=BLIND,results=scores),indent=2))
    rows=[]
    for vx,seed in product((0.,.15),BLIND):
        sim=DirectionalDuck()
        starts=initial_states(sim,vx,seed,27)
        sim.set_legacy(old_parameters(vx))
        for cname,pars in (("onceki",np.array([1.,0.,1.,0.,0.])),
                           ("yone_duyarli",np.asarray(scores[str(vx)]["settings"]))):
            sim.params=pars
            for (_,case),s in starts.items():
                for d,f in [*( (d,4.) for d in DIRECTIONS),("sol",2.),("sag",2.),("on",0.)]:
                    r=trial(sim,s,vx,d,f)
                    rows.append(dict(vx=vx,seed=seed,kosu=case,yon=d if f else "yok",
                                     kuvvet_N=f,kontrol=cname,**r))
            print("YON DOGRULAMA",vx,seed,cname,flush=True)
    with (args.output/"yon_toparlanma.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)


if __name__=="__main__":
    main()
