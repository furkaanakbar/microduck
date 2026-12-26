"""Koşma kabul deneyi: OLCUT.md'deki ölçütleri, projenin asıl simülasyonunda ve 500 Hz'de sınar.

    python dogrula.py --cikti ../sonuclar/kosma/kabul.csv
    python dogrula.py --tohum 990101 --adet 9 --model ADAY.npz        # hızlı ön deneme
    python dogrula.py --onceki                                        # eski 4 başlangıç, eski ölçme kodu
"""
import argparse
import csv
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from kosucu import DT, KOK, VARSAYILAN, KosanRobot, KosmaKatmani, zemin_kuvveti
from deney import DUSME_EGIM, MIN_YUKSEKLIK, OrijinalRobot, baslangiclar, sessiz

UCUS = .020
GECIS, SURE = 2., 10.
G = 9.81


def araliklar(bos):
    """True olan ardışık örneklerin (başlangıç, bitiş) çiftleri."""
    k = np.diff(np.r_[0, bos.astype(int), 0])
    return list(zip(np.flatnonzero(k == 1), np.flatnonzero(k == -1)))


def iz_al(sim, sure=SURE, vx=None):
    """500 Hz ham kayıt. vx verilirse hazır yürüyüş, verilmezse sim'in o anki koşma komutu."""
    d, m = sim.mj.data, sim.mj.model
    ileri, sol = sim.eksenler()
    p0, yaw0 = d.qpos[:3].copy(), sim.yaw_total
    va = m.jnt_dofadr[m.actuator_trnid[:, 0]]
    M = m.body_mass.sum()
    satir = []
    for i in range(round(sure / m.opt.timestep)):
        sim.step(vx=vx or 0., seconds=m.opt.timestep)
        fl, fr, var = zemin_kuvveti(sim)
        egim = np.degrees(np.arccos(np.clip(d.xmat[sim.govde, 8], -1, 1)))
        p = d.qpos[:3] - p0
        satir.append((fl, fr, var, egim, p @ ileri, p @ sol, d.qpos[2], np.degrees(sim.yaw_total - yaw0),
                      abs(d.actuator_force).max(), abs(d.qvel[va]).max(), np.abs(d.actuator_force * d.qvel[va]).sum(),
                      d.qvel[:3] @ ileri, d.subtree_com[1, 2]))
        if d.qpos[2] < MIN_YUKSEKLIK or egim >= DUSME_EGIM:
            break
    return np.array(satir), M


def degerlendir(a, M, sure=SURE, dt=.002):
    n = len(a)
    dustu = n < round(sure / dt)
    r = dict(ayakta=int(not dustu), sure_s=round(n * dt, 3))
    # 1. önceki ölçüt: ilk 7 s
    b = a[:3500]
    hava = b[:, 2] == 0
    uc = [(i, j) for i, j in araliklar(hava) if (j - i) * dt >= UCUS - 1e-9]
    destek = np.where((b[:, 0] > 0) & (b[:, 1] <= 0), 0, np.where((b[:, 1] > 0) & (b[:, 0] <= 0), 1, -1))
    son = []
    for i, _ in uc:
        g = destek[:i][destek[:i] >= 0]
        son.append(int(g[-1]) if len(g) else -1)
    degisim = sum(x != y for x, y in zip(son, son[1:]) if x >= 0 and y >= 0)
    hiz7 = b[-1, 4] / (len(b) * dt)
    r |= dict(ucus20_7s=len(uc), ayak_degisimi_7s=degisim, hiz_7s=round(hiz7, 4), egim_7s=round(b[:, 3].max(), 2),
              onceki_olcut=int(len(b) == 3500 and len(uc) >= 3 and degisim >= 2 and hiz7 >= .12 and b[:, 3].max() <= 25))
    # 2. gerçek koşma: geçişten sonraki bölüm
    c = a[round(GECIS / dt):]
    r |= dict.fromkeys(("adim", "ucuslu_adim_orani", "ucus_ort_ms", "ucus_en_uzun_ms", "yerde_sol", "yerde_sag",
                        "adim_frekansi_hz", "hiz", "hiz_en_yuksek_1s", "egim_tepe", "yon_sapma", "yanal_m", "tork_tepe", "eklem_hizi_tepe",
                        "tepe_kuvvet_agirlik", "guc_w", "tasima_maliyeti", "km_salinim_mm"))
    r["gercek_kosma"] = r["ucussuz"] = 0
    if len(c) < 500:
        return r
    temas = c[:, :2] > 0
    inis = []
    for ayak in (0, 1):
        for i, j in araliklar(~temas[:, ayak]):
            if (j - i) * dt >= .04 and j < len(c):      # 40 ms'den kısa kopmalar adım sayılmaz
                inis.append((j, ayak))
    inis.sort()
    hava = araliklar(c[:, 2] == 0)
    ucus, n_adim = [], 0
    for (t0, a0), (t1, a1) in zip(inis, inis[1:]):
        if a0 != a1:
            n_adim += 1
            ucus.append(max([(j - i) * dt for i, j in hava if i >= t0 and j <= t1] + [0.]))
    ucus = np.array(ucus + [0.] * (n_adim == 0))
    oran = float((ucus >= UCUS - 1e-9).mean())
    yer = temas.mean(0)
    T = len(c) * dt
    hiz = (c[-1, 4] - c[0, 4]) / T
    P = c[:, 10].mean()
    km = c[:, 12]
    hp = np.array([np.ptp(km[i:i + 200]) for i in range(0, len(km) - 200, 200)])
    v1 = max((c[i + 500, 4] - c[i, 4]) for i in range(0, len(c) - 500, 50)) if len(c) > 550 else hiz
    r |= dict(adim=n_adim, ucuslu_adim_orani=round(oran, 4), ucus_ort_ms=round(1e3 * ucus.mean(), 1),
              ucus_en_uzun_ms=round(1e3 * ucus.max(), 1), yerde_sol=round(yer[0], 4), yerde_sag=round(yer[1], 4),
              adim_frekansi_hz=round(n_adim / T, 2), hiz=round(hiz, 4), hiz_en_yuksek_1s=round(v1, 4), egim_tepe=round(a[:, 3].max(), 2),
              yon_sapma=round(float(np.abs(c[:, 7]).max()), 2), yanal_m=round(c[-1, 5], 3),
              tork_tepe=round(a[:, 8].max(), 3), eklem_hizi_tepe=round(c[:, 9].max(), 2),
              tepe_kuvvet_agirlik=round(float(np.percentile(c[:, :2].max(1), 99) / (M * G)), 2), guc_w=round(P, 2),
              tasima_maliyeti=round(P / (M * G * max(hiz, .01)), 2), km_salinim_mm=round(1e3 * float(np.median(hp)), 1))
    ortak = not dustu and r["egim_tepe"] <= 25 and hiz >= .20 and r["yon_sapma"] <= 30
    r["gercek_kosma"] = int(ortak and oran >= .9 and yer.max() < .5)
    r["ucussuz"] = int(ortak and oran < .1)
    return r


_sim = {}


def durumlar(sim, kume, tohum, adet):
    if kume == "yuruyus":
        return baslangiclar(sim, tohum)[:adet]
    rng = np.random.default_rng(tohum + 5000)
    c = []
    for _ in range(adet):
        sim.sifirla(); sim.yeni_kosu()
        sim.run(float(rng.uniform(.5, 2.5)))
        c.append(sim.kaydet())
    return c


def _is(g):
    model, kume, tohum, k, durum, komut = g
    if "s" not in _sim:
        _sim["s"] = sessiz(KosanRobot, model)
    s = _sim["s"]
    s.yukle(durum)
    s.yeni_kosu()
    s.kos(*komut)
    a, M = iz_al(s)
    return dict(kume=kume, tohum=tohum, baslangic=k, **degerlendir(a, M))


def kabul(model, komut=(None, None, None), kumeler=("yuruyus", "durus"), tohumlar=(881201, 881202), adet=27, isci=4):
    sim = sessiz(OrijinalRobot)
    g = [(model, ku, t, k, d, komut) for ku in kumeler for t in tohumlar for k, d in enumerate(durumlar(sim, ku, t, adet))]
    with Pool(isci) as p:
        return p.map(_is, g, chunksize=1)


def ozet(s):
    f = lambda k: np.mean([x[k] for x in s if x[k] is not None])
    return (f"önceki {sum(x['onceki_olcut'] for x in s)}/{len(s)}  gerçek koşma {sum(x['gercek_kosma'] for x in s)}/{len(s)}  "
            f"ayakta {sum(x['ayakta'] for x in s)}/{len(s)}  hız {f('hiz'):.3f}  uçuşlu adım {f('ucuslu_adim_orani'):.2f}  "
            f"uçuş {f('ucus_ort_ms'):.0f} ms  yerde {f('yerde_sol'):.2f}/{f('yerde_sag'):.2f}  eğim {f('egim_tepe'):.1f}  "
            f"adım {f('adim_frekansi_hz'):.1f} Hz  sapma {f('yon_sapma'):.0f}°")


def onceki(model, komut):
    """Eski koşma denemelerinin 0/4 aldığı ölçme fonksiyonu ve başlangıçlar, hiç değiştirilmeden."""
    sys_yol = [str(KOK / "deneyler")]
    import sys
    sys.path[:0] = sys_yol
    from hareketler import NORMAL, Profile, Yuruyus, measure

    class Kosan(KosmaKatmani, Yuruyus):
        yuruyor = property(lambda s: getattr(s, "_yuruyor", False), lambda s, v: s._ayarla(v))

        def _ayarla(self, v):
            self._yuruyor = v
            if v and hasattr(self, "aktor"):
                self.kos(*komut)
    s = []
    for w in (1.05, 1.25, 1.39, 1.53):
        sim = sessiz(Kosan, NORMAL)
        sim.kosma_yukle(model)
        s.append(measure("kosma", w, Profile(1., 0., 0.), simulator=sim))
    return s


def yaz(yol, s):
    yol.parent.mkdir(parents=True, exist_ok=True)
    with yol.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=s[0], lineterminator="\n")
        w.writeheader(); w.writerows(s)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", type=Path, default=VARSAYILAN)
    p.add_argument("--tohum", type=int, nargs="+", default=[881201, 881202])
    p.add_argument("--adet", type=int, default=27)
    p.add_argument("--komut", type=float, nargs=3, default=(None, None, None), metavar=("HIZ", "PERIYOT", "SALINIM"))
    p.add_argument("--onceki", action="store_true")
    p.add_argument("--cikti", type=Path)
    a = p.parse_args()
    if a.onceki:
        s = onceki(a.model, a.komut)
        print("eski ölçme kodu:", sum(x["kosma"] for x in s), "/ 4", [(x["ucus_ge_20ms"], round(x["hiz_m_s"], 3), round(x["egim_deg"], 1)) for x in s])
    else:
        s = kabul(a.model, a.komut, tohumlar=a.tohum, adet=a.adet)
        for ku in ("yuruyus", "durus"):
            print(ku, ozet([x for x in s if x["kume"] == ku]), flush=True)
    if a.cikti:
        yaz(a.cikti, s)


if __name__ == "__main__":
    main()
