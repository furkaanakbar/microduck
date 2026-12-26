"""Yürüyüş biçiminin ölçümü ve bağımsız doğrulama.

    python olcum.py --stil normal manken --tohum 880301 880302 --cikti ../sonuclar/stil/kabul.csv

Her koşu: hazır politikayla yürürken alınmış başlangıç durumu (27 farklı faz), 1,5 s durma, stile
geçiş, 12 s yürüyüş, 2,5 s duruş. Biçim ölçümleri geçişten 2 s sonra başlar. Temaslar 500 Hz okunur.
"""
import argparse
import csv
from pathlib import Path
import sys

import mujoco
import numpy as np

from kontrol import MODEL, StilRobot
from stiller import STILLER

KOK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(KOK / "deneyler"), str(KOK / "microduck-bitirme"), str(KOK / "subay-yuruyusu")]
from deney import DT, OrijinalRobot, baslangiclar, sessiz

DUR0, YURU, DUR1, ISIN = 1.5, 12., 2.5, 2.
ESKI = {"subay-eski": 1.04, "mizahi-eski": .91}


class Surucu:
    """Dört yürüyüşü aynı arayüzle sürer: baslat(durum), yuru(), dur(), adim(sn)."""

    def __init__(self, ad, model=None, kosul=None):
        self.ad, self.vx = ad, 0.
        self.kosul = kosul or {}
        if ad in STILLER:
            self.sim = sessiz(StilRobot, STILLER[ad], model)
        elif ad == "normal":
            self.sim = sessiz(OrijinalRobot)
        else:
            from hareketler import create
            self.sim = sessiz(create, "subay" if ad == "subay-eski" else "sener-sen")
        m = self.sim.mj.model
        self.kok = m.joint(self.sim.mj.floating_base_name).dofadr[0]
        k = self.kosul
        if k.get("surtunme"):
            m.geom_friction[m.geom("floor").id, 0] = k["surtunme"]
        if k.get("tork"):
            m.actuator_forcerange[:] = [-k["tork"], k["tork"]]
        if k.get("acik_cevrim"):
            self.sim.ogrenilmis = False

    def baslat(self, durum):
        OrijinalRobot.yukle(self.sim, durum)
        if self.ad in ESKI:
            self.sim.yuruyor, self.sim.onceki_komut = False, None
            self.sim.hava_suresi[:] = 0
            self.sim.head_offsets, self.sim.mj.phase_frequency_factor = None, 1.
        else:
            self.sim.yeni_kosu()
        self.vx = 0.

    def yuru(self):
        if self.ad in STILLER:
            self.sim.stil_ac()
            return
        self.vx = .15
        if self.ad in ESKI:
            self.sim.yuruyor, self.sim.mj.phase_frequency_factor = True, ESKI[self.ad]

    def dur(self):
        if self.ad in STILLER:
            self.sim.stil_kapat()
        else:
            self.vx = 0.
            if self.ad in ESKI:
                self.sim.yuruyor, self.sim.head_offsets, self.sim.mj.phase_frequency_factor = False, None, 1.

    def adim(self, sn=DT):
        self.sim.step(vx=self.vx, seconds=sn)


class Bicim:
    """500 Hz örneklerden biçim ölçüleri. Yanal eksen, ölçüm penceresindeki gerçek ilerleme yönüne diktir."""

    def __init__(self, sim):
        self.sim, m = sim, sim.mj.model
        self.m = m
        self.site = [m.site(f"{t}_foot").id for t in ("left", "right")]
        self.taban = [m.geom(f"{t}_foot_bottom_tpu").id for t in ("left", "right")]
        self.zemin = m.geom("floor").id
        self.kose = []
        for g in self.taban:
            k = m.geom_dataid[g]
            self.kose.append(m.mesh_vert[m.mesh_vertadr[k]:m.mesh_vertadr[k] + m.mesh_vertnum[k]])
        self.kalca = [m.joint(f"{t}_hip_pitch").id for t in ("left", "right")]
        self.adlar = list(sim.mj.actuator_names)
        self.qa = m.jnt_qposadr[m.actuator_trnid[:, 0]]
        self.govde = m.body("trunk_assembly").id
        self.x = []

    def oku(self):
        d = self.sim.mj.data
        sol = sag = carp = False
        for c in d.contact[:d.ncon]:
            cift = (c.geom1, c.geom2)
            if self.zemin in cift:
                sol |= self.taban[0] in cift
                sag |= self.taban[1] in cift
            else:
                carp = True
        o = self.sim.olcum()
        yuk = [float((d.geom_xpos[g][2] + self.kose[i] @ d.geom_xmat[g].reshape(3, 3)[2]).min()) for i, g in enumerate(self.taban)]
        bas = d.xmat[self.m.body("head_assembly").id].reshape(3, 3)
        self.x.append(np.r_[d.xpos[self.govde], d.site_xpos[self.site[0]], d.site_xpos[self.site[1]], yuk, sol, sag, carp,
                            o["roll"], o["pitch"], np.degrees(self.sim.yaw_total), o["egim"], np.degrees(d.qpos[self.qa]),
                            d.actuator_force, d.xanchor[self.kalca[0]], d.xanchor[self.kalca[1]]])

    def ozet(self, bas_s, dt):
        a = np.asarray(self.x)[round(bas_s / dt):]
        g, F, D = a[:, :3], (a[:, 3:6], a[:, 6:9]), dict
        yol = g[-1, :2] - g[0, :2]
        T = len(a) * dt
        e = yol / max(np.linalg.norm(yol), 1e-9)
        n = np.array([-e[1], e[0]])
        temas = a[:, 11:13].astype(bool)
        q, tork = a[:, 18:32], a[:, 32:46]
        def basma(i):
            """Ayağın en az 60 ms havada kaldıktan sonra yere basma anları (temas titremesi adım sayılmaz)."""
            t, k = temas[:, i], round(.06 / dt)
            r, son = [], 0
            for j in range(1, len(t)):
                if t[j] and not t[j - 1] and j - son >= k:
                    r.append(j)
                if t[j]:
                    son = j
            return r
        b = [basma(0), basma(1)]
        sira = sorted([(j, 0) for j in b[0]] + [(j, 1) for j in b[1]])
        # aynı ayağın üst üste basması yeni adım değildir; ayrıca raporlanır
        yeni = sum(i != i2 for (_, i), (_, i2) in zip(sira[1:], sira)) + bool(sira)
        acik, boy = [], []
        for (j, i), (_, i2) in zip(sira[1:], sira):
            if i == i2:
                continue
            f = F[i][j, :2] - F[1 - i][j, :2]          # basan ayak ile yerdeki ayak
            acik.append((f @ n) * (1 if i == 0 else -1))
            boy.append(f @ e)
        sal = lambda x: float(np.percentile(x, 97.5) - np.percentile(x, 2.5))
        yaw = a[:, 16] - np.polyval(np.polyfit(np.arange(len(a)), a[:, 16], 1), np.arange(len(a)))
        yanal = (g[:, :2] - g[0, :2]) @ n
        yanal = yanal - np.polyval(np.polyfit(np.arange(len(a)), yanal, 3), np.arange(len(a)))
        ij = {k: i for i, k in enumerate(self.adlar)}
        ko = (a[:, 46:49], a[:, 49:52])
        uz = [((F[i][:, :2] - ko[i][:, :2]) @ e)[~temas[:, i]] for i in range(2)]
        ort = lambda v: float(np.mean(v)) if len(v) else np.nan
        diz = [q[:, ij[f"{t}_knee"]][~temas[:, i]] for i, t in enumerate(("left", "right"))]
        return dict(hiz_m_s=float(np.linalg.norm(yol) / T), aciklik_cm=100 * ort(acik),
                    aciklik_ss_cm=100 * float(np.std(acik)) if acik else np.nan, adim_boyu_cm=100 * ort(boy),
                    adim_sikligi_Hz=yeni / T, ikinci_basma_orani=1 - yeni / max(len(sira), 1), destek_orani=float(temas.mean()),
                    cift_destek=float(temas.all(1).mean()), ucus=float((~temas.any(1)).mean()),
                    ayak_kalkma_mm=1000 * ort([np.percentile(a[:, 9 + i], 98) for i in range(2)]),
                    ileri_uzanma_cm=100 * ort([np.percentile(u, 97.5) if len(u) else np.nan for u in uz]),
                    govde_yukseklik_cm=100 * float(g[:, 2].mean()), govde_yatma_aralik_deg=sal(a[:, 14]),
                    govde_donme_aralik_deg=sal(yaw), govde_on_egim_deg=float(a[:, 15].mean()), yanal_salinim_cm=100 * sal(yanal),
                    egim_tepe_deg=float(a[:, 17].max()),
                    kalca_yan_aralik_deg=ort([sal(q[:, ij[f"{t}_hip_roll"]]) for t in ("left", "right")]),
                    kalca_donme_aralik_deg=ort([sal(q[:, ij[f"{t}_hip_yaw"]]) for t in ("left", "right")]),
                    kalca_on_aralik_deg=ort([sal(q[:, ij[f"{t}_hip_pitch"]]) for t in ("left", "right")]),
                    diz_en_duz_deg=ort([np.percentile(z, 2.5) if len(z) else np.nan for z in diz]),
                    diz_ort_deg=ort([q[:, ij[f"{t}_knee"]].mean() for t in ("left", "right")]),
                    bas_on_aralik_deg=sal(q[:, ij["neck_pitch"]] - q[:, ij["head_pitch"]]),
                    bas_donme_aralik_deg=sal(q[:, ij["head_yaw"]]), bas_yatma_aralik_deg=sal(q[:, ij["head_roll"]]),
                    tork_tepe_Nm=float(abs(tork).max()), tork_rms_Nm=float(np.sqrt((tork ** 2).mean())),
                    ayak_ayaga_carpma=float(a[:, 13].mean()), yon_sapma_deg=float(a[-1, 16] - a[0, 16]))


def dustu(sim):
    return sim.pose()[2] < .10 or sim.olcum()["egim"] >= 60


def kosu(sur, durum, yuru=YURU, iz=None):
    """Tek koşu: ayakta kalma, biçim ölçüleri ve duruşa dönüş."""
    sur.baslat(durum)
    for _ in range(round(DUR0 / DT)):
        sur.adim()
    sur.yuru()
    b, dt = Bicim(sur.sim), sur.sim.mj.sim_dt
    alt = round(DT / dt)
    r = dict(stil=sur.ad, ayakta=1, durdu=0, sure_s=yuru)
    F, d = sur.kosul.get("kuvvet") or 0., sur.sim.mj.data
    gid = sur.sim.mj.model.body("trunk_assembly").id
    for i in range(round(yuru / DT) * alt):
        if F and i == round(5. / dt):          # itme: 5. saniyede, 1 s, gövde kütle merkezine, sağa
            y = sur.sim._yaw()
            d.xfrc_applied[gid, :2] = F * np.sin(y), -F * np.cos(y)
        elif F and i == round(6. / dt):
            d.xfrc_applied[gid] = 0
        sur.adim(dt)
        b.oku()
        if dustu(sur.sim):
            d.xfrc_applied[gid] = 0
            return r | dict(ayakta=0, sure_s=round((i + 1) * dt, 3)), b
    r |= b.ozet(ISIN, dt)
    sur.dur()
    son = []
    for i in range(round(DUR1 / DT)):
        sur.adim()
        son.append((sur.sim.olcum()["egim"], np.linalg.norm(sur.sim.mj.data.qvel[sur.kok:sur.kok + 2])))
        if dustu(sur.sim):
            return r, b
    son = np.asarray(son)[-25:]
    r["durdu"] = int(son[:, 0].max() < 10.5 and son[:, 1].mean() < .06)
    return r, b


def _is(gorev):
    ad, model, tohum, bas, son, kosul = gorev
    sur = Surucu(ad, model, kosul)
    dur = baslangiclar(sessiz(OrijinalRobot), tohum)[bas:son]
    return [kosu(sur, d)[0] | dict(tohum=tohum, kosu=bas + i, **kosul) for i, d in enumerate(dur)]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--stil", nargs="+", default=["normal", *STILLER], choices=["normal", *STILLER, *ESKI])
    p.add_argument("--model", type=Path, help="tek stil için denenecek ağırlık dosyası")
    p.add_argument("--tohum", type=int, nargs="+", default=[880301, 880302])
    p.add_argument("--adet", type=int, default=27)
    p.add_argument("--is", dest="isp", type=int, default=4)
    p.add_argument("--cikti", type=Path)
    p.add_argument("--surtunme", type=float, help="zemin sürtünmesi (varsayılan 0,6)")
    p.add_argument("--tork", type=float, help="motor tork sınırı, N·m (varsayılan 3,23)")
    p.add_argument("--kuvvet", type=float, help="yürürken sağa 1 s itme, N")
    p.add_argument("--acik-cevrim", action="store_true", help="stil politikası kapalı, yalnızca referans hareket")
    a = p.parse_args()
    from multiprocessing import get_context
    kosul = {k: v for k in ("surtunme", "tork", "kuvvet", "acik_cevrim") if (v := getattr(a, k))}
    gorev = [(s, a.model, t, i, min(i + 7, a.adet), kosul) for s in a.stil for t in a.tohum for i in range(0, a.adet, 7)]
    with get_context("spawn").Pool(a.isp) as h:
        satir = [r for g in h.imap(_is, gorev) for r in g]
    alan = list(dict.fromkeys(k for r in satir for k in r))
    if a.cikti:
        a.cikti.parent.mkdir(parents=True, exist_ok=True)
        with a.cikti.open("w", newline="") as f:
            w = csv.DictWriter(f, alan)
            w.writeheader()
            w.writerows({k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()} for r in satir)
    print("ayakta / duruşa döndü:", {s: f"{sum(r['ayakta'] for r in satir if r['stil'] == s)} / {sum(r['durdu'] for r in satir if r['stil'] == s)} / "
                                      f"{sum(r['stil'] == s for r in satir)}" for s in a.stil})
    for k in alan:
        if k not in ("stil", "ayakta", "durdu", "tohum", "kosu", "sure_s", *kosul):
            print(f"{k:26s}", *(f"{np.nanmean([r.get(k, np.nan) for r in satir if r['stil'] == s]):10.2f}" for s in a.stil))


if __name__ == "__main__":
    main()
