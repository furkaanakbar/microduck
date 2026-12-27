"""Koşma kontrol diyagramı: python diyagram.py --cikti ../belgeler/diyagram/Kosma_Kontrol_Diyagrami.png"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

YAZI, SOLUK = "#191919", "#555555"
OGRENILEN, SABIT, FIZIK, EGITIM = ("#dcebfd", "#257de0"), ("#f3f3f3", "#8a8a8a"), ("#fdebdf", "#f47230"), ("#e3f6f1", "#00a07f")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cikti", type=Path, required=True)
    a = p.parse_args()
    f, ax = plt.subplots(figsize=(15, 8.2), dpi=150)
    ax.set_xlim(0, 150); ax.set_ylim(0, 82); ax.axis("off")

    def kutu(x, y, w, h, baslik, satirlar, renk):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=renk[0], ec=renk[1], lw=1.8))
        ax.text(x + w / 2, y + h - 2.9, baslik, ha="center", va="center", fontsize=12.5, fontweight="bold", color=YAZI)
        ax.text(x + w / 2, y + (h - 4.6) / 2, "\n".join(satirlar), ha="center", va="center", fontsize=10.5, color=YAZI, linespacing=1.45)

    def ok(*nokta, yazi=None, yer=None, kesik=False, renk="#444444"):
        for p0, p1 in zip(nokta[:-2], nokta[1:-1]):
            ax.plot(*zip(p0, p1), color=renk, lw=1.8, ls="--" if kesik else "-", solid_capstyle="round")
        ax.add_patch(FancyArrowPatch(nokta[-2], nokta[-1], arrowstyle="-|>", mutation_scale=16, lw=1.8, color=renk,
                                     ls="--" if kesik else "-", shrinkA=0, shrinkB=0))
        if yazi:
            ax.text(*yer, yazi, fontsize=10, color=SOLUK, ha="center", va="center")

    ax.text(2, 79, "Koşma kontrol sistemi", fontsize=18, fontweight="bold", color=YAZI)
    ax.text(2, 75.4, "Ağ 50 Hz, fizik ve motorun konum kontrolü 500 Hz çalışır. Koşarken hazır yürüyüş ağı kullanılmaz.", fontsize=11, color=SOLUK)
    kutu(2, 52, 27, 17, "Komut ve saat", ["ileri hız, çevrim süresi,", "havada kalma oranı", "sin / cos faz saati"], SABIT)
    kutu(2, 27, 27, 19, "Sensörler (son 0,16 s)", ["IMU: dönme hızı, eğim", "ayak temas anahtarları", "10 bacak ekleminin açısı", "ve hızı"], SABIT)
    kutu(38, 27, 22, 19, "Hız kestirici ağ", ["ileri, yana, yukarı", "gövde hızını kestirir", "(128, 64 nöron)"], OGRENILEN)
    kutu(68, 40, 24, 24, "Koşma ağı (aktör)", ["256, 128, 128 nöron", "PPO ile sıfırdan", "eğitildi", "çıktı: 10 motorun", "hedef açısı"], OGRENILEN)
    kutu(100, 44, 21, 16, "Güvenlik sınırları", ["hedef hızı", "≤ 5,24 rad/s", "eklem açı sınırları"], SABIT)
    kutu(127, 40, 21, 24, "Motor (P kontrol)", ["tork = 13,37 ×", "(hedef − açı)", "en çok 3,23 N·m"], SABIT)
    kutu(100, 25, 48, 11, "MuJoCo fiziği", ["robot modeli, zemin, sürtünme 0,6, yerçekimi"], FIZIK)
    ok((29, 60.5), (68, 60.5))
    ok((29, 36), (38, 36)); ok((60, 36), (64, 36), (64, 45), (68, 45), yazi="hız", yer=(66.3, 38))
    ok((29, 43.5), (33.5, 43.5), (33.5, 53), (68, 53), yazi="gözlem (127 sayı)", yer=(50, 55))
    ok((92, 52), (100, 52)); ok((121, 52), (127, 52))
    ok((137.5, 40), (137.5, 36), yazi="tork", yer=(141, 38))
    ok((124, 25), (124, 21.5), (15.5, 21.5), (15.5, 27), yazi="yeni ölçümler", yer=(50, 23.2))
    ax.add_patch(FancyBboxPatch((2, 2), 146, 15.5, boxstyle="round,pad=0,rounding_size=1.2", fc=EGITIM[0], ec=EGITIM[1], lw=1.8, ls="--"))
    ax.text(4.5, 14.4, "Yalnızca eğitimde", fontsize=12.5, fontweight="bold", color=YAZI, va="center")
    ax.text(4.5, 7.4, "Ödül: komut hızını tut + saate göre bas ve kaldır + iki ayak birden havadayken puan + dik dur − sert iniş − fazla tork − ani hareket\n"
            "Kritik ağ: simülasyonun bildiği gerçek hız ve temas kuvvetlerini görür, aktöre puan verir. Çalışma anında yoktur.\n"
            "Rastgele koşullar: sürtünme, motor gücü, gövde kütlesi, 20 ms gecikme, sensör gürültüsü, ani itme", fontsize=10.5, color=YAZI, va="center", linespacing=1.6)
    ok((80, 17.5), (80, 40), kesik=True, renk=EGITIM[1])
    f.savefig(a.cikti, bbox_inches="tight", facecolor="white"); plt.close(f)


if __name__ == "__main__":
    main()
