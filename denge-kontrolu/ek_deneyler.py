"""Ana kabul testinin dışındaki ek gruplar: itme süresi, çapraz yön, sürtünme, düşük motor torku, yanlış alarm.

Ana sonuçlara karıştırılmaz; her satır kendi grubuyla kaydedilir.
"""
import argparse
from itertools import product
from multiprocessing import get_context
from pathlib import Path

import numpy as np

from deney import DT, OrijinalRobot, baslangiclar, kosu, sessiz
from esik_olcum import robot, yaz
from telemetri import itme_algilandi

C = 2 ** -.5
CAPRAZ = {"on-sag": (C, -C), "on-sol": (C, C), "arka-sag": (-C, -C), "arka-sol": (-C, C)}


def gorev_yap(g):
    grup, ad, etiket, yon, kuvvet, sure, surtunme, tohum = g[:8]
    tork = g[8] if len(g) > 8 else 3.23
    ref, r = sessiz(OrijinalRobot), robot(ad)
    durumlar = baslangiclar(ref, tohum)
    z = r.mj.model.geom("floor").id
    r.mj.model.geom_friction[z, 0] = surtunme
    r.mj.model.actuator_forcerange[:] = -tork, tork
    return [dict(grup=grup, kontrol=ad, kosul=etiket, yon=yon if isinstance(yon, str) else etiket, kuvvet_N=kuvvet,
                 sure_s=sure, surtunme=surtunme, tork_siniri_Nm=tork, tohum=tohum, kosu=i, **kosu(r, d, "sol" if yon == "yok" else yon, kuvvet, sure=sure))
            for i, d in enumerate(durumlar)]


def uzun_yuruyus(g):
    """İtmesiz 60 s yürüyüş: gözleyici olmayan bir itme bildiriyor mu, hız korunuyor mu?"""
    ad, tohum = g
    ref, r = sessiz(OrijinalRobot), robot(ad)
    cikti = []
    for i, d in enumerate(baslangiclar(ref, tohum, 4)):
        r.yukle(d); r.yeni_kosu()
        alarm, kes, x0 = 0, [], np.array(r.pose()[:2])
        for _ in range(round(60 / DT)):
            r.step(vx=.15, seconds=DT)
            kes.append(np.array(getattr(r, "kestirim", np.zeros(4))[:2]))
            alarm += itme_algilandi(kes)
        cikti.append(dict(kontrol=ad, tohum=tohum, kosu=i, yanlis_alarm_adimi=int(alarm), toplam_adim=3000,
                          ayakta=int(r.olcum()["egim"] < 60), yol_m=round(float(np.linalg.norm(np.array(r.pose()[:2]) - x0)), 3)))
    return cikti


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kuvvet", type=float, required=True, help="yan yönler için kuvvet (N)")
    p.add_argument("--on-arka", type=float, required=True)
    p.add_argument("--tohum", type=int, default=990201)
    p.add_argument("--cikti", type=Path, default=Path(__file__).resolve().parents[1] / "sonuclar/denge")
    p.add_argument("--kontrol", nargs="+", default=["orijinal", "gelismis"])
    a = p.parse_args()
    F, S = a.kuvvet, a.on_arka
    g = []
    for ad in a.kontrol:
        g += [("sure", ad, f"{s:g} s", y, F, s, .6, a.tohum) for s, y in product((.25, .5, 2.), ("sag", "sol"))]
        g += [("capraz", ad, k, v, S, 1., .6, a.tohum) for k, v in CAPRAZ.items()]
        g += [("surtunme", ad, f"mu={m:g}", y, F, 1., m, a.tohum) for m, y in product((.4, .5, .8, 1.), ("sag", "sol"))]
        # ST3215 servosunun 7,4 V durma torku; iki robota birlikte uygulanır.
        g += [("tork", ad, "1.91 Nm", y, f, 1., .6, a.tohum, 1.91) for y, f in (("yok", 0.), ("sag", F), ("sol", F), ("on", S), ("arka", S))]
    with get_context("spawn").Pool(4) as h:
        s = [r for x in h.imap(gorev_yap, g) for r in x]
        u = [r for x in h.imap(uzun_yuruyus, product(a.kontrol, (a.tohum, a.tohum + 1))) for r in x]
    yaz(a.cikti / "ek_deneyler.csv", s)
    yaz(a.cikti / "uzun_yuruyus.csv", u)
    oz = {}
    for r in s:
        oz.setdefault((r["grup"], r["kosul"], r["yon"], r["kuvvet_N"]), {}).setdefault(r["kontrol"], []).append(r["basari"])
    for k, v in oz.items():
        print(*k, {ad: f"{sum(x)}/{len(x)}" for ad, x in v.items()})
    for r in u:
        print(r)


if __name__ == "__main__":
    main()
