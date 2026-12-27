"""Artık (residual) denge politikasının PPO ile eğitimi.

Hazır ONNX politikası dondurulur. Üzerine, yalnızca robotta ölçülebilen büyüklükleri gören
küçük bir ağ eklenir; bu ağ 10 bacak motorunun hedefine düzeltme ekler. Yanında, aynı
gözlemden dış kuvveti ve gövde hızını kestiren bir gözleyici ağ denetimli öğrenilir.
Kuvvet üst sınırı, yön ve uygulama noktası başına başarıya göre kendiliğinden artar.
"""
import argparse
import json
from pathlib import Path
import time

import numpy as np
import torch
from torch import nn

from ortam import BACAK, DT, GECIKME, KARE, Fizik, onnx_katmanlari

GOZLEM = KARE * (1 + len(GECIKME)) + 36
OLCEK, SINIR = .5, 3.   # artık eylem: 1 birim = 0,5 ONNX eylem birimi (0,125 rad)
HIZ_ORANI = .65         # hazır politikanın komuta göre gerçekleştirdiği ileri hız oranı
YON4 = np.array([[1., 0.], [-1., 0.], [0., 1.], [0., -1.]])
KAPI_AC, KAPI_KAPA, KAPI_BEKLE = .7, .4, 50   # N, N, kontrol adımı


def agla(giris, cikis, katman, kazanc=.01):
    b, n = [], giris
    for k in katman:
        b += [nn.Linear(n, k), nn.ELU()]
        nn.init.orthogonal_(b[-2].weight, 2 ** .5)
        nn.init.zeros_(b[-2].bias)
        n = k
    b.append(nn.Linear(n, cikis))
    nn.init.orthogonal_(b[-1].weight, kazanc)
    nn.init.zeros_(b[-1].bias)
    return nn.Sequential(*b)


class Ajan(nn.Module):
    def __init__(self, ayricalik=9):
        super().__init__()
        self.gozleyici = agla(GOZLEM, 4, (128, 64))
        self.aktor = agla(GOZLEM + 4, 10, (256, 128, 128))
        self.kritik = agla(GOZLEM + ayricalik, 1, (256, 128, 128), 1.)
        self.logstd = nn.Parameter(torch.full((10,), -.7))

    def ortalama(self, x):
        with torch.no_grad():
            k = self.gozleyici(x)
        return self.aktor(torch.cat((x, k), -1)), k


class Baz(nn.Module):
    """Hazır ONNX politikasının birebir toplu kopyası (dondurulmuş)."""

    def __init__(self):
        super().__init__()
        ort, carpan, katman = onnx_katmanlari()
        t = lambda a: torch.tensor(np.array(a), dtype=torch.float32)
        self.ort, self.carpan, self.k = t(ort), t(carpan), [(t(w), t(b)) for w, b in katman]

    def forward(self, x):
        x = (x - self.ort) * self.carpan
        for w, b in self.k[:-1]:
            x = nn.functional.silu(x @ w + b)
        w, b = self.k[-1]
        return torch.tanh((x @ w + b)[..., :14])


class Ortam:
    kuvvet_alt = .35     # koşunun kuvveti, sınırın en az bu oranı kadardır

    def __init__(self, n, tohum, kapi=False, rastgele=True, dogallik=.1):
        self.f, self.n, self.kapi = Fizik(n), n, kapi
        self.rng = np.random.default_rng(tohum)
        self.baz = Baz()
        self.dogallik = dogallik   # itme yokken hazır yürüyüşten sapmanın cezası
        m = self.f.m
        self.vars = self.f.sim.mj.default_actuator.copy()
        self.lo, self.hi = m.actuator_ctrlrange.T
        self.nokta_id = np.array([m.body("trunk_assembly").id, m.body("base").id])
        self.a1, self.a2, self.a3 = (np.zeros((n, 14)) for _ in range(3))
        self.hedef = np.tile(self.vars, (n, 1))
        self.faz = np.zeros(n)
        self.komut = np.zeros((n, 3))
        self.yaw_onceki, self.yaw, self.yaw_ref = np.zeros(n), np.zeros(n), np.zeros(n)
        self.gecmis = np.zeros((n, max(GECIKME) + 1, KARE))
        self.F = np.zeros((n, 2))
        self.tazele = np.ones(n, bool)
        self.art_onceki = np.zeros((n, 10))
        self.vf = np.zeros((n, 2))
        self.kapi_acik, self.kapi_kalan = np.zeros(n), np.zeros(n)
        self.t = np.zeros(n, int)
        self.fmax = np.array([[2.5, 1.2], [2., 1.], [4.5, 2.6], [4.5, 2.6]])   # yön × nokta
        self.oran = np.full((4, 2), .5)
        self.surtunme = np.full(n, .6)
        if rastgele:
            for i in range(n // 2, n):
                self.surtunme[i] = self.rng.uniform(.45, .9)
                f = self.f
                f.degistir(i, self.surtunme[i], self.rng.uniform(.92, 1.08, m.nu))
        self.gurultu = .7 if rastgele else 0.
        self._banka()

    # --- türetilen eğitimlerin değiştirebildiği noktalar --------------------------
    def suz(self, artik):
        return artik

    def ek_odul(self, artik, sakin, aktif):
        """(ek ödül, ihlal nedeniyle biten koşular)"""
        return 0., np.zeros(self.n, bool)

    def hucre_sec(self, n, k):
        """İtme yönü (n=4) ya da uygulama noktası (n=2) seçimi."""
        return self.rng.integers(n, size=k)

    def bicim_uygun(self):
        return np.ones(self.n, bool)

    # --- hazır politika ---------------------------------------------------------
    def olc(self):
        f = self.f
        R = f.govde[:, :9].reshape(-1, 3, 3)
        self.yercekimi = R[:, 2, :]
        yaw = np.arctan2(R[:, 1, 0], R[:, 0, 0])
        self.yaw += (yaw - self.yaw_onceki + np.pi) % (2 * np.pi) - np.pi
        self.yaw_onceki = yaw
        self.gyro, self.ivme = f.sensor[:, :3], f.sensor[:, 6:9]
        c, s = np.cos(yaw), np.sin(yaw)
        v = f.qvel[:, :3]
        self.v = np.stack((c * v[:, 0] + s * v[:, 1], -s * v[:, 0] + c * v[:, 1]), 1)
        self.egim = np.degrees(np.arccos(np.clip(R[:, 2, 2], -1, 1)))
        self.q, self.qd = f.qpos[:, 7:] - self.vars, f.qvel[:, 6:]

    def baz_eylem(self):
        self.faz = (self.faz + 1) % 27
        self.fz = np.stack((np.cos(self.faz / 27 * 2 * np.pi), np.sin(self.faz / 27 * 2 * np.pi)), 1)
        x = np.concatenate((self.gyro, self.ivme + [1.3, 0, 0], self.komut, np.zeros((self.n, 4)), self.q,
                            .05 * self.qd, self.a1, self.a2, self.a3, self.hedef, self.f.temas, self.fz), 1)
        with torch.no_grad():
            return self.baz(torch.from_numpy(x.astype(np.float32))).numpy().astype(np.float64)

    def uygula(self, eylem):
        self.a3, self.a2, self.a1 = self.a2, self.a1, eylem
        self.hedef = np.clip(self.vars + .25 * eylem, self.hedef - 5.24 * DT, self.hedef + 5.24 * DT)

    def _banka(self):
        """Hazır politikanın gerçek yürüyüşünden başlangıç durumları."""
        ev = self.f.sim.kaydet()[0]
        self.banka = []
        for i in range(self.n):
            self.f.durum_ver(i, ev)
            u = self.rng.random()
            self.komut[i] = ((.15, 0, 0) if u < .75 else (0, 0, 0) if u < .85 else
                             self.rng.uniform((-.1, -.1, -.5), (.15, .1, .5)))
        komut = self.komut.copy()
        self.komut[:] = 0
        for t in range(400):
            if t == 50:
                self.komut = komut.copy()
            self.f.adim(self.hedef, np.zeros((self.n, 4)))
            self.olc()
            self.uygula(self.baz_eylem())
            if t >= 150 and t % 60 == 0 or t == 399:
                for i in np.flatnonzero(self.egim < 15):
                    self.banka.append((self.f.durum_al(i), self.a1[i].copy(), self.a2[i].copy(), self.a3[i].copy(),
                                       self.hedef[i].copy(), self.faz[i], self.komut[i].copy(), self.yaw_onceki[i]))
            if t == 399:
                k = komut[:, 0] == .15
                print("baz ileri hız", self.v[k, 0].mean().round(3), "banka", len(self.banka), flush=True)

    def sifirla(self, idx):
        for i in idx:
            s, a1, a2, a3, h, faz, komut, yaw = self.banka[self.rng.integers(len(self.banka))]
            self.f.durum_ver(i, s)
            self.a1[i], self.a2[i], self.a3[i], self.hedef[i], self.faz[i] = a1, a2, a3, h, faz
            self.komut[i], self.yaw_onceki[i], self.yaw[i], self.yaw_ref[i] = komut, yaw, 0., 0.
        k = len(idx)
        r = self.rng
        self.t[idx] = 0
        self.art_onceki[idx] = 0
        self.vf[idx] = self.komut[idx, :2] * [HIZ_ORANI, 1]
        self.kapi_acik[idx] = self.kapi_kalan[idx] = 0
        self.tazele[idx] = True
        for ad, v in dict(
                bas=r.integers(5, 70, k), sure=np.where(r.random(k) < .8, 50, r.integers(10, 70, k)),
                hucre_y=self.hucre_sec(4, k), hucre_n=self.hucre_sec(2, k)).items():
            if not hasattr(self, ad):
                setattr(self, ad, np.zeros(self.n, int))
            getattr(self, ad)[idx] = v
        kuvvet = self.fmax[self.hucre_y[idx], self.hucre_n[idx]] * r.uniform(self.kuvvet_alt, 1., k)
        yon = YON4[self.hucre_y[idx]].copy()
        egik = r.random(k) < .3
        aci = r.uniform(-np.pi / 4, np.pi / 4, k) * egik
        c, s = np.cos(aci), np.sin(aci)
        yon = np.stack((c * yon[:, 0] - s * yon[:, 1], s * yon[:, 0] + c * yon[:, 1]), 1)
        kuvvet[r.random(k) < .1] = 0.
        if not hasattr(self, "itme"):
            self.itme, self.guc = np.zeros((self.n, 2)), np.zeros(self.n)
        yaw = self.yaw_onceki[idx]
        c, s = np.cos(yaw), np.sin(yaw)
        self.itme[idx] = np.stack((c * yon[:, 0] - s * yon[:, 1], s * yon[:, 0] + c * yon[:, 1]), 1) * kuvvet[:, None]
        self.guc[idx] = kuvvet

    def yenile(self, idx):
        """Sıfırlanan robotların ölçüm tamponlarını yüklenen durumdan doldurur."""
        self.f.oku(idx)
        self.olc()
        self.yaw[idx] = 0.
        self.F[idx] = 0.

    def gozlem(self):
        g = self.gurultu
        r = lambda a, s: a + g * s * self.rng.standard_normal(a.shape) if g else a
        kare = np.concatenate((.5 * r(self.gyro, .05), 3 * r(self.yercekimi, .01), .1 * r(self.ivme, .3),
                               self.f.temas, 2 * r(self.q[:, BACAK], .01)), 1)
        self.gecmis = np.roll(self.gecmis, 1, axis=1)
        self.gecmis[:, 0] = kare
        self.gecmis[self.tazele] = kare[self.tazele][:, None]
        self.tazele[:] = False
        self.b = self.baz_eylem()
        if self.kapi:   # kapı kapalıyken yön referansı yürüyüş çevrimi boyunca süzülür
            self.yaw_ref += DT / .54 * (self.yaw - self.yaw_ref) * (self.kapi_kalan == 0)
        yaw_h = np.clip(self.yaw - self.yaw_ref, -1.5, 1.5)
        x = np.concatenate((self.gecmis[:, [0, *GECIKME]].reshape(self.n, -1), .1 * r(self.qd[:, BACAK], .3),
                            self.b[:, BACAK], 2 * (self.hedef - self.vars)[:, BACAK], self.fz,
                            self.komut * [6.67, 5, 1], 2 * yaw_h[:, None]), 1)
        c, s = np.cos(self.yaw_onceki), np.sin(self.yaw_onceki)
        Fy = np.stack((c * self.F[:, 0] + s * self.F[:, 1], -s * self.F[:, 0] + c * self.F[:, 1]), 1)
        self.gercek = np.concatenate((Fy / 4, 3 * self.v), 1)
        ayr = np.concatenate((self.gercek, 3 * self.vf, self.hucre_n[:, None], 5 * (self.f.qpos[:, 2:3] - .16),
                              self.surtunme[:, None]), 1)
        return np.clip(x, -8, 8).astype(np.float32), np.clip(ayr, -8, 8).astype(np.float32)

    def kapi_guncelle(self, kestirim):
        """Kestirilen kuvvet eşiği aşınca düzeltmeyi açar; sakin kalınca yumuşak kapatır."""
        F = 4 * np.linalg.norm(kestirim[:, :2], axis=1)
        ac = F > KAPI_AC
        self.kapi_kalan = np.where(ac | ((F > KAPI_KAPA) & (self.kapi_kalan > 0)), KAPI_BEKLE,
                                   np.maximum(0, self.kapi_kalan - 1))
        self.kapi_acik += np.clip((self.kapi_kalan > 0) - self.kapi_acik, -.04, .5)

    def adim(self, artik, kestirim):
        artik = self.suz(np.clip(artik * OLCEK, -SINIR, SINIR))
        if self.kapi:
            self.kapi_guncelle(kestirim)
            artik = artik * self.kapi_acik[:, None]
        e = self.b.copy()
        e[:, BACAK] += artik
        self.uygula(e)
        self.t += 1
        aktif = (self.t > self.bas) & (self.t <= self.bas + self.sure)
        self.F = self.itme * aktif[:, None]
        self.f.adim(self.hedef, np.concatenate((self.nokta_id[self.hucre_n][:, None], self.F,
                                                np.zeros((self.n, 1))), 1))
        self.yaw_ref += self.komut[:, 2] * DT
        self.olc()
        # itme anındaki yöne göre süzülmüş hız
        yh = self.yaw - self.yaw_ref
        c, s = np.cos(yh), np.sin(yh)
        vr = np.stack((c * self.v[:, 0] - s * self.v[:, 1], s * self.v[:, 0] + c * self.v[:, 1]), 1)
        self.vf += (vr - self.vf) / 20
        dustu = (self.f.qpos[:, 2] < .11) | (self.egim > 50)
        sakin = (self.t < self.bas) | (self.t > self.bas + self.sure + 75) | (self.guc == 0)
        ev = ((self.vf - self.komut[:, :2] * [HIZ_ORANI, 1]) ** 2).sum(1)
        odul = (.5 + np.exp(-ev / np.where(aktif, .008, .003)) + np.exp(-(self.egim / 11) ** 2) + .5 * np.exp(-(yh / .35) ** 2)
                - .3 * np.minimum(np.abs(vr[:, 1]) / .15, 3) * ~aktif
                - (.02 + self.dogallik * sakin) * (artik ** 2).mean(1) - .10 * ((artik - self.art_onceki) ** 2).mean(1)
                - .02 * (self.f.tork ** 2).mean(1))
        ek, ihlal = self.ek_odul(artik, sakin, aktif)
        dustu = dustu | ihlal
        odul = (odul + ek) * .1 - 2. * dustu
        self.art_onceki = artik
        bitti = self.t >= self.bas + self.sure + 190
        son = dustu | bitti
        zorlu = son & (self.guc > .85 * self.fmax[self.hucre_y, self.hucre_n]) & (self.sure >= 50)
        iyi = bitti & ~dustu & (np.linalg.norm(self.vf - self.komut[:, :2] * [HIZ_ORANI, 1], axis=1) < .07) & self.bicim_uygun()
        for i in np.flatnonzero(zorlu):
            y, k = self.hucre_y[i], self.hucre_n[i]
            self.oran[y, k] += .04 * (iyi[i] - self.oran[y, k])
            if self.oran[y, k] > .8:
                self.fmax[y, k] *= 1.03
                self.oran[y, k] = .65
            elif self.oran[y, k] < .3:
                self.fmax[y, k] = max(.8, self.fmax[y, k] - .1)
                self.oran[y, k] = .45
        return odul.astype(np.float32), dustu, bitti & ~dustu


def kaydet(yol, ajan, ek):
    yol.parent.mkdir(parents=True, exist_ok=True)
    d = {f"{ad}.{i}.{k}": getattr(kat, k).detach().numpy() for ad in ("gozleyici", "aktor")
         for i, kat in enumerate(x for x in getattr(ajan, ad) if isinstance(x, nn.Linear)) for k in ("weight", "bias")}
    np.savez_compressed(yol, **d, ayar=json.dumps(ek))


def main(ortam=Ortam, secenekler=lambda p: None, kur=lambda a: {}):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--n", type=int, default=768)
    p.add_argument("--ufuk", type=int, default=24)
    p.add_argument("--dakika", type=float, default=30)
    p.add_argument("--tohum", type=int, default=5101)
    p.add_argument("--kapi", action="store_true", help="düzeltme yalnızca itme algılanınca etkin")
    p.add_argument("--entropi", type=float, default=.002, help="keşif ödülü; son aşamada 0")
    p.add_argument("--dogallik", type=float, default=.1, help="itme yokken düzeltme cezası")
    p.add_argument("--kuvvet-orani", type=float, default=1., help="devam ederken kuvvet sınırlarını ölçekler")
    p.add_argument("--std", type=float, help="devam ederken keşif gürültüsünü bu değere ayarlar")
    p.add_argument("--devam", type=Path)
    p.add_argument("--cikti", type=Path, required=True)
    secenekler(p)
    a = p.parse_args()
    ek = kur(a)
    torch.manual_seed(a.tohum)
    o = ortam(a.n, a.tohum, a.kapi, dogallik=a.dogallik, **ek)
    ajan = Ajan()
    opt = torch.optim.Adam(ajan.parameters(), 1e-3)
    lr, adim, gecen0 = 1e-3, 0, 0.
    if a.devam:
        k = torch.load(a.devam, weights_only=False)
        ajan.load_state_dict(k["ajan"]); opt.load_state_dict(k["opt"])
        o.fmax, adim, lr, gecen0 = k["fmax"] * a.kuvvet_orani, k["adim"], k["lr"], k["gecen"]
    if a.std:
        ajan.logstd.data.fill_(np.log(a.std))
    a.cikti.mkdir(parents=True, exist_ok=True)
    o.sifirla(np.arange(a.n))
    o.yenile(np.arange(a.n))
    x, ayr = o.gozlem()
    t0 = time.time(); son_kayit = t0; tur = 0
    ort = lambda m, s, e: -((e - m) ** 2 / (2 * s.exp() ** 2) + s).sum(-1)
    while time.time() - t0 < a.dakika * 60:
        tur += 1
        X, A, E, L, V, R, D, G, mu = ([] for _ in range(9))
        dusen = biten = 0
        for _ in range(a.ufuk):
            tx, ta = torch.from_numpy(x), torch.from_numpy(ayr)
            with torch.no_grad():
                m, kes = ajan.ortalama(tx)
                e = m + ajan.logstd.exp() * torch.randn_like(m)
                v = ajan.kritik(torch.cat((tx, ta), 1))[:, 0]
            X.append(tx); A.append(ta); E.append(e); mu.append(m); V.append(v)
            L.append(ort(m, ajan.logstd.detach(), e)); G.append(torch.from_numpy(o.gercek.astype(np.float32)))
            r, dustu, zaman = o.adim(e.numpy().astype(np.float64), kes.numpy())
            son = dustu | zaman
            if zaman.any():   # süre dolması düşme değildir: değer tahminiyle tamamla
                r = r + .99 * v.numpy() * zaman
            if son.any():
                o.sifirla(np.flatnonzero(son))
                o.yenile(np.flatnonzero(son))
            dusen += dustu.sum(); biten += son.sum()
            x, ayr = o.gozlem()
            R.append(torch.from_numpy(r)); D.append(torch.from_numpy(son.astype(np.float32)))
        with torch.no_grad():
            nv = ajan.kritik(torch.cat((torch.from_numpy(x), torch.from_numpy(ayr)), 1))[:, 0]
        adv, g = [], 0.
        for t in reversed(range(a.ufuk)):
            g = R[t] + .99 * nv * (1 - D[t]) - V[t] + .99 * .95 * (1 - D[t]) * g
            nv = V[t]; adv.append(g)
        adv = torch.stack(adv[::-1]).flatten(); V_ = torch.stack(V).flatten(); don = adv + V_
        X, A, E, L, G, mu = (torch.cat(z) for z in (X, A, E, L, G, mu))
        adv = (adv - adv.mean()) / (adv.std() + 1e-6)
        s0 = ajan.logstd.detach().clone(); kl_t = []
        for _ in range(4):
            for i in torch.randperm(len(X)).split(len(X) // 4):
                m, _ = ajan.ortalama(X[i])
                oran = (ort(m, ajan.logstd, E[i]) - L[i]).exp()
                kl = (ajan.logstd - s0 + (s0.exp() ** 2 + (mu[i] - m) ** 2) / (2 * ajan.logstd.exp() ** 2) - .5).sum(-1).mean().item()
                kl_t.append(kl)
                lr = max(1e-5, lr / 1.5) if kl > .02 else min(1e-3, lr * 1.5) if kl < .005 else lr
                for q in opt.param_groups: q["lr"] = lr
                v = ajan.kritik(torch.cat((X[i], A[i]), 1))[:, 0]
                loss = (-torch.min(oran * adv[i], oran.clamp(.8, 1.2) * adv[i]).mean() + .5 * ((don[i] - v) ** 2).mean()
                        - a.entropi * ajan.logstd.sum() + ((ajan.gozleyici(X[i]) - G[i]) ** 2).mean())
                opt.zero_grad(); loss.backward()
                nn.utils.clip_grad_norm_(ajan.parameters(), 1.); opt.step()
                ajan.logstd.data.clamp_(-2.5, 0.)
        adim += len(X)
        if tur % 20 == 0:
            gz = ((ajan.gozleyici(X) - G) ** 2).mean(0).sqrt().detach().numpy()
            kay = dict(adim=adim, sn=round(gecen0 + time.time() - t0), odul=round(torch.stack(R).mean().item(), 4),
                       dusme=round(float(dusen / max(1, biten)), 3), std=round(ajan.logstd.exp().mean().item(), 3), lr=round(lr, 6),
                       fmax=o.fmax.round(1).tolist(), oran=o.oran.round(2).tolist(),
                       kestirim_N=round(float(4 * gz[:2].mean()), 2), kestirim_v=round(float(gz[2:].mean() / 3), 3), **getattr(o, "izle", dict)())
            with (a.cikti / "ilerleme.jsonl").open("a") as f:
                f.write(json.dumps(kay) + "\n")
        if time.time() - son_kayit > 240 or time.time() - t0 >= a.dakika * 60:
            son_kayit = time.time()
            kaydet(a.cikti / f"adim_{adim:010d}.npz", ajan, dict(adim=adim, kapi=a.kapi, fmax=o.fmax.tolist(), **ek))
            torch.save(dict(ajan=ajan.state_dict(), opt=opt.state_dict(), fmax=o.fmax, adim=adim, lr=lr,
                            gecen=gecen0 + time.time() - t0), a.cikti / "son.pt")


if __name__ == "__main__":
    main()
