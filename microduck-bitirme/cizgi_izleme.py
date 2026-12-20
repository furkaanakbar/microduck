"""Aşama 5. Sanal kamera görüntüsünden MuJoCo çizgi izleme."""
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from yuruyus_olcum import NORMAL, Yuruyus

OUT = Path(__file__).resolve().parent/"olcum"
W,H=96,64
u,v=np.meshgrid((np.arange(W)-(W-1)/2)/68.,
                (np.arange(H)-(H-1)/2)/68.)
pitch=np.deg2rad(38.)
rays=np.stack((np.cos(pitch)-v*np.sin(pitch),-u,-np.sin(pitch)-v*np.cos(pitch)),axis=-1)


def line(x, offset):
    return offset+.070*np.sin(2.5*x)


def image(position, rotation, offset):
    origin=position+rotation@np.array([.075,0.,.051])
    direction=rays@rotation.T
    down=direction[:,:,2]<-.01
    t=np.zeros((H,W))
    t[down]=-origin[2]/direction[:,:,2][down]
    hit=origin+direction*t[:,:,None]
    on_line=down & (np.abs(hit[:,:,1]-line(hit[:,:,0],offset))<.014)
    return np.where(on_line,20,226).astype(np.uint8)


def command(gray):
    centers=[]
    for row in range(22,54):
        dark=np.flatnonzero(gray[row]<70)
        if 1<=len(dark)<=16:
            centers.append((row,float(dark.mean())))
    if len(centers)<10:
        return 0.,0.,None,None
    y,x=np.array(centers).T
    b,a=np.polyfit(y,x,1)
    offset=((W-1)/2-(a+38*b))/(W/2)
    heading=20*b/(W/2)
    yaw=float(np.clip(1.5*offset+.72*heading,-.6,.6))
    speed=.15-.028*min(1.,abs(yaw)/.6)
    return speed,yaw,offset,heading


def trial(offset, use_camera):
    sim=Yuruyus(NORMAL)
    sim.run(1.)
    d=sim.mj.data
    trail=[]
    frames=[]
    t=0.
    for i in range(150):
        pos=d.xpos[sim.govde].copy()
        rot=d.xmat[sim.govde].reshape(3,3)
        im=image(pos,rot,offset)
        vx,wz,e,a=command(im)
        if i in (0,45,95):
            frames.append(im)
        if not use_camera:
            vx,wz=.15,0.
        for _ in range(5):
            sim.step(vx=vx,wz=wz,seconds=.02)
        t+=.10
        x,y,z,_=sim.pose()
        tilt=np.degrees(np.arccos(np.clip(d.xmat[sim.govde,8],-1.,1.)))
        fall=z<.10 or tilt>=60
        trail.append((t,x,y,y-line(x,offset),int(e is not None),vx,wz,e,a,int(fall)))
        if fall:
            break
    return trail,frames


def main():
    OUT.mkdir(exist_ok=True)
    rows=[]
    summary=[]
    fig,axs=plt.subplots(2,3,figsize=(13,6))
    for j,offset in enumerate((-.045,0.,.045)):
        for use in (False,True):
            vals,frames=trial(offset,use)
            rows.extend((offset,int(use),*row) for row in vals)
            t,x,y,e,visible,*_=np.asarray([row[:5] for row in vals]).T
            summary.append((offset,int(use),int(vals[-1][-1]==0),len(vals),float(x[-1]-x[0]),
                            float(np.sqrt(np.mean(e**2))),float(np.max(abs(e))),float(visible.mean())))
            axs[0,j].plot(x,y,label="Kamera" if use else "Düz komut")
            if use and len(frames)>1:
                axs[1,j].imshow(frames[1],cmap="gray",vmin=0,vmax=255)
        xx=np.linspace(0,1.45,200)
        axs[0,j].plot(xx,line(xx,offset),ls="--",color="k",label="Çizgi")
        axs[0,j].set_title(f"Başlangıç çizgi ofseti {offset*100:+.1f} cm")
        axs[0,j].set(xlabel="x (m)",ylabel="y (m)")
        axs[0,j].grid(alpha=.2)
        axs[1,j].axis("off")
    axs[0,0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT/"cizgi_demo.png",dpi=135)
    plt.close(fig)
    for path,head,data in (
        ("cizgi_iz.csv",("ofset_m","kamera","t_s","x_m","y_m","hata_m","cizgi_var","vx","wz","goruntu_ofseti","goruntu_acisi_yaklasik","dustu"),rows),
        ("cizgi_ozet.csv",("ofset_m","kamera","ayakta","ornek","ilerleme_m","rmse_m","maks_hata_m","gorunur_oran"),summary)):
        with (OUT/path).open("w",newline="",encoding="utf-8-sig") as f:
            w=csv.writer(f); w.writerow(head); w.writerows(data)
    print(summary)


if __name__=="__main__":
    main()
