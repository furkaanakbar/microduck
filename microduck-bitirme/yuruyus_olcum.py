"""Aşama 1–2. Yürüme periyodu ve motor komutlarının MuJoCo ölçümü."""
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT.parent / "subay-yuruyusu"))
from microduck_toren_yuruyusu import NORMAL, Yuruyus


def record(sim, vx, wz, seconds, force=0.):
    mj = sim.mj
    m, d = mj.model, mj.data
    idx = m.jnt_qposadr[m.actuator_trnid[:, 0]]
    vidx = m.jnt_dofadr[m.actuator_trnid[:, 0]]
    yaw = sim._yaw()
    lateral = np.array([-np.sin(yaw), np.cos(yaw), 0.])
    dt = mj.sim_dt * mj.decimation
    rows = []
    for i in range(round(seconds / dt)):
        f = force if 2 <= i*dt < 3 else 0.
        d.xfrc_applied[sim.govde,:3] = lateral*f
        sim.step(vx=vx, wz=wz, seconds=dt)
        left, right = mj.get_feet_contacts(d)
        x,y,z,yaw = sim.pose()
        tilt = np.degrees(np.arccos(np.clip(d.xmat[sim.govde,8],-1.,1.)))
        rows.append(((i+1)*dt,mj.imitation_i,int(left),int(right),x,y,z,
                     np.degrees(yaw),tilt,f,*np.degrees(d.qpos[idx]),*np.degrees(d.ctrl),
                     *np.degrees(d.qvel[vidx]),*d.actuator_force))
        if z < .10 or tilt >= 60:
            break
    d.xfrc_applied[sim.govde] = 0
    return np.asarray(rows)


def main():
    out = PROJECT / "olcum"
    out.mkdir(exist_ok=True)
    cases = {"v05": (.05,0.,0.), "v10": (.10,0.,0.), "v15": (.15,0.,0.),
             "sol_donus": (.10,.5,0.), "sag_donus": (.10,-.5,0.),
             "sol_itme": (.15,0.,2.), "sag_itme": (.15,0.,-2.)}
    results = {}
    for name, (vx,wz,f) in cases.items():
        sim = Yuruyus(NORMAL)
        sim.run(1.)
        a = record(sim,vx,wz,10.,f)
        results[name] = a
    mj = sim.mj
    m = mj.model
    names = tuple(mj.actuator_names)
    n = len(names)
    header = ("zaman_s","faz_indeksi","sol_temas","sag_temas","x_m","y_m","z_m",
              "yaw_deg","egim_deg","yanal_N")
    for name,a in results.items():
        with (out/f"{name}.csv").open("w",newline="",encoding="utf-8-sig") as f:
            w=csv.writer(f)
            w.writerow((*header,*(motor+suffix for suffix in ("_aci_deg","_hedef_deg","_hiz_deg_s","_Nm") for motor in names)))
            w.writerows(np.round(a,7))
    a=results["v15"]
    dt=mj.sim_dt*mj.decimation
    wrap=np.flatnonzero(np.diff(a[:,1])<0)+1
    bas=next(j for j in wrap if a[j,0]>=4 and j+int(mj.PRM.nb_steps_in_period)<len(a))
    blok=a[bas:bas+int(mj.PRM.nb_steps_in_period)]
    fig,axes=plt.subplots(5,3,figsize=(13,10),sharex=True)
    for idx,(name,ax) in enumerate(zip(names,axes.flat)):
        ax.plot(blok[:,0]-blok[0,0],blok[:,10+idx],label="Ölçülen")
        ax.plot(blok[:,0]-blok[0,0],blok[:,10+n+idx],ls="--",label="Hedef")
        ax.set_title(name,fontsize=9)
        ax.grid(alpha=.2)
    axes.flat[0].legend(fontsize=8)
    axes.flat[-1].axis("off")
    fig.supxlabel("Döngü içi zaman (s)")
    fig.supylabel("Eklem açısı (°)")
    fig.suptitle("Open Duck Mini v2 · Bir döngüde 14 motor")
    fig.tight_layout()
    fig.savefig(out/"motor_dongusu.png",dpi=135)
    plt.close(fig)
    stats={"motorlar":names,"fizik_dt_s":mj.sim_dt,"decimation":int(mj.decimation),
           "referans_ornek":int(mj.PRM.nb_steps_in_period),
           "referans_s":float(mj.PRM.nb_steps_in_period*dt),
           "motor_hiz_siniri_rad_s":mj.max_motor_velocity,
           "motor_kuvvet_araligi":m.actuator_forcerange.tolist(),
           "rotor_kuvvet_kisitli":m.actuator_forcelimited.astype(int).tolist(),
           "kutle_kg":float(m.body_mass.sum()),
           "temas_10s":np.bincount((a[:,2]+2*a[:,3]).astype(int),minlength=4).tolist(),
           "temas_bir_dongu":np.bincount((blok[:,2]+2*blok[:,3]).astype(int),minlength=4).tolist(),
           "kosullar":{k:{"ileri_m":float(v[-1,4]-v[0,4]),"yanal_m":float(v[-1,5]-v[0,5]),
                          "yaw_deg":float(v[-1,7]-v[0,7]),"en_buyuk_egim_deg":float(v[:,8].max()),
                          "sure_s":float(v[-1,0]),
                          "bacak_tepe_tork_Nm":float(np.abs(v[:,10+3*n:][:,[i for i,name in enumerate(names) if name.startswith(("left_","right_"))]]).max())}
                       for k,v in results.items()}}
    (out/"yuruyus_ozeti.json").write_text(json.dumps(stats,indent=2),encoding="utf-8")
    print(json.dumps(stats,indent=2))


if __name__=="__main__":
    main()
