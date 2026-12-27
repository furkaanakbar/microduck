"""Yürüyüş biçiminin ölçümü ve doğal yürüyüş ölçütleri.

Ayak açıklığı: iki ayak tabanı merkezinin, gövdenin o anki ileri yönüne dik yatay eksendeki
uzaklığı. Bütün robotlarda aynı noktalar ve aynı tanım kullanılır.

    python yuruyus.py     itmesiz yürüyüşte robotları ölçer, sonuclar/dogal/ altına yazar
"""
import argparse
import csv
import json
from multiprocessing import get_context
from pathlib import Path

import mujoco
import numpy as np

from deney import DT, Kosu, OrijinalRobot, baslangiclar, sessiz

CIKTI = Path(__file__).resolve().parents[1] / "sonuclar" / "dogal"
PERIYOT = 27
BACAK_AD = [f"{y}_{e}" for y in ("left", "right") for e in ("hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle")]


def eksen(d, govde):
    x = d.xmat[govde].reshape(3, 3)[:2, 0]
    x = x / np.linalg.norm(x)
    return np.array([x, [-x[1], x[0]]])


class Yuruyus:
    """Kosu ile birlikte çağrılır; her kontrol adımında yürüyüş ölçümlerini saklar."""

    def __init__(self, sim):
        self.sim = sim
        m = sim.mj.model
        self.ayak = [m.geom(f"{y}_foot_bottom_tpu").id for y in ("left", "right")]
        self.taban0 = None
        self.qa = [m.jnt_qposadr[m.actuator_trnid[sim.mj.actuator_names.index(a), 0]] for a in BACAK_AD]
        self.ia = [sim.mj.actuator_names.index(a) for a in BACAK_AD]
        self.s, self.temas500 = [], []
        self.e0 = eksen(sim.mj.data, sim.govde)     # yanal salınım için sabit eksen

    def ara(self):
        """500 Hz temas örneği."""
        self.temas500.append(np.array(self.sim.mj.get_feet_contacts(self.sim.mj.data), bool))

    def oku(self, t):
        d, sim = self.sim.mj.data, self.sim
        e = eksen(d, sim.govde)
        fark = e @ (d.geom_xpos[self.ayak[0]] - d.geom_xpos[self.ayak[1]])[:2]
        R = d.xmat[sim.govde].reshape(3, 3)
        self.s.append((t, int(sim.mj.imitation_i) % PERIYOT, 100 * fark[1], 100 * fark[0],
                       *(100 * d.geom_xpos[a][2] for a in self.ayak), *map(int, sim.mj.get_feet_contacts(d)),
                       100 * d.subtree_com[1][2], np.degrees(np.arccos(np.clip(R[2, 2], -1, 1))),
                       np.degrees(np.arctan2(R[2, 1], R[2, 2])), np.degrees(-np.arcsin(np.clip(R[2, 0], -1, 1))),
                       *(e @ d.qvel[:2]), *(self.e0 @ d.subtree_com[1][:2] * 100),
                       *np.degrees(d.qpos[self.qa]), *np.abs(d.actuator_force[self.ia])))

    ALAN = ["t", "faz", "aciklik", "ileri_fark", "sol_z", "sag_z", "sol_temas", "sag_temas", "km_z", "egim", "roll", "pitch",
            "hiz_ileri", "hiz_yanal", "km_ileri", "km_yanal", *(f"{a}_aci" for a in BACAK_AD), *(f"{a}_tork" for a in BACAK_AD)]

    def dizi(self):
        a = np.array(self.s)
        return {k: a[:, i] for i, k in enumerate(self.ALAN)}


def basma_olaylari(temas500, dt=.002, bosluk=.02):
    """20 ms'den kısa kopmaları temas sayarak basış anları, destek ve salınım süreleri."""
    c = np.asarray(temas500, bool).copy()
    k = round(bosluk / dt)
    sonuc = []
    for a in range(2):
        x = c[:, a]
        kenar = np.flatnonzero(np.diff(x.astype(int)))
        for i, j in zip(kenar[:-1], kenar[1:]):
            if not x[i + 1] and j - i < k:
                x[i + 1:j + 1] = True
        for i, j in zip(kenar[:-1], kenar[1:]):       # çok kısa dokunuşlar basış değildir
            if x[i + 1] and x[i + 1:j + 1].all() and j - i < k and not x[i] and j + 1 < len(x) and not x[j + 1]:
                x[i + 1:j + 1] = False
        kenar = np.flatnonzero(np.diff(x.astype(int)))
        bas = [i + 1 for i in kenar if x[i + 1]]
        sure = [(j - i) * dt for i, j in zip(kenar[:-1], kenar[1:]) if x[i + 1]]
        sal = [(j - i) * dt for i, j in zip(kenar[:-1], kenar[1:]) if not x[i + 1]]
        sonuc.append((bas, sure, sal))
    return sonuc, c


def itmesiz(sim, durum, sure=10.8, isinma=2.16):
    """İtmesiz yürüyüş: ilk 4 çevrim atılır, 16 çevrim ölçülür."""
    k, y = Kosu(sim, durum, "sag", 0.), Yuruyus(sim)
    n0 = round(isinma / DT)
    for i in range(n0 + round((sure - isinma) / DT)):
        k.ilerle(10, y.ara if i >= n0 else None)
        if i >= n0:
            y.oku(k.t)
        if k.dustu:
            break
    return y


def ozetle(y):
    d = y.dizi()
    olay, c = basma_olaylari(y.temas500)
    T = len(c) * .002
    adim = []
    for a, (bas, _, _) in enumerate(olay):
        adim += [(1 if a == 0 else -1) * d["ileri_fark"][min(i // 10, len(d["t"]) - 1)] for i in bas]
    r = dict(aciklik_ort=d["aciklik"].mean(), aciklik_min=d["aciklik"].min(), aciklik_maks=d["aciklik"].max(),
             adim_uzunlugu_cm=np.mean(adim), adim_frekansi_hz=sum(len(o[0]) for o in olay) / T,
             destek_s=np.mean([s for o in olay for s in o[1]]), salinim_s=np.mean([s for o in olay for s in o[2]] or [0]),
             cift_destek=c.all(1).mean(), tek_destek=(c.sum(1) == 1).mean(), ucus=(~c.any(1)).mean(),
             hiz=d["hiz_ileri"].mean(), km_z=d["km_z"].mean(), egim_ort=d["egim"].mean(), egim_maks=d["egim"].max(),
             ayak_kaldirma_cm=np.mean([np.percentile(d[k], 98) - np.percentile(d[k], 2) for k in ("sol_z", "sag_z")]),
             yanal_salinim_cm=np.ptp(d["km_yanal"] - np.polyval(np.polyfit(d["t"], d["km_yanal"], 1), d["t"])),
             tork_ort=np.mean([d[f"{a}_tork"].mean() for a in BACAK_AD]))
    return {k: round(float(v), 4) for k, v in r.items()}


def faz_ortalamasi(yler, alan):
    v = [[] for _ in range(PERIYOT)]
    for y in yler:
        d = y.dizi()
        for f, x in zip(d["faz"].astype(int), d[alan]):
            v[f].append(x)
    return np.array([(np.mean(x), np.std(x), np.min(x), np.max(x)) for x in v])


def is_yap(g):
    from esik_olcum import robot
    ad, tohum, adet = g
    ref, r = sessiz(OrijinalRobot), robot(ad)
    return ad, [itmesiz(r, s) for s in baslangiclar(ref, tohum, adet)]


def sadelestir(y):
    y.sim = None
    return y


def _is(g):
    ad, ys = is_yap(g)
    return ad, [sadelestir(y) for y in ys]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kontrol", nargs="+", default=["orijinal", "gelismis"])
    p.add_argument("--tohum", nargs="+", type=int, default=[770101, 770102])
    p.add_argument("--adet", type=int, default=27)
    p.add_argument("--cikti", type=Path, default=CIKTI)
    a = p.parse_args()
    a.cikti.mkdir(parents=True, exist_ok=True)
    with get_context("spawn").Pool(4) as h:
        sonuc = h.map(_is, [(k, t, a.adet) for k in a.kontrol for t in a.tohum], 1)
    satir, faz = [], []
    for k in a.kontrol:
        ys = [y for ad, q in sonuc if ad == k for y in q]
        oz = [ozetle(y) for y in ys]
        satir += [dict(kontrol=k, kosu=i, **o) for i, o in enumerate(oz)]
        print(k, json.dumps({q: [round(float(np.mean([o[q] for o in oz])), 3), round(float(np.std([o[q] for o in oz])), 3)] for q in oz[0]}))
        for alan in ("aciklik", "ileri_fark", "sol_z", "sag_z", "sol_temas", "sag_temas", "km_z", "roll", "pitch", *(f"{b}_aci" for b in BACAK_AD)):
            faz += [dict(kontrol=k, olcum=alan, faz=f, ort=round(o, 3), std=round(s, 3), min=round(lo, 3), maks=round(hi, 3))
                    for f, (o, s, lo, hi) in enumerate(faz_ortalamasi(ys, alan))]
    for ad, s in (("yuruyus_ozet", satir), ("yuruyus_faz", faz)):
        with (a.cikti / f"{ad}.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=s[0], lineterminator="\n")
            w.writeheader(); w.writerows(s)


if __name__ == "__main__":
    main()
