"""Dans videoları. Bütün kareler MuJoCo fiziğinden doğrudan üretilir; ekran kaydı değildir.

    python video.py tek salsa --cikti Salsa.mp4        tam dans, yavaş çekim, 54 koşunun sonucu
    python video.py toplu --cikti Toplu.mp4            beş dans, robot sıfırlanmadan art arda
    python video.py ag --cikti Agli_Agsiz.mp4          aynı plan: denge ağı kapalı ve açık, yan yana
"""
import argparse
import csv
import os
from pathlib import Path
import sys

if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
    os.environ.setdefault("MUJOCO_GL", "egl")

import numpy as np
from PIL import Image, ImageDraw

from dans import Gosteri
from ekran import CIZGI, G, KART, KIRMIZI, OLCUM, PLAN, SOLUK, YAZI, YESIL, Y, ZEMIN, Ekran, Video, tr, yazi
from kontrol import DansKontrol
from kosu import DANSLAR, DansKosu, referanslar, robot, yerlestir
from koreografi import DT, HAZIRLIK

KOK = Path(__file__).resolve().parents[1]
FPS = 50
VURGU = {"salsa": (0., 4.), "vals": (3., 9.), "carliston": (0., 4.), "hiphop": (4., 7.), "robot": (6., 9.)}   # yavaş çekim, vuruş


def kart(baslik, satirlar, tablo=None):
    im = Image.new("RGB", (G, Y), ZEMIN)
    c = ImageDraw.Draw(im)
    c.rectangle((130, 150, 138, 214), fill=OLCUM)
    c.text((160, 146), baslik, font=yazi(52, True), fill=YAZI)
    y = 260
    if tablo:
        x = (160, 640, 900, 1170, 1440)
        for i, s in enumerate(tablo):
            if i:
                c.rounded_rectangle((140, y - 10, G - 140, y + 46), 8, fill=KART)
            for xx, h in zip(x, s):
                c.text((xx, y), h, font=yazi(27 if i else 21, bool(i)), fill=YAZI if i else SOLUK)
            y += 68 if i else 46
        y += 20
    for s in satirlar:
        c.text((160, y), s, font=yazi(26), fill=SOLUK)
        y += 46
    return np.asarray(im)


def kabul():
    s = {}
    yol = KOK / "sonuclar/danslar/kabul.csv"
    with yol.open() as f:
        for r in csv.DictReader(f):
            s.setdefault((r["dans"], r["kontrol"]), []).append(r)
    return s


def tablo(adlar):
    s, t = kabul(), [("Dans", "Ağ kapalı", "Ağ açık", "Vuruş hatası", "Eklem hatası")]
    for ad in adlar:
        a, b = s[ad, "yalniz_referans"], s[ad, "ogrenilmis"]
        o = lambda k: np.mean([float(r[k]) for r in b if r[k]])
        t.append((DANSLAR[ad]().baslik, *(f"{sum(int(r['basari']) for r in x)}/{len(x)}" for x in (a, b)), f"{o('basma_hatasi_ms'):.0f} ms", tr(f"{o('eklem_rms_deg'):.1f}°")))
    return t


ACIKLAMA = ["Başarı: düşmeme, planlanan ayak kaldırmaların en az %90'ı ve sonunda 1 s kararlı duruş.",
            "Her koşu farklı bozulmuş başlangıç duruşundan yapılır; eğitimde kullanılmayan tohumlar.",
            "Sonuçlar simülasyona aittir. Görüntü: MuJoCo fizik karelerinden doğrudan üretim, 50 kare/s."]


def tek(ad, yol):
    v, g = Video(yol, FPS), Gosteri([ad])
    while True:
        v.yaz(g.e.kare())
        if not g.ilerle():
            break
    print(ad, g.sonuclar[0][1])
    g.sec(0)
    vr = DANSLAR[ad]().vurus
    a, b = (HAZIRLIK + x * vr for x in VURGU[ad])
    while g.kosu.i * DT < b:
        if g.kosu.i * DT >= a:
            g.kosu.ilerle(5, lambda: v.yaz(g.e.kare("YAVAŞ ÇEKİM 5×")))
            g.e.guncelle()
        else:
            g.ilerle()
    v.yaz(kart(f"{g.ref[ad].baslik}: bağımsız doğrulama, 54 koşu", ACIKLAMA, tablo([ad])), 5 * FPS)
    v.kapat()


def toplu(yol):
    v, g = Video(yol, FPS), Gosteri(DANSLAR)
    v.yaz(kart("Microduck: beş yeni dans", ["Robot danslar arasında sıfırlanmaz; beş dans tek kesintisiz fizik koşusudur.",
                                            "Adımlar elle yazıldı, dengeyi PPO ile eğitilen tek bir ağ sağlıyor."]), 3 * FPS)
    while True:
        v.yaz(g.e.kare())
        if not g.ilerle():
            break
    for ad, s in g.sonuclar:
        print(ad, s)
    v.yaz(kart("Bağımsız doğrulama, dans başına 54 koşu", ACIKLAMA, tablo(DANSLAR)), 7 * FPS)
    v.kapat()


def ag(yol):
    """Aynı referans, aynı başlangıç: solda ağ kapalı, sağda açık."""
    v = Video(yol, FPS)
    v.yaz(kart("Denge ağı ne işe yarıyor?", ["İki robota da aynı dans planı gönderiliyor, başlangıç ve fizik aynı.",
                                              "Soldaki motorlara yalnızca plan gidiyor, sağdakinde öğrenilmiş ağ planı düzeltiyor."]), 4 * FPS)
    S = [robot(), robot()]
    R = referanslar(S[0])
    E = [Ekran(s, (G // 2, 760), False) for s in S]
    for ad in DANSLAR:
        K = []
        for s, e, acik in zip(S, E, (False, True)):
            yerlestir(s, R[ad])
            K.append(DansKosu(s, R[ad], DansKontrol(s, R[ad], acik=acik)))
            e.k, e.bak, e.y0, e.kam.distance = K[-1], s.mj.data.xpos[s.govde].copy(), 0., .95
        dusme = None
        while not K[1].bitti and K[1].i * DT < min(10., (dusme or 99) + 4.):
            im = Image.new("RGB", (G, Y), ZEMIN)
            c = ImageDraw.Draw(im)
            for i, (k, e) in enumerate(zip(K, E)):
                k.ilerle(); e.guncelle()
                x, r = i * G // 2, k.satir[-1]
                im.paste(Image.fromarray(e.sahne()), (x, 90))
                c.rectangle((x + 24, 20, x + 31, 72), fill=(PLAN, OLCUM)[i])
                c.text((x + 46, 16), ("DENGE AĞI KAPALI", "DENGE AĞI AÇIK")[i], font=yazi(26, True), fill=YAZI)
                c.text((x + 46, 50), ("Motorlara yalnızca dans planı gidiyor", "Plan + öğrenilmiş düzeltme (PPO)")[i], font=yazi(17), fill=SOLUK)
                d, renk = ("DÜŞTÜ", KIRMIZI) if k.dustu else ("AYAKTA", YESIL)
                w = c.textlength(d, font=yazi(24, True))
                xd = x + (20 if i == 0 else G // 2 - 48 - w)      # ortadaki dans adının altında kalmasın
                c.rounded_rectangle((xd, 108, xd + 28 + w, 152), 8, fill=renk)
                c.text((xd + 14, 130), d, font=yazi(24, True), fill=(255, 255, 255), anchor="lm")
                y = 90 + 760 + 24
                for j, (a, b) in enumerate((("Gövde eğimi", f"{r['egim']:.0f}°"), ("Roll / Pitch", f"{r['roll']:+.0f}° / {r['pitch']:+.0f}°"),
                                            ("Gövde yüksekliği", f"{100 * r['z']:.1f} cm"), ("Ayak teması (sol / sağ)", " / ".join("yerde" if r[q] else "havada" for q in ("sol", "sag"))))):
                    c.text((x + 46, y + 44 * j), a, font=yazi(22), fill=SOLUK)
                    c.text((x + 620, y + 44 * j), tr(b), font=yazi(22, True), fill=YAZI, anchor="ra")
            if K[0].dustu and dusme is None:
                dusme = K[0].satir[-1]["t"]
            c.line((G // 2, 0, G // 2, Y), fill=CIZGI, width=3)
            c.rounded_rectangle((G // 2 - 170, 100, G // 2 + 170, 172), 8, fill=ZEMIN)
            c.text((G // 2, 122), R[ad].baslik, font=yazi(22, True), fill=YAZI, anchor="mm")
            c.text((G // 2, 152), tr(f"t = {K[0].i * DT:.2f} s"), font=yazi(18, True), fill=SOLUK, anchor="mm")
            v.yaz(np.asarray(im))
        print(ad, "ağsız düşme", dusme)
    v.yaz(kart("Dans başına 54 koşu, ağ kapalı ve açık", ACIKLAMA, tablo(DANSLAR)), 7 * FPS)
    v.kapat()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("tur", choices=("tek", "toplu", "ag"))
    p.add_argument("dans", nargs="?", choices=list(DANSLAR))
    p.add_argument("--cikti", type=Path, required=True)
    a = p.parse_args()
    tek(a.dans, a.cikti) if a.tur == "tek" else toplu(a.cikti) if a.tur == "toplu" else ag(a.cikti)
