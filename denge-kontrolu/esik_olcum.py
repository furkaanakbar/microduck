"""Kuvvet taraması: seçilen kontrol sistemini kuvvet × yön × nokta ızgarasında ölçer."""
import argparse
import csv
from itertools import product
from multiprocessing import get_context
from pathlib import Path

import numpy as np

from deney import OrijinalRobot, YONLER, baslangiclar, kosu, sessiz

_sim = {}


def robot(ad):
    if ad == "orijinal":
        return sessiz(OrijinalRobot)
    if ad == "onceki":       # önceki çalışmanın en iyi yürüyüş adayı (yöne duyarlı ayar)
        return sessiz(onceki_aday)
    from kontrolcu import GelismisRobot, GeriBeslemesiz, VARSAYILAN
    if ad == "geri-beslemesiz":
        return sessiz(GeriBeslemesiz, baslangiclar(robot("orijinal"), 1, 1)[0])
    ad, _, eksik = ad.partition(":")      # "c2:geri-beslemesiz", "c2:gozleyicisiz": katkı ayrıştırma
    model = {"gelismis": VARSAYILAN, "c1": VARSAYILAN.with_name("dogal_c1.npz"),
             "c2": VARSAYILAN.with_name("dogal_c2.npz")}.get(ad, ad)
    if eksik == "geri-beslemesiz":
        return sessiz(GeriBeslemesiz, baslangiclar(robot("orijinal"), 1, 1)[0], model)
    r = sessiz(GelismisRobot, model)
    if eksik:
        assert eksik == "gozleyicisiz", eksik
        r.gozleyici_acik = False
    return r


def onceki_aday():
    import json
    import sys
    kok = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(kok / "deneyler"))
    from toparlanma import old_parameters
    from yone_duyarli import DirectionalDuck

    class OncekiAday(DirectionalDuck):
        ad = "onceki"

        def yeni_kosu(self):
            """Bu denetleyicinin koşuya özgü belleği yukle() ile sıfırlanır."""

    r = OncekiAday()
    r.set_legacy(old_parameters(.15))
    r.params = np.array(json.loads((kok / "sonuclar/yon_ayar.json").read_text())["results"]["0.15"]["settings"])
    return r


def is_yap(gorev):
    ad, tohum, adet, nokta, yon, kuvvetler, vx = gorev
    if "ref" not in _sim:
        _sim["ref"] = robot("orijinal")
    if ad not in _sim:
        _sim[ad] = _sim["ref"] if ad == "orijinal" else robot(ad)
    anahtar = ("bas", tohum, adet, vx)
    if anahtar not in _sim:
        _sim[anahtar] = baslangiclar(_sim["ref"], tohum, adet, vx)
    return [dict(kontrol=ad, nokta=nokta, yon=yon if f else "yok", kuvvet_N=f, vx=vx, tohum=tohum,
                 kosu=k, faz=int(s[1]["imitation_i"]), **kosu(_sim[ad], s, yon, f, nokta, vx))
            for f in kuvvetler for k, s in enumerate(_sim[anahtar])]


def tara(kontroller, noktalar, yonler, kuvvetler, tohumlar, adet=27, vx=.15, surec=4):
    gorevler = [(ad, t, adet, n, y, tuple(f for f in kuvvetler[i::2] if f or y == "sol"), vx)
                for ad, n, y, t, i in product(kontroller, noktalar, yonler, tohumlar, (0, 1))]
    with get_context("spawn").Pool(surec) as havuz:
        satirlar = [r for grup in havuz.imap_unordered(is_yap, gorevler) for r in grup]
    return sorted(satirlar, key=lambda r: tuple(str(r[k]) for k in
                                                ("kontrol", "nokta", "yon", "kuvvet_N", "tohum", "kosu")))


def yaz(yol, satirlar):
    yol.parent.mkdir(parents=True, exist_ok=True)
    with yol.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=satirlar[0], lineterminator="\n")
        w.writeheader()
        w.writerows(satirlar)


def ozet(satirlar, olcut=("ayakta", "toparlandi", "basari")):
    gruplar = {}
    for r in satirlar:
        gruplar.setdefault((r["nokta"], r["yon"], r["kontrol"]), {}).setdefault(r["kuvvet_N"], []).append(r)
    for k, v in sorted(gruplar.items()):
        print(*k, " ".join(f"{f:g}N:" + "/".join(str(sum(r[o] for r in rs)) for o in olcut)
                           + f"({len(rs)})" for f, rs in sorted(v.items())), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kontrol", nargs="+", default=["orijinal"])
    p.add_argument("--nokta", nargs="+", default=["govde", "eski"])
    p.add_argument("--yon", nargs="+", default=list(YONLER))
    p.add_argument("--kuvvet", nargs="+", type=float, default=list(np.arange(0, 5.01, .5)))
    p.add_argument("--tohum", nargs="+", type=int, default=[770101, 770102])
    p.add_argument("--adet", type=int, default=27)
    p.add_argument("--vx", type=float, default=.15)
    p.add_argument("--surec", type=int, default=4)
    p.add_argument("--cikti", type=Path)
    a = p.parse_args()
    satirlar = tara(a.kontrol, a.nokta, a.yon, a.kuvvet, a.tohum, a.adet, a.vx, a.surec)
    ozet(satirlar)
    if a.cikti:
        yaz(a.cikti, satirlar)


if __name__ == "__main__":
    main()
