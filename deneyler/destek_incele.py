"""Gerçek zemin temaslarından konveks zarf ve eşlenmiş destek izleri."""
import csv
import json

import matplotlib.pyplot as plt
import numpy as np

from faz_denge import BLIND, OUT, PhaseDuck, contacts, posture, starts, write
from toparlanma import DIRECTIONS, old_parameters, trial
from yone_duyarli import DirectionalDuck


def hull(points):
    points=sorted({tuple(p) for p in points})
    if len(points)<3:
        return np.asarray(points)
    def half(path):
        boundary=[]
        for p in path:
            while len(boundary)>=2:
                a,b=boundary[-2:]
                cross=(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
                if cross>1e-12:
                    break
                boundary.pop()
            boundary.append(p)
        return boundary[:-1]
    return np.asarray(half(points)+half(reversed(points)))


def signed_distance(poly,p):
    if not len(poly):
        return float("nan")
    if len(poly)==1:
        return -float(np.linalg.norm(p-poly[0]))
    edge=np.roll(poly,-1,axis=0)-poly
    u=p-poly
    dot=np.clip((edge*u).sum(1)/(edge*edge).sum(1),0.,1.)
    dist=float(np.linalg.norm(u-dot[:,None]*edge,axis=1).min())
    interior=len(poly)>=3 and np.all(edge[:,0]*u[:,1]-edge[:,1]*u[:,0]>=0.)
    return dist if interior else -dist


def main():
    records=[]
    metadata={}
    for vx in (0.,.15):
        s=PhaseDuck()
        if not vx:
            s.par=np.array(json.loads((OUT.parent/"durus_ayar.json").read_text())["parameter"])
        selected=json.loads((OUT/"faz_checkpoint.json").read_text())[str(vx)]["setting"]
        source=starts(PhaseDuck(),vx,BLIND[0],27)
        nominal=DirectionalDuck() if vx else s
        if vx:
            nominal.set_legacy(old_parameters(vx))
            nominal.params=np.array(json.loads((OUT.parent/"yon_ayar.json").read_text())["results"][str(vx)]["settings"])
        m=s.mj.model
        metadata[str(vx)]=dict(mass_kg=float(m.body_mass.sum()),
                             limit_Nm=m.actuator_forcerange.tolist(),
                             slew_rad_s=s.mj.max_motor_velocity)
        for k in (0,8,16):
            for direction in DIRECTIONS:
                for name,model,config in (("79_5",nominal,None),("faz_adayi",s,selected)):
                    model.setting=config
                    state=source[k]
                    def sample(force,fallen):
                        d=model.mj.data
                        basis,com,velocity,cp=posture(model)
                        p,f=contacts(model)
                        poly=hull(p@basis.T)
                        gm=basis@com
                        torque=d.actuator_force
                        saturation=int(np.sum((np.abs(torque)>=m.actuator_forcerange[:,1]-1e-5)
                                              & m.actuator_forcelimited.astype(bool)))
                        records.append(dict(vx=vx,kosu=k,yon=direction,kontrol=name,
                            t=round(d.time-state[0][0],5),N=np.linalg.norm(force),
                            sol=int(model.mj.get_feet_contacts(d)[0]),sag=int(model.mj.get_feet_contacts(d)[1]),
                            faz=model.mj.imitation_i,com_z=com[2],com_poligon_m=signed_distance(poly,gm),
                            cp_poligon_m=signed_distance(poly,cp),poligon_n=len(poly),
                            zmp_baski_x= (p.T@f[:,2])@basis[0]/f[:,2].sum() if f[:,2].sum()>1. else np.nan,
                            govde_egim_deg=np.degrees(np.arccos(np.clip(d.xmat[model.govde,8],-1,1))),
                            en_buyuk_tork_Nm=np.abs(torque).max(),tork_doyan=saturation,dustu=int(fallen)))
                        return True
                    trial(model,state,vx,direction,4.,draw=sample)
    write("destek_poligon.csv",records)
    (OUT/"model_sinirlari.json").write_text(json.dumps(metadata,indent=2))
    fig,axes=plt.subplots(3,1,sharex=True,figsize=(10,7))
    for name in ("79_5","faz_adayi"):
        q=[r for r in records if r["vx"]==.15 and r["yon"]=="sag" and r["kosu"]==0 and r["kontrol"]==name]
        for ax,key in zip(axes,("cp_poligon_m","govde_egim_deg","en_buyuk_tork_Nm")):
            ax.plot([r["t"] for r in q],[r[key] for r in q],label=name)
    for ax,label in zip(axes,("CP-zarf uzaklığı (m)","Gövde eğimi (°)","Tepe motor torku (Nm)")):
        ax.axvspan(0.,1.,color="gray",alpha=.12)
        ax.grid(alpha=.2)
        ax.set_ylabel(label)
    axes[0].axhline(0,ls=":",c="gray")
    axes[0].legend()
    axes[-1].set_xlabel("İtmeden sonra zaman (s)")
    fig.tight_layout()
    fig.savefig(OUT/"destek_poligon.png",dpi=140)


if __name__=="__main__":
    main()
