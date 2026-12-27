"""Koşma çalışmasının grafikleri: öğrenme eğrisi, temas düzeni ve ayar taraması.

    python grafikler.py --cikti ../sonuclar/kosma/grafik
"""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from dogrula import iz_al      # denge-kontrolu/dogrula.py ile karışmasın diye önce
from kosucu import KOK, KosanRobot
from deney import OrijinalRobot, baslangiclar, sessiz

VERI = KOK / "sonuclar/kosma"
MAVI, TURUNCU, SU = "#257de0", "#f47230", "#00b894"
YAZI, SOLUK, IZGARA = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 11, "text.color": YAZI, "axes.labelcolor": SOLUK, "xtick.color": SOLUK, "ytick.color": SOLUK,
                     "axes.edgecolor": "#cccccc", "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": IZGARA, "axes.axisbelow": True, "axes.titlelocation": "left", "axes.titleweight": "bold",
                     "axes.titlesize": 12, "figure.dpi": 160})


def ogrenme(c):
    s = [json.loads(l) for l in (VERI / "egitim_ilerleme.jsonl").read_text().splitlines()]
    x = [r["adim"] / 1e6 for r in s]
    sinir = [r["adim"] / 1e6 for p, r in zip(s, s[1:]) if r["asama"] != p["asama"]]
    f, ax = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    for a, k, b in zip(ax, ("ucus20_hz", "hiz"), ("Saniyedeki uçuş sayısı (20 ms ve üstü)", "İleri hız (m/s)")):
        a.plot(x, [r[k] for r in s], color=MAVI, lw=2)
        a.set_title(b); a.set_ylim(0)
        for z in sinir:
            a.axvline(z, color="#bbbbbb", lw=1)
    for n, z in enumerate([0, *sinir]):
        ax[0].text(z + .4, ax[0].get_ylim()[1] * .97, f"{n + 1}. aşama", color=SOLUK, va="top", fontsize=10)
    ax[1].set_xlabel("Kontrol adımı (milyon)")
    f.tight_layout(); f.savefig(c / "ogrenme.png"); plt.close(f)


def temas(c):
    A, B = sessiz(OrijinalRobot), sessiz(KosanRobot)
    d = baslangiclar(A, 660101)[0]
    iz = []
    for s, kos in ((A, False), (B, True)):
        s.yukle(d); s.yeni_kosu()
        if kos:
            s.kos()
        iz.append(iz_al(s, 6., .15)[0][2000:2600])
    t = np.arange(600) * .002
    f, ax = plt.subplots(2, 2, figsize=(12, 6), sharex=True, sharey="row")
    for j, (a, ad) in enumerate(zip(iz, ("Hazır yürüyüş", "Koşma"))):
        for k, (r, n) in enumerate(((MAVI, "sol ayak"), (TURUNCU, "sağ ayak"))):
            ax[0, j].plot(t, a[:, k] / (2.1071 * 9.81), color=r, lw=1.6, label=n)
        ax[0, j].set_title(f"{ad}: yerin ayağa uyguladığı kuvvet (robot ağırlığı katı)")
        ax[1, j].plot(t, 100 * a[:, 12], color=YAZI, lw=2)
        ax[1, j].set_title("Kütle merkezi yüksekliği (cm)")
        for y in ax[:, j]:
            hava = np.r_[0, (a[:, 2] == 0).astype(int), 0]
            for p, q in zip(np.flatnonzero(np.diff(hava) == 1), np.flatnonzero(np.diff(hava) == -1)):
                if q - p >= 10:
                    y.axvspan(p * .002, q * .002, color="#f2a600", alpha=.22, lw=0)
        ax[1, j].set_xlabel("Zaman (s)")
    ax[0, 0].legend(frameon=False, loc="upper left")
    f.text(.995, .005, "Sarı bölge: iki ayak da havada (en az 20 ms)", ha="right", color=SOLUK, fontsize=10)
    f.tight_layout(rect=(0, .02, 1, 1)); f.savefig(c / "temas.png"); plt.close(f)


def tarama(c):
    s = list(csv.DictReader((VERI / "adim_taramasi.csv").open()))
    v = sorted({float(r["hiz_komutu"]) for r in s})
    f, ax = plt.subplots(1, len(v), figsize=(4 * len(v), 3.8), sharey=True, squeeze=False)
    P, S = sorted({float(r["periyot"]) for r in s}), sorted({float(r["salinim"]) for r in s})
    from matplotlib.colors import LinearSegmentedColormap
    ton = LinearSegmentedColormap.from_list("mavi", ["#cce3fd", "#6aabf1", "#257de0", "#0e3d7e"])
    en = max(float(r["ucus_ort_ms"]) for r in s)
    for a, h in zip(ax[0], v):
        g = {(float(r["salinim"]), float(r["periyot"])): r for r in s if float(r["hiz_komutu"]) == h}
        M = np.array([[float(g[y, x]["ucus_ort_ms"]) for x in P] for y in S])
        a.imshow(M, cmap=ton, vmin=0, vmax=en, origin="lower", aspect="auto"); a.grid(False)
        for i, y in enumerate(S):
            for j, x in enumerate(P):
                tam = float(g[y, x]["gercek_kosma"]) == 1
                a.text(j, i, f"{M[i, j]:.0f}" + ("" if tam else "*"), ha="center", va="center",
                       color="white" if M[i, j] > .55 * en else YAZI, fontweight="bold" if tam else "normal")
        a.set_xticks(range(len(P)), [f"{x:.2f}".replace(".", ",") for x in P]); a.set_yticks(range(len(S)), [f"{y:.2f}".replace(".", ",") for y in S])
        a.set_title(f"Hız komutu {h:.2f} m/s".replace(".", ",")); a.set_xlabel("Çevrim süresi (s)")
    ax[0, 0].set_ylabel("Havada kalma oranı komutu")
    f.text(.995, .005, "Sayılar: ortalama uçuş süresi (ms). *: ölçütü geçmeyen koşu var", ha="right", color=SOLUK, fontsize=9)
    f.tight_layout(rect=(0, .03, 1, 1)); f.savefig(c / "adim_taramasi.png"); plt.close(f)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cikti", type=Path, default=VERI / "grafik")
    a = p.parse_args()
    a.cikti.mkdir(parents=True, exist_ok=True)
    ogrenme(a.cikti); temas(a.cikti); tarama(a.cikti)


if __name__ == "__main__":
    main()
