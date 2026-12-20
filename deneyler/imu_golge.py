"""Online IMU calibration in the physics loop, without actuator writes."""
from collections import deque
import csv
import json

import numpy as np

from faz_denge import ROOT
from imu_birlesim import load
from imu_guvenlik import OUT
from imu_kalibre import encode, probability
from imu_dogrula import CaptureDuck, classify
from toparlanma import DT, DIRECTIONS, initial_states, trial

SHADOW=(420541,420549)


class ShadowDuck(CaptureDuck):
    def __init__(self):
        super().__init__()
        self.observe=True
        self.model=load(ROOT/"sonuclar/ucuncu/imu_fit.json")
        cfg=json.loads((OUT/"kalibrasyon_ayar.json").read_text())
        self.weights=[np.array(p) for p in cfg["parameters"]]
        self.mix,self.threshold,self.streak=[cfg[k] for k in ("mixture","threshold","streak")]
        self.reset_events()

    def reset_events(self):
        self.window=deque(maxlen=17)
        self.scores=[]
        self.samples=[]
        self.targets=[]
        self.events=[]
        self.stable=True

    def yukle(self,record):
        super().yukle(record)
        self.reset_events()

    def step(self,vx=0.,wz=0.,**kwargs):
        super().step(vx=vx,wz=wz,**kwargs)
        d=self.mj.data
        self.targets.append(d.ctrl.copy())
        if not self.observe:
            return
        gyro=d.sensor("gyro").data
        acc=d.sensor("accelerometer").data
        point=dict(value=np.r_[gyro,acc],phase=self.mj.imitation_i)
        self.samples.append(point)
        self.window.append(point)
        old,features=encode(list(self.window),vx,wz,self.model)
        score=float(self.mix*old[-1]+(1-self.mix)*probability(features[-1:],self.weights)[0])
        self.scores.append(score)
        ready=len(self.scores)>=self.streak and min(self.scores[-self.streak:])>self.threshold
        if ready and self.stable:
            self.events.append(len(self.scores)*DT)
        self.stable=not ready


def main():
    sim=ShadowDuck()
    result=[]
    for seed in SHADOW:
        states=list(initial_states(CaptureDuck(),.15,seed,5).values())
        for i,state in enumerate(states):
            for direction,force in [("on",0.),*((d,4.) for d in DIRECTIONS)]:
                sim.observe=False
                plain=trial(sim,state,.15,direction,force)
                original=np.asarray(sim.targets,dtype=np.float64)
                sim.observe=True
                shadow=trial(sim,state,.15,direction,force)
                base,features=encode(sim.samples,.15,0.,sim.model)
                batch=sim.mix*base+(1-sim.mix)*probability(features,sim.weights)
                np.testing.assert_allclose(sim.scores,batch,rtol=1e-5,atol=1e-7)
                assert plain==shadow
                assert np.array_equal(original,np.asarray(sim.targets,dtype=np.float64))
                result.append(dict(seed=seed,case=i,yon=direction if force else "yok",
                    force_N=force,commands_equal=1,causal_scores_equal=1,events=len(sim.events),
                    first_event_s=sim.events[0] if sim.events else None,**shadow))
    with (OUT/"golge_test.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=result[0],lineterminator="\n")
        w.writeheader()
        w.writerows(result)
    print(len(result),"eşlenmiş fizik koşusunda komut izleri bit düzeyinde eşit")


if __name__=="__main__":
    main()
