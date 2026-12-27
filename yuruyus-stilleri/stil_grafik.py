"""Doğrulama koşularından özet tablo, biçim karşılaştırma grafiği ve denetim diyagramı.

    python stil_grafik.py            sonuclar/stil/kabul.csv dosyasını okur
"""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np

KOK = Path(__file__).resolve().parents[1]
KLASOR = KOK / "sonuclar/stil"
AD = {"normal": "Normal", "subay-eski": "Eski subay", "mizahi-eski": "Eski mizahi",
      "subay": "Subay (yeni)", "mizahi": "Mizahi (yeni)", "manken": "Manken"}
RENK = {"normal": "#6b7683", "subay-eski": "#a9c9ef", "mizahi-eski": "#e6cf96", "subay": "#257de0", "mizahi": "#c58600", "manken": "#d63f7f"}
OLCU = (("aciklik_cm", "Ayak açıklığı (cm)"), ("adim_boyu_cm", "Adım boyu (cm)"), ("adim_sikligi_Hz", "Adım sıklığı (adım/s)"),
        ("ayak_kalkma_mm", "Ayak kaldırma (mm)"), ("ileri_uzanma_cm", "Ayağın öne uzanması (cm)"), ("diz_en_duz_deg", "En düz diz açısı (°)"),
        ("govde_yatma_aralik_deg", "Gövde yana yatma aralığı (°)"), ("govde_donme_aralik_deg", "Gövde dönme aralığı (°)"),
        ("kalca_on_aralik_deg", "Kalça öne-arkaya aralığı (°)"), ("govde_yukseklik_cm", "Gövde yüksekliği (cm)"),
        ("bas_yatma_aralik_deg", "Baş yatma aralığı (°)"), ("hiz_m_s", "İleri hız (m/s)"))
tr = lambda v, b=".1f": format(v, b).replace(".", ",").replace("-", "−")
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "axes.edgecolor": "#aab4bf", "text.color": "#1f2933", "xtick.color": "#5d6b7a", "ytick.color": "#1f2933",
                     "axes.titlelocation": "left", "axes.titlesize": 11, "axes.titleweight": "bold", "savefig.dpi": 170})


def oku():
    with (KLASOR / "kabul.csv").open() as f:
        s = list(csv.DictReader(f))
    return {k: [r for r in s if r["stil"] == k] for k in AD if any(r["stil"] == k for r in s)}


def degerler(r, k):
    return np.array([float(x[k]) for x in r if x.get(k) not in (None, "")])


def tablo(v):
    with (KLASOR / "ozet.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(("stil", "kosu", "ayakta", "durusa_dondu", *(f"{k}_{x}" for k, _ in OLCU for x in ("ort", "ss"))))
        for ad, r in v.items():
            w.writerow((ad, len(r), sum(int(x["ayakta"]) for x in r), sum(int(x["durdu"]) for x in r),
                        *(round(float(g(degerler(r, k))), 4) for k, _ in OLCU for g in (np.mean, np.std))))


def bicim(v):
    fig, ax = plt.subplots(3, 4, figsize=(15, 8.6))
    for a, (k, baslik) in zip(ax.flat, OLCU):
        for i, (ad, r) in enumerate(v.items()):
            x = degerler(r, k)
            a.barh(i, x.mean(), .62, color=RENK[ad], xerr=x.std(), error_kw=dict(lw=1, ecolor="#1f2933"))
            a.text(x.mean() + x.std(), i, "  " + tr(x.mean(), ".2f" if k == "hiz_m_s" else ".1f"), va="center", fontsize=9)
        a.set_yticks(range(len(v)), [AD[z] for z in v])
        a.invert_yaxis()
        a.set_title(baslik)
        a.tick_params(length=0)
        a.set_xticks([])
        a.spines["bottom"].set_visible(False)
        a.margins(x=.18)
    n = len(next(iter(v.values())))
    fig.suptitle(f"Yürüyüş biçimleri: stil başına {n} bağımsız koşunun ortalaması (çizgi: standart sapma)", x=.01, ha="left", fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, .97))
    fig.savefig(KLASOR / "bicim_karsilastirma.png")
    plt.close(fig)


def egitim():
    yollar = sorted(KLASOR.glob("egitim_*.jsonl"))
    if not yollar:
        return
    fig, ax = plt.subplots(1, 2, figsize=(12, 3.8))
    for y in yollar:
        ad = y.stem.split("_")[1]
        s = [json.loads(z) for z in y.open()]
        x = np.array([z["adim"] for z in s]) / 1e6
        for a, k in zip(ax, ("odul", "dusme")):
            v = np.array([z[k] for z in s])
            w = np.convolve(np.pad(v, 3, "edge"), np.ones(7) / 7, "valid")
            a.plot(x, w * (100 if k == "dusme" else 1), color=RENK[ad], lw=2, label=AD[ad])
    ax[0].set_title("Kontrol adımı başına ortalama ödül")
    ax[1].set_title("Düşmeyle biten bölümlerin oranı (%)")
    for a in ax:
        a.set_xlabel("Kontrol geçişi (milyon)")
        a.grid(axis="y", color="#e3e7ec")
        a.set_axisbelow(True)
        a.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(KLASOR / "egitim.png")
    plt.close(fig)


def diyagram():
    GRI, YENI, ELLE = "#44566a", "#0f6cbd", "#b35c00"
    fig, ax = plt.subplots(figsize=(15, 7.6))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 15), ylim=(0, 7.6))
    ax.axis("off")

    def kutu(x, y, w, h, baslik, satir, renk=GRI, dolgu="white"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=.1", lw=1.8, ec=renk, fc=dolgu, zorder=2))
        ax.text(x + .16, y + h - .16, baslik, va="top", fontsize=12.5, fontweight="bold", color=renk, zorder=3)
        ax.text(x + .16, y + h - .55, "\n".join(satir), va="top", fontsize=10.5, linespacing=1.45, zorder=3)

    def ok(n, renk=GRI, yazi=None, yer=None):
        x, y = zip(*n)
        ax.plot(x[:-1], y[:-1], color=renk, lw=1.8, zorder=1)
        ax.annotate("", n[-1], n[-2], zorder=4, arrowprops=dict(arrowstyle="-|>", color=renk, lw=1.8, shrinkA=0, shrinkB=0, mutation_scale=16))
        if yazi:
            ax.text(*yer, yazi, fontsize=10, color=renk, ha="center", va="center", fontweight="bold", zorder=5, bbox=dict(fc="white", ec="none", pad=1.5))

    ax.text(.4, 7.2, "Stil yürüyüşünün denetimi", fontsize=19, fontweight="bold", va="center")
    for x, r, d, t in ((6.6, ELLE, "#fdf1e3", "elle tasarlandı"), (9.2, YENI, "#e8f2fc", "PPO ile öğrenildi"), (12.0, GRI, "white", "model ve ölçüm")):
        ax.add_patch(FancyBboxPatch((x, 7.07), .32, .25, boxstyle="round,pad=0,rounding_size=.05", ec=r, fc=d, lw=1.8))
        ax.text(x + .45, 7.2, t, va="center", fontsize=11, color=r, fontweight="bold")
    kutu(.4, 4.5, 3.3, 2.1, "Faz ve şiddet", ["faz: çevrimin neresindeyiz (0-1)", "şiddet: 0 duruş, 1 tam stil", "geçiş 1,2 s"], ELLE, "#fdf1e3")
    kutu(4.5, 4.5, 4.0, 2.1, "Referans hareket", ["ayak ve gövde yolu (stil başına)", "ters kinematik → 14 eklem açısı", "ilk 6 harmonikle yumuşatma"], ELLE, "#fdf1e3")
    kutu(.4, 1.3, 3.3, 2.4, "Sensör ölçümleri", ["jiroskop, ivmeölçer", "yerçekimi yönü, yön açısı", "eklem açısı ve hızı", "sol / sağ ayak teması", "50 Hz"])
    kutu(4.5, 1.3, 4.0, 2.4, "Stil politikası", ["140 girdi, ağ 256-128-128", "çıkış: 10 bacak motoruna Δq", "Δq = 0,20 rad × ağ çıkışı", "sıfırdan eğitildi, stil başına bir ağ"], YENI, "#e8f2fc")
    kutu(9.3, 3.3, 2.5, 2.1, "Motor hedefi", ["q* = q_ref + Δq", "hız sınırı 5,24 rad/s", "eklem sınırları"])
    kutu(12.4, 3.3, 2.3, 2.1, "Servo + fizik", ["τ = kp(q* − q)", "|τ| ≤ 3,23 N·m", "MuJoCo, 500 Hz"])
    ok([(3.7, 5.55), (4.5, 5.55)], ELLE)
    ok([(3.7, 2.5), (4.5, 2.5)])
    ok([(6.5, 4.5), (6.5, 3.7)], ELLE, "q_ref", (6.95, 4.1))
    ok([(8.5, 5.55), (8.9, 5.55), (8.9, 4.8), (9.3, 4.8)], ELLE, "q_ref", (8.95, 5.8))
    ok([(8.5, 2.5), (8.9, 2.5), (8.9, 3.9), (9.3, 3.9)], YENI, "Δq", (8.95, 2.25))
    ok([(11.8, 4.35), (12.4, 4.35)], yazi="q*", yer=(12.1, 4.6))
    ok([(13.5, 3.3), (13.5, .75), (2.05, .75), (2.05, 1.3)], yazi="kapalı çevrim geri besleme", yer=(8, .75))
    ax.text(.4, .3, "Stil açıkken hazır ONNX politikası çalışmaz; robot normal yürürken ve dururken kullanılır. PPO yalnızca eğitimdedir, çalışırken ağırlıklar sabittir.",
            fontsize=11, color="#5d6b7a", va="center")
    fig.savefig(KOK / "belgeler/diyagram/Stil_Kontrol_Diyagrami.png", dpi=150, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    KLASOR.mkdir(parents=True, exist_ok=True)
    diyagram()
    egitim()
    if (KLASOR / "kabul.csv").exists():
        v = oku()
        tablo(v)
        bicim(v)
