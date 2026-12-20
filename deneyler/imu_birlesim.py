"""İki sabit IMU algılayıcısını ayrı seçme ve test kümelerinde karşılaştır."""
import ast
import json
from itertools import product

import numpy as np

import faz_denge
from imu_dogrula import CaptureDuck,classify,sample
from imu_yenilik import OUT,ROOT,augmented,features,logits,metrics

SELECT,BLIND=271209,(271241,271249)


def load(path):
    cfg=json.loads(path.read_text())
    center,scale={},{}
    for key,(a,b) in cfg["template"].items():
        center[ast.literal_eval(key)]=np.array(a)
        scale[ast.literal_eval(key)]=np.array(b)
    return cfg,center,scale,[np.array(x) for x in cfg["weights"]]


def main():
    faz_denge.OUT=OUT
    old,ca,sa,wa=load(ROOT/"sonuclar/ikinci/imu_zaman_checkpoint.json")
    _,cb,sb,wb=load(OUT/"imu_fit.json")
    new=json.loads((OUT/"imu_yenilik_checkpoint.json").read_text())
    sim=CaptureDuck()
    def paired(seeds,count):
        for c in sample(sim,seeds,count):
            _,vx,wz,_,_,_,raw=c
            yield c,logits(features(raw,vx,wz,ca,sa),wa),logits(augmented(raw,vx,wz,cb,sb),wb)
    choice=list(paired((SELECT,),20))
    options=[]
    for weight,t,streak in product((.25,.45,.65,.8),(.78,.82,.86,.9,.93,.95),range(2,5)):
        fp,hit,early,low=metrics([(c,weight*a+(1-weight)*b) for c,a,b in choice],t,streak)
        options.append(((fp<=2,early<=12,hit,-fp,-early,low),weight,t,streak))
    rank,w,t,streak=max(options)
    (OUT/"imu_birlesim_checkpoint.json").write_text(json.dumps(dict(selection=SELECT,blind=BLIND,
        weight=w,threshold=t,streak=streak,selection_counts=rank,alternatives=options),indent=2))
    rows=[]
    for c,a,b in paired(BLIND,9):
        seed,vx,wz,case,d,f,raw=c
        for label,values,threshold,n in (
             ("zaman",a,old["threshold"],old["streak"]),
             ("yenilik",b,new["threshold"],new["streak"]),("birlesim",w*a+(1-w)*b,t,streak)):
            endpoint,_=classify(raw,values,threshold,n)
            rows.append(dict(model=label,seed=seed,vx=vx,wz=wz,case=case,direction=d,N=f,**endpoint))
    faz_denge.write("imu_birlesim.csv",rows)
    for name in ("zaman","yenilik","birlesim"):
        chosen=[r for r in rows if r["model"]==name]
        hit=[r for r in chosen if r["N"]==4. and r["hit"]]
        print(name,len(hit),sum(r["any"] for r in chosen if not r["N"]),
              np.median([r["delay"] for r in hit]),flush=True)


if __name__=="__main__":
    main()
