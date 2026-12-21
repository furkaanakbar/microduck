"""Yayımlanmış ham izlerden grafik ve gruplandırılmış tablolara."""
import argparse
from collections import defaultdict
import csv
import gzip
from pathlib import Path
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from kalkma import OUT, write_rows
from parkur import line

STYLES={"normal":"#646c79","konum":"#16705e","goruntu":"#2d55ac","goruntu-arama":"#ce591c"}


def route_figures(output):
    groups=defaultdict(list)
    with (output/"rota_ozet.csv").open() as f:
        for r in csv.DictReader(f):
            groups[r["kosul"],r["mod"]].append(r)
    summary=[]
    for (case,mode),rows in groups.items():
        record=dict(kosul=case,mod=mode,n=len(rows))
        for key in ("dustu","cikti","dondu","dondu_ve_yurudu","hedefe_vardi","kesintisiz",
                    "takip_basari","yeniden_buldu","sonda_yurudu"):
            record[key]=sum(int(r[key]) for r in rows)
        record["max_sapma_cm"]=round(max(float(r["maks_cm"]) for r in rows),3)
        for key in ("rms_cm","yon_rms_deg","donus_s","ilk_bulma_s"):
            valid=[float(r[key]) for r in rows if r[key]]
            record[f"ortalama_{key}"]=round(st.mean(valid),3) if valid else None
        record["buldu"]=sum(bool(r["ilk_bulma_s"]) for r in rows)
        summary.append(record)
    write_rows(output/"rota_ozet_grup.csv",summary)

    examples = (("duz","itme2","Yanal 2 N · düz çizgi",0),
                ("duz","itme4","Yanal 4 N · düşme koşusu",0),
                ("duz","goruntu-disi","Görüş alanı dışında başlangıç",1),
                ("viraj","birlesik","Viraj · kaygan, rüzgâr ve yanal 2 N",0))
    sample=defaultdict(list)
    with gzip.open(output/"rota_iz.csv.gz","rt") as f:
        for r in csv.DictReader(f):
            for course,case,_,start in examples:
                if (r["parkur"],r["kosul"],int(r["baslangic"]))==(course,case,start):
                    sample[course,case,r["mod"]].append(r)
                    break
    fig,ax=plt.subplots(2,2,figsize=(10,7.1),layout="constrained")
    for axes,(course,case,label,_) in zip(ax.flat,examples):
        bounds=[]
        for mode,color in STYLES.items():
            rows=sample[course,case,mode]
            x,y=[np.asarray([float(r[k]) for r in rows]) for k in ("x_m","y_m")]
            bounds.extend(x)
            axes.plot(x,y,label=mode,color=color,linewidth=2 if mode=="goruntu-arama" else 1.4)
            if rows[-1]["dustu"]=="1":
                axes.plot(x[-1],y[-1],marker="x",color=color,markersize=8)
            pulses=[i for i,r in enumerate(rows) if np.hypot(float(r["fx_N"]),float(r["fy_N"]))>0]
            if pulses:
                axes.scatter(x[pulses[0]],y[pulses[0]],s=12,color=color)
        x=np.linspace(min(bounds)-.07,max(bounds)+.08,200)
        axes.plot(x,line(x,course),"k--",linewidth=1,label="hedef çizgi")
        axes.set(title=label,xlabel="Dünya x (m)",ylabel="Dünya y (m)")
        axes.grid(alpha=.22)
    ax[0,0].legend(fontsize=8)
    fig.savefig(output/"Rota_Karsilastirmasi.png",dpi=200)
    plt.close(fig)


def getup_figures(output):
    grouped=defaultdict(list)
    with (output/"kalkma_iz.csv").open() as f:
        for r in csv.DictReader(f):
            grouped[r["sahne"],r["yon"],float(r["baslangic_s"])].append(r)
    stats=[]
    for (scene,direction,phase),rows in grouped.items():
        active=[r for r in rows if r["durum"] in ("Topla","Desteğe aktar","Yükselt","Dikleş","Hedefi tut")]
        if not active:
            continue
        motors=[k for k in active[0] if k.endswith("_tork_Nm")]
        torque=np.array([[float(r[k]) for k in motors] for r in active])
        stats.append(dict(sahne=scene,yon=direction,baslangic_s=phase,
                          en_kucuk_egim_deg=round(min(float(r["egim_deg"]) for r in active),3),
                          max_z_m=round(max(float(r["z_m"]) for r in active),4),
                          tork_max_Nm=round(abs(torque).max(),4),
                          en_yuksek_tork_motoru=motors[np.argmax(abs(torque).max(axis=0))].removesuffix("_tork_Nm"),
                          doygun_ornek_yuzde=round(100*np.mean(np.any(abs(torque)>=3.22,axis=1)),3),
                          ayak_temas_ornek=sum(int(r["taban_temas"])>0 for r in active),
                          kabuk_temas_ornek=sum(int(r["kabuk_temas"])>0 for r in active)))
    write_rows(output/"kalkma_tork_ozet.csv",stats)

    fig,axes=plt.subplots(3,2,figsize=(10,8),sharex=True,layout="constrained")
    for row in (0,1,2):
        for col in (0,1):
            axes[row,col].grid(alpha=.23)
    for j,scene in enumerate(("orijinal","kabuk")):
        rows=grouped[scene,"sag",.06]
        t=[float(r["t_s"]) for r in rows]
        for i,key,label in ((0,"z_m","Kök yüksekliği (m)"),
                            (1,"egim_deg","Gövde eğimi (°)"),
                            (2,"gyro_norm","Gyro normu (rad/s)")):
            axes[i,j].plot(t,[float(r[key]) for r in rows],color="#16705e" if j else "#2d55ac")
            axes[i,j].set_ylabel(label)
        axes[0,j].axhline(.13,ls="--",color="#707070")
        axes[1,j].axhline(20,ls="--",color="#707070")
        axes[0,j].set_title("Yalnız taban teması" if not j else "Deneysel kabuk temasları")
        axes[2,j].set_xlabel("İtme başlangıcından sonra (s)")
    fig.savefig(output/"Kalkma_Karsilastirmasi.png",dpi=190)
    plt.close(fig)

    rows=grouped["kabuk","sag",.06]
    t=[float(r["t_s"]) for r in rows]
    fig,axes=plt.subplots(3,1,figsize=(10,7),sharex=True,layout="constrained")
    for motor in ("left_hip_pitch","right_hip_pitch","left_knee","right_ankle"):
        axes[0].plot(t,[float(r[f"{motor}_aci_rad"]) for r in rows],label=motor)
        axes[1].plot(t,[float(r[f"{motor}_tork_Nm"]) for r in rows],label=motor)
    for axis in "xyz":
        axes[2].plot(t,[float(r[f"ivme_m_s2_{axis}"]) for r in rows],label=axis)
    for ax,label in zip(axes,("Eklem açısı (rad)","Aktüatör torku (N·m)","IMU ivmesi (m/s²)")):
        ax.set_ylabel(label)
        ax.legend(ncol=4,fontsize=8)
        ax.grid(alpha=.24)
    axes[2].set_xlabel("İtme başlangıcından sonra (s)")
    fig.savefig(output/"Kalkma_Motor_IMU.png",dpi=190)
    plt.close(fig)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=OUT)
    args=p.parse_args()
    route_figures(args.output)
    getup_figures(args.output)
