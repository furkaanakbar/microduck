"""Dansların bağımsız doğrulaması: yön başına değil, dans başına 54 koşu.

    python dogrula.py                          ana kabul: 5 dans x 54 başlangıç, ağ açık ve kapalı
    python dogrula.py --deney dayaniklilik     sürtünme, motor sertliği, itme ve tork sınırı koşulları
"""
import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
import os
from pathlib import Path

import numpy as np

from kontrol import MODEL, DansKontrol
from kosu import DANSLAR, kos, referanslar, robot

KOK = Path(__file__).resolve().parents[1]
KOSULLAR = {   # ad: (sürtünme, motor sertliği oranı, itme N, tork sınırı N·m)
    "nominal": (.6, 1., 0., None), "surtunme_0.45": (.45, 1., 0., None), "surtunme_0.90": (.90, 1., 0., None),
    "motor_%90": (.6, .9, 0., None), "motor_%110": (.6, 1.1, 0., None), "itme_1N": (.6, 1., 1., None),
    "itme_2N": (.6, 1., 2., None), "tork_1.91": (.6, 1., 0., 1.91)}


def is_(a):
    ad, acik, model, kosul, tohumlar = a
    sim = robot()
    m = sim.mj.model
    mu, kp, F, tork = KOSULLAR[kosul]
    m.geom_friction[m.geom("floor").id, 0] = mu
    m.actuator_gainprm[:, 0] *= kp
    m.actuator_biasprm[:, 1] *= kp
    if tork:
        m.actuator_forcerange[:] = [-tork, tork]
    ref = referanslar(sim, [ad])[ad]
    k = DansKontrol(sim, ref, model, acik)
    c = []
    for t in tohumlar:
        rng = np.random.default_rng([990000 + t, list(DANSLAR).index(ad)])
        itme = None
        if F:      # dansın rastgele bir anında, rastgele yönden 0,2 s
            y = rng.uniform(-np.pi, np.pi)
            itme = (rng.uniform(1.5, len(ref.q) * .02 - 3), .2, F * np.cos(y), F * np.sin(y))
        c.append(dict(dans=ad, kontrol="ogrenilmis" if acik else "yalniz_referans", kosul=kosul, tohum=t, **kos(sim, ref, k, rng, itme).sonuc()))
    return c


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--deney", choices=("kabul", "dayaniklilik"), default="kabul")
    p.add_argument("--danslar", nargs="*", default=list(DANSLAR))
    p.add_argument("--kosullar", nargs="*", choices=list(KOSULLAR), default=[k for k in KOSULLAR if k != "nominal"])
    p.add_argument("--model", type=Path, default=MODEL)
    p.add_argument("--adet", type=int)
    p.add_argument("--ilk-tohum", type=int, default=0)
    p.add_argument("--yalniz-ogrenilmis", action="store_true")
    p.add_argument("--cikti", type=Path)
    a = p.parse_args()
    n = a.adet or (54 if a.deney == "kabul" else 27)
    toh = np.arange(a.ilk_tohum, a.ilk_tohum + n)
    if a.deney == "kabul":
        isler = [(d, ac, a.model, "nominal", x) for ac in ((True,) if a.yalniz_ogrenilmis else (True, False)) for d in a.danslar
                 for x in np.array_split(toh, 2)]
    else:
        isler = [(d, True, a.model, k, toh) for d in a.danslar for k in a.kosullar]
    with ProcessPoolExecutor(os.cpu_count()) as h:
        S = [s for c in h.map(is_, isler) for s in c]
    for ac in dict.fromkeys((s["kontrol"], s["kosul"], s["dans"]) for s in S):
        r = [s for s in S if (s["kontrol"], s["kosul"], s["dans"]) == ac]
        o = lambda k: np.mean([s[k] for s in r if s[k] is not None])
        print(*ac, *(f"{k} {sum(s[k] for s in r)}/{len(r)}" for k in ("ayakta", "figur", "durus", "basari")),
              f"eklem {o('eklem_rms_deg'):.1f}° basma {o('basma_hatasi_ms') if any(s['basma_hatasi_ms'] is not None for s in r) else float('nan'):.0f} ms eğim {o('tepe_egim_deg'):.0f}° sapma {o('konum_sapma_cm'):.0f} cm yön {o('yon_sapma_deg'):.0f}°",
              "kaldırma", r[0]["kaldirma"], "düşme", sorted(s["dusme_s"] for s in r if s["dusme_s"])[:3])
    if a.cikti:
        a.cikti.parent.mkdir(parents=True, exist_ok=True)
        with a.cikti.open("w", newline="") as f:
            w = csv.DictWriter(f, S[0], lineterminator="\n"); w.writeheader(); w.writerows(S)


if __name__ == "__main__":
    main()
