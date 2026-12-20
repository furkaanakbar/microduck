"""Tören yürüyüşü taraması ve ekranlı gösterim. Hesap yalnızca MuJoCo'da yapılır."""
import argparse
import csv
from dataclasses import asdict, dataclass
from pathlib import Path
import time

import mujoco
import numpy as np
from microduck_toren_adimi import TorenSim, DuckSim


@dataclass(frozen=True)
class Ayar:
    tempo: float
    hiz: float
    ileri_mm: float
    yukari_mm: float
    salinim_s: float
    bilek: float
    yontem: str = "jac"


NORMAL = Ayar(1.0, .15, 0, 0, .14, 0)
SECILEN = Ayar(tempo=1.04, hiz=0.15, ileri_mm=20, yukari_mm=19, salinim_s=0.22, bilek=0.6, yontem='jac')
DT = .02


class Yuruyus(TorenSim):
    def __init__(self, ayar):
        super().__init__("normal")
        self.secim = ayar

    def _policy_tick(self):
        DuckSim._policy_tick(self)
        a = self.secim
        if not self.yuruyor or (not a.ileri_mm and not a.yukari_mm):
            return
        mj, d = self.mj, self.mj.data
        m = mj.model
        ileri, yanal = self.eksenler()
        temas = mj.get_feet_contacts(d)
        for i, (g, _, dofs, motors) in enumerate(self.tabanlar):
            if temas[i]:
                self.hava_suresi[i] = 0
                continue
            self.hava_suresi[i] += DT
            faz = min(self.hava_suresi[i] / a.salinim_s, 1.)
            zarf = np.sin(np.pi * faz) ** 2
            if a.yontem == "eklem":
                # İki bacağın kalça dönme işaretleri farklıdır.
                yon = 1 if i == 0 else -1
                delta = np.array([yon*a.ileri_mm/100, -a.yukari_mm/100, a.bilek])
                d.ctrl[motors] += zarf * delta
                continue
            mujoco.mj_jacGeom(m, d, self.jac, self.jac_aci, g)
            j = np.stack((ileri @ self.jac[:, dofs], self.jac[2, dofs],
                          .05 * (yanal @ self.jac_aci[:, dofs])))
            hedef = zarf * np.array([a.ileri_mm / 1000, a.yukari_mm / 1000,
                                      -.05 * a.bilek * self.taban_egimi(i, ileri)])
            delta = j.T @ np.linalg.solve(j @ j.T + .0005 * np.eye(3), hedef)
            d.ctrl[motors] += np.clip(delta, -.38, .38)

        if self.onceki_komut is not None:
            limit = mj.max_motor_velocity * DT
            d.ctrl[:] = np.clip(d.ctrl, self.onceki_komut - limit, self.onceki_komut + limit)
        d.ctrl[:] = np.clip(d.ctrl, *m.actuator_ctrlrange.T)
        self.onceki_komut = d.ctrl.copy()


def salinim_ortalari(a):
    tepe = []
    for i in range(2):
        havada = ~a[:, 9 + i].astype(bool)
        kenarlar = np.flatnonzero(np.diff(havada, prepend=False, append=False))
        donguler = [a[bas:son] for bas, son in zip(kenarlar[::2], kenarlar[1::2])
                    if bas > 0 and son < len(a) and son - bas >= 3]
        if not donguler:
            return [float("nan")] * 8
        tepe.append([np.median([np.max(g[:, j]) for g in donguler]) for j in (1+i, 3+i, 5+i)])
        tepe[-1].append(np.median([abs(g[np.argmax(g[:, 1+i]), 7+i]) for g in donguler]))
    return list(np.asarray(tepe).ravel())


def yuru(ayar, bekleme, sure=8, gorunum=False):
    sim = Yuruyus(ayar)
    sim.run(bekleme)
    sim.yuruyor = True
    sim.mj.phase_frequency_factor = ayar.tempo
    m, d = sim.mj.model, sim.mj.data
    x0, y0, _, _ = sim.pose()
    yon = sim._yaw()
    p = None
    if gorunum:
        from mujoco import viewer

        p = viewer.launch_passive(m, d, show_left_ui=False, show_right_ui=False)
        with p.lock():
            p.cam.azimuth = np.degrees(yon) + 90
            p.cam.elevation = -11
            p.cam.distance = .68
    baslangic = time.monotonic()
    sonuc = []
    dustu = False
    try:
        for i in range(round(sure / DT)):
            if p is not None and not p.is_running():
                break
            sim.step(vx=ayar.hiz)
            x, y, z, _ = sim.pose()
            ileri, _ = sim.eksenler()
            vektor = d.xanchor[sim.bilek] - d.xanchor[sim.kalca]
            yukseklik = sim.taban_mm()
            taban_egimi = [np.degrees(sim.taban_egimi(j, ileri)) for j in range(2)]
            temas = sim.mj.get_feet_contacts(d)
            ilerleme = (x-x0) * np.cos(yon) + (y-y0) * np.sin(yon)
            sapma = (y-y0) * np.cos(yon) - (x-x0) * np.sin(yon)
            govde_egim = np.degrees(np.arccos(np.clip(d.xmat[sim.govde, 8], -1, 1)))
            sonuc.append([(i+1)*DT, *yukseklik, *sim.bacak_acilari(),
                           *(1000 * (vektor @ ileri)), *taban_egimi, *temas,
                           ilerleme, sapma, govde_egim])
            dustu = z < .10 or govde_egim >= 60
            if p is not None:
                with p.lock():
                    p.cam.lookat[:] = (x + .06, y, .15)
                p.set_texts((None, None, f"{'NORMAL' if ayar == NORMAL else 'TOREN ADIMI'} | "
                             f"{(i+1)*DT:.1f} s\nTaban yuksekligi: {yukseklik[0]:.0f} / "
                             f"{yukseklik[1]:.0f} mm", ""))
                p.sync()
                time.sleep(max(0, baslangic + (i+1)*DT - time.monotonic()))
            if dustu:
                break
        if p is not None:
            while p.is_running():
                time.sleep(.05)
    finally:
        if p is not None:
            p.close()
    a = np.asarray(sonuc).reshape(-1, 14)
    if not len(a):
        return None, a
    metrik = [*salinim_ortalari(a), a[-1,11], 100*np.max(np.abs(a[:,12])),
              np.max(a[:,13]), int(dustu), a[-1,0]]
    return metrik, a


def siralama(m):
    if m is None or m[-2] or m[-1] < 7.98 or not np.isfinite(m).all() or m[8] < .35:
        return -np.inf
    kaldirma = min(m[0], m[4])
    ileri = min(m[2], m[6])
    # İki ayağın da belirgin kalkmasını, öne uzanmasını ve kısa rotada kalmasını tart.
    return 1.6*kaldirma + .35*max(m[0], m[4]) + .4*ileri - .10*m[9] - .25*(m[3] + m[7])


def adaylar():
    yield NORMAL
    yield Ayar(1., .15, 16, 12, .15, 1.)
    rng = np.random.default_rng(29)
    for i in range(64):
        tempo = float(rng.choice([.7, .85, 1., 1.12]))
        hiz = float(rng.choice([.12, .15]))
        salinim = float(rng.choice([.10, .14, .18, .22]))
        if i % 3 == 0:
            yield Ayar(tempo, hiz, float(rng.integers(7, 38)), float(rng.integers(5, 27)),
                       salinim, float(rng.choice([-.08, 0., .08])), "eklem")
        else:
            yield Ayar(tempo, hiz, float(rng.integers(5, 64)), float(rng.integers(6, 49)),
                       salinim, float(rng.choice([.0, .6, 1.2])), "jac")

    yield Ayar(1.12, .15, 16, 19, .22, .6)
    for tempo in (1.04, 1.12, 1.20):
        for ileri, yukari in ((12, 16), (16, 23), (20, 19), (20, 26), (26, 19), (26, 26)):
            yield Ayar(tempo, .15, ileri, yukari, .22, .6)
    for sure in (.17, .19, .24, .27):
        yield Ayar(1.12, .15, 16, 19, sure, .6)


METRIKLER = ("sol_tepe_mm", "sol_bacak_deg", "sol_bilek_kalca_ileri_mm", "sol_taban_egimi_deg",
             "sag_tepe_mm", "sag_bacak_deg", "sag_bilek_kalca_ileri_mm", "sag_taban_egimi_deg",
             "ileri_m", "en_buyuk_sapma_cm", "en_buyuk_govde_egim_deg", "dustu", "sure_s")


def csv_yaz(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(("aday", "asama", "bekleme_s", *asdict(NORMAL), *METRIKLER))
        for i, asama, bekleme, a, m in rows:
            w.writerow((i, asama, bekleme, *asdict(a).values(), *m))


def grafik(out, seriler):
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(11, 6), sharex=True)
    for ad, seri in seriler:
        for i, taraf in enumerate(("Sol", "Sağ")):
            axes[i, 0].plot(seri[:,0], seri[:,1+i], label=ad)
            axes[i, 1].plot(seri[:,0], seri[:,3+i], label=ad)
            axes[i, 0].set_ylabel(f"{taraf} taban yüksekliği (mm)")
            axes[i, 1].set_ylabel(f"{taraf} bacak açısı (°)")
    for ax in axes.flat:
        ax.axhline(0, color="#777", ls=":", lw=.9)
        ax.set_xlim(4.4, 6.2)
        ax.grid(alpha=.2)
    for ax in axes[-1]:
        ax.set_xlabel("Süre (s)")
    axes[0, 0].legend(frameon=False)
    fig.suptitle("Microduck · Tören yürüyüşü karşılaştırması")
    fig.tight_layout()
    fig.savefig(out / "microduck_toren_yuruyusu.png", dpi=150)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mod = p.add_mutually_exclusive_group()
    mod.add_argument("--tara", action="store_true")
    mod.add_argument("--goster", choices=("normal", "toren"))
    args = p.parse_args()
    out = Path(__file__).resolve().parent
    if args.goster:
        yuru(NORMAL if args.goster == "normal" else SECILEN, 1.0, sure=10, gorunum=True)
        return
    if not args.tara:
        for ad, a in (("Normal", NORMAL), ("Tören", SECILEN)):
            print(ad, dict(zip(METRIKLER, yuru(a, 1.0)[0])))
        return

    rows = []
    candidates = list(adaylar())
    for i, a in enumerate(candidates):
        m, _ = yuru(a, 1.0)
        rows.append((i, "tarama", 1.0, a, m))
        if i % 10 == 0:
            print(f"Tarama {i + 1}/{len(candidates)}", flush=True)
    sec = sorted(rows, key=lambda r: siralama(r[-1]), reverse=True)
    sec = [r for r in sec if np.isfinite(siralama(r[-1]))][:8]
    if not any(r[0] == 0 for r in sec):
        sec.append(rows[0])
    sirali = []
    for i, _, _, a, _ in sec:
        metrikler = []
        for bek in (1.04, 1.12, 1.24, 1.36, 1.48):
            m, _ = yuru(a, bek)
            metrikler.append(m)
            rows.append((i, "dogrulama", bek, a, m))
        if all(np.isfinite(siralama(m)) and m[9] <= 30 for m in metrikler):
            sirali.append((float(np.median([siralama(m) for m in metrikler])), i, a,
                           np.median(metrikler, axis=0).tolist()))
    sirali.sort(reverse=True)
    for skor, i, a, m in sirali:
        print(i, a, np.round(m, 2).tolist(), round(skor, 2), flush=True)
    csv_yaz(out / "microduck_toren_taramasi.csv", rows)
    if sirali:
        _, _, a, _ = sirali[0]
        print("SECILEN", repr(a), flush=True)
        _, normal = yuru(NORMAL, 1.0)
        _, secilen = yuru(a, 1.0)
        grafik(out, [("Normal", normal), ("Seçilen", secilen)])


if __name__ == "__main__":
    main()
