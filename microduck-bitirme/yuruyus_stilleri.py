"""Aşama 4. Tören, mizahi yürüyüş ve hız/tempo zarfı."""
import csv
from dataclasses import replace
from itertools import product
from pathlib import Path

import numpy as np

from yuruyus_olcum import NORMAL, Yuruyus
from microduck_toren_yuruyusu import SECILEN

OUT = Path(__file__).resolve().parent/"olcum"
STYLE = replace(NORMAL,tempo=.91,hiz=.15,ileri_mm=9,yukari_mm=14,
                salinim_s=.19,bilek=.35)


class Mizahi(Yuruyus):
    """Özgün, baş hareketli ve sekmeli bir stil yorumu."""
    def _policy_tick(self):
        phase=2*np.pi*self.mj.imitation_i/self.mj.PRM.nb_steps_in_period
        once=self.mj.data.ctrl.copy()
        self.head_offsets=(0.,.11*np.sin(2*phase),.12*np.sin(phase),.10*np.cos(phase))
        super()._policy_tick()
        if self.yuruyor:
            ids=[self.mj.model.actuator(n).id for n in
                 ("neck_pitch","head_pitch","head_yaw","head_roll")]
            d=self.mj.data
            limit=self.mj.max_motor_velocity*self.mj.sim_dt*self.mj.decimation
            d.ctrl[ids]=np.clip(d.ctrl[ids],once[ids]-limit,once[ids]+limit)


def trial(ad, a, start, force=0., fine=False):
    sim=(Mizahi if ad=="mizahi" else Yuruyus)(a)
    sim.run(start)
    sim.yuruyor=True
    sim.mj.phase_frequency_factor=a.tempo
    mj=sim.mj
    m,d=mj.model,mj.data
    floor=m.geom("floor").id
    _,lat=sim.eksenler()
    axis=sim.eksenler()[0]
    qv=m.jnt_dofadr[m.actuator_trnid[:,0]]
    legs=[i for i,n in enumerate(mj.actuator_names) if n.startswith(("left_","right_"))]
    dt=mj.sim_dt if fine else mj.sim_dt*mj.decimation
    q0=np.asarray(sim.pose()[:2])
    torque=speed=air=peak_air=tilt_max=goal_slew=0.
    head=[]
    tail=[]
    previous=d.ctrl.copy()
    flight_count=0
    legs_torque_saturated=0
    feet=[[],[]]
    fall=False
    for i in range(round(7./dt)):
        now=i*dt
        d.xfrc_applied[sim.govde,:3]=lat*(force if 3.<=now<4. else 0.)
        sim.step(vx=a.hiz,seconds=dt)
        tilt=float(np.degrees(np.arccos(np.clip(d.xmat[sim.govde,8],-1.,1.))))
        t=float(np.abs(d.actuator_force[legs]).max())
        speed=max(speed,float(np.abs(d.qvel[qv[legs]]).max()))
        torque=max(torque,t)
        tilt_max=max(tilt_max,tilt)
        legs_torque_saturated+=t>=3.23-1e-6
        if (i+1)%round(.02/dt)==0:
            goal_slew=max(goal_slew,float(np.abs(d.ctrl-previous).max()/.02))
            previous=d.ctrl.copy()
            head.append([d.qpos[sim.head_joint_ids[n]] for n in ("head_pitch","head_yaw","head_roll")])
            for values,z in zip(feet,sim.taban_mm()):
                values.append(z)
        grounded=any(floor in (c.geom1,c.geom2) for c in d.contact)
        if not grounded:
            air+=dt
            peak_air=max(peak_air,air)
        elif air:
            flight_count+=int(air+.0000001>=.020)
            air=0.
        if now>=6.00:
            tail.append((tilt,float(axis@d.qvel[sim._qadr:sim._qadr+3]),
                         float(lat@d.qvel[sim._qadr:sim._qadr+3])))
        if sim.pose()[2]<.10 or tilt>=60.:
            fall=True
            break
    displacement=float(axis[:2]@(np.asarray(sim.pose()[:2])-q0))
    t=(i+1)*dt
    z=np.asarray(tail)
    recover=(not fall and len(z)>0 and z[:,0].max()<=10.5
             and .06<=z[:,1].mean()<=.24 and np.abs(z[:,2]).mean()<=.08)
    head_span=np.degrees(np.ptp(np.asarray(head),axis=0)).tolist() if head else [0.,0.,0.]
    return (ad,a.hiz,a.tempo,start,force,int(not fall),int(recover),t,displacement,
            displacement/t,peak_air,flight_count,torque,speed,goal_slew,legs_torque_saturated,
            tilt_max,*(max(x) if x else 0. for x in feet),*head_span)


def main():
    header=("stil","vx","tempo","bekleme_s","kuvvet_N","ayakta","toparlandi","sure_s",
            "mesafe_m","ortalama_ileri_m_s","en_uzun_ucus_s","ucus_sayisi_ge_20ms",
            "tepe_tork_Nm","tepe_eklem_hizi_rad_s","tepe_hedef_hizi_rad_s",
            "tork_doyum_ornegi","govde_tepe_deg","sol_taban_tepe_mm","sag_taban_tepe_mm",
            "bas_pitch_aralik_deg","bas_yaw_aralik_deg","bas_roll_aralik_deg")
    rows=[]
    for ad,a in (("normal",NORMAL),("subay",SECILEN),("mizahi",STYLE)):
        for start,f in product((1.02,1.16,1.28,1.40), (0.,-2.,2.,-3.,3.,-4.,4.)):
            rows.append(trial(ad,a,start,f))
        print("STİL",ad,flush=True)
    with (OUT/"stil_itme.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    speeds=[]
    for vx,t in product((.10,.125,.15,.18,.21),(.85,1.,1.20,1.40,1.60)):
        speeds.append(trial("hiz",replace(NORMAL,hiz=vx,tempo=t),1.12,fine=True))
    ok=[r for r in speeds if r[5] and r[11]==0 and r[1]<=.15]
    fastest=max(ok,key=lambda r:r[9])
    for start in (1.04,1.28,1.42):
        speeds.append(trial("hiz_dogrulama",replace(NORMAL,hiz=fastest[1],
                                                    tempo=fastest[2]),start,fine=True))
    with (OUT/"hiz_ve_kosma.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.writer(f)
        w.writerow(header)
        w.writerows(speeds)
    with (OUT/"hiz_subay_ek.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.writer(f)
        w.writerow(header)
        for start in (1.04,1.28,1.42):
            w.writerow(trial("subay_hiz_dogrulama",SECILEN,start,fine=True))
    print("HIZ",fastest,flush=True)


if __name__=="__main__":
    main()
