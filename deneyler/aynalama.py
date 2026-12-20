"""Aynı robotta orijinal ve aynalanmış politika girdilerinin karşılaştırması."""
import argparse
import csv
from itertools import product
from pathlib import Path

import numpy as np

from toparlanma import CaptureDuck, ROOT, TEST, initial_states, trial

SIGNS={"hip_yaw":-1,"hip_roll":-1,"hip_pitch":-1,"knee":1,"ankle":1,
       "neck_pitch":1,"head_pitch":1,"head_yaw":-1,"head_roll":-1}


class MirrorDuck(CaptureDuck):
    def __init__(self, weight):
        super().__init__()
        self.weight=weight
        names=tuple(self.mj.actuator_names)
        mates=[]
        sign=[]
        for name in names:
            if name.startswith(("left_","right_")):
                side,kind=name.split("_",1)
                mate=("left" if side=="right" else "right")+"_"+kind
            else:
                kind=mate=name
            mates.append(names.index(mate))
            sign.append(SIGNS[kind])
        self.mates=np.array(mates)
        self.sign=np.array(sign)
        self.home=np.asarray(self.mj.default_actuator).copy()
        self.action_scale=self.mj.action_scale

    def joint(self,x):
        return x[self.mates]*self.sign

    def action(self,x):
        return (self.joint(self.home+x*self.action_scale)-self.home)/self.action_scale

    def policy_action(self,observation):
        x=np.asarray(observation)
        if x.shape!=(101,):
            raise ValueError(f"Beklenen 101 bileşenli gözlem, bulunan {x.shape}")
        y=x.copy()
        y[:6]*=(-1.,1.,-1.,1.,-1.,1.)
        y[6:13]*=(1.,-1.,-1.,1.,1.,-1.,-1.)
        y[13:27]=self.joint(x[13:27]+self.home)-self.home
        y[27:41]=self.joint(x[27:41])
        for j in (41,55,69):
            y[j:j+14]=self.action(x[j:j+14])
        y[83:97]=self.joint(x[83:97])
        y[97:99]=x[97:99][::-1]
        y[99:101]=-x[99:101]
        reversed_action=self.action(super().policy_action(y))
        if self.weight==1.:
            return reversed_action
        return self.weight*reversed_action+(1-self.weight)*super().policy_action(x)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=ROOT/"sonuclar")
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    rows=[]
    for vx,weight,seed in product((0.,.15),(.5,1.),TEST):
        sim=MirrorDuck(weight)
        states=initial_states(sim,vx,seed,27)
        for (command,phase),s in states.items():
            for d in ("sag","sol","on","arka","yok"):
                r=trial(sim,s,vx,d if d!="yok" else "on",4. if d!="yok" else 0.)
                rows.append(dict(vx=command,seed=seed,kosu=phase,ayna=weight,yon=d,**r))
        print("AYNA",vx,weight,seed,flush=True)
    with (args.output/"ayna_test.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)


if __name__=="__main__":
    main()
