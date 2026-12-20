"""Hard-negative-aware calibration for the frozen early-impact detector."""
import csv
import json
from itertools import product

import numpy as np

from imu_dogrula import CaptureDuck, classify, sample
from imu_guvenlik import OUT
from imu_birlesim import load
from imu_yenilik import OUT as PREVIOUS, ROOT, augmented, logits

FIT=(420301,420303)
SELECT=(420309,420311)
TEST=(420341,420349)


def log_odds(x):
    a=np.clip(x,1e-5,1-1e-5)
    return np.log(a/(1-a))


def encode(raw,vx,wz,model):
    _,centers,scales,params=model
    features=augmented(raw,vx,wz,centers,scales)
    p=logits(features,params)
    z=log_odds(p)
    short=z[np.maximum(0,np.arange(len(z))-2)]
    past=z[np.maximum(0,np.arange(len(z))-7)]
    return p,np.c_[z,np.minimum(z,short),z-past,features[:,0:12],
                   features[:,24:36],np.repeat([[vx*5,wz]],len(p),axis=0)]


def train(rows):
    xs=[]
    ys=[]
    weights=[]
    for case,base,x in rows:
        force=case[-2]
        t=np.asarray([r["t"] for r in case[-1]])
        positive=(force>=2.)&(t>=.44)&(t<=.64)
        before=t<=.40
        include=before | positive | (force==0.)
        xs.append(x[include])
        ys.append(positive[include])
        # Emphasize false alarms around difficult motion transients.
        cost=np.where(positive,4.0 if force==4. else 1.5,1.+3.*base**2)
        weights.append(cost[include])
    x=np.vstack(xs)
    y=np.concatenate(ys)
    weights=np.concatenate(weights)
    weights*=np.where(y,.5/weights[y].sum(),.5/weights[~y].sum())
    mean=x.mean(0)
    scale=np.maximum(x.std(0),.22)
    x=np.c_[np.ones(len(x)),(x-mean)/scale]
    w=np.zeros(x.shape[1])
    for _ in range(250):
        p=1/(1+np.exp(-np.clip(x@w,-30,30)))
        w-=.09*(x.T@(weights*(p-y))+.012*np.r_[0.,w[1:]])
    return mean,scale,w


def probability(x,model):
    mean,s,w=model
    return 1./(1.+np.exp(-np.clip(w[0]+((x-mean)/s)@w[1:],-30,30)))


def summary(selection, mix, threshold, streak):
    scores=[]
    for case,base,calibrated in selection:
        values=mix*base+(1.-mix)*calibrated
        result,_=classify(case[-1],values,threshold,streak)
        scores.append((case[-2],result))
    return (sum(r["hit"] for f,r in scores if f==4.),
            sum(r["any"] for f,r in scores if not f),
            sum(r["early"] for f,r in scores if f))


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    trained=load(PREVIOUS/"imu_fit.json")
    frozen=json.loads((PREVIOUS/"imu_yenilik_checkpoint.json").read_text())
    sim=CaptureDuck()
    def dataset(seeds,n):
        def form(case):
            _,vx,wz,_,_,_,raw=case
            base,x=encode(raw,vx,wz,trained)
            return case,base,x
        return (form(c) for c in sample(sim,seeds,n))
    model=train(dataset(FIT,10))
    selection=[(c,p,probability(x,model)) for c,p,x in dataset(SELECT,9)]
    baseline=summary(selection,1.,frozen["threshold"],frozen["streak"])
    configurations=[]
    for mix,t,k in product((.40,.55,.70,.82),(.69,.74,.79,.83,.87,.91,.95),(1,2,3)):
        tp,fp,early=summary(selection,mix,t,k)
        configurations.append(((tp>=baseline[0],fp<baseline[1],early<=baseline[2],-fp,tp,-early),
                               (mix,t,k),(tp,fp,early)))
    _,(mix,threshold,streak),selection_candidate=max(configurations)
    (OUT/"kalibrasyon_ayar.json").write_text(json.dumps(dict(train=FIT,selection=SELECT,blind=TEST,
         mixture=mix,threshold=threshold,streak=streak,selection_baseline=baseline,
         selection_candidate=selection_candidate,parameters=[x.tolist() for x in model]),indent=2))
    rows=[]
    for case,p,x in dataset(TEST,12):
        seed,vx,wz,k,d,N,raw=case
        for name,values,t,n in (
             ("mevcut",p,frozen["threshold"],frozen["streak"]),
             ("kalibre",mix*p+(1.-mix)*probability(x,model),threshold,streak)):
            result,_=classify(raw,values,t,n)
            rows.append(dict(model=name,seed=seed,vx=vx,wz=wz,case=k,direction=d,N=N,
                phase=raw[20]["phase"] if len(raw)>20 else None,**result))
    with (OUT/"kalibre_kor_test.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for name in ("mevcut","kalibre"):
        data=[r for r in rows if r["model"]==name]
        hits=[r["delay"] for r in data if r["N"]==4. and r["hit"]]
        print(name,len(hits),sum(r["any"] for r in data if not r["N"]),
              1000*np.median(hits) if hits else None,flush=True)


if __name__=="__main__":
    main()
