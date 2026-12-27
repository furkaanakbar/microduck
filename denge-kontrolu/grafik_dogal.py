"""Doğal yürüyüş deneyinin grafikleri: açıklık, eğim ve hız serileri; faza göre açıklık; kuvvete göre kabul oranı."""
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from grafikler import MUREKKEP, SOLUK, itme_bandi, oku, virgul, wilson
from olcut import C2_USTU, SAKIN_ANLIK

KOK = Path(__file__).resolve().parents[1] / "sonuclar/dogal"
RENK = {"orijinal": "#d9662b", "gelismis": "#2a78d6", "c1": "#d1478f", "c2": "#1baf7a"}
AD = {"orijinal": "A: orijinal", "gelismis": "B: geniş adımlı", "c1": "C1: geçici geniş adım", "c2": "C2: açıklığı koruyan"}
YON = (("sag", "Sağa itme"), ("sol", "Sola itme"), ("on", "Öne itme"), ("arka", "Arkaya itme"))


def zaman(izler, baslik, yol):
    """izler: karsilastirma.py --csv çıktıları; her robot bir kez alınır."""
    r = {}
    for s in izler:
        for x in s:
            r.setdefault((x["robot"], id(s)), []).append(x)
    tek = {}
    for (ad, _), s in r.items():
        tek.setdefault(ad, s)
    alan = (("aciklik_cm", "Ayak açıklığı (cm)"), ("egim", "Gövde eğimi (°)"), ("hiz_ort", "İleri hız, 0,54 s ortalama (m/s)"))
    fig, axs = plt.subplots(3, 1, figsize=(11, 9.6), sharex=True, constrained_layout=True)
    for ax, (k, ad) in zip(axs, alan):
        itme_bandi(ax)
        if k == "aciklik_cm":
            ax.axhspan(*SAKIN_ANLIK, color="#e9f3ec", lw=0, zorder=0)
            ax.text(6.95, SAKIN_ANLIK[0] - .3, "doğal yürüyüş bandı", ha="right", va="top", fontsize=9, color=SOLUK)
        for rb in RENK:
            if rb not in tek:
                continue
            s = tek[rb]
            n = next((i + 1 for i, x in enumerate(s) if x["durum"] == "DÜŞTÜ"), len(s))
            t, v = (np.array([float(x[a]) for x in s[:n]]) for a in ("t", k))
            ax.plot(t, v, color=RENK[rb], lw=1.9, label=AD[rb])
            if n < len(s):
                ax.plot(t[-1], v[-1], "X", color=RENK[rb], ms=9, mec="white")
        ax.set_title(ad)
    axs[-1].set_xlabel("itme başlangıcından itibaren süre (s); çarpı: düşme anı")
    axs[0].legend(frameon=False, ncols=4, loc="lower left", bbox_to_anchor=(0, 1.12), borderaxespad=0)
    fig.suptitle(baslik, x=.01, ha="left", fontsize=13, fontweight="bold")
    fig.savefig(yol)
    plt.close(fig)


def faz(yol):
    s = oku(KOK / "yuruyus_kabul/yuruyus_faz.csv")
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.4), constrained_layout=True)
    for ax, (k, ad) in zip(axs, (("aciklik", "Ayak açıklığı (cm)"), ("sol_z", "Sol ayak yüksekliği (cm)"))):
        virgul(ax)
        for rb in RENK:
            q = sorted((int(x["faz"]), float(x["ort"]), float(x["std"])) for x in s if x["kontrol"] == rb and x["olcum"] == k)
            if q:
                f, o, d = np.array(q).T
                ax.fill_between(f, o - d, o + d, color=RENK[rb], alpha=.15, lw=0)
                ax.plot(f, o, color=RENK[rb], lw=2, label=AD[rb])
        ax.set_title(ad)
        ax.set_xlabel("yürüyüş fazı (27 adım = 0,54 s)")
    fig.legend(*axs[0].get_legend_handles_labels(), frameon=False, ncols=4, loc="outside lower center")
    fig.suptitle("İtme yokken yürüyüş çevrimi: ortalama ve standart sapma", x=.01, ha="left", fontsize=13, fontweight="bold")
    fig.savefig(yol)
    plt.close(fig)


def oran(s, nokta, yol):
    fig, axs = plt.subplots(2, 4, figsize=(15, 7.4), sharey=True, constrained_layout=True)
    for j, (yon, yad) in enumerate(YON):
        for i, (olcut, oad) in enumerate((("basari", "dayandı"), ("kabul_c1", "dayandı ve doğal yürüyüşe döndü"))):
            ax = axs[i, j]
            virgul(ax)
            for rb in RENK:
                g = {}
                for x in s:
                    if x["kontrol"] == rb and x["nokta"] == nokta and x["yon"] == yon:
                        g.setdefault(float(x["kuvvet_N"]), []).append(int(float(x[olcut])))
                if not g:
                    continue
                f = np.array(sorted(g)); k = np.array([sum(g[q]) for q in f]); n = np.array([len(g[q]) for q in f])
                a, u = wilson(k, n)
                ax.fill_between(f, 100 * a, 100 * u, color=RENK[rb], alpha=.12, lw=0)
                ax.plot(f, 100 * k / n, color=RENK[rb], lw=2, marker="o", ms=4.5, mec="white", mew=.7, label=AD[rb])
            ax.set(ylim=(-3, 104), xlabel="kuvvet (N), 1 s" if i else "")
            ax.set_title(f"{yad}: {oad}" if not i else oad, fontsize=10)
        axs[0, 0].set_ylabel("koşuların yüzdesi"); axs[1, 0].set_ylabel("koşuların yüzdesi")
    h = {b: a for ax in axs.flat for a, b in zip(*ax.get_legend_handles_labels())}
    fig.legend(h.values(), h.keys(), frameon=False, ncols=4, loc="outside lower center")
    fig.suptitle("Kuvvete göre sonuç; nokta başına 54 bağımsız koşu, açık bant %95 güven aralığı", x=.01, ha="left", fontsize=13, fontweight="bold")
    fig.savefig(yol)
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--iz", type=Path, nargs="*", default=[])
    p.add_argument("--baslik", default="")
    p.add_argument("--ad", default="zaman_serileri")
    p.add_argument("--kabul", action="store_true")
    a = p.parse_args()
    c = KOK / "grafik"
    c.mkdir(parents=True, exist_ok=True)
    if a.iz:
        zaman([oku(y) for y in a.iz], a.baslik, c / f"{a.ad}.png")
    if a.kabul:
        faz(c / "faz_aciklik.png")
        s = [r for y in sorted(KOK.glob("kabul_*.csv")) for r in oku(y)]
        oran(s, "govde", c / "kabul_orani.png")


if __name__ == "__main__":
    main()
