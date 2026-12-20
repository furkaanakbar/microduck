"""Fizik açık diz, adım ve ritim adaylarının ayrı başlangıçlarda kıyası."""
import argparse
import json
from itertools import product
import numpy as np
import matplotlib.pyplot as plt

import faz_denge
from faz_denge import ROOT
from hareketler import create, measure, setting
from stil_karsilastir import Camera, StyleDuck, montage
from karsilastirma_video import encode

OUT=ROOT/"sonuclar"/"ucuncu"


class RhythmDuck(StyleDuck):
    def __init__(self,style,parameters,tilt):
        super().__init__(style,parameters)
        self.feedback=tilt

    def _policy_tick(self):
        d,m=self.mj.data,self.mj.model
        previous=d.ctrl.copy()
        super()._policy_tick()
        if not self.yuruyor:
            return
        forward,left=self.eksenler()
        lean=d.xmat[self.govde].reshape(3,3)[:,2]
        phase=2*np.pi*self.mj.imitation_i/27
        for index,side in enumerate(("left","right")):
            contact=self.hava_suresi[index]==0.
            ankle=m.actuator(side+"_ankle").id
            hip=m.actuator(side+"_hip_roll").id
            if contact:
                d.ctrl[ankle]+=self.feedback*(forward@lean)
                d.ctrl[hip]-=.6*self.feedback*(left@lean)
            elif self.style=="sener-sen":
                d.ctrl[ankle]+=.07*np.sin(2*phase+index*np.pi)
        limit=self.mj.max_motor_velocity*.02
        d.ctrl[:]=np.clip(np.clip(d.ctrl,previous-limit,previous+limit),*m.actuator_ctrlrange.T)
        self.onceki_komut=d.ctrl.copy()


def model(style,config):
    return RhythmDuck(style,*config) if config else create(style)


def evaluate(style,config,t,trace=None):
    return measure(style,t,simulator=model(style,config),trace=trace)


def rank(style,results):
    parts=[]
    for r in results:
        stable=r["ayakta"] and r["egim_deg"]<22 and r["hiz_m_s"]>.060
        reach=1000*min((r[f"{s}_uzanma_m"] or 0.) for s in ("sol","sag"))
        lift=min((r[f"{s}_yukseklik_mm"] or 0.) for s in ("sol","sag"))
        knee=max((r[f"{s}_diz_deg"] or 90.) for s in ("sol","sag"))
        length=1000*min((r[f"{s}_adim_m"] or 0.) for s in ("sol","sag"))
        if style=="subay":
            aim=reach+1.4*lift-.8*knee+.08*length-.40*r["egim_deg"]
        else:
            aim=lift+.12*length+.28*reach-.32*r["egim_deg"]-13*abs(r["yanal_m"])
        parts.append((stable,aim))
    return sum(p[0] for p in parts),float(np.mean([p[1] for p in parts]))


def make_media(style,previous,new):
    labels=("Normal","Onceki aday","Yeni aday")
    tracks=[create("normal"),StyleDuck(style,previous),model(style,new)]
    cameras=[Camera(t) for t in tracks]
    for tag,sim in zip(("normal",style,style),tracks):
        sim.run(1.23)
        sim.yuruyor=True
        sim.mj.phase_frequency_factor=setting(tag)[2]
    frames=[]
    lifts=[]
    for i in range(140):
        for s in tracks:
            s.step(vx=.15)
        if i%4==0:
            frames.append(montage([c.frame(s,label) for c,s,label in zip(cameras,tracks,labels)],3))
            lifts.append(max(tracks[-1].taban_mm()))
    gif=OUT/f"{style}_ritim.gif"
    frames[0].save(gif,save_all=True,append_images=frames[1:],duration=80,loop=0,optimize=True)
    encode(gif,gif.with_suffix(".avi"))
    center=max(range(4,len(frames)-4),key=lifts.__getitem__)
    montage([frames[i] for i in (center-2,center,center+2)],1).save(OUT/f"{style}_ritim_poz.png")


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--temkinli",action="store_true")
    conservative=parser.parse_args().temkinli
    if conservative:
        OUT=OUT/"stil_temkinli"
    OUT.mkdir(parents=True,exist_ok=True)
    faz_denge.OUT=OUT
    prior=json.loads((ROOT/"sonuclar/ikinci/stil_checkpoint.json").read_text())
    full=[]
    checkpoints={}
    fig,axes=plt.subplots(2,2,figsize=(10,6),sharex=True)
    for row,style in enumerate(("subay","sener-sen")):
        previous=prior[style]["pool"][prior[style]["index"]]
        if conservative:
            candidates=[]
            for amplitude,feedback in product((.15,.35,.55),(.0,.18,.33)):
                h,r,k,p,g,c=previous
                if style=="subay":
                    config=(h+5*amplitude,r+6*amplitude,k+.12*amplitude,p,g,c)
                else:
                    config=(h+3*amplitude,r+3*amplitude,k,p+.04*amplitude,g+.025*amplitude,c+.035*amplitude)
                candidates.append((config,feedback))
        elif style=="subay":
            candidates=[((h,r,k,.35,0.,0.),f) for h,r,k,f in product((23,28),(24,32),(.40,.62),(.3,.7))]
        else:
            candidates=[((h,r,0.,p,.10,c),.5) for h,r,p,c in product((17,23),(10,17),(.20,.28),(.12,.23))]
        fit=[evaluate(style,a,1.16 if conservative else 1.13) for a in candidates]
        top=sorted(range(len(candidates)),key=lambda i:rank(style,[fit[i]]),reverse=True)[:5]
        selection={i:[evaluate(style,candidates[i],w) for w in ((1.11,1.33,1.63) if conservative else (1.18,1.35))] for i in top}
        winner=max(top,key=lambda i:rank(style,selection[i]))
        checkpoints[style]=dict(pool=candidates,fit=fit,selection=selection,winner=winner)
        (OUT/"stil_ritim_checkpoint.json").write_text(json.dumps(checkpoints,indent=2))
        # Earlier visual candidate and the new candidate share all holdout starts.
        new=candidates[winner]
        for j,wait in enumerate((1.02,1.29,1.45,1.67) if conservative else (1.03,1.26,1.42,1.55)):
            for name,controller in (("normal",create("normal")),("onceki_aday",StyleDuck(style,previous)),
                                    ("yeni_aday",model(style,new))):
                trace=[] if j==1 else None
                tag="normal" if name=="normal" else style
                result=measure(tag,wait,simulator=controller,trace=trace)
                full.append(dict(comparison=style,model=name,**result))
                if trace:
                    arr=np.asarray(trace)
                    for col,joint in enumerate(("left_knee","left_ankle")):
                        idx=controller.mj.actuator_names.index(joint)
                        window=(arr[:,0]>=1)&(arr[:,0]<=2.)
                        axes[row,col].plot(arr[window,0],arr[window,4+idx],label=name)
                        axes[row,col].set_title(f"{style} / {joint}")
                        axes[row,col].grid(alpha=.2)
        make_media(style,previous,new)
        print(style,winner,[(r["model"],r["ayakta"]) for r in full if r["comparison"]==style],flush=True)
    axes[0,0].legend()
    fig.supxlabel("Zaman (s)")
    fig.supylabel("Ölçülen eklem açısı (°)")
    fig.tight_layout()
    fig.savefig(OUT/"stil_ritim_motor.png",dpi=145)
    faz_denge.write("stil_ucuncu.csv",full)


if __name__=="__main__":
    main()
