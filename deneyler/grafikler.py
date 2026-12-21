"""Tekrarlanmış deneylere ait grafik, IMU izi ve eşlenmiş faz kayıtları."""
import csv
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"deneyler"))
from parkur import COURSES,MODES,line
from toparlanma import YanAdim,initial_states,old_parameters,trial,DIRECTIONS

OUT=ROOT/"sonuclar"


def records(name):
    with (OUT/name).open() as f:
        return list(csv.DictReader(f))


def motor_phase():
    rows=records("stil_motor_iz.csv")
    motors=[s.removeprefix("olculen_") for s in rows[0] if s.startswith("olculen_")]
    styles=("normal","subay","subay_uzanma","sener-sen")
    x=np.linspace(0.,1.,101)
    fig,axes=plt.subplots(7,2,figsize=(13,16),sharex=True)
    summaries=[]
    with (OUT/"stil_faz_motor.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(("stil","motor","faz","olculen_deg","hedef_deg","dongu_sayisi"))
        for name,style in zip(("Normal","Subay","Uzanma deneyi","Mizahi"),styles):
            s=[r for r in rows if r["stil"]==style]
            contact=np.array([int(r["sol"]) for r in s])
            starts=np.flatnonzero(np.diff(contact)==1)+1
            cycles=[(i,j) for i,j in zip(starts,starts[1:]) if 16<=j-i<=42 and float(s[i]["t_s"])>1.]
            if not cycles:
                raise ValueError(f"{style}: geçerli tam çevrim yok")
            summaries.append((style,len(cycles)))
            for motor,ax in zip(motors,axes.flat):
                means=[]
                for port in ("olculen","hedef"):
                    y=np.array([float(r[f"{port}_{motor}"]) for r in s])
                    aligned=np.array([np.interp(x,np.linspace(0.,1.,j-i+1),y[i:j+1])
                                      for i,j in cycles])
                    means.append(aligned.mean(axis=0))
                ax.plot(100*x,means[0],label=name)
                ax.set_title(motor,fontsize=9)
                ax.grid(alpha=.2)
                writer.writerows((style,motor,float(p),a,b,len(cycles)) for p,a,b in zip(x,*means))
    axes[0,0].legend(loc="best",fontsize=7)
    for a in axes[:,0]:
        a.set_ylabel("Ölçülen açı (°)")
    for a in axes[-1,:]:
        a.set_xlabel("Sol ayak basışından sonraki faz (%)")
    fig.suptitle("Stiller · faza hizalanmış 14 motor")
    fig.tight_layout()
    fig.savefig(OUT/"stil_motor_faz.png",dpi=120)
    plt.close(fig)
    print("FAZ GRAFIGI",summaries)


def environment():
    rows=records("cevre_motor_rms.csv")
    cols=("kaygan","ruzgar","itme","dusme")
    motors=list(dict.fromkeys(r["motor"] for r in rows))
    vals=np.array([[np.mean([float(r["olculen_rms_deg"]) for r in rows
                            if r["senaryo"]==control and r["motor"]==m])
                   for m in motors] for control in cols])
    fig,ax=plt.subplots(figsize=(12,4))
    im=ax.imshow(vals,aspect="auto",cmap="viridis")
    ax.set_xticks(range(len(motors)),motors,rotation=48,ha="right",fontsize=8)
    ax.set_yticks(range(len(cols)),cols)
    fig.colorbar(im,ax=ax,label="Beş başlangıçta ortalama ölçülen açı RMS farkı (°)")
    fig.tight_layout()
    fig.savefig(OUT/"cevre_motor.png",dpi=135)
    plt.close(fig)


def routes():
    rows=records("parkur_iz.csv")
    fig,axes=plt.subplots(1,3,figsize=(12,4),sharey=True)
    x=np.linspace(0,1.5,300)
    for course,ax in zip(COURSES,axes):
        ax.plot(x,line(x,course),"k--",label="Çizgi")
        for mode in MODES:
            group=[r for r in rows if r["parkur"]==course and r["mod"]==mode
                   and float(r["ofset_m"])==.05 and abs(float(r["aci_deg"])-16)<1e-6]
            ax.plot([float(r["x_m"]) for r in group],[float(r["y_m"]) for r in group],label=mode)
        ax.set(xlabel="x (m)",title=course)
        ax.grid(alpha=.25)
    axes[0].set_ylabel("y (m)")
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT/"parkur.png",dpi=135)
    plt.close(fig)


def matched_trace():
    history=records("toparlanma_test.csv")
    item=next(r for r in history if r["vx"]=="0.15" and r["kontrol"]=="onceki"
              and r["yon"]=="sol" and r["toparlandi"]=="1")
    sim=YanAdim()
    state=initial_states(sim,.15,int(item["seed"]),27)[.15,float(item["kosu"])]
    sim.agirliklar,sim.param=old_parameters(.15)
    fig,axes=plt.subplots(3,1,figsize=(9,8),sharex=True)
    summary=[]
    with (OUT/"eslesmis_imu_profili.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(("yon","t_s","itme","egim_deg","z_m","vx","vy","dx","dy",
                    "gyro_x","gyro_y","gyro_z","ivme_x","ivme_y","ivme_z","sol","sag"))
        for d in DIRECTIONS:
            trace=[]
            r=trial(sim,state,.15,d,trace=trace)
            summary.append((d,r["ayakta"],r["toparlandi"],r["toparlanma_s"]))
            a=np.asarray(trace)
            w.writerows((d,*row) for row in trace)
            for ax,col in zip(axes,(2,7,8)):
                ax.plot(a[:,0],a[:,col],label=d)
    for ax,label in zip(axes,("Gövde eğimi (°)","Yanal sapma (m)","Yerel gyro X (rad/s)")):
        ax.axvspan(0.,1.,color="#dddddd",alpha=.5)
        ax.set_ylabel(label)
        ax.grid(alpha=.2)
    axes[0].legend(ncol=4)
    axes[-1].set_xlabel("İtme başlangıcından sonra (s)")
    fig.suptitle(f"Aynı başlangıç · faz {item['faz']} · destek {item['destek']} · 4 N")
    fig.tight_layout()
    fig.savefig(OUT/"eslesmis_imu_profili.png",dpi=135)
    plt.close(fig)
    print("ESLESMIS",item["seed"],item["kosu"],summary)


if __name__=="__main__":
    motor_phase()
    environment()
    routes()
    matched_trace()
