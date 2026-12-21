"""Var olan denetleyicilerle düşme ve rota yeteneklerinin ölçümü."""
import argparse
import csv
from itertools import product
import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from faz_denge import PhaseDuck, starts
from parkur import inputs, start
from toparlanma import CaptureDuck, DIRECTIONS, DT, old_parameters
from yone_duyarli import DirectionalDuck

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"sonuclar/hoca-ek"


def write(output, name, rows):
    with (output/name).open("w",newline="") as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def observation(sim):
    x,y,z,_=sim.pose()
    yaw=sim._yaw()
    up=sim.mj.data.xmat[sim.govde].reshape(3,3)[:,2]
    tilt=np.degrees(np.arccos(np.clip(up[2],-1.,1.)))
    return x,y,z,np.degrees(np.arctan2(np.sin(yaw),np.cos(yaw))),tilt,up


def falls(output):
    summary,raw=[],[]
    reference=DirectionalDuck()
    reference.set_legacy(old_parameters(.15))
    reference.params=np.array(json.loads((ROOT/"sonuclar/yon_ayar.json").read_text())["results"]["0.15"]["settings"])
    initial=list(starts(PhaseDuck(),.15,48121,27))
    for (label,sim),direction,case in product((("onnx",CaptureDuck()),("yon",reference)),DIRECTIONS,(1,10,19)):
        sim.yukle(initial[case])
        data=sim.mj.data
        pos=np.array(sim.pose()[:2])
        forward,left=sim.eksenler()
        force=4.*(np.array(DIRECTIONS[direction])@np.stack((forward,left)))
        fall_time=None
        lean=""
        window=[]
        rise_time=None
        walked=False
        post=[]
        for i in range(round(12/DT)):
            now=i*DT
            active=1<=now<2 and fall_time is None
            data.xfrc_applied[sim.govde,:3]=force if active else 0.
            sim.step(vx=.15,seconds=DT)
            t=round((i+1)*DT,4)
            x,y,z,yaw,tilt,up=observation(sim)
            dx=np.array([x,y])-pos
            along=float(forward[:2]@dx)
            if fall_time is None and (z<.10 or tilt>=60):
                fall_time=t
                long,side=float(up@forward),float(up@left)
                lean=("on" if long>=0 else "arka") if abs(long)>=abs(side) else ("sol" if side>=0 else "sag")
            if fall_time is not None:
                post.append((t,z,tilt))
                if z>=.13 and tilt<=20.:
                    window.append((t,along))
                    if len(window)>=50:
                        rise_time=t if rise_time is None else rise_time
                        walked |= window[-1][1]-window[-50][1]>=.05
                else:
                    window=[]
            raw.append(dict(model=label,direction=direction,case=case,t_s=t,force_N=4 if active else 0,
                            x_m=x,y_m=y,z_m=z,yaw_deg=yaw,tilt_deg=tilt,fall_seen=int(fall_time is not None)))
            if (fall_time is None and t>=4.) or (fall_time is not None and t>=fall_time+8-1e-7):
                break
        summary.append(dict(model=label,direction=direction,case=case,phase=initial[case][1]["imitation_i"],
                            fell=int(fall_time is not None),fall_time_s=fall_time,lean=lean,
                            stood=int(rise_time is not None),walked=int(walked),
                            after_fall_s=(round(post[-1][0]-fall_time,3) if post else None),
                            final_z_m=z,final_tilt_deg=tilt))
    write(output,"kalkma_ozet.csv",summary)
    write(output,"kalkma_iz.csv",raw)
    fig,ax=plt.subplots(figsize=(7.6,3.2))
    for d in DIRECTIONS:
        q=[r for r in raw if r["model"]=="onnx" and r["direction"]==d and r["case"]==1]
        ax.plot([r["t_s"] for r in q],[r["z_m"] for r in q],label=d)
    ax.axhline(.13,color="#777777",ls="--",label="Kalkma yüksekliği")
    ax.set(xlabel="Süre (s)",ylabel="Gövde yüksekliği (m)")
    ax.legend(ncol=3)
    ax.grid(alpha=.25)
    fig.tight_layout()
    fig.savefig(output/"kalkma.png",dpi=180)
    plt.close(fig)


def path_tests(output):
    raw,summary=[],[]
    modes=("normal","konum","goruntu")
    conditions=("normal","kaygan","ruzgar","itme2","itme4")
    for mode,condition,wait in product(modes,conditions,(0.,.12,.24)):
        sim=start("duz",0.,0.)
        model,data=sim.mj.model,sim.mj.data
        model.geom_friction[model.geom("floor").id,0]=.15 if condition=="kaygan" else .60
        if condition=="ruzgar":
            model.opt.density,model.opt.viscosity=1.2,.00002
        sim.run(wait)
        x0=sim.pose()[0]
        series=[]
        count=round(.10/DT)
        fell=False
        for step_index in range(round(12/DT)):
            now=step_index*DT
            effect=3<=now<4
            magnitude={"itme2":2.,"itme4":4.}.get(condition,0.) if effect else 0.
            wind=8. if condition=="ruzgar" and effect else 0.
            model.opt.wind[:]=[0.,wind,0.]
            data.xfrc_applied[sim.govde,:3]=[0.,magnitude,0.]
            if step_index%count==0:
                vx,wz=(.15,0.) if mode=="normal" else inputs(sim,"duz",mode)[:2]
            sim.step(vx=vx,wz=wz,seconds=DT)
            t=round((step_index+1)*DT,3)
            x,y,z,yaw,tilt,_=observation(sim)
            period="once" if now<3 else "sira" if now<4 else "sonra"
            fell=z<.10 or tilt>=60
            series.append(dict(mode=mode,condition=condition,wait_s=wait,t_s=t,period=period,x_m=x-x0,
                               y_m=y,yaw_deg=yaw,z_m=z,tilt_deg=tilt,force_N=magnitude,wind_m_s=wind,
                               vx_command=vx,wz_command=wz,fell=int(fell)))
            if fell:
                break
        raw.extend(series)
        outside=False
        streak=0
        returned=None
        for r in series:
            off=abs(r["y_m"])>.05 or abs(r["yaw_deg"])>10
            if r["period"]!="once" and off:
                outside=True
            if r["period"]=="sonra" and outside and not off and not r["fell"]:
                streak+=1
                if streak>=50 and returned is None:
                    returned=r["t_s"]
            else:
                streak=0
        result=dict(mode=mode,condition=condition,wait_s=wait,fell=int(fell),exited_corridor=int(outside),
                    returned=int(returned is not None),return_time_s=returned,
                    controlled_forward=int(not fell and series[-1]["x_m"]-series[-51]["x_m"]>=.05),
                    final_y_cm=100*series[-1]["y_m"],final_yaw_deg=series[-1]["yaw_deg"])
        for phase in ("once","sira","sonra"):
            part=[r for r in series if r["period"]==phase]
            result[f"{phase}_rms_cm"]=100*np.sqrt(np.mean([r["y_m"]**2 for r in part])) if part else None
            result[f"{phase}_yaw_rms_deg"]=np.sqrt(np.mean([r["yaw_deg"]**2 for r in part])) if part else None
        summary.append(result)
    write(output,"guzergah_ozet.csv",summary)
    write(output,"guzergah_iz.csv",raw)
    fig,axes=plt.subplots(2,2,figsize=(7.6,5.3),sharey=True)
    for ax,condition in zip(axes.flat,conditions[1:]):
        for label in modes:
            q=[r for r in raw if r["mode"]==label and r["condition"]==condition and r["wait_s"]==0]
            ax.plot([r["x_m"] for r in q],[100*r["y_m"] for r in q],label=label)
            pulses=[r for r in q if r["period"]=="sira"]
            if pulses:
                ax.scatter(pulses[0]["x_m"],100*pulses[0]["y_m"],s=14)
        ax.axhline(0,color="#222222",ls="--",label="hedef çizgi")
        ax.set_title(condition)
        ax.grid(alpha=.25)
    axes[0,0].legend(fontsize=7)
    fig.supxlabel("İleri yer değiştirme (m)")
    fig.supylabel("Yanal konum (cm)")
    fig.tight_layout()
    fig.savefig(output/"guzergah.png",dpi=185)
    plt.close(fig)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT, help="Ham veri ve grafiklerin dizini")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    falls(args.output)
    path_tests(args.output)
