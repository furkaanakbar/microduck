"""Frozen detector arbitration and independent early-hit/no-push tests."""
import csv
import json
from collections import deque
from itertools import product

import numpy as np

from faz_denge import ROOT
from imu_birlesim import load
from imu_dogrula import CaptureDuck, classify, sample
from imu_yenilik import augmented, features, logits

OUT=ROOT/"sonuclar/imu-guvenlik"
PREVIOUS=ROOT/"sonuclar/ucuncu"
# No seeds from the detector's fit, earlier thresholds, or earlier blind tests.
SELECT=(420101,420109)
BLIND=(420141,420149)


class Detector:
    """One emission per armed episode. Rearm requires quiet samples."""
    def __init__(self,high,minimum,window,count,release=.30):
        self.high=high
        self.minimum=minimum
        self.count=count
        self.release=release
        self.history=deque(maxlen=window)
        self.reset()

    def reset(self):
        self.history.clear()
        self.latched=False
        self.quiet=0

    def push(self,score,previous):
        self.history.append(score>=self.high and previous>=self.minimum)
        if self.latched:
            self.quiet=self.quiet+1 if score<self.release else 0
            if self.quiet>=8:
                self.reset()
            return False
        if len(self.history)==self.history.maxlen and sum(self.history)>=self.count and self.history[-1]:
            self.latched=True
            return True
        return False


def emit(new,old,config):
    det=Detector(*config)
    return np.fromiter((det.push(a,b) for a,b in zip(new,old)),bool,count=len(new))


def evaluate(case,flags):
    rows=case[-1]
    times=np.array([r["t"] for r in rows])
    active=bool(case[-2])
    first=np.flatnonzero(flags & (times>.4)&(times<=.65+1e-8)) if active else []
    return dict(any=int(flags.any()),early=int(np.any(flags & (times<=.4))),
                hit=int(len(first)>0),delay=round(float(times[first[0]]-.4),4) if len(first) else None,
                events=int(flags.sum()))


def scores(cases,prior,new):
    _,ca,sa,wa=prior
    _,cb,sb,wb=new
    for case in cases:
        _,vx,wz,_,_,_,raw=case
        yield case,logits(augmented(raw,vx,wz,cb,sb),wb),logits(features(raw,vx,wz,ca,sa),wa)


def measure_config(rows,config,frozen):
    tp,fp,early=0,0,0
    for case,new,old in rows:
        if config is None:
            result,_=classify(case[-1],new,frozen["threshold"],frozen["streak"])
        else:
            result=evaluate(case,emit(new,old,config))
        force=case[-2]
        if force==4.:
            tp+=result["hit"]
        if not force:
            fp+=result["any"]
        else:
            early+=result["early"]
    return tp,fp,early


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    prior=load(ROOT/"sonuclar/ikinci/imu_zaman_checkpoint.json")
    new=load(PREVIOUS/"imu_fit.json")
    frozen=json.loads((PREVIOUS/"imu_yenilik_checkpoint.json").read_text())
    sim=CaptureDuck()
    selection=list(scores(sample(sim,SELECT,8),prior,new))
    baseline=measure_config(selection,None,frozen)
    options=[]
    for high,minimum,window,count in product((.75,.80,.85,.90,.94),(.00,.25,.50,.66),(3,4),(2,3)):
        config=(high,minimum,window,count)
        tp,fp,early=measure_config(selection,config,frozen)
        options.append(((tp>=baseline[0],fp<baseline[1],early<=baseline[2],-fp,tp,-early),
                         config,(tp,fp,early)))
    _,winner,selection_counts=max(options)
    (OUT/"kilitli_ayar.json").write_text(json.dumps(dict(selection=SELECT,blind=BLIND,
        selection_base=baseline,selection_candidate=selection_counts,configuration=winner,
        candidates=options),indent=2))
    rows=[]
    for case,score,old in scores(sample(sim,BLIND,12),prior,new):
        seed,vx,wz,k,d,N,raw=case
        result,flags=classify(raw,score,frozen["threshold"],frozen["streak"])
        result.pop("fallen")
        for name,res in (("mevcut",dict(result,events=int(flags.sum()))),
                         ("guard",evaluate(case,emit(score,old,winner)))):
            rows.append(dict(model=name,seed=seed,vx=vx,wz=wz,case=k,direction=d,N=N,
                phase=raw[20]["phase"] if len(raw)>20 else None,**res))
    with (OUT/"kor_test.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for label in ("mevcut","guard"):
        g=[r for r in rows if r["model"]==label]
        pos=[r for r in g if r["N"]==4.]
        neg=[r for r in g if not r["N"]]
        hit=[r["delay"] for r in pos if r["hit"]]
        print(label,"hit",len(hit),len(pos),"fp",sum(r["any"] for r in neg),len(neg),
              "median_ms",np.median(hit)*1000 if hit else None,flush=True)


if __name__=="__main__":
    main()
