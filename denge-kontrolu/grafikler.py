"""Karşılaştırma grafikleri: tek koşunun zaman serileri ve kuvvete göre başarı oranı."""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter

A, B = "#d9662b", "#2a78d6"
MUREKKEP, SOLUK, IZGARA = "#1f2933", "#5d6b7a", "#e3e7ec"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#aab4bf",
                     "axes.labelcolor": SOLUK, "xtick.color": SOLUK, "ytick.color": SOLUK, "text.color": MUREKKEP,
                     "axes.grid": True, "grid.color": IZGARA, "grid.linewidth": .8, "axes.axisbelow": True,
                     "axes.titlelocation": "left", "axes.titlesize": 11, "axes.titleweight": "bold", "savefig.dpi": 170})
YON_AD = {"on": "öne", "arka": "arkaya", "sol": "sola", "sag": "sağa"}
MOTORLAR = (("hip_roll", "kalça yan"), ("hip_pitch", "kalça ön-arka"), ("knee", "diz"), ("ankle", "bilek"))


def oku(yol):
    with yol.open() as f:
        return list(csv.DictReader(f))


def iz(satirlar, robot):
    s = [r for r in satirlar if r["robot"] == robot]
    return {k: np.array([float(r[k]) for r in s]) for k in s[0] if k not in ("robot", "durum")}, [r["durum"] for r in s]


def virgul(ax):
    for e in (ax.xaxis, ax.yaxis):
        e.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.6g}".replace(".", ",").replace("-", "−")))


def itme_bandi(ax):
    virgul(ax)
    ax.axvspan(0, 1, color="#f6dfe1", lw=0, zorder=0)
    for t in (0, 1):
        ax.axvline(t, color="#c23a48", lw=1, zorder=1)


def zaman_grafigi(satirlar, baslik, yol):
    (a, da), (b, _) = iz(satirlar, "orijinal"), iz(satirlar, "gelismis")
    n = da.index("DÜŞTÜ") + 1 if "DÜŞTÜ" in da else len(da)     # düşme sonrası çizilmez
    ort = lambda v: np.convolve(np.r_[np.full(26, v[0]), v], np.ones(27) / 27, "valid")
    seri = (("Gövde eğimi (°)", lambda r: r["egim"]), ("Roll açısı (°)", lambda r: r["roll"]),
            ("Pitch açısı (°)", lambda r: r["pitch"]), ("Açısal hız (rad/s)", lambda r: r["acisal_hiz"]),
            ("İleri hız, 0,54 s ortalama (m/s)", lambda r: ort(r["hiz_ileri"])), ("Dış kuvvet (N)", lambda r: r["F"]),
            ("Kütle merkezi yüksekliği (cm)", lambda r: 100 * r["km_z"]),
            ("İtme anındaki rotadan yana sapma (cm)", lambda r: np.where(r["t"] > 0, 100 * r["sapma_yanal"], np.nan)))
    fig, axs = plt.subplots(4, 2, figsize=(12, 12.2), sharex=True, constrained_layout=True)
    for ax, (ad, f) in zip(axs.flat, seri):
        itme_bandi(ax)
        ax.plot(b["t"], f(b), color=B, lw=2, label="geliştirilmiş")
        ax.plot(a["t"][:n], f(a)[:n], color=A, lw=2, label="orijinal", ls=(0, (5, 2)) if ad.startswith("Dış") else "-")
        if n < len(da):
            ax.plot(a["t"][n - 1], f(a)[n - 1], "X", color=A, ms=9, mec="white", label="düşme anı")
        ax.set_title(ad)
    for ax in axs[-1]:
        ax.set_xlabel("itme başlangıcından itibaren süre (s)")
    axs[0, 0].legend(frameon=False, loc="upper right")
    fig.suptitle(baslik + "\nKırmızı bant: kuvvetin uygulandığı 1 saniye", x=.01, ha="left", fontsize=13, fontweight="bold")
    fig.savefig(yol)
    plt.close(fig)


def motor_grafigi(satirlar, baslik, yol):
    (a, da), (b, _) = iz(satirlar, "orijinal"), iz(satirlar, "gelismis")
    n = da.index("DÜŞTÜ") + 1 if "DÜŞTÜ" in da else len(da)
    fig, axs = plt.subplots(4, 2, figsize=(12, 12.2), sharex=True, constrained_layout=True)
    for i, (m, ad) in enumerate(MOTORLAR):
        for j, (yan, yad) in enumerate((("left", "Sol"), ("right", "Sağ"))):
            ax, k = axs[i, j], f"{yan}_{m}"
            itme_bandi(ax)
            for r, renk, ad2, s in ((a, A, "orijinal", n), (b, B, "geliştirilmiş", len(b["t"]))):
                ax.plot(r["t"][:s], np.degrees(r[k + "_aci"][:s]), color=renk, lw=1.8, label=f"{ad2}: ölçülen")
                ax.plot(r["t"][:s], np.degrees(r[k + "_hedef"][:s]), color=renk, lw=1, ls=(0, (2, 1.5)), label=f"{ad2}: hedef")
            ax.set_title(f"{yad} {ad} (°)")
            ax.set_xlim(-.5, 3.5)
    for ax in axs[-1]:
        ax.set_xlabel("itme başlangıcından itibaren süre (s)")
    axs[0, 0].legend(frameon=False, fontsize=8, ncols=2)
    fig.suptitle(baslik + "\nMotor hedefi ve ölçülen açı", x=.01, ha="left", fontsize=13, fontweight="bold")
    fig.savefig(yol)
    plt.close(fig)


def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    o, y = (p + z * z / (2 * n)) / d, z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return o - y, o + y


def oran(satirlar, kontrol, nokta, yon):
    g = {}
    for r in satirlar:
        if r["kontrol"] == kontrol and r["nokta"] == nokta and r["yon"] in (yon, "yok"):
            g.setdefault(float(r["kuvvet_N"]), []).append(int(r["basari"]))
    x = sorted(g)
    return np.array(x), np.array([sum(g[f]) for f in x]), np.array([len(g[f]) for f in x])


def basari_grafigi(satirlar, nokta, baslik, yol):
    fig, axs = plt.subplots(2, 2, figsize=(12, 7.6), sharey=True, constrained_layout=True)
    for ax, (yon, ad) in zip(axs.flat, (("sag", "Sağa itme"), ("sol", "Sola itme"), ("on", "Öne itme"), ("arka", "Arkaya itme"))):
        for kontrol, renk, isim, isaret in (("orijinal", A, "orijinal", "s"), ("gelismis", B, "geliştirilmiş", "o")):
            x, k, n = oran(satirlar, kontrol, nokta, yon)
            alt, ust = wilson(k, n)
            ax.fill_between(x, 100 * alt, 100 * ust, color=renk, alpha=.14, lw=0)
            ax.plot(x, 100 * k / n, color=renk, lw=2, marker=isaret, ms=5.5, mec="white", mew=.8, label=isim)
        virgul(ax)
        ax.set_title(ad)
        ax.set(ylim=(-3, 104), xlabel="kuvvet (N), 1 s")
    for ax in axs[:, 0]:
        ax.set_ylabel("başarılı koşu (%)")
    axs[0, 0].legend(frameon=False, loc="lower left")
    fig.suptitle(baslik, x=.01, ha="left", fontsize=13, fontweight="bold")
    fig.savefig(yol)
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--iz", type=Path, help="karsilastirma.py --csv çıktısı")
    p.add_argument("--tarama", type=Path, nargs="*", default=[], help="esik_olcum.py çıktıları")
    p.add_argument("--baslik", default="")
    p.add_argument("--cikti", type=Path, required=True)
    a = p.parse_args()
    a.cikti.mkdir(parents=True, exist_ok=True)
    if a.iz:
        s = oku(a.iz)
        zaman_grafigi(s, a.baslik, a.cikti / "zaman_serileri.png")
        motor_grafigi(s, a.baslik, a.cikti / "motor_acilari.png")
    if a.tarama:
        s = [r for y in a.tarama for r in oku(y)]
        for nokta, ad in (("govde", "gövde kütle merkezine"), ("eski", "eski deney noktasına (baş hizası)")):
            basari_grafigi(s, nokta, f"Kuvvete göre toparlanma başarısı, kuvvet {ad} uygulanıyor\n"
                           "Nokta başına 54 koşu; açık bant %95 güven aralığı", a.cikti / f"basari_orani_{nokta}.png")


if __name__ == "__main__":
    main()
