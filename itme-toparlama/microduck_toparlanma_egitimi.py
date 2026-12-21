"""MuJoCo'da ONNX yürüyüş politikası üzerinde motor düzeltmesi eğitir."""
import argparse
import csv
from pathlib import Path

import numpy as np

from microduck_4N_toparlanma import DT, Toparlanma

EGITIM_ANLARI = (2.94, 3.16, 3.38, 3.66, 3.84)
TEST_ANLARI = (2.88, 3.06, 3.24, 3.42, 3.60, 3.78)
HIZLAR = (0., .15)
SEKIL = (10, 7)
SURE = 4.


class OgrenenDuck(Toparlanma):
    def __init__(self):
        super().__init__()
        self.agirliklar = np.zeros(SEKIL)
        self.bacak_motorlari = np.array([i for i, ad in enumerate(self.mj.actuator_names)
                                         if ad.startswith(("left_", "right_"))])
        assert len(self.bacak_motorlari) == SEKIL[0]

    def hareket(self):
        d = self.mj.data
        ileri, sol = self.eksenler()
        imu = d.site_xmat[self.imu].reshape(3, 3)
        up = d.xmat[self.govde].reshape(3, 3)[:, 2]
        roll = np.arctan2(up @ sol, up[2])
        gyro = -(ileri @ imu @ d.sensor("gyro").data)
        ivme = sol @ imu @ d.sensor("accelerometer").data
        yanal_hiz = sol @ imu @ d.sensor("local_linvel").data
        sol_temas, sag_temas = self.mj.get_feet_contacts(d)
        sinif = float(sol_temas) - float(sag_temas)
        giris = np.clip((roll / .20, gyro / 2., ivme / 5., yanal_hiz / .35,
                         gyro / 2. * sinif, roll / .20 * sinif,
                         gyro / 2. * float(self.mj.commands[0] > 0)), -1., 1.)
        return giris

    def _policy_tick(self):
        onceki = self.son_komut.copy()
        super()._policy_tick()
        if not np.any(self.agirliklar):
            return
        giris = self.hareket()
        d, m = self.mj.data, self.mj.model
        duzeltme = np.clip(self.agirliklar @ giris, -.22, .22)
        hedef = d.ctrl.copy()
        hedef[self.bacak_motorlari] += duzeltme
        lim = self.mj.max_motor_velocity * DT
        d.ctrl[:] = np.clip(np.clip(hedef, onceki-lim, onceki+lim), *m.actuator_ctrlrange.T)
        self.son_komut = d.ctrl.copy()


def ilk_durumlar(sim):
    sim.run(1.)
    ilk = sim.kaydet()
    kayit = {}
    anlar = set(EGITIM_ANLARI + TEST_ANLARI)
    for vx in HIZLAR:
        sim.yukle(ilk)
        for i in range(round(max(anlar)/DT) + 1):
            t = round(i * DT, 2)
            if t in anlar:
                kayit[vx, t] = sim.kaydet()
            sim.step(vx=vx, seconds=DT)
    return kayit


def kos(sim, durumlar, agirliklar, kosul):
    vx, bas, kuvvet = kosul
    sim.yukle(durumlar[vx, bas])
    sim.agirliklar = agirliklar
    d = sim.mj.data
    ileri, sol = sim.eksenler()
    kok_dof = sim.mj.model.joint(sim.mj.floating_base_name).dofadr[0]
    sadece_ayakta = True
    egimler, hizlar, yanal_hizlar = [], [], []
    odul = 0.
    for i in range(round(SURE/DT)):
        d.xfrc_applied[sim.govde, :3] = (kuvvet if i < round(1./DT) else 0.) * sol
        sim.step(vx=vx, seconds=DT)
        egim = float(np.degrees(np.arccos(np.clip(d.xmat[sim.govde, 8], -1., 1.))))
        hiz = float(ileri @ d.qvel[kok_dof:kok_dof+3])
        yanal_hiz = float(sol @ d.qvel[kok_dof:kok_dof+3])
        if i >= round(3./DT):
            egimler.append(egim)
            hizlar.append(hiz)
            yanal_hizlar.append(yanal_hiz)
        if d.qpos[sim._qadr+2] < .10 or egim >= 60.:
            sadece_ayakta = False
            break
        odul += DT * (1. - .55 * egim/60.
                      - .20 * min(abs(hiz-vx)/.3, 1.)
                      - .25 * min(abs(yanal_hiz)/.3, 1.))
    d.xfrc_applied[sim.govde] = 0.
    son_egim = max(egimler) if egimler else float("nan")
    son_hiz = np.mean(hizlar) if hizlar else float("nan")
    son_yanal = np.mean(np.abs(yanal_hizlar)) if yanal_hizlar else float("nan")
    hiz_ok = abs(son_hiz) <= .06 if vx == 0 else .06 <= son_hiz <= .24
    toparladi = sadece_ayakta and son_egim <= 10.5 and hiz_ok and son_yanal <= .08
    odul += 1.5 * sadece_ayakta + 2. * toparladi
    if sadece_ayakta and not toparladi:
        odul -= .30 * min(abs(son_hiz-vx)/.15, 1.)
    return odul, int(sadece_ayakta), int(toparladi), (i+1)*DT, son_egim, son_hiz, son_yanal


def degerlendir(sim, durumlar, agirliklar, kosullar):
    rows = [kos(sim, durumlar, agirliklar, k) for k in kosullar]
    return float(np.mean([r[0] for r in rows])), rows


def egit(sim, durumlar, args):
    seed = np.random.default_rng(args.seed)
    merkez = np.zeros(SEKIL)
    log = args.cikti / "egitim_gunlugu.csv"
    with log.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(("kuvvet_N", "nesil", "aday_sayisi", "ortalama_odul", "ayakta",
                    "toparladi", "kosul_sayisi"))
        for kuvvet in (2., 3., 4.):
            sigma = args.sigma
            en_iyi = merkez.copy()
            kosullar = [(vx, t, yon * kuvvet) for vx in HIZLAR
                        for t in EGITIM_ANLARI for yon in (-1, 1)]
            guvenli_kosullar = [(vx, t, 0.) for vx in HIZLAR for t in EGITIM_ANLARI[:2]]
            def sabit_puan(agirliklar):
                puan, rows = degerlendir(sim, durumlar, agirliklar, kosullar)
                temiz, _ = degerlendir(sim, durumlar, agirliklar, guvenli_kosullar)
                return puan + .35 * temiz, rows

            tepe, _ = sabit_puan(en_iyi)
            for nesil in range(1, args.nesil + 1):
                sec = seed.choice(EGITIM_ANLARI, size=2, replace=False)
                mini = [(vx, t, yon * kuvvet) for vx in HIZLAR for t in sec for yon in (-1, 1)]
                mini += [(vx, float(sec[0]), 0.) for vx in HIZLAR]
                perturbasyon = seed.normal(0., sigma, size=(args.aday // 2, *SEKIL))
                adaylar = [merkez, en_iyi, *(merkez + perturbasyon), *(merkez - perturbasyon)]
                sirali = sorted(((degerlendir(sim, durumlar, a, mini)[0], idx)
                                 for idx, a in enumerate(adaylar)), reverse=True)
                elit = [adaylar[idx] for _, idx in sirali[:max(2, len(adaylar)//4)]]
                merkez = np.clip(.35 * merkez + .65 * np.mean(elit, axis=0), -.3, .3)
                for aday in (elit[0], merkez):
                    p, rows = sabit_puan(aday)
                    if p > tepe:
                        tepe, en_iyi = p, aday.copy()
                p, rows = sabit_puan(en_iyi)
                w.writerow((kuvvet, nesil, len(adaylar), p, sum(r[1] for r in rows),
                            sum(r[2] for r in rows), len(rows)))
                f.flush()
                np.savez(args.cikti / f"agirliklar_{int(kuvvet)}N.npz", agirliklar=en_iyi)
                print(f"EĞİTİM {kuvvet:g} N nesil {nesil}/{args.nesil}: ödül {p:.3f}, "
                      f"ayakta {sum(r[1] for r in rows)}/{len(rows)}, "
                      f"toparlanma {sum(r[2] for r in rows)}/{len(rows)}", flush=True)
                sigma = max(.025, sigma*.80)
            merkez = en_iyi.copy()
    return merkez


def dogrula(sim, durumlar, agirliklar, cikti):
    with (cikti / "egitim_dogrulama.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(("kontrol", "vx_komut_m_s", "itme_baslangic_s", "kuvvet_N", "odul",
                    "ayakta", "toparladi", "sure_s", "son_tepe_egim_deg",
                    "son_ortalama_ileri_hiz_m_s", "son_ortalama_mutlak_yanal_hiz_m_s"))
        for ad, parametre in (("mevcut", np.zeros(SEKIL)), ("egitilen", agirliklar)):
            for vx in HIZLAR:
                for t in TEST_ANLARI:
                    for kuvvet in (0., -2., 2., -3., 3., -4., 4.):
                        k = vx, t, kuvvet
                        w.writerow((ad, *k, *kos(sim, durumlar, parametre, k)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nesil", type=int, default=4)
    parser.add_argument("--aday", type=int, default=12)
    parser.add_argument("--sigma", type=float, default=.075)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--cikti", type=Path,
                        default=Path(__file__).resolve().parent / "egitim" / "deneme-01")
    args = parser.parse_args()
    if args.nesil < 1 or args.aday < 4 or args.sigma <= 0:
        parser.error("nesil en az 1, aday en az 4 ve sigma pozitif olmalı")
    args.cikti.mkdir(parents=True, exist_ok=True)
    sim = OgrenenDuck()
    durumlar = ilk_durumlar(sim)
    agirliklar = egit(sim, durumlar, args)
    dogrula(sim, durumlar, agirliklar, args.cikti)


if __name__ == "__main__":
    main()
