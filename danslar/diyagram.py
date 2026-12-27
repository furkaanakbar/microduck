"""Dans kontrol sisteminin blok diyagramı."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

EL, MAT, OGR, GRI, YAZI = ("#b45f06", "#fdf1e3"), ("#44566a", "#f3f5f8"), ("#0f6cbd", "#e8f2fc"), ("#44566a", "white"), "#16232f"


def ciz(yol):
    fig, ax = plt.subplots(figsize=(16, 8.4))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 16), ylim=(0, 8.4)); ax.axis("off")

    def kutu(x, y, w, h, baslik, satir, renk):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=.1", lw=1.8, ec=renk[0], fc=renk[1], zorder=2))
        ax.text(x + .18, y + h - .18, baslik, va="top", fontsize=13, fontweight="bold", color=renk[0], zorder=3)
        ax.text(x + .18, y + h - .62, "\n".join(satir), va="top", fontsize=11, color=YAZI, linespacing=1.5, zorder=3)

    def ok(n, etiket=None, yer=None, renk="#44566a"):
        x, y = zip(*n)
        ax.plot(x[:-1], y[:-1], color=renk, lw=1.8, zorder=1)
        ax.annotate("", n[-1], n[-2], zorder=4, arrowprops=dict(arrowstyle="-|>", color=renk, lw=1.8, shrinkA=0, shrinkB=0, mutation_scale=16))
        if etiket:
            ax.text(*yer, etiket, fontsize=11, color=renk, ha="center", va="center", fontweight="bold", zorder=5, bbox=dict(fc="white", ec="none", pad=1.5))

    ax.text(.4, 7.95, "Microduck: dans kontrol sistemi", fontsize=20, fontweight="bold", color=YAZI, va="center")
    for x, r, s in ((7.6, EL, "elle yazılan"), (9.9, MAT, "matematiksel hesap"), (13.0, OGR, "öğrenilmiş (PPO)")):
        ax.add_patch(FancyBboxPatch((x, 7.82), .34, .26, boxstyle="round,pad=0,rounding_size=.05", ec=r[0], fc=r[1], lw=1.8))
        ax.text(x + .5, 7.95, s, va="center", fontsize=12, color=r[0], fontweight="bold")
    kutu(.4, 5.0, 3.2, 2.3, "1  Koreografi", ["vuruş vuruş adım planı", "ayak yeri, yönü, yüksekliği", "gövde ve baş eğrileri", "koreografi.py"], EL)
    kutu(4.3, 5.0, 3.6, 2.3, "2  Kütle merkezi yolu", ["ayak basışlarından ZMP", "ters sarkaç: c − (h/g)·c̈ = zmp", "en küçük kareler", "referans.py"], MAT)
    kutu(8.6, 5.0, 3.2, 2.3, "3  Ters kinematik", ["ayak + gövde hedefi", "→ 14 eklem açısı q_ref(t)", "eklem sınırları içinde", "referans.py"], MAT)
    kutu(12.5, 5.0, 3.1, 2.3, "Motor hedefi", ["q* = q_ref + Δq", "hız sınırı 5,24 rad/s", "baş: yalnız q_ref", "50 Hz"], GRI)
    kutu(.4, 1.55, 3.2, 2.5, "Sensörler (50 Hz)", ["IMU: jiroskop, yerçekimi", "10 bacak eklemi açı + hız", "ayak basma anahtarları", "yön sapması (yaw)", "konum bilgisi YOK"], GRI)
    kutu(5.4, 1.55, 4.6, 2.5, "4  Denge ağı", ["215 girdi: ölçümler + planın 0,24 s sonrası", "256-128-128, ELU", "çıkış: 10 bacak motoruna Δq", "beş dans için tek ağ", "kontrol.py"], OGR)
    kutu(12.5, 1.55, 3.1, 2.5, "Servolar ve MuJoCo", ["τ = 13,37·(q* − q) − sönüm", "|τ| ≤ 3,23 N·m", "500 Hz fizik, 2,11 kg", "sürtünme 0,6"], GRI)
    ok([(3.6, 6.15), (4.3, 6.15)]); ok([(7.9, 6.15), (8.6, 6.15)]); ok([(11.8, 6.15), (12.5, 6.15)], "q_ref", (12.15, 6.42))
    ok([(3.6, 2.8), (5.4, 2.8)], "ölçüm", (4.5, 3.05))
    ok([(9.6, 5.0), (9.6, 4.05)], "planın devamı", (9.6, 4.55))
    ok([(10.0, 2.8), (11.3, 2.8), (11.3, 4.55), (13.3, 4.55), (13.3, 5.0)], "Δq", (11.3, 3.6), OGR[0])
    ok([(14.6, 5.0), (14.6, 4.05)], "q*", (14.9, 4.52))
    ok([(14.05, 1.55), (14.05, .95), (2.0, .95), (2.0, 1.55)], "kapalı çevrim geri besleme", (8, .95))
    ax.text(.4, .38, "Hazır ONNX yürüyüş modeli danslarda kullanılmaz. PPO yalnızca eğitimde çalıştı; dans sırasında ağın ağırlıkları sabittir.", fontsize=12, color="#5d6b7a", va="center")
    yol.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(yol, dpi=130, facecolor="white")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cikti", type=Path, default=Path(__file__).resolve().parents[1] / "belgeler/diyagram/Dans_Kontrol_Diyagrami.png")
    ciz(p.parse_args().cikti)
