"""Tören adımı için kinematik hareket referansı. MuJoCo fiziğini ilerletmez."""
import argparse
import math
from pathlib import Path
import time

import mujoco
import numpy as np
from scipy.optimize import least_squares

from microduck_toren_adimi import TorenSim, AYAKLAR, toren_pozu

FPS = 50
EVRELER = ((0.24, "Agirlik aktarimi"), (.40, "One uzatma"),
           (.18, "Tutus"), (.40, "Indirme"), (.14, "Basisi tamamlama"))
ADIM_M = .070


def yumusat(t):
    return t*t*(3-2*t)


def referans():
    sim = TorenSim("normal")
    sim.run(1.0)
    m, d = sim.mj.model, sim.mj.data
    mujoco.mj_forward(m, d)
    q0 = d.qpos.copy()
    ileri, yanal = sim.eksenler()
    ayak = [m.site(f"{taraf}_foot").id for taraf in AYAKLAR]
    konum = d.site_xpos[ayak].copy()
    mat = d.site_xmat[ayak].reshape(2,3,3).copy()
    taban_bas = sim.taban_mm()
    for i in range(2):
        konum[i, 2] -= taban_bas[i] / 1000
    eklemler = [[m.joint(f"{taraf}_{eklem}").id for eklem in
                 ("hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle")] for taraf in AYAKLAR]
    idler = np.ravel(eklemler)
    adresler = m.jnt_qposadr[idler]
    lo, hi = m.jnt_range[idler].T
    deger = np.clip(q0[adresler], lo, hi)
    yuksek, q_pozlar = [], []
    for i, taraf in enumerate(AYAKLAR):
        poz, _, _ = toren_pozu(taraf)
        ref = poz.mj.data.site_xpos[ayak[i]]
        fark = ref - d.site_xpos[ayak[i]]
        yuksek.append([float(fark @ ileri), float(fark[2])])
        q_pozlar.append(poz.mj.data.qpos[adresler].copy())
    yer = konum.copy()
    kareler = []

    for salinan in (0, 1):
        destek = 1 - salinan
        ilk = yer.copy()
        son = ilk[salinan] + ADIM_M*ileri
        tepe = ilk[salinan] + yuksek[salinan][0]*ileri + (0, 0, yuksek[salinan][1])
        ilk_merkez = ilk.mean(axis=0)
        son_merkez = (ilk[destek] + son) / 2
        for evre, (sure, ad) in enumerate(EVRELER):
            for ilerleme in np.linspace(0, 1, round(FPS * sure), endpoint=False):
                u = yumusat(ilerleme)
                hedef = ilk.copy()
                agirlik = 0
                govde = ilk_merkez.copy()
                if evre == 0:
                    govde += .55*u*((ilk[destek] - ilk_merkez) @ yanal)*yanal
                elif evre in (1, 2, 3):
                    govde += .55*((ilk[destek] - ilk_merkez) @ yanal)*yanal
                    if evre == 1:
                        hedef[salinan] = (1-u)*ilk[salinan] + u*tepe
                        agirlik = u
                    elif evre == 2:
                        hedef[salinan] = tepe
                        agirlik = 1
                    else:
                        hedef[salinan] = (1-u)*tepe + u*son
                        agirlik = 1-u
                        govde += u*(son_merkez - ilk_merkez)
                else:
                    hedef[salinan] = son
                    govde = son_merkez + .55*(1-u)*((ilk[destek] - ilk_merkez) @ yanal)*yanal

                kayma = govde - konum.mean(axis=0)
                d.qpos[:] = q0
                d.qpos[sim._qadr:sim._qadr+2] += kayma[:2]
                yatay_hedef = (1-agirlik)*q0[adresler] + agirlik*q_pozlar[salinan]

                def hata(a):
                    d.qpos[adresler] = a
                    mujoco.mj_kinematics(m, d)
                    donus = d.site_xmat[ayak].reshape(2,3,3)
                    fark = d.site_xpos[ayak] - hedef
                    fark[destek] *= 2
                    return np.r_[fark.ravel(), .025*(donus-mat).ravel(),
                                 .002*(a-yatay_hedef)]

                deger = least_squares(hata, deger, bounds=(lo, hi),
                                      max_nfev=10, ftol=1e-6).x
                hata(deger)
                d.qpos[sim._qadr:sim._qadr+3] += hedef[destek] - d.site_xpos[ayak[destek]]
                mujoco.mj_kinematics(m, d)
                kareler.append((d.qpos.copy(), ad, salinan, evre,
                                sim.bacak_acilari()[salinan],
                                math.degrees(sim.taban_egimi(salinan, ileri)),
                                sim.taban_mm()[salinan]))
        yer[salinan] = son
    return sim, kareler


def goster(sim, kareler):
    from mujoco import viewer

    m, d = sim.mj.model, sim.mj.data
    ileri, _ = sim.eksenler()
    tekrar_ofseti = np.zeros(3)
    with viewer.launch_passive(m, d, show_left_ui=False, show_right_ui=False) as p:
        while p.is_running():
            for qpos, ad, bacak, _, aci, taban, _ in kareler:
                if not p.is_running():
                    return
                bas = time.monotonic()
                d.qpos[:] = qpos
                d.qpos[sim._qadr:sim._qadr+3] += tekrar_ofseti
                d.qvel[:] = 0
                mujoco.mj_forward(m, d)
                x, y, _, _ = sim.pose()
                with p.lock():
                    p.cam.lookat[:] = (x+.06, y, .18)
                    p.cam.azimuth = 90 + np.degrees(sim._yaw())
                    p.cam.elevation = -8
                    p.cam.distance = .82
                p.set_texts((None, None,
                             f"HAREKET REFERANSI | FIZIK KAPALI\n{ad} | {AYAKLAR[bacak]}\n"
                             f"Bacak {aci:.0f} derece | taban {taban:.0f} derece", ""))
                p.sync()
                time.sleep(max(0, 1/FPS - (time.monotonic()-bas)))
            tekrar_ofseti += ADIM_M * ileri


def grafik(sim, kareler):
    import matplotlib.pyplot as plt

    m, d = sim.mj.model, sim.mj.data
    ileri, _ = sim.eksenler()
    fig, axes = plt.subplots(1, 4, figsize=(12.5, 4.4), sharey=True)
    fig.subplots_adjust(top=.67, bottom=.17, left=.07, right=.98, wspace=.26)
    fig.text(.07, .92, "Microduck · Tören adımının hareket referansı", fontsize=19, weight="bold")
    fig.text(.07, .84, "Yandan görünüm · eklem geometrisi · fizik ilerletilmedi", fontsize=10)
    for ax, (evre, isim) in zip(axes, ((0,"Ağırlık aktarımı"), (1,"Öne uzatma"),
                                        (2,"Kısa tutuş"), (3,"İndirme"))):
        adaylar = [k for k in kareler if k[2] == 0 and k[3] == evre]
        q, _, _, _, aci, _, _ = adaylar[3*len(adaylar)//4]
        d.qpos[:] = q
        mujoco.mj_kinematics(m, d)
        for i, taraf in enumerate(AYAKLAR):
            ids = [m.joint(f"{taraf}_{eklem}").id for eklem in ("hip_pitch","knee","ankle")]
            pts = d.xanchor[ids]
            renk = ("#08786d", "#6c7990")[i]
            ax.plot(pts @ ileri*100, pts[:,2]*100, "-o", lw=3, color=renk)
            g, vertices, _, _ = sim.tabanlar[i]
            vertices = vertices @ d.geom_xmat[g].reshape(3,3).T + d.geom_xpos[g]
            xx, z = (vertices @ ileri)*100, vertices[:,2]*100
            taban_z = np.median(z)
            ax.plot([pts[-1] @ ileri*100, np.median(xx)], [pts[-1, 2]*100, taban_z],
                    lw=1.5, alpha=.65, color=renk)
            ax.plot([xx.min(),xx.max()],[taban_z]*2, lw=4, color=renk)
        ax.axhline(0, color="#888", lw=1)
        ax.set_title(f"{isim}\nBacak açısı {aci:.0f}°", fontsize=10, loc="left")
        ax.set(xlim=(-9, 14), ylim=(-.5, 21), xlabel="İleri eksen (cm)", aspect="equal")
        ax.spines[["top","right"]].set_visible(False)
        ax.grid(alpha=.18)
    axes[0].set_ylabel("Yerden yükseklik (cm)")
    fig.savefig(Path(__file__).resolve().parent / "microduck_toren_referansi.png", dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--goster", action="store_true")
    args = parser.parse_args()
    sim, kareler = referans()
    for i, ad in enumerate(AYAKLAR):
        tutus = [k for k in kareler if k[2] == i and k[3] == 2]
        print(f"{ad}: tutuşta bacak {np.median([k[4] for k in tutus]):.1f}°, "
              f"taban {np.median([k[5] for k in tutus]):.1f}°, "
              f"taban yüksekliği {np.median([k[6] for k in tutus]):.1f} mm")
    if args.goster:
        goster(sim, kareler)
    else:
        grafik(sim, kareler)


if __name__ == "__main__":
    main()
