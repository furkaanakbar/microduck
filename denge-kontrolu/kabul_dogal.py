"""İtme deneyi + yürüyüş biçimi: her koşuda dayanım ve doğallık ölçütleri ayrı ayrı kaydedilir."""
import argparse
from itertools import product
from multiprocessing import get_context
from pathlib import Path

from deney import OrijinalRobot, YONLER, Kosu, baslangiclar, sessiz
from esik_olcum import robot, yaz
from olcut import degerlendir
from yuruyus import Yuruyus

OLCUTLER = ("ayakta", "toparlandi", "basari", "once_dogal", "sonra_dogal", "aciklik_hep", "kabul_c1", "kabul_c2")
_sim = {}


def is_yap(g):
    ad, tohum, adet, nokta, yon, F = g
    if "ref" not in _sim:
        _sim["ref"] = sessiz(OrijinalRobot)
    if ad not in _sim:
        _sim[ad] = robot(ad)
    if (tohum, adet) not in _sim:
        _sim[tohum, adet] = baslangiclar(_sim["ref"], tohum, adet)
    s = []
    for i, d in enumerate(_sim[tohum, adet]):
        k, y = Kosu(_sim[ad], d, yon, F, nokta), Yuruyus(_sim[ad])
        while not (k.bitti or k.dustu):
            k.ilerle(10, y.ara)
            y.oku(k.t)
        r = k.sonuc()
        s.append(dict(kontrol=ad, nokta=nokta, yon=yon if F else "yok", kuvvet_N=F, vx=k.vx, tohum=tohum, kosu=i,
                      faz=int(d[1]["imitation_i"]), **r, **degerlendir(y, r)))
    return s


def tara(kontroller, noktalar, yonler, kuvvetler, tohumlar, adet=27, surec=4):
    g = [x for x in product(kontroller, tohumlar, (adet,), noktalar, yonler, kuvvetler) if x[5] or x[4] == yonler[0]]
    with get_context("spawn").Pool(surec) as h:
        return [r for x in h.imap(is_yap, g, 1) for r in x]


def ozet(s, olcutler=OLCUTLER):
    g = {}
    for r in s:
        g.setdefault((Path(r["kontrol"]).stem, r["nokta"], r["yon"], r["kuvvet_N"]), []).append(r)
    print("kontrol nokta yon kuvvet (n):", " ".join(olcutler), "| açıklık önce/itme maks/toparlanma maks/sonra | eklem rms sonra")
    ort = lambda rs, k: sum(v) / len(v) if (v := [r[k] for r in rs if r[k] is not None]) else float("nan")
    for k, rs in g.items():
        print(*k, f"({len(rs)}):", " ".join(str(sum(r[o] for r in rs)) for o in olcutler), "|",
              " ".join(f"{ort(rs, q):.1f}" for q in ("once_ort", "itme_maks", "topar_maks", "sonra_ort")), "|",
              f"{ort(rs, 'sonra_eklem_rms'):.1f}", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kontrol", nargs="+", default=["orijinal"])
    p.add_argument("--nokta", nargs="+", default=["govde"])
    p.add_argument("--yon", nargs="+", default=list(YONLER))
    p.add_argument("--kuvvet", nargs="+", type=float, required=True)
    p.add_argument("--tohum", nargs="+", type=int, default=[770101, 770102])
    p.add_argument("--adet", type=int, default=27)
    p.add_argument("--surec", type=int, default=4)
    p.add_argument("--cikti", type=Path)
    a = p.parse_args()
    s = tara(a.kontrol, a.nokta, a.yon, a.kuvvet, a.tohum, a.adet, a.surec)
    ozet(s)
    if a.cikti:
        yaz(a.cikti, s)


if __name__ == "__main__":
    main()
