"""Koşma ağının sınırları: zayıf motor, farklı zemin, komut gecikmesi, itme, uzun koşu ve yürüyüşe dönüş.

Bu deneylerde fizik bilerek zorlaştırılır; kabul sonuçlarına karıştırılmaz.

    python ek_deneyler.py --cikti ../sonuclar/kosma/ek_deneyler.csv
"""
import argparse
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from dogrula import OrijinalRobot, degerlendir, durumlar, iz_al, ozet, sessiz, yaz
from deney import DT, DUSME_EGIM, MIN_YUKSEKLIK
from kosucu import VARSAYILAN, KosanRobot

KOSULLAR = ("esas", "tork 2,5 N·m", "tork 1,91 N·m", "sürtünme 0,4", "sürtünme 0,9", "gecikme 20 ms", "kütle +%10 gövde",
            "itme 2 N sağa 1 s", "itme 2 N arkaya 1 s", "uzun koşu 30 s", "yürüyüşe dönüş")


class Gecikmeli(KosanRobot):
    gecikme = False

    def _policy_tick(self):
        onceki = self.mj.prev_motor_targets.copy()
        super()._policy_tick()
        if self.gecikme and self.kosuyor:
            self.mj.data.ctrl[:] = onceki


def dene(g):
    model, kosul, k, durum = g
    s = sessiz(Gecikmeli, model)
    m, d = s.mj.model, s.mj.data
    if kosul.startswith("tork"):
        t = float(kosul.split()[1].replace(",", "."))
        m.actuator_forcerange[:] = [-t, t]
    elif kosul.startswith("sürtünme"):
        m.geom_friction[m.geom("floor").id, 0] = float(kosul.split()[1].replace(",", "."))
    elif kosul.startswith("kütle"):
        m.body_mass[m.body("trunk_assembly").id] *= 1.1
    s.gecikme = kosul.startswith("gecikme")
    s.yukle(durum); s.yeni_kosu(); s.kos()
    sure = 30. if kosul.startswith("uzun") else 10.
    if kosul.startswith("itme"):
        yon = {"sağa": (0, -1), "arkaya": (-1, 0)}[kosul.split()[3]]
        s.itme_baslat_yerel(0., yon, .01)
        t0 = s.time
        def kanca(sim):
            if not kanca.oldu and sim.time - t0 >= 4.:
                kanca.oldu = True
                sim.itme_baslat_yerel(2., yon, 1.)
        kanca.oldu = False
        s.adim_kancalari.append(kanca)
    a, M = iz_al(s, sure)
    r = dict(kosul=kosul, baslangic=k, **degerlendir(a, M, sure))
    r["yuruyuse_dondu"] = None
    if kosul == "yürüyüşe dönüş" and r["ayakta"]:
        s.yuru()
        ok = True
        for i in range(300):
            s.step(vx=.15 if i > 0 else 0., seconds=DT)
            e = np.degrees(np.arccos(np.clip(d.xmat[s.govde, 8], -1, 1)))
            ok &= e < DUSME_EGIM and d.qpos[2] > MIN_YUKSEKLIK
        r["yuruyuse_dondu"] = int(ok)
    return r


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", type=Path, default=VARSAYILAN)
    p.add_argument("--adet", type=int, default=27)
    p.add_argument("--tohum", type=int, default=770101)
    p.add_argument("--kosul", nargs="+", default=KOSULLAR)
    p.add_argument("--cikti", type=Path)
    a = p.parse_args()
    d = durumlar(sessiz(OrijinalRobot), "yuruyus", a.tohum, a.adet)
    with Pool(4) as h:
        s = h.map(dene, [(a.model, k, i, x) for k in a.kosul for i, x in enumerate(d)], chunksize=1)
    for k in a.kosul:
        g = [r for r in s if r["kosul"] == k]
        y = [r["yuruyuse_dondu"] for r in g if r["yuruyuse_dondu"] is not None]
        print(f"{k:22s}", ozet(g), f"  yürüyüşe döndü {sum(y)}/{len(g)}" if y else "", flush=True)
    if a.cikti:
        yaz(a.cikti, s)


if __name__ == "__main__":
    main()
