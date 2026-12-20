"""Simülasyonda görüntüye veya konuma dayalı çizgi izleme."""
import argparse
import csv
from itertools import product
from pathlib import Path
import sys

import mujoco
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"microduck-bitirme")]
from cizgi_izleme import command, rays
from yuruyus_olcum import NORMAL,Yuruyus

COURSES=("duz","egik","viraj")
MODES=("goruntu","konum")
DT=.10


def line(x,course):
    if course=="egik":
        return .26*x
    if course=="viraj":
        return .11*np.sin(2.8*x)
    return np.zeros_like(x)


def tangent(x,course):
    return float(np.arctan2(line(x+.005,course)-line(x-.005,course),.01))


def camera_image(position,rotation,course):
    origin=position+rotation@np.array([.075,0.,.051])
    direction=rays@rotation.T
    down=direction[:,:,2]<-.01
    distance=np.zeros(direction.shape[:2])
    distance[down]=-origin[2]/direction[:,:,2][down]
    point=origin+distance[:,:,None]*direction
    stripe=down & (np.abs(point[:,:,1]-line(point[:,:,0],course))<.014)
    return np.where(stripe,20,226).astype(np.uint8)


def cross_track(x,y,course):
    # Signed, orthogonal distance to a polyline with 5 mm sampling.
    nodes=np.linspace(x-.35,x+.35,141)
    p=np.column_stack((nodes,line(nodes,course)))
    seg=np.diff(p,axis=0)
    v=np.array([x,y])-p[:-1]
    u=np.clip(np.sum(v*seg,axis=1)/np.sum(seg**2,axis=1),0.,1.)
    d=v-u[:,None]*seg
    idx=int(np.argmin(np.sum(d**2,axis=1)))
    cross=seg[idx,0]*d[idx,1]-seg[idx,1]*d[idx,0]
    return float(np.copysign(np.linalg.norm(d[idx]),cross))


def inputs(sim,course,mode):
    if mode=="goruntu":
        d=sim.mj.data
        gray=camera_image(d.xpos[sim.govde],d.xmat[sim.govde].reshape(3,3),course)
        vx,wz,error,_=command(gray)
        return vx,wz,error is not None
    x,y,_,_=sim.pose()
    error=cross_track(x,y,course)
    head=tangent(x+.16,course)
    delta=head-sim._yaw()
    delta=np.arctan2(np.sin(delta),np.cos(delta))
    turn=float(np.clip(1.45*delta-3.2*error,-.60,.60))
    return .15-.026*abs(turn)/.60,turn,True


def start(course,offset,angle):
    sim=Yuruyus(NORMAL)
    sim.run(1.)
    d=sim.mj.data
    idx=sim._qadr
    d.qpos[idx+1]+=offset
    a=angle+tangent(float(d.qpos[idx]),course)
    yaw=np.array([np.cos(a/2),0.,0.,np.sin(a/2)])
    current=d.qpos[idx+3:idx+7].copy()
    mujoco.mju_mulQuat(d.qpos[idx+3:idx+7],yaw,current)
    mujoco.mj_forward(sim.mj.model,d)
    sim._yaw_prev=sim._yaw()
    sim.yaw_total=0.
    return sim


def trial(course,mode,offset,angle):
    sim=start(course,offset,angle)
    begin=sim.pose()[0]
    rows=[]
    fallen=False
    for i in range(150):
        vx,wz,visible=inputs(sim,course,mode)
        sim.step(vx=vx,wz=wz,seconds=DT)
        x,y,z,_=sim.pose()
        error=cross_track(x,y,course)
        tilt=np.degrees(np.arccos(np.clip(sim.mj.data.xmat[sim.govde,8],-1.,1.)))
        fallen=z<.10 or tilt>=60
        rows.append(((i+1)*DT,x,y,error,vx,wz,int(visible),int(fallen)))
        if fallen:
            break
    a=np.asarray(rows)
    rmse=float(np.sqrt(np.mean(a[:,3]**2)))
    advance=float(a[-1,1]-begin)
    accepted=not fallen and rmse<=.05 and advance>=.65
    return dict(parkur=course,mod=mode,ofset_m=offset,aci_deg=np.degrees(angle),
                ayakta=int(not fallen),gecti=int(accepted),rmse_cm=100*rmse,
                sapma_cm=100*np.abs(a[:,3]).max(),ilerleme_m=advance,
                algilama_orani=float(a[:,6].mean())),a


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=ROOT/"sonuclar")
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    reports=[]
    with (args.output/"parkur_iz.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(("parkur","mod","ofset_m","aci_deg","t_s","x_m","y_m",
                    "sapma_m","vx","wz","algilandi","dustu"))
        for course,mode,offset,angle in product(COURSES,MODES,(-.05,0.,.05),(-16,0,16)):
            report,a=trial(course,mode,offset,np.deg2rad(angle))
            reports.append(report)
            w.writerows((course,mode,offset,angle,*row) for row in np.round(a,6))
    with (args.output/"parkur_ozet.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=reports[0])
        w.writeheader()
        w.writerows(reports)
    for course,mode in product(COURSES,MODES):
        group=[r for r in reports if r["parkur"]==course and r["mod"]==mode]
        print(course,mode,sum(r["gecti"] for r in group),len(group),
              round(np.mean([r["rmse_cm"] for r in group]),2))


if __name__=="__main__":
    main()
