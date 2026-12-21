"""Yürüyüş stilleri ve aktüatör tabanlı koşma profili."""
import argparse
import csv
from dataclasses import asdict,dataclass
from itertools import product
import json
from pathlib import Path
import sys

import mujoco
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"microduck-bitirme")]
from yuruyus_stilleri import Mizahi, STYLE
from yuruyus_olcum import NORMAL,Yuruyus
from microduck_toren_yuruyusu import SECILEN

STYLES=("normal","yavas","hizli","subay","sener-sen","don","dur")
FLIGHT=.020
MIN_FLIGHTS=3
MIN_RUNNING_SPEED=.12


@dataclass(frozen=True)
class Profile:
    tempo: float
    forward: float
    raise_foot: float
    straight: float=0.
    push_off: float=0.
    push_duration: float=.10


class ProfileDuck(Yuruyus):
    """Phase-dependent virtual foot targets using only existing actuators."""
    def __init__(self,profile):
        super().__init__(NORMAL)
        self.profile=profile
        self.contact_age=np.zeros(2)
        self.swing_age=np.zeros(2)

    def _policy_tick(self):
        before=self.mj.data.ctrl.copy()
        super()._policy_tick()
        if not self.yuruyor:
            return
        mj=self.mj
        m,d=mj.model,mj.data
        a=self.profile
        forward,left=self.eksenler()
        contacts=mj.get_feet_contacts(d)
        for i,(geom,_,dofs,motors) in enumerate(self.tabanlar):
            contact=bool(contacts[i])
            self.contact_age[i]=self.contact_age[i]+.02 if contact else 0.
            self.swing_age[i]=self.swing_age[i]+.02 if not contact else 0.
            mujoco.mj_jacGeom(m,d,self.jac,self.jac_aci,geom)
            j=np.stack((forward@self.jac[:,dofs],self.jac[2,dofs],
                        .055*(left@self.jac_aci[:,dofs])))
            if contact:
                t=self.contact_age[i]/a.push_duration
                envelope=np.sin(np.pi*min(t,1.))**2
                target=envelope*np.array([-.30*a.push_off,-a.push_off,0.])
            else:
                duration=.20/a.tempo
                envelope=np.sin(np.pi*min(self.swing_age[i]/duration,1.))**2
                target=envelope*np.array([a.forward,a.raise_foot,
                    -.055*.75*self.taban_egimi(i,forward)])
                if a.straight:
                    knee=next(jj for jj,k in enumerate(motors)
                              if mj.actuator_names[k].endswith("_knee"))
                    row=np.zeros(len(dofs)); row[knee]=.07
                    j=np.vstack((j,row))
                    name=mj.actuator_names[motors[knee]]
                    current=d.qpos[m.joint(name).qposadr[0]]
                    target=np.r_[target,.07*envelope*np.clip(.48-current,-a.straight,0.)]
            correction=j.T@np.linalg.solve(j@j.T+.00035*np.eye(len(j)),target)
            d.ctrl[motors]+=np.clip(correction,-.62,.62)
        lim=mj.max_motor_velocity*.02
        d.ctrl[:]=np.clip(np.clip(d.ctrl,before-lim,before+lim),*m.actuator_ctrlrange.T)


def setting(style):
    return {"normal":(.15,0.,1.),"yavas":(.10,0.,1.),"hizli":(.15,0.,1.40),
            "subay":(.15,0.,1.04),"sener-sen":(.15,0.,.91),"don":(0.,.55,1.),
            "dur":(0.,0.,1.),"kosma":(.15,0.,1.)}[style]


def create(style,profile=None):
    if profile is not None:
        return ProfileDuck(profile)
    if style=="subay":
        return Yuruyus(SECILEN)
    if style=="sener-sen":
        return Mizahi(STYLE)
    return Yuruyus(NORMAL)


def measure(style,start,profile=None,heading=1,trace=None,simulator=None):
    sim=simulator if simulator is not None else create(style,profile)
    vx,wz,tempo=setting(style)
    if profile is not None:
        tempo=profile.tempo
    sim.run(start)
    if style=="dur":
        sim.run(2.,vx=.15)
    sim.yuruyor=True
    sim.mj.phase_frequency_factor=tempo
    mj=sim.mj
    m,d=mj.model,mj.data
    origin=np.array(sim.pose()[:2])
    heading_origin=sim.pose()[3]
    axis,side=sim.eksenler()
    floor=m.geom("floor").id
    knees=[m.joint(f"{n}_knee").qposadr[0] for n in ("left","right")]
    hips=[m.joint(f"{n}_hip_pitch").id for n in ("left","right")]
    feet=[m.geom(f"{n}_foot_bottom_tpu").id for n in ("left","right")]
    qidx=m.jnt_qposadr[m.actuator_trnid[:,0]]
    dt=mj.sim_dt
    count=0
    tilt_max=torque=air=0.
    runs=[]
    apex=[[],[]]
    swing=[None,None]
    last_contact=[True,True]
    touchdowns=[[],[]]
    last_single=None
    previous_flight_support=None
    alternations=0
    stance_samples=np.zeros(2,dtype=int)
    fallen=False
    for i in range(round(7./dt)):
        sim.step(vx=vx,wz=wz*heading,seconds=dt)
        contacts=tuple(mj.get_feet_contacts(d))
        stance_samples+=contacts
        touches=[c for c in d.contact if floor in (c.geom1,c.geom2)]
        if not touches:
            air+=dt
        else:
            if air:
                runs.append(air)
                if air+1e-9>=FLIGHT:
                    if last_single is not None and previous_flight_support is not None and last_single!=previous_flight_support:
                        alternations+=1
                    previous_flight_support=last_single
                air=0.
            if contacts[0]!=contacts[1]:
                last_single=0 if contacts[0] else 1
        tilt=float(np.degrees(np.arccos(np.clip(d.xmat[sim.govde,8],-1.,1.))))
        tilt_max=max(tilt_max,tilt)
        torque=max(torque,float(np.abs(d.actuator_force).max()))
        if i%10==0:
            heights=sim.taban_mm()
            forward,_=sim.eksenler()
            for j,contact in enumerate(contacts):
                sample=(heights[j],float((d.geom_xpos[feet[j]]-d.xanchor[hips[j]])@forward),
                        float(np.degrees(d.qpos[knees[j]])),
                        float(np.degrees(sim.taban_egimi(j,forward))))
                if not contact and (swing[j] is None or sample[0]>swing[j][0]):
                    swing[j]=sample
                if contact and not last_contact[j]:
                    if swing[j] is not None:
                        apex[j].append(swing[j]);swing[j]=None
                    touchdowns[j].append(((i+1)*dt,d.geom_xpos[feet[j]].copy()))
                last_contact[j]=contact
            if trace is not None:
                trace.append(((i+1)*dt,int(contacts[0]),int(contacts[1]),tilt,
                              *np.degrees(d.qpos[qidx]),*np.degrees(d.ctrl)))
        count=i+1
        fallen=sim.pose()[2]<.10 or tilt>=60.
        if fallen:
            break
    if air:
        runs.append(air)
    duration=count*dt
    displacement=np.array(sim.pose()[:2])-origin
    speed=float(displacement@axis[:2]/duration)
    flight_count=sum(t+1e-9>=FLIGHT for t in runs)
    running=not fallen and flight_count>=MIN_FLIGHTS and alternations>=2 and speed>=MIN_RUNNING_SPEED and tilt_max<=25.
    def med(foot,k):
        return float(np.median([a[k] for a in apex[foot]])) if apex[foot] else None
    def stride(foot):
        p=touchdowns[foot]
        return float(np.median([float((b[1]-a[1])@axis) for a,b in zip(p,p[1:])])) if len(p)>1 else None
    def frequency(foot):
        times=[x[0] for x in touchdowns[foot]]
        return float(1/np.median(np.diff(times))) if len(times)>1 else None
    phase=[]
    for (t,_),(u,_) in zip(touchdowns[0],touchdowns[0][1:]):
        right=next((v for v,_ in touchdowns[1] if t<v<u),None)
        if right is not None:
            phase.append((right-t)/(u-t))
    return dict(stil=style,bekleme_s=start,tempo=tempo,vx_komut=vx,wz_komut=wz*heading,
                ayakta=int(not fallen),kosma=int(running),sure_s=duration,
                hiz_m_s=speed,ileri_m=float(displacement@axis[:2]),yanal_m=float(displacement@side[:2]),
                yaw_deg=float(np.degrees(sim.pose()[3]-heading_origin)),egim_deg=tilt_max,
                tepe_tork_Nm=torque,max_ucus_s=max(runs,default=0.),
                ucus_ge_20ms=flight_count,ucus_destek_degisim=alternations,
                sol_duty=float(stance_samples[0]/count),sag_duty=float(stance_samples[1]/count),
                sol_adim_m=stride(0),sag_adim_m=stride(1),sol_Hz=frequency(0),sag_Hz=frequency(1),
                sag_faz=float(np.median(phase)) if phase else None,
                sol_yukseklik_mm=med(0,0),sag_yukseklik_mm=med(1,0),
                sol_uzanma_m=med(0,1),sag_uzanma_m=med(1,1),
                sol_diz_deg=med(0,2),sag_diz_deg=med(1,2),
                sol_taban_deg=med(0,3),sag_taban_deg=med(1,3))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=ROOT/"sonuclar")
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    baseline=measure("subay",1.10)
    march=[]
    for forward,rise,straight in product((.035,.055,.075),(.018,.027),(.25,.45)):
        a=Profile(1.04,forward,rise,straight)
        march.append((a,measure("subay",1.10,a)))
    viable=[(a,r) for a,r in march if r["ayakta"] and r["sol_uzanma_m"] is not None
            and r["sag_uzanma_m"] is not None and r["hiz_m_s"]>=.06]
    def military(pair):
        a,r=pair
        return (min(r["sol_uzanma_m"],r["sag_uzanma_m"])
                - .0013*max(r["sol_diz_deg"],r["sag_diz_deg"])
                - .0004*max(abs(r["sol_taban_deg"]),abs(r["sag_taban_deg"])))
    champion=max(viable,key=military)[0] if viable else None
    states=(1.02,1.16,1.28,1.40)
    rec=[]
    for s in STYLES:
        for wait in states:
            rec.append(measure(s,wait,heading=1 if wait<1.2 else -1))
    if champion is not None:
        newer=[measure("subay",wait,champion) for wait in states]
        for r in newer:
            r["stil"]="subay_uzanma"
        rec.extend(newer)
    run=[]
    for tempo,thrust,width in product((1.15,1.45,1.75),(.035,.065,.095),(.075,.11)):
        a=Profile(tempo,.025,.018,0.,thrust,width)
        run.append((a,measure("kosma",1.10,a)))
    attempted=max(run,key=lambda v:(v[1]["kosma"],v[1]["ayakta"],v[1]["ucus_ge_20ms"],v[1]["hiz_m_s"]))[0]
    validation=[measure("kosma",wait,attempted) for wait in states]
    rec.extend(validation)
    with (args.output/"hareket_test.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rec[0]);w.writeheader();w.writerows(rec)
    profiles=dict(subay=asdict(champion) if champion else None,kosma=asdict(attempted),
                  march_default=baseline,run_grid=[dict(profile=asdict(a),result=r) for a,r in run],
                  march_grid=[dict(profile=asdict(a),result=r) for a,r in march],
                  kosma_dogrulandi=all(r["kosma"] for r in validation),
                  criteria=dict(air_s=FLIGHT,min_episodes=MIN_FLIGHTS,min_speed=MIN_RUNNING_SPEED))
    (args.output/"hareket_ayar.json").write_text(json.dumps(profiles,indent=2))
    names=Yuruyus(NORMAL).mj.actuator_names
    with (args.output/"stil_motor_iz.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("stil","t_s","sol","sag","egim_deg",
                       *(f"olculen_{x}" for x in names),*(f"hedef_{x}" for x in names)))
        for s,a in (("normal",None),("subay",None),("subay_uzanma",champion),("sener-sen",None)):
            trace=[]
            measure("subay" if s=="subay_uzanma" else s,1.16,a,trace=trace)
            w.writerows((s,*row) for row in trace)
    print("KOSMA",profiles["kosma_dogrulandi"],[(r["max_ucus_s"],r["ucus_ge_20ms"],r["ayakta"]) for r in validation])
    print("SUBAY",profiles["subay"])


if __name__=="__main__":
    main()
