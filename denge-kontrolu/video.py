"""Hocaya gidecek videolar. Kareler karsilastirma.py ekranının kendisidir.

    python video.py kisa     tek kuvvet: gerçek zamanlı koşu, yavaş çekim, sonuç tablosu
    python video.py yonler   dört yönde aynı karşılaştırma ve kontrol diyagramı
    python video.py dayanim  artan kuvvet dizisi
"""
import argparse
import csv
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from karsilastirma import (CIZGI, G, KART, RENK, SOLUK, YAZI, Y, YON_AD, ZEMIN, Ekran, Video, ayarlar, yazi)

KOK = Path(__file__).resolve().parents[1]
FPS = 50


def oku(yollar):
    s = []
    for y in yollar:
        with y.open() as f:
            s += list(csv.DictReader(f))
    return s


def say(s, kontrol, nokta, yon, f):
    r = [int(x["basari"]) for x in s if x["kontrol"] == kontrol and x["nokta"] == nokta
         and x["yon"] == yon and float(x["kuvvet_N"]) == f]
    return sum(r), len(r)


def guvenilir(s, kontrol, nokta, yon):
    """Taranan ızgarada, kendisi ve altındaki bütün kuvvetlerde koşuların tamamı başarılı olan en büyük kuvvet."""
    en = 0.
    for f in sorted({float(x["kuvvet_N"]) for x in s if x["yon"] == yon and x["nokta"] == nokta and x["kontrol"] == kontrol}):
        k, n = say(s, kontrol, nokta, yon, f)
        if k < n:
            break
        en = f
    return en


def tr(x, b="g"):
    return format(x, b).replace(".", ",")


def baslik_karti(baslik, satirlar):
    im = Image.new("RGB", (G, Y), ZEMIN)
    c = ImageDraw.Draw(im)
    c.text((160, 380), baslik, font=yazi(56, True), fill=YAZI)
    for i, s in enumerate(satirlar):
        c.text((160, 490 + 52 * i), s, font=yazi(30), fill=SOLUK)
    return np.asarray(im)


def tablo_karti(s, kuvvet, yon, nokta, ek):
    im = Image.new("RGB", (G, Y), ZEMIN)
    c = ImageDraw.Draw(im)
    c.text((120, 80), "Bağımsız doğrulama sonuçları", font=yazi(48, True), fill=YAZI)
    c.text((120, 150), "Yön ve kuvvet başına 54 koşu: 27 farklı yürüyüş fazı × 2 tohum. Eğitimde kullanılmayan başlangıçlar.",
           font=yazi(25), fill=SOLUK)
    x = (120, 620, 1010, 1400)
    y = 230
    for xx, b, r in zip(x, ("İtme yönü (1 s, yürürken)", "Orijinal", "Geliştirilmiş", "Fark"), (SOLUK, RENK[0], RENK[1], SOLUK)):
        c.text((xx, y), b, font=yazi(27, True), fill=r)
    c.text((120, y + 50), "Güvenilir en büyük kuvvet (54/54)", font=yazi(21), fill=SOLUK)
    for i, yn in enumerate(("sag", "sol", "on", "arka")):
        yy = y + 90 + 74 * i
        c.rounded_rectangle((100, yy - 12, G - 100, yy + 50), 8, fill=KART)
        a, b = (guvenilir(s, k, nokta, yn) for k in ("orijinal", "gelismis"))
        c.text((x[0], yy), YON_AD[yn].capitalize(), font=yazi(30, True), fill=YAZI)
        c.text((x[1], yy), f"{tr(a)} N", font=yazi(30, True), fill=RENK[0])
        c.text((x[2], yy), f"{tr(b)} N", font=yazi(30, True), fill=RENK[1])
        c.text((x[3], yy), f"+{tr(b - a)} N  (%{100 * (b - a) / a:.0f} artış)", font=yazi(30, True), fill=YAZI)
    yy = y + 90 + 74 * 4 + 30
    c.line((120, yy, G - 120, yy), fill=CIZGI, width=2)
    (k1, n1), (k2, n2) = (say(s, k, nokta, yon, kuvvet) for k in ("orijinal", "gelismis"))
    c.text((120, yy + 34), f"Videodaki deney: {tr(kuvvet)} N {YON_AD[yon]}", font=yazi(32, True), fill=YAZI)
    c.text((x[1] + 210, yy + 34), f"{k1}/{n1} başarılı", font=yazi(32, True), fill=RENK[0])
    c.text((x[2] + 230, yy + 34), f"{k2}/{n2} başarılı", font=yazi(32, True), fill=RENK[1])
    for i, z in enumerate(ek):
        c.text((120, yy + 108 + 38 * i), z, font=yazi(23), fill=SOLUK)
    return np.asarray(im)


class Film:
    def __init__(self, yol, argv):
        self.v, self.e = Video(yol, FPS), Ekran(ayarlar(argv))

    def deney(self, yon, kuvvet, bitis=7., yavas=False):
        e = self.e
        e.a.yon, e.a.kuvvet = yon, kuvvet
        e.basla()
        while e.taraf[0].kosu.t < bitis - 1e-6:
            t = e.taraf[0].kosu.t
            if yavas and -.1 <= t < 2.0:
                e.ilerle(5, lambda: self.v.yaz(e.kare("YAVAŞ ÇEKİM 5×")))
            else:
                e.ilerle()
                if not yavas:
                    self.v.yaz(e.kare())
            if yavas and t >= 2.0:
                break
        return {T.sim.ad: T.kosu.sonuc() for T in e.taraf}

    def dur(self, kare, sn):
        self.v.yaz(kare, round(sn * FPS))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("tur", choices=("kisa", "yonler", "dayanim"))
    p.add_argument("--yon", default="sag")
    p.add_argument("--kuvvet", type=float, nargs="+", required=True, help="yonler için sırayla sağ sol ön arka")
    p.add_argument("--nokta", default="govde")
    p.add_argument("--tohum", default="990101")
    p.add_argument("--kosu", default="0")
    p.add_argument("--kabul", type=Path, nargs="+", default=sorted((KOK / "sonuclar/denge").glob("kabul_*.csv")))
    p.add_argument("--cikti", type=Path, required=True)
    a = p.parse_args()
    s = oku(a.kabul)
    f = Film(a.cikti, ["--nokta", a.nokta, "--tohum", a.tohum, "--kosu", a.kosu])
    ornek = f"Gösterilen koşu: tohum {a.tohum}, başlangıç {a.kosu}, yürüyüş fazı {int(f.e.durumlar[int(a.kosu)][1]['imitation_i'])}/27."
    nokta = {"govde": "gövdenin kütle merkezine", "eski": "baş hizasına (önceki deneylerin noktası)"}[a.nokta]
    if a.tur == "kisa":
        k = a.kuvvet[0]
        r = f.deney(a.yon, k)
        f.deney(a.yon, k, yavas=True)
        f.dur(tablo_karti(s, k, a.yon, a.nokta, [
            f"Kuvvet {nokta} 1 s uygulanır. {ornek}",
            "Başarı: düşmeme, 3 s içinde kararlı yürüyüşe dönme ve 3 s daha yürüme.",
            "İki robotta model, motor sınırı, kütle ve sürtünme aynıdır. Sonuçlar simülasyona aittir."]), 7)
        print(r)
    elif a.tur == "yonler":
        f.dur(baslik_karti("Dört yönde itme karşılaştırması", [f"Kuvvet {nokta}, yürürken, 1 s.", ornek]), 3)
        for yon, k in zip(("sag", "sol", "on", "arka"), a.kuvvet):
            print(yon, k, f.deney(yon, k))
            f.deney(yon, k, yavas=True)
        d = Image.open(KOK / "belgeler/diyagram/Denge_Kontrol_Diyagrami.png").convert("RGB")
        o = min(G / d.width, Y / d.height)
        d = d.resize((int(d.width * o), int(d.height * o)), Image.LANCZOS)
        im = Image.new("RGB", (G, Y), "white"); im.paste(d, ((G - d.width) // 2, (Y - d.height) // 2))
        f.dur(np.asarray(im), 8)
        f.dur(tablo_karti(s, a.kuvvet[0], "sag", a.nokta, [f"Kuvvet {nokta} 1 s uygulanır. {ornek}"]), 7)
    else:
        f.dur(baslik_karti(f"Artan kuvvet: {YON_AD[a.yon]} itme", [f"Kuvvet {nokta}, yürürken, 1 s. Her kuvvette aynı başlangıç.", ornek]), 3)
        for k in a.kuvvet:
            print(k, f.deney(a.yon, k, 4.))
            (k1, n1), (k2, n2) = (say(s, z, a.nokta, a.yon, k) for z in ("orijinal", "gelismis"))
            f.dur(baslik_karti(f"{tr(k)} N {YON_AD[a.yon]}", [f"Orijinal: {k1}/{n1} başarılı", f"Geliştirilmiş: {k2}/{n2} başarılı"]), 1.6)
        f.dur(tablo_karti(s, a.kuvvet[0], a.yon, a.nokta, [f"Kuvvet {nokta} 1 s uygulanır. {ornek}"]), 7)
    f.v.kapat()


if __name__ == "__main__":
    main()
