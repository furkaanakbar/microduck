"""İki kontrol sistemi için ortak itme deneyi, başlangıç durumları ve başarı ölçütleri.

Yön, kuvvetin gittiği taraftır. Bütün başlangıç durumları orijinal robotla üretilir ve
iki robota aynen yüklenir; itmeden önce her robot 2 s kendi denetimiyle yürür.
"""
import contextlib
import io
from pathlib import Path
import sys

import numpy as np

KOK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(KOK), str(KOK / "itme-toparlama")]
from microduck_4N_toparlanma import Toparlanma

DT = .02
YONLER = {"on": (1., 0.), "arka": (-1., 0.), "sol": (0., 1.), "sag": (0., -1.)}
VX = .15
ON_YURUYUS, ITME, TOPARLANMA, DEVAM = 2., 1., 3., 3.
# Düşme ve kararlılık eşikleri önceki deneylerle (deneyler/toparlanma.py) aynıdır.
MIN_YUKSEKLIK, DUSME_EGIM = .10, 60.
KARARLI_EGIM, KARARLI_YANAL = 10.5, .08
HIZ_ARALIGI = (.06, .24)
# "govde": gövdenin (trunk_assembly) kütle merkezi.
# "eski": önceki deneylerin noktası. "base" gövdesinin kütlesi yok, atalet noktası
# robotun 22 cm üstünde tanımlı; kuvvet fiilen baş hizasından uygulanır.
NOKTALAR = {"govde": "trunk_assembly", "eski": "base"}


class OrijinalRobot(Toparlanma):
    """Robot A: hazır ONNX politikası, ek denge katmanı yok."""

    ad = "orijinal"

    def yeni_kosu(self):
        """Koşuya özgü denetleyici belleğini sıfırlar."""


def sessiz(sinif, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return sinif(*args, **kwargs)


def baslangiclar(sim, tohum, adet=27, vx=VX):
    """27 farklı yürüyüş fazından, rastgele adım sayısı ve alt adım kaymasıyla durumlar."""
    rng = np.random.default_rng(tohum)
    periyot = int(sim.mj.PRM.nb_steps_in_period)
    sim.sifirla()
    sim.yeni_kosu()
    sim.run(1.)
    ilk = sim.kaydet()
    durumlar = []
    for faz in np.resize(rng.permutation(periyot), adet):
        sim.yukle(ilk)
        n = periyot * int(rng.integers(5, 13)) + int(faz)
        sim.step(vx=vx, seconds=n * DT + float(rng.choice([.002, .006, .010, .014, .018])))
        durumlar.append(sim.kaydet())
    return durumlar


def kararli(pencere, vx):
    hiz = pencere[:, 1].mean()
    uygun = abs(hiz) <= .06 if vx == 0 else HIZ_ARALIGI[0] <= hiz <= HIZ_ARALIGI[1]
    return bool(pencere[:, 0].max() <= KARARLI_EGIM
                and abs(pencere[:, 2]).mean() <= KARARLI_YANAL and uygun)


class Kosu:
    """Tek itme koşusu. `ilerle()` bir kontrol adımı (0,02 s) ilerletir, `sonuc()` ölçütleri verir."""

    def __init__(self, sim, durum, yon, kuvvet, nokta="govde", vx=VX, sure=ITME, devam=DEVAM):
        sim.yukle(durum)
        sim.yeni_kosu()
        m, d = sim.mj.model, sim.mj.data
        self.sim, self.vx, self.kuvvet = sim, vx, kuvvet
        self.uygulanan_govde = m.body(NOKTALAR[nokta]).id
        self.kok = m.joint(sim.mj.floating_base_name).dofadr[0]
        self.vadr = m.jnt_dofadr[m.actuator_trnid[:, 0]]
        self.eksen = np.stack(sim.eksenler())
        self.F = np.asarray(YONLER[yon] if isinstance(yon, str) else yon) @ self.eksen * kuvvet
        self.n0, self.n1 = round(ON_YURUYUS / DT), round((ON_YURUYUS + sure) / DT)
        self.n2 = self.n1 + round(TOPARLANMA / DT)
        self.n3 = self.n2 + round(devam / DT)
        self.i, self.dustu, self.dusme_adimi, self.olcum = 0, False, None, []
        self.yaw0, self.k0 = sim.yaw_total, d.xpos[sim.govde].copy()
        self.onceki = d.ctrl.copy()
        self.aktif_F = np.zeros(3)
        self.hedef_hizi = self.eklem_hizi = self.tork = 0.

    @property
    def t(self):
        """İtmenin başlangıcına göre zaman (s)."""
        return self.i * DT - ON_YURUYUS

    @property
    def itme(self):
        return self.kuvvet > 0 and self.n0 <= self.i < self.n1

    @property
    def bitti(self):
        return self.i >= self.n3

    def ilerle(self, bol=1, ara=None):
        sim, d = self.sim, self.sim.mj.data
        if self.i == self.n0:
            self.yaw0, self.k0 = sim.yaw_total, d.xpos[sim.govde].copy()
        d.xfrc_applied[:] = 0.
        self.aktif_F = self.F if self.itme else np.zeros(3)
        d.xfrc_applied[self.uygulanan_govde, :3] = self.aktif_F
        for _ in range(bol):      # bol > 1 yalnızca yavaş çekim için ara kare verir
            sim.step(vx=self.vx, seconds=DT / bol)
            if ara:
                ara()
        d.xfrc_applied[:] = 0.
        self.i += 1
        if self.dustu:
            return
        egim = float(np.degrees(np.arccos(np.clip(d.xmat[sim.govde, 8], -1, 1))))
        z = float(d.qpos[sim._qadr + 2])
        self.olcum.append((egim, *(self.eksen @ d.qvel[self.kok:self.kok + 3]),
                           *(self.eksen @ (d.xpos[sim.govde] - self.k0)), z))
        self.hedef_hizi = max(self.hedef_hizi, float(abs(d.ctrl - self.onceki).max()) / DT)
        self.onceki = d.ctrl.copy()
        self.eklem_hizi = max(self.eklem_hizi, float(abs(d.qvel[self.vadr]).max()))
        self.tork = max(self.tork, float(abs(d.actuator_force).max()))
        if z < MIN_YUKSEKLIK or egim >= DUSME_EGIM:
            self.dustu, self.dusme_adimi = True, self.i

    def sonuc(self):
        a, w = np.asarray(self.olcum), round(1. / DT)
        ayakta3 = len(a) >= self.n2 and (self.dusme_adimi or self.n2 + 1) > self.n2
        topar = ayakta3 and kararli(a[self.n2 - w:self.n2], self.vx)
        sure_t = None
        if topar:
            bayrak = [kararli(a[j - w:j], self.vx) for j in range(self.n1 + w, self.n2 + 1)]
            kotu = max((j for j, b in enumerate(bayrak) if not b), default=-1)
            # Kararlı kalan ilk 1 s'lik pencerenin bittiği an, itme sonundan itibaren.
            sure_t = round(1. + (kotu + 1) * DT, 2)
        son = a[-w:]
        surdu = topar and not self.dustu and len(a) == self.n3 and kararli(son, self.vx)
        return dict(ayakta=int(not self.dustu), toparlandi=int(topar), basari=int(surdu),
                    toparlanma_s=sure_t, gozlem_s=round(len(a) * DT, 2),
                    dusme_s=None if not self.dustu else round(self.dusme_adimi * DT - ON_YURUYUS, 2),
                    tepe_egim_deg=round(float(a[self.n0:, 0].max()), 2) if len(a) > self.n0 else None,
                    son_hiz_m_s=round(float(son[:, 1].mean()), 4), yanal_sapma_m=round(float(a[-1, 4]), 4),
                    yon_sapma_deg=round(float(np.degrees(self.sim.yaw_total - self.yaw0)), 2),
                    tork_tepe_Nm=round(self.tork, 3), hedef_hizi_tepe=round(self.hedef_hizi, 3),
                    eklem_hizi_tepe=round(self.eklem_hizi, 3))


def kosu(sim, durum, yon, kuvvet, nokta="govde", vx=VX, **kw):
    k = Kosu(sim, durum, yon, kuvvet, nokta, vx, **kw)
    while not (k.bitti or k.dustu):
        k.ilerle()
    return k.sonuc()
