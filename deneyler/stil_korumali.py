"""Gövde eğimiyle sınırlı subay adımı ve fiziksel kör karşılaştırma."""
from dataclasses import replace
import json

import matplotlib.pyplot as plt
import numpy as np

import faz_denge
from faz_denge import ROOT
from hareketler import create,measure
from karsilastirma_video import encode
from stil_karsilastir import Camera,StyleDuck,montage

OUT=ROOT/"sonuclar"/"ucuncu"/"stil_korumali"


class GuardedStyle(StyleDuck):
    def __init__(self,previous,spill):
        super().__init__("subay",previous)
        self.previous=previous
        self.original=self.secim
        self.spill=spill
        self.low=.0

    def _policy_tick(self):
        d=self.mj.data
        leaning=np.degrees(np.arccos(np.clip(d.xmat[self.govde,8],-1.,1.)))
        # Turn an experimental increment down before the nominal stability limit.
        request=np.clip((9.5-leaning)/4.,0.,1.)*self.spill
        self.low+=np.clip(request-self.low,-.33,.15)
        h,r,k,p,g,c=self.previous
        self.params=(h+2.6*self.low,r+4.8*self.low,k+.055*self.low,p,g,c)
        self.secim=replace(self.original,yukari_mm=self.params[0],ileri_mm=self.params[1])
        super()._policy_tick()


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    faz_denge.OUT=OUT
    initial=json.loads((ROOT/"sonuclar/ikinci/stil_checkpoint.json").read_text())["subay"]
    previous=initial["pool"][initial["index"]]
    def ranking(rows):
        return sum(r["ayakta"] for r in rows),sum((r["sol_uzanma_m"] or 0.)+(r["sag_uzanma_m"] or 0.) for r in rows)
    regularization=(.35,.50,.70,.85)
    train={a:[measure("subay",w,simulator=GuardedStyle(previous,a)) for w in (1.07,1.24,1.50)] for a in regularization}
    best=max(train,key=lambda a:ranking(train[a]))
    (OUT/"ayar.json").write_text(json.dumps(dict(options=train,winner=best,previous=previous),indent=2))
    rows=[]
    traces={}
    for j,wait in enumerate((.99,1.19,1.37,1.58,1.72,1.88)):
        for name,s in (("normal",create("normal")),("onceki_aday",StyleDuck("subay",previous)),
                       ("korumali",GuardedStyle(previous,best))):
            trace=[] if j==1 else None
            rows.append(dict(model=name,**measure("normal" if name=="normal" else "subay",wait,
                                                  simulator=s,trace=trace)))
            if trace:
                traces[name]=(np.array(trace),s.mj.actuator_names.index("left_knee"))
    faz_denge.write("stil_korumali.csv",rows)
    fig,ax=plt.subplots(figsize=(9,3))
    for name,(x,i) in traces.items():
        keep=(x[:,0]>=1.)&(x[:,0]<=2.)
        ax.plot(x[keep,0],x[keep,4+i],label=name)
    ax.set(xlabel="Zaman (s)",ylabel="Sol diz açısı (°)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT/"motor.png",dpi=145)
    plt.close(fig)
    sims=(create("normal"),StyleDuck("subay",previous),GuardedStyle(previous,best))
    cameras=[Camera(s) for s in sims]
    for j,s in enumerate(sims):
        s.run(1.19)
        s.yuruyor=True
        s.mj.phase_frequency_factor=1.04 if j else 1.
    frames=[]
    lift=[]
    for i in range(144):
        for s in sims:
            s.step(vx=.15)
        if i%4==0:
            frames.append(montage([c.frame(s,label) for c,s,label in zip(cameras,sims,
                                  ("Normal","Onceki aday","Korumali aday"))],3))
            lift.append(max(sims[-1].taban_mm()))
    gif=OUT/"subay_korumali.gif"
    frames[0].save(gif,save_all=True,append_images=frames[1:],duration=80,loop=0,optimize=True)
    encode(gif,gif.with_suffix(".avi"))
    apex=max(range(4,len(lift)-4),key=lift.__getitem__)
    montage([frames[i] for i in (apex-2,apex,apex+2)],1).save(OUT/"poz.png")
    print(best,[(r["model"],r["ayakta"]) for r in rows])


if __name__=="__main__":
    main()
