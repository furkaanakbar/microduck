"""Düz zeminde 4 N itme deneyi ve IMU/motor kaydı."""
import argparse
import csv
from pathlib import Path
import sys

import numpy as np

HOME = Path.home()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from duck_sim import DuckSim

DT = 0.02
ITME_S = 1.0
TAKIP_S = 3.0
BASLANGICLAR = (3.00, 3.18, 3.36)
SUTUNLAR = (
    "vx_komut_m_s", "itme_baslangic_s", "kuvvet_hedef_N", "zaman_s",
    "itmeye_gore_zaman_s", "itme_N", "faz_indeksi", "govde_z_m",
    "govde_egim_deg", "yanal_govde_egimi_deg", "yanal_konum_m",
    "ileri_gyro_deg_s", "yanal_ivme_m_s2",
    "gyro_x_rad_s", "gyro_y_rad_s", "gyro_z_rad_s",
    "ivme_x_m_s2", "ivme_y_m_s2", "ivme_z_m_s2",
    "sol_temas", "sag_temas", "dusme_esigi",
)
OZET = (
    "vx_komut_m_s", "itme_baslangic_s", "kuvvet_hedef_N", "baslangic_faz_indeksi",
    "uygulanan_itme_s", "tepe_govde_egim_deg", "dusme_itmeden_sonra_s",
    "ayakta_bitirdi", "egim_toparladi",
)


def dene(vx, baslangic, kuvvet):
    sim = DuckSim(str(HOME / "Open_Duck_Playground"),
                  str(HOME / "Open_Duck_Mini" / "BEST_WALK_ONNX_2.onnx"))
    mj = sim.mj
    m, d = mj.model, mj.data
    govde = m.jnt_bodyid[m.joint(mj.floating_base_name).id]
    imu = m.site("imu").id
    isimler = tuple(mj.actuator_names)
    motorlar = [m.actuator(ad).id for ad in isimler]
    sim.run(1.0)
    yaw = sim._yaw()
    ileri = np.array([np.cos(yaw), np.sin(yaw), 0.])
    sol = np.array([-np.sin(yaw), np.cos(yaw), 0.])
    bas = round(baslangic / DT)
    bit = bas + round(ITME_S / DT)
    kayit = []
    faz_bas = None
    for i in range(bit + round(TAKIP_S / DT)):
        if i == bas:
            faz_bas = float(mj.imitation_i)
        f = kuvvet if bas <= i < bit else 0.
        d.xfrc_applied[govde, :3] = f * sol
        sim.step(vx=vx, seconds=DT)
        z = sim.pose()[2]
        up = d.xmat[govde].reshape(3, 3)[:, 2]
        egim = np.degrees(np.arccos(np.clip(up[2], -1, 1)))
        yana_egim = np.degrees(np.arctan2(up @ sol, up[2]))
        # Ham sensörler IMU koordinat sistemindedir. Dünya eksenine döndürüp
        # başlangıçtaki ileri ve sol eksenlere izdüşürüyoruz.
        imu_rot = d.site_xmat[imu].reshape(3, 3)
        gyro = d.sensor("gyro").data.copy()
        ivme = d.sensor("accelerometer").data.copy()
        ileri_gyro = np.degrees(ileri @ imu_rot @ gyro)
        yanal_ivme = sol @ imu_rot @ ivme
        zaman = (i + 1) * DT
        dustu = z < .10 or egim >= 60.
        kayit.append((vx, baslangic, kuvvet, zaman, zaman - baslangic, f,
                      mj.imitation_i, z, egim, yana_egim, d.xpos[govde] @ sol,
                      ileri_gyro, yanal_ivme, *gyro, *ivme,
                      *map(int, mj.get_feet_contacts(d)), int(dustu),
                      *np.degrees(d.ctrl[motorlar])))
        if dustu:
            break
    d.xfrc_applied[govde] = 0.
    a = np.asarray(kayit)
    ayakta = len(a) == bit + round(TAKIP_S / DT) and not dustu
    son_egimler = a[-round(1. / DT):, 8]
    once_egimler = a[bas-round(.5 / DT):bas, 8]
    toparladi = ayakta and son_egimler.max() <= once_egimler.max() + 5.
    ozet = (vx, baslangic, kuvvet, faz_bas, DT * np.count_nonzero(a[:, 5]),
            a[:, 8].max(), a[-1, 4] if dustu else "", int(ayakta), int(toparladi))
    return isimler, a, ozet


def grafik(kayitlar, isimler, path):
    import matplotlib.pyplot as plt

    secimler = ((0., -4.), (0., 4.), (.15, -4.), (.15, 4.))
    fig, axes = plt.subplots(4, 4, figsize=(15, 9.5), sharex=True)
    for j, (vx, f) in enumerate(secimler):
        a = kayitlar[vx, 3., f]
        kontrol = kayitlar[vx, 3., 0.][:len(a)]
        t = a[:, 4]
        once = t >= -.40
        gosterim = once & (t <= 2.)
        etkide = (t >= 0) & (t <= .5)
        motorlar = [i for i, ad in enumerate(isimler) if ad.startswith(("left_", "right_"))]
        rms = np.sqrt(np.mean((a[etkide, len(SUTUNLAR):] -
                               kontrol[etkide, len(SUTUNLAR):]) ** 2, axis=0))
        motor = max(motorlar, key=lambda i: rms[i])
        for row, col in enumerate((8, 11, 12, len(SUTUNLAR) + motor)):
            ax = axes[row, j]
            ax.axvspan(0, t[np.flatnonzero(a[:, 5])[-1]], color="#f6d5b3", alpha=.6)
            ax.plot(t[gosterim], kontrol[gosterim, col], color="#6c788b", lw=1.5,
                    linestyle="--", label="İtmesiz")
            ax.plot(t[gosterim], a[gosterim, col], color="#086f69", lw=1.8, label="4 N")
            if a[-1, 21]:
                ax.axvline(t[-1], color="#a93838", lw=1)
            if row == 3:
                ax.set_title(isimler[motor], fontsize=9, loc="left")
            ax.grid(alpha=.18)
        durum = "Sıfır hız komutu" if vx == 0. else "İleri yürüyüş"
        yon = "sağa" if f < 0 else "sola"
        axes[0, j].set_title(f"{durum} · {yon}")
        axes[3, j].set_xlabel("İtme başlangıcına göre süre (s)")
    for row, etiket in enumerate(("Gövde eğimi (°)", "İleri eksende gyro (°/s)",
                                  "Yanal ivme (m/s²)", "Motor hedef açısı (°)")):
        axes[row, 0].set_ylabel(etiket)
    axes[0, 0].legend(loc="upper left", frameon=False)
    fig.suptitle("Microduck · 4 N yanal itmede IMU ve motor tepkisi", y=.985, fontsize=16)
    fig.text(.5, .952, "Turuncu alan uygulanan itme süresi · Kırmızı çizgi düşme eşiği",
             ha="center", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, .94))
    fig.savefig(path, dpi=140)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cikti", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    args.cikti.mkdir(parents=True, exist_ok=True)
    kayitlar, ozetler = {}, []
    for komut in (0., .15):
        for baslangic in BASLANGICLAR:
            for kuvvet in (0., -4., 4.):
                isimler, kayit, ozet = dene(komut, baslangic, kuvvet)
                kayitlar[komut, baslangic, kuvvet] = kayit
                ozetler.append(ozet)
    with (args.cikti / "microduck_4N_imu_izleri.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow((*SUTUNLAR, *(f"{ad}_hedef_deg" for ad in isimler)))
        for kayit in kayitlar.values():
            writer.writerows(np.round(kayit, 6))
    with (args.cikti / "microduck_4N_imu_ozet.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(OZET)
        writer.writerows(ozetler)
    grafik(kayitlar, isimler, args.cikti / "microduck_4N_imu_grafik.png")


if __name__ == "__main__":
    main()
