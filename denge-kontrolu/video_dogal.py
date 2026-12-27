"""Doğal yürüyüşü koruyan kontrolün videoları. Kareler karsilastirma.py ekranının kendisidir.

    python video_dogal.py --sol orijinal --sag c2 --deney sag:6 on:4 --yavas --cikti video.mp4
    python video_dogal.py --sol gelismis --sag c2 --deney sag:0 sag:5 --cikti genislik.mp4
    python video_dogal.py --deney sag:6 sol:5.25 on:4.75 arka:4.25 --asim sag:6.25 --cikti en_buyuk.mp4

Her deney için gerçek zamanlı koşu, istenirse 5 kat yavaş çekim ve sonunda bağımsız doğrulama tablosu.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from karsilastirma import G, KART, ROBOTLAR, SOLUK, YAZI, Y, YON_AD, ZEMIN, yazi
from video import KOK, Film, baslik_karti, guvenilir, oku, tr

AD = {"orijinal": "Orijinal", "gelismis": "Geniş adımlı", "c1": "C1", "c2": "C2"}


def say(s, kontrol, yon, f, olcut, nokta="govde"):
    r = [int(float(x[olcut])) for x in s if x["kontrol"] == kontrol and x["nokta"] == nokta
         and x["yon"] == yon and float(x["kuvvet_N"]) == f]
    return f"{sum(r)}/{len(r)}" if r else "ölçülmedi"


def tablo(s, robotlar, deneyler, notlar):
    im = Image.new("RGB", (G, Y), ZEMIN)
    c = ImageDraw.Draw(im)
    c.text((120, 60), "Bağımsız doğrulama sonuçları", font=yazi(46, True), fill=YAZI)
    c.text((120, 128), "Yön ve kuvvet başına 54 koşu, geliştirmede kullanılmayan başlangıçlar. Kuvvet: kütle merkezine 1 s.",
           font=yazi(24), fill=SOLUK)
    xs = [760 + i * (1040 // len(robotlar)) for i in range(len(robotlar))]

    def satir(y, ad, degerler, boy=28, kart=True):
        if kart:
            c.rounded_rectangle((100, y - 10, G - 100, y + 46), 8, fill=KART)
        c.text((120, y), ad, font=yazi(boy, True), fill=YAZI)
        for x, r, d in zip(xs, robotlar, degerler):
            c.text((x, y), d, font=yazi(boy, True), fill=ROBOTLAR[r][3])
    satir(195, "Güvenilir en büyük kuvvet (54/54)", [AD[r] for r in robotlar], 25, False)
    for i, yn in enumerate(("sag", "sol", "on", "arka")):
        satir(250 + 66 * i, f"{YON_AD[yn].capitalize()} itme", [f"{tr(guvenilir(s, r, 'govde', yn))} N" for r in robotlar])
    y = 545
    ort = lambda r: [float(x["sonra_ort"]) for x in s if x["kontrol"] == r and float(x["kuvvet_N"]) == 0]
    satir(y, "Normal yürüyüşte ayak açıklığı", [f"{tr(np.mean(ort(r)), '.1f')} cm" for r in robotlar])
    for i, (yn, f) in enumerate(deneyler[:4]):
        satir(y + 66 * (i + 1), f"{tr(f)} N {YON_AD[yn]}: dayandı / doğala döndü",
              ["ölçülmedi" if (d := say(s, r, yn, f, "basari")) == "ölçülmedi" else f"{d} / {say(s, r, yn, f, 'kabul_c1')}"
               for r in robotlar], 26)
    for i, n in enumerate(notlar):
        c.text((120, 890 + 36 * i), n, font=yazi(22), fill=SOLUK)
    return np.asarray(im)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sol", default="orijinal")
    p.add_argument("--sag", default="c2")
    p.add_argument("--deney", nargs="+", default=["sag:6"], help="yön:kuvvet")
    p.add_argument("--asim", nargs="*", default=[], help="sınırın üstünde, kartla ayrılarak gösterilen yön:kuvvet")
    p.add_argument("--yavas", action="store_true")
    p.add_argument("--bitis", type=float, default=7., help="itme başlangıcından sonra gösterilen süre (s)")
    p.add_argument("--baslik", default="")
    p.add_argument("--tohum", default="990101")
    p.add_argument("--kosu", default="0")
    p.add_argument("--tablo", nargs="*", default=["orijinal", "gelismis", "c2"])
    p.add_argument("--cikti", type=Path, required=True)
    a = p.parse_args()
    deneyler, asim = ([(d.split(":")[0], float(d.split(":")[1])) for d in x] for x in (a.deney, a.asim))
    s = [r for y in sorted((KOK / "sonuclar/dogal").glob("kabul_*.csv")) for r in oku([y])]
    f = Film(a.cikti, ["--sol", a.sol, "--sag", a.sag, "--tohum", a.tohum, "--kosu", a.kosu])
    ornek = f"Gösterilen koşular: tohum {a.tohum}, başlangıç {a.kosu}, yürüyüş fazı {int(f.e.durumlar[int(a.kosu)][1]['imitation_i'])}/27."
    if a.baslik:
        f.dur(baslik_karti(a.baslik, ["Sarı çizgi, gövde yönüne dik eksende anlık ayak açıklığını gösterir.", ornek]), 3)
    for yon, k in deneyler:
        print(yon, k, f.deney(yon, k, a.bitis), flush=True)
        if a.yavas and k:
            f.deney(yon, k, yavas=True)
    for yon, k in asim:
        f.dur(baslik_karti(f"Sınırın üstü: {tr(k)} N {YON_AD[yon]}", [
            f"{AD[a.sag]} bu kuvvette {say(s, a.sag, yon, k, 'basari')} koşuda dayandı; 54/54 sınırı {tr(guvenilir(s, a.sag, 'govde', yon))} N.",
            "Başlangıç koşulu ve kamera öncekilerle aynıdır; gösterilen koşu sınırın üstünde ne olduğunu gösterir."]), 4)
        print("aşım", yon, k, f.deney(yon, k, a.bitis), flush=True)
    if a.tablo:
        f.dur(tablo(s, a.tablo, [d for d in deneyler if d[1]], [
            ornek, "Dayandı: düşmeme, 3 s içinde kararlı yürüyüşe dönme ve 3 s daha yürüme.",
            "Doğala döndü: itmeden önce ve sonra açıklık ±%5, adım sıklığı, ayak kaldırma, hız ve eklem açıları ölçüt sınırlarında.",
            "Robot modeli, motor sınırları, kütle ve sürtünme bütün sistemlerde aynıdır. Sonuçlar simülasyona aittir."]), 8)
    f.v.kapat()


if __name__ == "__main__":
    main()
