"""Dört fizik ortamında faz eşlemeli motor ve IMU karşılaştırması."""
import argparse
import csv
from itertools import product
from pathlib import Path
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from microduck_gorsel_deney import DEMOLAR,BEKLEMELER,dene
from duck_sim import DuckSim


def source():
    return DuckSim(str(Path.home()/"Open_Duck_Playground"),
                   str(Path.home()/"Open_Duck_Mini"/"BEST_WALK_ONNX_2.onnx"))


def collect(name,wait):
    sim=source()
    m,d=sim.mj.model,sim.mj.data
    joints=m.actuator_trnid[:,0]
    idx=m.jnt_qposadr[joints]
    body=int(m.jnt_bodyid[m.joint(sim.mj.floating_base_name).id])
    data=[]
    def sample(*args,**kwargs):
        original(*args,**kwargs)
        data.append((float(d.time),int(sim.mj.imitation_i), *map(int,sim.mj.get_feet_contacts(d)),
                     *sim.pose()[:3],float(np.degrees(np.arccos(np.clip(d.xmat[body,8],-1.,1.)))),
                     *d.sensor("gyro").data,*d.sensor("accelerometer").data,
                     *np.degrees(d.qpos[idx]),*np.degrees(d.ctrl)))
    original=sim.step
    sim.step=sample
    result=dene(sim,DEMOLAR[name],wait)
    data=data[round(wait/.02):]
    return result,np.asarray(data),tuple(sim.mj.actuator_names)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=ROOT/"sonuclar")
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    results=[];series={}
    plan=("normal","kaygan","durgun_hava","ruzgar","itme","dusme")
    with (a.output/"cevre_motor_iz.csv").open("w",newline="") as f:
        w=csv.writer(f);first=True
        for name,wait in product(plan,BEKLEMELER):
            result,values,motors=collect(name,wait)
            if first:
                w.writerow(("senaryo","bekleme_s","t_s","faz","sol","sag","x","y","z","egim_deg",
                            "gyro_x","gyro_y","gyro_z","ivme_x","ivme_y","ivme_z",
                            *(f"olculen_{x}" for x in motors),*(f"hedef_{x}" for x in motors)))
                first=False
            w.writerows((name,wait,*row) for row in np.round(values,6))
            series[name,wait]=values
            results.append(result)
    with (a.output/"cevre_ozet.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=results[0]);w.writeheader();w.writerows(results)
    with (a.output/"cevre_motor_rms.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(("senaryo","kontrol","bekleme_s","motor","ornek","hedef_rms_deg","olculen_rms_deg"))
        for cond,base in (("kaygan","normal"),("ruzgar","durgun_hava"),("itme","normal"),("dusme","normal")):
            for wait in BEKLEMELER:
                x,y=series[cond,wait],series[base,wait]
                n=min(len(x),len(y))
                # Compare identical physical ticks from the disturbance onset.
                assert np.array_equal(x[150:n,:2],y[150:n,:2])
                diff=np.sqrt(np.mean((x[150:n,14:]-y[150:n,14:])**2,axis=0))
                for i,motor in enumerate(motors):
                    w.writerow((cond,base,wait,motor,n-150,diff[14+i],diff[i]))
    print("CEVRE",len(results),"koşu")


if __name__=="__main__":
    main()
