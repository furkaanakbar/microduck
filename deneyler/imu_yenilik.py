"""Faz koşullu değişim ve kısa pencereli doğrusal olmayan itme algılama."""
import json
import numpy as np

from imu_dogrula import CaptureDuck, classify, sample, template
from imu_zaman_modeli import model_fit, logits, features
from faz_denge import ROOT, write
import faz_denge

OUT=ROOT/"sonuclar"/"ucuncu"
TRAIN,SELECT,BLIND=271101,271109,(271141,271149)


def augmented(rows,vx,wz,centers,scales):
    base=features(rows,vx,wz,centers,scales)
    residual=base[:,:6]
    # Contrast present motion with the 100 ms window immediately before it.
    past=residual[np.maximum(0,np.arange(len(residual))-5)]
    change=residual-past
    phase=np.array([r["phase"] for r in rows])*2*np.pi/27
    tone=np.column_stack((np.sin(phase),np.cos(phase)))
    cross=(residual[:,:,None]*tone[:,None,:]).reshape(len(rows),-1)
    power=np.minimum(base[:,:24]**2,36)
    return np.hstack((base,change,np.abs(change),cross,power))


def metrics(cases,threshold,streak):
    counts=np.zeros(4,dtype=int)
    for case,scores in cases:
        f=case[-2]
        out,_=classify(case[-1],scores,threshold,streak)
        counts+=np.array([int(not f)*out["any"],int(f==4.)*out["hit"],
                          int(f!=0)*out["early"],int(f==2.)*out["hit"]])
    return tuple(map(int,counts))


def main():
    OUT.mkdir(exist_ok=True)
    faz_denge.OUT=OUT
    sim=CaptureDuck()
    centers,scales=template(list(sample(sim,(TRAIN,),12,active=False)))
    prior=json.loads((ROOT/"sonuclar/ikinci/imu_zaman_checkpoint.json").read_text())
    prior_mean,prior_scale={},{}
    import ast
    for key,(mu,scale) in prior["template"].items():
        prior_mean[ast.literal_eval(key)]=np.asarray(mu)
        prior_scale[ast.literal_eval(key)]=np.asarray(scale)
    old_params=[np.asarray(v) for v in prior["weights"]]
    fit=[(case,augmented(case[-1],case[1],case[2],centers,scales)) for case in sample(sim,(TRAIN,),11)]
    params=model_fit(fit)
    (OUT/"imu_fit.json").write_text(json.dumps({"train":TRAIN,"weights":[v.tolist() for v in params],
        "template":{str(k):[v.tolist(),scales[k].tolist()] for k,v in centers.items()}}))
    def new_scores(c):
        return logits(augmented(c[-1],c[1],c[2],centers,scales),params)
    def old_scores(c):
        return logits(features(c[-1],c[1],c[2],prior_mean,prior_scale),old_params)
    selection=[(c,new_scores(c)) for c in sample(sim,(SELECT,),12)]
    options=[]
    for t in np.arange(.48,.981,.02):
        for streak in (1,2,3,4):
            fp,hit,early,low=metrics(selection,t,streak)
            options.append(((fp<=1,early<=10,hit,-fp,-early,low),float(t),streak))
    best,t,streak=max(options)
    (OUT/"imu_yenilik_checkpoint.json").write_text(json.dumps(dict(selection=SELECT,blind=BLIND,
        threshold=t,streak=streak,score=best,all_options=options),indent=2))
    rows=[]
    for case in sample(sim,BLIND,9):
        seed,vx,wz,k,direction,force,raw=case
        for name,scores,threshold,count in (
            ("zaman",old_scores(case),prior["threshold"],prior["streak"]),
            ("yenilik",new_scores(case),t,streak)):
            result,_=classify(raw,scores,threshold,count)
            rows.append(dict(model=name,seed=seed,vx=vx,wz=wz,case=k,phase_at_push=raw[20]["phase"] if len(raw)>20 else "",
                             direction=direction,N=force,**result))
    write("imu_ucuncu.csv",rows)
    for name in ("zaman","yenilik"):
        results=[r for r in rows if r["model"]==name]
        positive=[r for r in results if r["N"]==4 and r["hit"]]
        print(name,"tp",len(positive),"fp",sum(r["any"] for r in results if not r["N"]),
              "ms",1000*np.median([r["delay"] for r in positive]),flush=True)


if __name__=="__main__":
    main()
