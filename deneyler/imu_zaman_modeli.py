"""Fazdan arındırılmış nedensel IMU penceresi için gözetimli algılama."""
import json
from itertools import product

import numpy as np

from imu_dogrula import TRAIN,SELECT,TEST,CaptureDuck,sample,template,classify,plot
from faz_denge import OUT,write


def features(rows,vx,wz,centers,scales):
    x=np.array([(r["value"]-centers[vx,wz,int(r["phase"])])/scales[vx,wz,int(r["phase"])] for r in rows])
    x=np.clip(x,-12.,12.)
    s=np.vstack((np.zeros(x.shape[1]),np.cumsum(x,axis=0)))
    end=np.arange(1,len(x)+1)
    columns=[x,np.abs(x)]
    for width in (3,6,10):
        start=np.maximum(0,end-width)
        mean=(s[end]-s[start])/(end-start)[:,None]
        columns.extend([mean,np.abs(mean)])
    return np.hstack(columns)


def model_fit(cases):
    matrices=[]
    targets=[]
    for case,x in cases:
        rows=case[-1]
        t=np.asarray([r["t"] for r in rows])
        n=case[-2]
        valid=(t<.40) | ((.44<=t)&(t<=.66)) | (not n)
        matrices.append(x[valid])
        targets.append(((t[valid]>=.44)&(n>0)).astype(float))
    x=np.vstack(matrices)
    y=np.concatenate(targets)
    mu=x.mean(0)
    sigma=np.maximum(x.std(0),.30)
    x=np.c_[np.ones(len(x)),(x-mu)/sigma]
    w=np.zeros(x.shape[1])
    weight=np.where(y>0,.50/max(y.mean(),1e-9),.50/(1-y.mean()))
    for _ in range(240):
        p=1/(1+np.exp(-np.clip(x@w,-30,30)))
        w-=.06*(x.T@(weight*(p-y))/len(x)+.008*np.r_[0.,w[1:]])
    return mu,sigma,w


def logits(x,params):
    mean,sigma,w=params
    return 1/(1+np.exp(-np.clip(w[0]+((x-mean)/sigma)@w[1:],-30,30)))


def main():
    sim=CaptureDuck()
    centers,scales=template(list(sample(sim,(TRAIN,),12,active=False)))
    def data(seeds,count):
        return [(case,features(case[-1],case[1],case[2],centers,scales)) for case in sample(sim,seeds,count)]
    model=model_fit(data((TRAIN,),9))
    chooser=[(a[-1],logits(x,model),a[-2]) for a,x in data((SELECT,),7)]
    def evaluate(t,s):
        scored=[(classify(r,v,t,s)[0],f) for r,v,f in chooser]
        false=sum(int(a["any"]) for a,f in scored if not f)
        pre=sum(int(a["early"]) for a,f in scored if f)
        hit=sum(a["hit"] for a,f in scored if f==4.)
        return (false<=1,pre<=16,hit,-false,-pre)
    _,threshold,streak=max((evaluate(t,s),t,s) for t,s in product(np.arange(.50,.995,.025),range(1,5)))
    rows=[]
    trace=[]
    for (seed,vx,wz,case,direction,f,raw),x in data(TEST,9):
        score=logits(x,model)
        result,hits=classify(raw,score,threshold,streak)
        rows.append(dict(seed=seed,vx=vx,wz=wz,kosu=case,yon=direction,N=f,**result))
        if seed==TEST[0] and (vx,wz)==(.15,0.) and (not trace or case==trace[0]["kosu"]):
            for row,value,hit in zip(raw,score,hits):
                row=row.copy()
                val=row.pop("value")
                trace.append(dict(kosu=case,yon=direction,N=f,score=value,trigger=int(hit),
                    **{f"imu_{j}":v for j,v in enumerate(val)},**row))
    write("imu_zaman_test.csv",rows)
    write("imu_zaman_iz.csv",trace)
    plot(trace,threshold,filename="imu_zaman_modeli.png")
    (OUT/"imu_zaman_checkpoint.json").write_text(json.dumps(dict(seeds=[TRAIN,SELECT,TEST],
        threshold=threshold,streak=streak,weights=[x.tolist() for x in model],
        template={str(key):[mu.tolist(),scales[key].tolist()] for key,mu in centers.items()}),indent=2))


if __name__=="__main__":
    main()
