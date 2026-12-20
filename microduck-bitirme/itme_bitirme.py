"""Aşama 3. Dengeli eğitim, bir kez açılan test ve faza göre karşılaştırma."""
import csv
import json
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/"itme-toparlama"))
from microduck_son_adim_egitimi import YanAdim, NULL, LOW, HIGH, SHAPE
from microduck_toparlanma_egitimi import kos, DT

SEED_TRAIN, SEED_SELECT, SEED_TEST = 581129, 581131, 781137
OLD = ROOT.parent/"itme-toparlama"/"egitim"
OUT = ROOT/"olcum"/"itme"
NO = np.tile(NULL,(2,1))


def saves(sim, vx, seed, n, jitter):
    rng = np.random.default_rng(seed)
    sim.agirliklar=np.zeros(SHAPE)
    sim.param=NO
    if not hasattr(sim, "temiz_baslangic"):
        sim.run(1.)
        sim.temiz_baslangic=sim.kaydet()
    initial=sim.temiz_baslangic
    period=int(sim.mj.PRM.nb_steps_in_period)
    phases=rng.permutation(period)[:n]
    states={}
    for phase in phases:
        sim.yukle(initial)
        count=period*int(rng.integers(8,12))+int(phase)
        sim.step(vx=vx,seconds=count*DT+float(rng.choice(jitter)))
        serial=float(count)
        if (vx,serial) in states:
            raise ValueError("Çakışan koşu")
        states[vx,serial]=sim.kaydet()
    return states


def evaluate(sim, states, weights, p, forces):
    sim.param=p
    return [(k, kos(sim,states,weights,k)) for vx,t in states for f in forces if (k:=(vx,t,f))]


def score(rows):
    guard=[r for k,r in rows if abs(k[2])<=3]
    plus=[r for k,r in rows if k[2]==4.]
    minus=[r for k,r in rows if k[2]==-4.]
    p=sum(r[2] for r in plus)
    m=sum(r[2] for r in minus)
    return (sum(r[1] for r in guard),sum(r[2] for r in guard),
            min(p,m),p+m,sum(r[1] for r in plus+minus),sum(r[0] for _,r in rows))


def train(vx):
    sim=YanAdim()
    train_states=saves(sim,vx,SEED_TRAIN,12,(0.,.004,.008))
    select_states=saves(sim,vx,SEED_SELECT,8,(.010,.012))
    with np.load(OLD/"son-kontrol"/f"secilen_vx_{vx:.2f}.npz",allow_pickle=False) as f:
        learned=f["agirliklar"]
    with np.load(OLD/f"kapanis-{'durus' if vx==0 else 'yuruyus'}"/"secilen.npz",allow_pickle=False) as f:
        adim=f["yan_adim"]
    base=(learned,NO)
    elite=(learned,adim)
    scenarios=(0.,-2.,2.,-3.,3.,-4.,4.)
    select=lambda a:score(evaluate(sim,select_states,*a,scenarios))
    chosen=max((base,elite),key=select)
    best=select(chosen)
    random=np.random.default_rng(SEED_TRAIN+int(vx*100))
    shifts=[
        ("daha_erken_algilama", np.array([0.,0.,0.,0.,0.,-.08])),
        ("yana_basma", np.array([.08,0.,.04,.01,0.,0.])),
        ("ileri_hizi_azaltma", np.array([0.,.40,0.,0.,0.,0.])),
        ("destek_kalcasi", np.array([0.,0.,0.,0.,.30,0.])),
        ("simetrik_cift_yon", np.zeros(6)),
    ]
    records=[]
    for i,(name,delta) in enumerate(shifts):
        weights,steps=chosen
        keys=list(train_states)
        subset={keys[j]:train_states[keys[j]] for j in random.choice(len(keys),4,replace=False)}
        plus=np.clip(steps+delta,LOW,HIGH)
        minus=np.clip(steps-delta,LOW,HIGH)
        symmetric=np.repeat(steps.mean(axis=0)[None,:],2,axis=0)
        candidates=[chosen,(weights,plus),(weights,minus),(weights,symmetric)]
        for _ in range(4):
            noise=random.normal(0.,.028,size=weights.shape)
            param=np.clip(plus+random.normal(size=plus.shape)*[.10,.20,.025,.014,.16,.040],LOW,HIGH)
            candidates.append((np.clip(weights+noise,-.42,.42),param))
        kf=(0.,-2.,2.) if i==0 else (0.,-2.,2.,-3.,3.) if i==1 else scenarios
        short=sorted(((score(evaluate(sim,subset,*a,kf)),j) for j,a in enumerate(candidates)),reverse=True)
        for _,j in short[:2]:
            s=select(candidates[j])
            if s>best:
                chosen,best=candidates[j],s
        records.append((vx,i+1,name,len(candidates),*best[:5]))
        print("ITER",records[-1],flush=True)
    return sim,base,elite,chosen,records


def observed(sim, state, weights, p, vx, f):
    sim.param=p
    sim.yukle(state)
    sim.agirliklar=weights
    d,m=sim.mj.data,sim.mj.model
    phase=int(sim.mj.imitation_i)
    forward,lateral=sim.eksenler()
    origin=d.xpos[sim.govde].copy()
    feet=[m.geom(f"{side}_foot_bottom_tpu").id for side in ("left","right")]
    pre=tuple(map(int,sim.mj.get_feet_contacts(d)))
    prior=pre
    land=[None,None]
    trace=[]
    for i in range(round(4./DT)):
        d.xfrc_applied[sim.govde,:3]=lateral*(f if i<round(1./DT) else 0.)
        sim.step(vx=vx,seconds=DT)
        tilt=float(np.degrees(np.arccos(np.clip(d.xmat[sim.govde,8],-1,1))))
        z=float(d.qpos[sim._qadr+2])
        c=tuple(map(int,sim.mj.get_feet_contacts(d)))
        gyro=d.sensor("gyro").data.copy()
        accel=d.sensor("accelerometer").data.copy()
        rot=d.site_xmat[sim.imu].reshape(3,3)
        roll_rate=float(np.degrees(forward@rot@gyro))
        vs=d.qvel[sim._qadr:sim._qadr+3]
        pts=d.geom_xpos[feet]-origin
        ys=pts@lateral
        for j in range(2):
            if c[j] and not prior[j] and land[j] is None:
                land[j]=float(ys[j])
        prior=c
        trace.append(((i+1)*DT,tilt,z,roll_rate,float(forward@vs),float(lateral@vs),
                      *c,*ys,*gyro,*accel,*np.degrees(d.ctrl)))
        if z<.10 or tilt>=60:
            break
    d.xfrc_applied[sim.govde]=0.
    a=np.asarray(trace)
    safe=len(a)==round(4./DT) and a[-1,1]<60 and a[-1,2]>=.10
    tail=a[-50:]
    speed=tail[:,4].mean()
    side=np.abs(tail[:,5]).mean()
    recovery=safe and tail[:,1].max()<=10.5 and side<=.08 and (
        abs(speed)<=.06 if vx==0 else .06<=speed<=.24)
    early=a[:25]
    return (phase,*pre,int(safe),int(recovery),a[-1,0],float(a[:,1].max()),
            float(np.abs(early[:,3]).max()),*land),a


def clean(sim, cases, vx, weights, p):
    sim.param=p
    sim.yukle(cases)
    sim.agirliklar=weights
    result=[]
    for name,x,wz in (("duz",.15,0.),("sol",.10,.5),("sag",.10,-.5),("dusuk",.07,0.),("hizlan",.15,0.)):
        yaw=sim.yaw_total
        base=np.asarray(sim.pose()[:2])
        ok=True
        for i in range(100):
            sim.step(vx=x,wz=wz,seconds=DT)
            if sim.pose()[2]<.10 or sim.mj.data.xmat[sim.govde,8]<.5:
                ok=False
                break
        result.append((name,int(ok),round(float(np.linalg.norm(np.asarray(sim.pose()[:2])-base)),4),
                       round(float(np.degrees(sim.yaw_total-yaw)),3)))
    return result


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/"itme_iterasyon.csv").open("w",newline="",encoding="utf-8-sig") as f, \
         (OUT/"itme_kor_test.csv").open("w",newline="",encoding="utf-8-sig") as g, \
         (OUT/"itme_iz.csv").open("w",newline="",encoding="utf-8-sig") as h, \
         (OUT/"itmesiz_gecis.csv").open("w",newline="",encoding="utf-8-sig") as c:
        log,test,trace,non=map(csv.writer,(f,g,h,c))
        log.writerow(("vx","iterasyon","hipotez","aday","koruma_ayakta","koruma_toparlandi",
                      "daha_zayif_yon_toparlandi","4N_toparlandi","4N_ayakta"))
        test.writerow(("vx","kontrol","seed","kosu","kuvvet_N","faz","sol_destek","sag_destek",
                       "ayakta","toparlandi","sure_s","tepe_egim_deg","ilk_0_5_s_gyro_tepe_deg_s",
                       "sol_ilk_basma_y_m","sag_ilk_basma_y_m"))
        traced=False
        non.writerow(("kontrol","asama","ayakta","xy_yer_degistirme_m","yon_deg"))
        for vx in (0.,.15):
            sim,base,elite,champ,records=train(vx)
            log.writerows(records)
            f.flush()
            np.savez(OUT/f"itme_secilen_{vx:.2f}.npz",agirliklar=champ[0],yan_adim=champ[1])
            states=saves(sim,vx,SEED_TEST,27,(.002,.006,.014,.016,.018))
            if not traced:
                trace.writerow(("kontrol","kosu","kuvvet_N","zaman_s","egim_deg","govde_z_m",
                                "gyro_roll_deg_s","ileri_m_s","yanal_m_s","sol_destek","sag_destek",
                                "sol_ayak_y_m","sag_ayak_y_m",*(f"gyro_{a}" for a in "xyz"),
                                *(f"ivme_{a}" for a in "xyz"),*sim.mj.actuator_names))
                traced=True
            for name,a in (("orijinal",(np.zeros(SHAPE),NO)),("karma",base),("secilen",champ)):
                for vx_,id_ in states:
                    for f_ in (-4.,4.,-3.,3.,-2.,2.,0.):
                        r,data=observed(sim,states[vx_,id_],*a,vx_,f_)
                        test.writerow((vx_,name,SEED_TEST,id_,f_,*r))
                        if vx_ and abs(f_)==4 and name in ("orijinal","secilen"):
                            trace.writerows((name,id_,f_,*v) for v in np.round(data,6))
                if vx:
                    non.writerows((name,*r) for r in clean(sim,next(iter(states.values())),vx,*a))
            g.flush()
            h.flush()
            print("TEST",vx,len(states),flush=True)


if __name__=="__main__":
    main()
