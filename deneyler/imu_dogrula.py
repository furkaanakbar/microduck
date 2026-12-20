"""Faz bazlı IMU artık algılayıcısı ve ayrık koşul doğrulaması."""
import json
from itertools import product

import matplotlib.pyplot as plt
import numpy as np

from faz_denge import OUT, write
from toparlanma import CaptureDuck, DT, DIRECTIONS, initial_states

TRAIN, SELECT = 170501, 170509
TEST = (170541,170549)
MODES = ((.15,0.),(.10,0.),(.08,.42),(.08,-.42))


def record(sim, state, vx, wz, direction, magnitude):
    sim.yukle(state)
    data = sim.mj.data
    force = magnitude * (np.array(DIRECTIONS[direction]) @ np.stack(sim.eksenler()))
    index = sim.mj.model.jnt_qposadr[sim.mj.model.actuator_trnid[:,0]]
    rows = []
    try:
        for i in range(95):
            applied = .4 <= i*DT < 1.4
            data.xfrc_applied[sim.govde,:3] = force if applied else 0.
            sim.step(vx=vx,wz=wz)
            phase = sim.mj.imitation_i
            tilt = np.degrees(np.arccos(np.clip(data.xmat[sim.govde,8],-1.,1.)))
            v = np.r_[data.sensor("gyro").data,data.sensor("accelerometer").data]
            rows.append(dict(t=(i+1)*DT,force=magnitude if applied else 0.,phase=phase,
                tilt=tilt,z=sim.pose()[2],value=v,
                **{f"ctrl_{n}":a for n,a in zip(sim.mj.actuator_names,data.ctrl)},
                **{f"angle_{n}":a for n,a in zip(sim.mj.actuator_names,data.qpos[index])},
                **{f"tq_{n}":a for n,a in zip(sim.mj.actuator_names,data.actuator_force)}))
            if sim.pose()[2] < .10 or tilt >= 60.:
                break
    finally:
        data.xfrc_applied[sim.govde,:3] = 0.
    return rows


def sample(sim, seeds, count, active=True):
    for seed,(vx,wz) in product(seeds,MODES):
        for (_,case),state in initial_states(sim,vx,seed,count).items():
            yield seed,vx,wz,case,"yok",0.,record(sim,state,vx,wz,"on",0.)
            if active:
                for name,magnitude in product(DIRECTIONS,(2.,4.)):
                    yield seed,vx,wz,case,name,magnitude,record(sim,state,vx,wz,name,magnitude)


def template(clean):
    centers,scales={},{}
    for vx,wz in MODES:
        xs=[r for _,u,w,_,_,_,rows in clean if (u,w)==(vx,wz) for r in rows]
        for phase in range(27):
            x=np.array([r["value"] for r in xs if int(r["phase"])==phase])
            q=np.median(x,axis=0)
            centers[vx,wz,phase]=q
            scales[vx,wz,phase]=np.maximum(1.4826*np.median(abs(x-q),axis=0),
                                           [.22,.22,.22,1.,1.,1.])
    return centers,scales


def indications(rows,vx,wz,centers,scales):
    values=[]
    for r in rows:
        k=(vx,wz,int(r["phase"]))
        values.append(float(np.linalg.norm((r["value"]-centers[k])/scales[k])))
    return np.asarray(values)


def classify(rows, values, threshold, streak):
    times=np.array([r["t"] for r in rows])
    hits=np.convolve(values>threshold,np.ones(streak,dtype=int),mode="full")[:len(times)]==streak
    early=bool(np.any(hits & (times<=.4)))
    applied=any(r["force"] for r in rows)
    detected=np.flatnonzero(hits & (times>.4) & (times<=.65+1e-8)) if applied else []
    latency=round(times[detected[0]]-.4,4) if len(detected) else None
    return dict(early=int(early),any=int(np.any(hits)),hit=int(latency is not None),
                delay=latency,fallen=int(rows[-1]["tilt"]>=60. or rows[-1]["z"]<.1)),hits


def main():
    OUT.mkdir(exist_ok=True)
    sim=CaptureDuck()
    centers,scales=template(list(sample(sim,(TRAIN,),12,active=False)))
    chooser=[(r,indications(r,u,w,centers,scales),f) for _,u,w,_,_,f,r in sample(sim,(SELECT,),5)]
    options=[]
    for threshold,streak in product((4.,5.,6.,7.,8.,10.,12.,15.),(1,2,3)):
        evaluated=[(classify(r,ind,threshold,streak)[0],f) for r,ind,f in chooser]
        fp=sum(a["any"] for a,f in evaluated if not f)
        early=sum(a["early"] for a,f in evaluated if f)
        tp=sum(a["hit"] for a,f in evaluated if f==4)
        options.append(((fp==0, tp,-early,-fp),threshold,streak))
    _,threshold,streak=max(options)
    settings=dict(train=TRAIN,selection=SELECT,blind=TEST,threshold=threshold,streak=streak,
        deadline_s=.25,template={str(k):[q.tolist(),scales[k].tolist()] for k,q in centers.items()})
    (OUT/"imu_checkpoint.json").write_text(json.dumps(settings,indent=2))
    result=[]; trace=[]
    for seed,vx,wz,case,direction,f,rows in sample(sim,TEST,9):
        ind=indications(rows,vx,wz,centers,scales)
        score,hits=classify(rows,ind,threshold,streak)
        result.append(dict(seed=seed,vx=vx,wz=wz,kosu=case,yon=direction,N=f,**score))
        if seed==TEST[0] and (vx,wz)==MODES[0] and (not trace or case==trace[0]["kosu"]):
            for row,i,hit in zip(rows,ind,hits):
                row=row.copy()
                val=row.pop("value")
                trace.append(dict(kosu=case,yon=direction,N=f,score=i,trigger=int(hit),
                    **{f"imu_{j}":v for j,v in enumerate(val)},**row))
    write("imu_test.csv",result)
    write("imu_iz.csv",trace)
    plot(trace,threshold)


def plot(rows,threshold,filename="imu_zaman.png"):
    fig,axes=plt.subplots(4,1,figsize=(10,8),sharex=True)
    for direction,force in [("yok",0.),*((d,4.) for d in DIRECTIONS)]:
        x=[r for r in rows if r["yon"]==direction and r["N"]==force]
        t=[r["t"] for r in x]
        axes[0].plot(t,[np.linalg.norm([r[f"imu_{j}"] for j in range(3)]) for r in x],label=direction)
        axes[1].plot(t,[r["score"] for r in x])
        flagged=[r for r in x if r["trigger"]]
        axes[1].scatter([r["t"] for r in flagged],[r["score"] for r in flagged],s=4)
        axes[2].plot(t,[r["tilt"] for r in x])
        axes[3].plot(t,[r["tq_left_ankle"] for r in x])
    axes[1].axhline(threshold,c="gray",ls=":")
    for ax,label in zip(axes,("Gyro normu (rad/s)","Algılama skoru","Gövde eğimi (°)","Sol bilek torku (Nm)")):
        ax.set_ylabel(label)
        ax.axvspan(.4,1.4,color="gray",alpha=.10)
        ax.grid(alpha=.25)
    axes[0].legend(ncol=5)
    axes[-1].set_xlabel("Zaman (s)")
    fig.tight_layout()
    fig.savefig(OUT/filename,dpi=130)
    plt.close(fig)


if __name__=="__main__":
    main()
