"""Aynı ağa farklı hız, çevrim süresi ve havada kalma oranı komutları verip en iyi çalışma noktasını arar.

Crowley vd. 2023'teki gibi: ağ bir komut aralığında eğitilir, en iyi adım ayarı sonradan ölçülerek seçilir.
Seçim tohumları kabul deneyinin tohumlarından farklıdır.

    python tarama.py --model ADAY.npz --cikti ../sonuclar/kosma/adim_taramasi.csv
"""
import argparse
from itertools import product
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from dogrula import OrijinalRobot, _is, durumlar, sessiz, yaz


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--hiz", type=float, nargs="+", default=[.25, .35, .45])
    p.add_argument("--periyot", type=float, nargs="+", default=[.34, .38, .42, .46])
    p.add_argument("--salinim", type=float, nargs="+", default=[.58, .62, .66])
    p.add_argument("--adet", type=int, default=4)
    p.add_argument("--tohum", type=int, default=660101)
    p.add_argument("--cikti", type=Path)
    a = p.parse_args()
    sim = sessiz(OrijinalRobot)
    d = durumlar(sim, "yuruyus", a.tohum, a.adet)
    ayar = list(product(a.hiz, a.periyot, a.salinim))
    with Pool(4) as h:
        s = h.map(_is, [(a.model, "yuruyus", a.tohum, k, x, y) for y in ayar for k, x in enumerate(d)], chunksize=2)
    cikti = []
    for i, y in enumerate(ayar):
        g = s[i * a.adet:(i + 1) * a.adet]
        o = {k: round(float(np.mean([r[k] for r in g if r[k] is not None] or [np.nan])), 3) for k in (
            "gercek_kosma", "ayakta", "hiz", "ucuslu_adim_orani", "ucus_ort_ms", "yerde_sol", "egim_tepe", "yon_sapma",
            "tasima_maliyeti", "eklem_hizi_tepe", "tepe_kuvvet_agirlik", "adim_frekansi_hz", "km_salinim_mm")}
        cikti.append(dict(hiz_komutu=y[0], periyot=y[1], salinim=y[2], **o))
    for r in sorted(cikti, key=lambda r: (-r["gercek_kosma"], -r["ucuslu_adim_orani"]))[:14]:
        print(r)
    if a.cikti:
        yaz(a.cikti, cikti)


if __name__ == "__main__":
    main()
