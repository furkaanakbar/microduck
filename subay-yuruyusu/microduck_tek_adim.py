"""Tek tören adımı. Motor hedefleri kinematikten, hareket MuJoCo fiziğinden gelir."""
import argparse, csv, time
import numpy as np
import mujoco
from scipy.optimize import least_squares
from pathlib import Path
from microduck_toren_adimi import TorenSim
def ease(t):
    t=np.clip(t,0,1);return t*t*(3-2*t)
def dene(taraf, yuk, shift, forward, speed=1.4, bekleme=1.5, goster=False):
    s = TorenSim('normal')
    s.run(bekleme)
    m,d=s.mj.model,s.mj.data
    m.opt.iterations=10
    k=mujoco.MjData(m)
    q0=d.qpos.copy()
    aids=np.array([m.actuator(n).id for n in s.mj.actuator_names if n.startswith(('left_','right_'))])
    joints=m.actuator_trnid[aids,0]
    adrs=m.jnt_qposadr[joints]
    lo,hi=m.jnt_range[joints].T
    u=np.clip(q0[adrs],lo,hi)
    qadr=s._qadr
    feet=np.array([m.site(n+'_foot').id for n in ('left','right')])
    S=0 if taraf=='left' else 1
    govde=m.jnt_bodyid[m.joint(s.mj.floating_base_name).id]
    mujoco.mj_forward(m,d)
    f0=d.site_xpos[feet].copy()
    mats=d.site_xmat[feet].reshape(2,3,3).copy()
    fx,fy=s.eksenler()
    com=d.subtree_com[govde].copy()
    shift_vec=shift*np.dot(f0[1-S]-com,fy)*fy
    prev=d.ctrl.copy()
    out=[]
    p = None
    if goster:
        from mujoco import viewer
        p = viewer.launch_passive(m, d, show_left_ui=False, show_right_ui=False)
        with p.lock():
            p.cam.azimuth = 90 + np.degrees(s._yaw())
            p.cam.elevation = -14
            p.cam.distance = .9
    wall = time.monotonic()
    for st in range(round(3.6/speed/.02)):
        if p is not None and not p.is_running():
            break
        t=st*.02*speed
        up=ease((t-1.10)/.48)*(1-ease((t-1.78)/.52))
        advance=ease((t-1.10)/.7)
        transfer=ease(t/1.0)*(1-.7*ease((t-2.30)/.7))
        base=shift_vec*transfer+forward*.48*ease((t-2.15)/.9)*fx
        target=f0.copy()
        target[S]+=forward*advance*fx+np.array([0,0,yuk*up])
        k.qpos[:]=q0
        k.qpos[qadr:qadr+3]+=base
        def err(x):
            k.qpos[adrs]=x
            mujoco.mj_kinematics(m,k)
            pm=k.site_xmat[feet].reshape(2,3,3)
            return np.r_[(target-k.site_xpos[feet]).ravel(), .04*(mats-pm).ravel(), .001*(x-q0[adrs])]
        u=least_squares(err,u,bounds=(lo,hi),max_nfev=10,ftol=1e-5).x
        cmd=prev.copy();cmd[aids]=u
        cmd=np.clip(cmd, prev-.10,prev+.10);prev=cmd
        d.ctrl[:]=cmd
        for _ in range(10):
            mujoco.mj_step(m,d)
        sol,sag=s.mj.get_feet_contacts(d)
        pos=d.qpos[qadr:qadr+3].copy()
        dz=s.taban_mm()[S];ang=s.bacak_acilari()[S]
        upz=d.xmat[govde].reshape(3,3)[2,2]
        ayak_ileri_mm = 1000 * (d.site_xpos[feet[S]] - f0[S]) @ fx
        out.append([st*.02, dz, ang, sol, sag, pos[2],
                    np.degrees(np.arccos(np.clip(upz, -1, 1))), ayak_ileri_mm])
        if p is not None:
            with p.lock():
                p.cam.lookat[:] = (pos[0] + .03, pos[1], .15)
            p.set_texts((None, None,
                         f"TEK ADIM | {taraf.upper()} | {st*.02:.2f} s\n"
                         f"Taban {dz:.1f} mm | ileri {ayak_ileri_mm:.1f} mm\n"
                         f"Sol temas {int(sol)} | sag temas {int(sag)}", ""))
            p.sync()
            time.sleep(max(0, wall + st * .02 - time.monotonic()))
        if pos[2] < .10 or upz < .45:
            break
    if p is not None:
        while p.is_running():
            time.sleep(.05)
        p.close()
    a=np.asarray(out)
    return a

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--goster", action="store_true")
    args = parser.parse_args()
    secilen = ("right", .030, 1.2, .045)
    if args.goster:
        dene(*secilen, goster=True)
        return
    ayarlar = {"secilen": secilen, "yuksek": ("right", .045, .85, .065)}
    kayitlar = {}
    for ad, kombinasyon in ayarlar.items():
        for bekleme in (1.44, 1.50, 1.56):
            a = dene(*kombinasyon, bekleme=bekleme)
            tek_destek = (a[:, 3] == 1) & (a[:, 4] == 0)
            havada = a[tek_destek]
            tepe = float(havada[:, 1].max()) if len(havada) else 0
            tamam = a[-1, 0] >= 2.54 and a[-1, 3:5].all() and a[:, 6].max() < 35
            print(f"{ad}, bekleme={bekleme:.2f} s: tepe={tepe:.1f} mm, "
                  f"son ayak ilerlemesi={a[-1, 7]:.1f} mm, en büyük gövde eğimi={a[:, 6].max():.1f}°, "
                  f"iki ayakla ayakta bitirdi={int(tamam)}", flush=True)
            kayitlar[ad, bekleme] = a
    out = Path(__file__).resolve().parent
    with (out / "microduck_tek_adim_kaydi.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(("ayar", "bekleme_s", "zaman_s", "sag_taban_mm", "bacak_deg", "sol_temas",
                         "sag_temas", "govde_z_m", "govde_egim_deg", "sag_ayak_ileri_mm"))
        for (ad, bekleme), a in kayitlar.items():
            writer.writerows((ad, bekleme, *[round(v, 5) for v in row]) for row in a)
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(3, 1, figsize=(10, 7), sharex=True)
    for ad, renk, etiket in (("secilen", "#14796b", "Seçilen ayar"),
                            ("yuksek", "#af4746", "Daha yüksek hedef")):
        a = kayitlar[ad, 1.50]
        for ax, col in zip(axes, (1, 7, 6)):
            ax.plot(a[:, 0], a[:, col], color=renk, lw=1.8, label=etiket)
    for ax, etiket in zip(axes, ("Sağ taban yüksekliği (mm)", "Sağ ayak ilerlemesi (mm)", "Gövde eğimi (°)")):
        ax.set_ylabel(etiket)
        ax.grid(alpha=.2)
        ax.axvspan(1.10/1.4, 2.30/1.4, color="#e7e8ef", alpha=.6)
    axes[0].legend(frameon=False)
    axes[-1].set_xlabel("Simülasyon süresi (s)")
    fig.suptitle("Microduck · Tek tören adımı, fizik açık")
    fig.tight_layout()
    fig.savefig(out / "microduck_tek_adim_grafik.png", dpi=150)


if __name__ == "__main__":
    main()
