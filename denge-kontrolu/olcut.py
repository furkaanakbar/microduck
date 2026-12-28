"""Doğal yürüyüş kabul ölçütleri.

26 Aralık 2026'da, yeni politikaların hiçbir sonucu görülmeden sabitlendi. Dayanak, hazır
robotun ölçümleridir: açıklık 15,3-16,6 cm (ortalama 16,0); dayanabildiği itmelerde 12,8-16,9 cm.
"""
import csv

import numpy as np

from yuruyus import BACAK_AD, CIKTI, PERIYOT, basma_olaylari

ACIKLIK_ORT = 15.99
SAKIN_ORT = (15.2, 16.8)        # ortalama, ±%5
SAKIN_ANLIK = (14.4, 17.6)      # her an, ±%10
EKLEM_RMS = 3.0                 # derece; aynı fazdaki hazır eklem açısından sapma
FREKANS = (3.33, 4.08)          # Hz, 3,71 ± %10
HIZ = (.082, .110)              # m/s, 0,096 ± %15
KALDIRMA = .8 * 1.095           # cm, hazır ayak kaldırmanın %80'i
C2_USTU = 17.6                  # cm; açıklığı koruyan sürümde (c2) itme ve toparlanma dahil hiçbir an aşılmaz
C2_ALTI = 12.8

# İtme başına göre zaman pencereleri (s). Sakin pencereler üç yürüyüş çevrimidir.
ONCE, ITME, TOPAR, SONRA = (-1.62, 0.), (0., 1.), (1., 4.), (5.38, 7.)
_ref = None


def referans():
    global _ref
    if _ref is None:
        _ref = np.zeros((PERIYOT, 10))
        with (CIKTI / "yuruyus_faz.csv").open() as f:
            for r in csv.DictReader(f):
                if r["kontrol"] == "orijinal" and r["olcum"].endswith("_aci"):
                    _ref[int(r["faz"]), BACAK_AD.index(r["olcum"][:-4])] = float(r["ort"])
    return _ref


def _pencere(d, w):
    return (d["t"] > w[0] + 1e-6) & (d["t"] <= w[1] + 1e-6)


def _sakin(d, temas500, w):
    p = _pencere(d, w)
    if p.sum() < 60:
        return None
    a = d["aciklik"][p]
    q = np.stack([d[f"{b}_aci"][p] for b in BACAK_AD], 1)
    t5 = np.asarray(temas500).reshape(len(d["t"]), -1, 2)[p].reshape(-1, 2)
    olay, _ = basma_olaylari(t5)
    r = dict(ort=a.mean(), min=a.min(), maks=a.max(), eklem_rms=np.sqrt(((q - referans()[d["faz"][p].astype(int)]) ** 2).mean()),
             frekans=sum(len(o[0]) for o in olay) / (len(t5) * .002), hiz=d["hiz_ileri"][p].mean(),
             kaldirma=np.mean([np.percentile(d[k][p], 98) - np.percentile(d[k][p], 2) for k in ("sol_z", "sag_z")]))
    r["dogal"] = int(SAKIN_ORT[0] <= r["ort"] <= SAKIN_ORT[1] and r["min"] >= SAKIN_ANLIK[0] and r["maks"] <= SAKIN_ANLIK[1]
                     and r["eklem_rms"] <= EKLEM_RMS and FREKANS[0] <= r["frekans"] <= FREKANS[1]
                     and HIZ[0] <= r["hiz"] <= HIZ[1] and r["kaldirma"] >= KALDIRMA)
    return r


def degerlendir(y, sonuc):
    """Tek koşu: yürüyüş ölçümleri ve ayrı ayrı ölçütler. `sonuc`, Kosu.sonuc() çıktısıdır."""
    d = y.dizi()
    o = {}
    for ad, w in (("once", ONCE), ("sonra", SONRA)):
        s = _sakin(d, y.temas500, w) if ad == "once" or not sonuc["dusme_s"] else None
        for k in ("ort", "min", "maks", "eklem_rms", "frekans", "hiz", "kaldirma", "dogal"):
            o[f"{ad}_{k}"] = round(float(s[k]), 3) if s else (0 if k == "dogal" else None)
    for ad, w in (("itme", ITME), ("topar", TOPAR)):
        a = d["aciklik"][_pencere(d, w)]
        for k, f in (("ort", np.mean), ("min", np.min), ("maks", np.max)):
            o[f"{ad}_{k}"] = round(float(f(a)), 3) if len(a) else None
    a = d["aciklik"][d["t"] > 0]
    o["aciklik_hep"] = int(o["once_dogal"] and len(a) and a.max() <= C2_USTU and a.min() >= C2_ALTI)
    # Kabul: geçici adım açan sürüm (c1) düşmez, 3 s içinde toparlanır, yürür ve biçimine döner. Açıklığı koruyan sürüm (c2) ayrıca açıklığı hiç bozmaz.
    o["kabul_c1"] = int(sonuc["basari"] and o["once_dogal"] and o["sonra_dogal"])
    o["kabul_c2"] = int(o["kabul_c1"] and o["aciklik_hep"])
    return o
