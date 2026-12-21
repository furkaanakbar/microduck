"""Anıtkabir tören adımından esinlenen, öne uzayan adım deneyi."""
import argparse
import csv
import math
import time
from pathlib import Path

import mujoco
import numpy as np
from microduck_subay_yuruyusu import AyakKaldirmaSim, DuckSim, AYAKLAR, ILERI_HIZ

AYARLAR = {
    "normal": (0, 0),
    "hafif": (16, 12),
    "orta": (32, 22),
    "guclu": (52, 35),
    "en_yuksek": (72, 50),
}
BEKLEMELER = (1.00, 1.12, 1.24)


class TorenSim(AyakKaldirmaSim):
    def __init__(self, ayar):
        super().__init__(0)
        self.ayar = ayar
        self.ofset = np.array(AYARLAR[ayar], dtype=float) / 1000
        m = self.mj.model
        self.govde = m.jnt_bodyid[m.joint(self.mj.floating_base_name).id]
        self.kalca = [m.joint(f"{ad}_hip_pitch").id for ad in AYAKLAR]
        self.bilek = [m.joint(f"{ad}_ankle").id for ad in AYAKLAR]
        self.jac_aci = np.zeros((3, m.nv))
        self.normaller = []
        for g, verts, _, _ in self.tabanlar:
            normal = np.linalg.svd(verts - verts.mean(axis=0), full_matrices=False)[2][-1]
            if (self.mj.data.geom_xmat[g].reshape(3, 3) @ normal)[2] < 0:
                normal = -normal
            self.normaller.append(normal)

    def eksenler(self):
        yaw = self._yaw()
        ileri = np.array([math.cos(yaw), math.sin(yaw), 0.])
        yanal = np.array([-ileri[1], ileri[0], 0.])
        return ileri, yanal

    def taban_egimi(self, i, ileri):
        g = self.tabanlar[i][0]
        normal = self.mj.data.geom_xmat[g].reshape(3, 3) @ self.normaller[i]
        return math.atan2(float(normal @ ileri), float(normal[2]))

    def _policy_tick(self):
        DuckSim._policy_tick(self)
        if not self.yuruyor or self.ayar == "normal":
            return
        m, d = self.mj.model, self.mj.data
        dt = self.mj.sim_dt * self.mj.decimation
        ileri, yanal = self.eksenler()
        for i, temas in enumerate(self.mj.get_feet_contacts(d)):
            if temas:
                self.hava_suresi[i] = 0
                continue
            self.hava_suresi[i] += dt
            faz = min(self.hava_suresi[i] / 0.15, 1)
            agirlik = math.sin(math.pi * faz) ** 2
            g, _, dofs, motors = self.tabanlar[i]
            mujoco.mj_jacGeom(m, d, self.jac, self.jac_aci, g)
            j = np.stack((ileri @ self.jac[:, dofs],
                          self.jac[2, dofs], .06 * (yanal @ self.jac_aci[:, dofs])))
            egim_duzeltme = -.06 * self.taban_egimi(i, ileri)
            hedef = agirlik * np.array([*self.ofset, egim_duzeltme])
            delta = j.T @ np.linalg.solve(j @ j.T + .0009 * np.eye(3), hedef)
            d.ctrl[motors] += np.clip(delta, -.38, .38)
        if self.onceki_komut is not None:
            fark = self.mj.max_motor_velocity * dt
            d.ctrl[:] = np.clip(d.ctrl, self.onceki_komut - fark, self.onceki_komut + fark)
        d.ctrl[:] = np.clip(d.ctrl, m.actuator_ctrlrange[:, 0], m.actuator_ctrlrange[:, 1])
        self.onceki_komut = d.ctrl.copy()

    def bacak_acilari(self):
        ileri, _ = self.eksenler()
        d = self.mj.data
        vektorler = d.xanchor[self.bilek] - d.xanchor[self.kalca]
        return np.degrees(np.arctan2(vektorler[:, 2], vektorler @ ileri))


def yuru(ayar, bekleme, pencere_ac=False):
    sim = TorenSim(ayar)
    sim.run(bekleme)
    sim.yuruyor = True
    m, d = sim.mj.model, sim.mj.data
    x0, y0, _, _ = sim.pose()
    yon = sim._yaw()
    dt = sim.mj.sim_dt
    rows = []
    dustu = False
    p = None
    if pencere_ac:
        from mujoco import viewer
        p = viewer.launch_passive(m, d, show_left_ui=False, show_right_ui=False)
        with p.lock():
            p.cam.azimuth = 90 + math.degrees(yon)
            p.cam.elevation = -12
            p.cam.distance = 1.12
    start = time.monotonic()
    try:
        for adim in range(round(10 / dt)):
            if p is not None and not p.is_running():
                break
            sim.step(vx=ILERI_HIZ, seconds=dt)
            x, y, z, _ = sim.pose()
            ileri, _ = sim.eksenler()
            temas = sim.mj.get_feet_contacts(d)
            satir = [adim * dt, *sim.taban_mm(), *sim.bacak_acilari(),
                     *[math.degrees(sim.taban_egimi(i, ileri)) for i in range(2)], *temas,
                     (x-x0)*math.cos(yon)+(y-y0)*math.sin(yon),
                     (y-y0)*math.cos(yon)-(x-x0)*math.sin(yon)]
            rows.append(satir)
            dustu = z < .10
            if p is not None and (adim % 10 == 0 or dustu):
                with p.lock():
                    p.cam.lookat[:] = (x + .03, y, .16)
                p.set_texts((None, None, f"{ayar.upper()} | {adim * dt:.1f} s\n"
                             f"Bacak acisi: sol {satir[3]:.0f} | sag {satir[4]:.0f}\n"
                             "0 derece = yatay", ""))
                p.sync()
                time.sleep(max(0., start + adim * dt - time.monotonic()))
            if dustu:
                break
        if p is not None:
            while p.is_running():
                time.sleep(.05)
    finally:
        if p is not None:
            p.close()
    a = np.asarray(rows, dtype=float).reshape((-1, 11))
    return a, dustu


def ozet(a):
    degerler = []
    for i in range(2):
        havada = ~a[:, 7+i].astype(bool)
        kenar = np.flatnonzero(np.diff(havada, prepend=False, append=False))
        aralik = [a[bas:son] for bas, son in zip(kenar[::2], kenar[1::2])
                  if bas > 0 and son < len(a) and son-bas >= 25]
        if not aralik:
            degerler.extend([float("nan")]*3)
            continue
        noktalar = [p[np.argmax(p[:, 3+i])] for p in aralik]
        degerler.extend([float(np.median([max(p[:, 1+i]) for p in aralik])),
                        float(np.median([p[3+i] for p in noktalar])),
                        float(np.median([abs(p[5+i]) for p in noktalar]))])
    return [*degerler, a[-1, 9], 100*np.max(np.abs(a[:, 10]))]


def toren_pozu(taraf):
    from scipy.optimize import least_squares

    sim = TorenSim("normal")
    sim.run(1.0)
    m, d = sim.mj.model, sim.mj.data
    i = AYAKLAR.index(taraf)
    joints = [m.joint(f"{taraf}_{ad}") for ad in ("hip_pitch", "knee", "ankle")]
    ids = [j.id for j in joints]
    adr = [j.qposadr[0] for j in joints]
    lo, hi = m.jnt_range[ids].T
    ileri, _ = sim.eksenler()

    def hata(u):
        d.qpos[adr] = u
        mujoco.mj_forward(m, d)
        kalca, diz, bilek = d.xanchor[ids]
        uyluk, baldir = diz-kalca, bilek-diz
        return np.r_[uyluk / np.linalg.norm(uyluk) - ileri,
                     baldir / np.linalg.norm(baldir) - ileri,
                     .9 * sim.taban_egimi(i, ileri)]

    baslangiclar = (np.clip(d.qpos[adr], lo, hi), (lo+hi)/2,
                    lo+.05*(hi-lo), hi-.05*(hi-lo))
    cozum = min((least_squares(hata, x, bounds=(lo, hi)) for x in baslangiclar),
                key=lambda c: np.linalg.norm(c.fun))
    hata(cozum.x)
    return sim, sim.bacak_acilari()[i], math.degrees(sim.taban_egimi(i, ileri))


def poz_goster(taraf):
    from mujoco import viewer

    sim, aci, taban = toren_pozu(taraf)
    m, d = sim.mj.model, sim.mj.data
    print(f"Sabit poz | bacak {aci:.1f} derece | taban {taban:.1f} derece", flush=True)
    with viewer.launch_passive(m, d, show_left_ui=False, show_right_ui=False) as p:
        with p.lock():
            x, y, _, _ = sim.pose()
            p.cam.lookat[:] = (x+.06, y, .21)
            p.cam.azimuth = 90 + math.degrees(sim._yaw())
            p.cam.elevation = -7
            p.cam.distance = .74
        p.set_texts((None, None, f"SABIT POZ | fizik adimi yok\nBacak {aci:.1f} derece | taban {taban:.1f} derece", ""))
        p.sync()
        while p.is_running():
            time.sleep(.05)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mod = parser.add_mutually_exclusive_group()
    mod.add_argument("--goster", choices=AYARLAR)
    mod.add_argument("--poz", choices=AYAKLAR)
    parser.add_argument("--ayarlar", nargs="+", choices=AYARLAR)
    args = parser.parse_args()
    if args.poz:
        poz_goster(args.poz)
        return
    if args.goster:
        yuru(args.goster, 1.0, pencere_ac=True)
        return
    out = Path(__file__).resolve().parent
    sonuclar, ornekler = [], {}
    for ayar in args.ayarlar or AYARLAR:
        for bekleme in BEKLEMELER:
            a, dustu = yuru(ayar, bekleme)
            row = [ayar, bekleme, *ozet(a), int(dustu)]
            sonuclar.append(row)
            if bekleme == BEKLEMELER[0]:
                ornekler[ayar] = a
            print([round(float(v), 3) if not isinstance(v, str) else v for v in row], flush=True)
    with (out / "microduck_toren_adimi_sonuclari.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(("ayar", "bekleme_s", "sol_yukseklik_mm", "sol_bacak_deg", "sol_taban_egimi_deg",
                    "sag_yukseklik_mm", "sag_bacak_deg", "sag_taban_egimi_deg", "ileri_m",
                    "yanal_sapma_cm", "dustu"))
        w.writerows(sonuclar)
    grafik(ornekler, out)


def grafik(ornekler, out):
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.5), sharex=True)
    for i in range(2):
        for ayar, a in ornekler.items():
            if a[-1, 0] < 4.4:
                continue
            axes[i, 0].plot(a[:, 0], a[:, 3+i], label=ayar)
            axes[i, 1].plot(a[:, 0], a[:, 1+i], label=ayar)
        for ax in axes[i]:
            ax.axhline(0, color="#888", ls=":", lw=1)
            ax.set_xlim(4.4, 6.02)
            ax.grid(alpha=.2)
        taraf = ("Sol", "Sağ")[i]
        axes[i, 0].set_ylabel(f"{taraf} bacak açısı (°)")
        axes[i, 1].set_ylabel(f"{taraf} taban yüksekliği (mm)")
    for ax in axes[-1]:
        ax.set_xlabel("Süre (s)")
    axes[0, 0].legend(frameon=False, fontsize=8)
    fig.suptitle("Tören adımı prototipi · bacak açısında 0° yatay")
    fig.tight_layout()
    fig.savefig(out / "microduck_toren_adimi_grafik.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
