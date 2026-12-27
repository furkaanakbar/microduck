"""Dans takip politikasının PPO ile eğitimi.

Referans hareket (koreografi.py + referans.py) sabittir. Öğrenilen küçük ağ, 10 bacak motorunun
referans açısına düzeltme ekler; ödül, DeepMimic'teki gibi referansa benzerliktir. Bütün danslar
tek ağla öğrenilir: ağ hangi dansta olduğunu değil, referansın önümüzdeki 0,24 s'sini görür.
"""
import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "denge-kontrolu"))
from koreografi import DT
from kontrol import BACAK, GECIKME, ILERI, KARE, OLCEK, SINIR, gozlem_ref
from ortam import Fizik
from referans import hepsi, kuat

GOZLEM = KARE * (1 + len(GECIKME)) + 10 + 10 + 10 + 1 + 28 * len(ILERI)
SON_TUT = round(.8 / DT)      # dans bittikten sonra eğitimde istenen ayakta kalma süresi


def agla(giris, cikis, katman, kazanc):
    b, n = [], giris
    for k in katman:
        b += [nn.Linear(n, k), nn.ELU()]
        nn.init.orthogonal_(b[-2].weight, 2 ** .5); nn.init.zeros_(b[-2].bias)
        n = k
    b.append(nn.Linear(n, cikis))
    nn.init.orthogonal_(b[-1].weight, kazanc); nn.init.zeros_(b[-1].bias)
    return nn.Sequential(*b)


class Ajan(nn.Module):
    def __init__(self, ayricalik):
        super().__init__()
        self.aktor = agla(GOZLEM, 10, (256, 128, 128), .01)
        self.kritik = agla(GOZLEM + ayricalik, 1, (256, 128, 128), 1.)
        self.logstd = nn.Parameter(torch.full((10,), -.7))


class Ortam:
    AYRICALIK = 3 + 3 + 3 + 6 + 2 + 2

    def __init__(self, n, tohum, danslar=None):
        self.f, self.n, self.rng = Fizik(n), n, np.random.default_rng(tohum)
        m = self.f.m
        self.lo, self.hi = m.actuator_ctrlrange.T
        self.sens = {m.sensor(i).name: slice(m.sensor_adr[i], m.sensor_adr[i] + m.sensor_dim[i]) for i in range(m.nsensor)}
        R = hepsi(self.f.sim)
        self.ad = [a for a in R if not danslar or a in danslar]
        self.R = [R[a] for a in self.ad]
        # bütün referanslar tek dizide; her dansın sonunda bitiş pozu uzatılır
        U = max(ILERI) + SON_TUT + 2
        uz = lambda x: np.concatenate((x, np.repeat(x[-1:], U, 0)))
        self.bas_i = np.cumsum([0] + [len(r.q) + U for r in self.R])[:-1]
        self.boy = np.array([len(r.q) + SON_TUT for r in self.R])
        self.q, self.kok, self.rpy, self.tem, self.ayak = (np.concatenate([uz(getattr(r, k)) for r in self.R])
                                                           for k in ("q", "kok", "rpy", "temas", "ayak"))
        fark = lambda x: np.concatenate([np.gradient(uz(getattr(r, x)), DT, axis=0) for r in self.R])
        self.qh, self.kokh, self.rpyh = fark("q"), fark("kok"), fark("rpy")
        self.on = gozlem_ref(self.q, self.rpy, self.rpyh, self.tem)
        self.surtunme = np.full(n, .6)
        for i in range(n // 2, n):
            self.surtunme[i] = self.rng.uniform(.45, .9)
            self.f.degistir(i, self.surtunme[i], self.rng.uniform(.92, 1.08, m.nu))
        self.s0 = self.f.sim.kaydet()[0]
        self.nq = m.nq
        self.d, self.t, self.t0 = np.zeros(n, int), np.zeros(n, int), np.zeros(n, int)
        self.hedef, self.a1 = np.zeros((n, 14)), np.zeros((n, 10))
        self.xy0, self.yaw0 = np.zeros((n, 2)), np.zeros(n)
        self.gecmis = np.zeros((n, max(GECIKME) + 1, KARE))
        self.tazele = np.ones(n, bool)
        self.yaw_p, self.yaw = np.zeros(n), np.zeros(n)
        self.itme = np.zeros((n, 5))      # başlangıç, bitiş, Fx, Fy, -
        self.dus = np.full(len(self.R), .5)
        self.zorluk = [np.ones(int(np.ceil(b / 50))) for b in self.boy]   # 1 s'lik dilimlerin düşme oranı
        self.sifirla(np.arange(n))

    @property
    def i(self):
        return self.bas_i[self.d] + self.t

    def sifirla(self, idx):
        r = self.rng
        for i in idx:
            d = r.choice(len(self.R), p=(self.dus + .15) / (self.dus + .15).sum())
            z = self.zorluk[d] + .15
            t = int(min(self.boy[d] - 60, (r.choice(len(z), p=z / z.sum()) + r.random()) * 50))
            if r.random() < .25:
                t = 0
            self.d[i], self.t[i], self.t0[i] = d, t, t
            j = self.bas_i[d] + t
            s = self.s0.copy()
            # durum = [zaman, qpos, qvel, ...]
            q = np.zeros(self.nq)
            yaw = r.uniform(-np.pi, np.pi)
            c, k = np.cos(yaw), np.sin(yaw)
            rpy = self.rpy[j] + r.normal(0, .015, 3)
            q[:2] = c * self.kok[j, 0] - k * self.kok[j, 1], k * self.kok[j, 0] + c * self.kok[j, 1]
            q[2] = self.kok[j, 2] + .001
            q[3:7] = kuat(rpy[0], rpy[1], rpy[2] + yaw)
            q[7:] = self.q[j] + r.normal(0, .02, 14)
            v = np.zeros(6 + 14)
            v[:3] = c * self.kokh[j, 0] - k * self.kokh[j, 1], k * self.kokh[j, 0] + c * self.kokh[j, 1], self.kokh[j, 2]
            v[3:6] = self.rpyh[j] + r.normal(0, .1, 3)
            v[6:] = self.qh[j] + r.normal(0, .1, 14)
            s[1:1 + self.nq] = q
            s[1 + self.nq:1 + self.nq + 20] = v
            self.f.durum_ver(i, s)
            self.hedef[i], self.a1[i] = np.clip(self.q[j], self.lo, self.hi), 0.
            self.xy0[i], self.yaw0[i] = 0., yaw
            t1 = t + r.integers(10, 250)
            F = r.uniform(0, 1.5) * (r.random() < .5)
            y = r.uniform(-np.pi, np.pi)
            self.itme[i] = t1, t1 + r.integers(5, 30), F * np.cos(y), F * np.sin(y), 0
        self.f.oku(idx)
        self.tazele[idx] = True
        self.olc()
        self.yaw[idx] = self.rpy[self.i[idx], 2]

    def olc(self):
        f = self.f
        R = f.govde[:, :9].reshape(-1, 3, 3)
        self.dik = R[:, 2, :]
        yaw = np.arctan2(R[:, 1, 0], R[:, 0, 0])
        self.yaw += (yaw - self.yaw_p + np.pi) % (2 * np.pi) - np.pi
        self.yaw_p = yaw
        self.gyro = f.sensor[:, self.sens["gyro"]]

    def gozlem(self):
        r = lambda a, s: a + .7 * s * self.rng.standard_normal(a.shape)
        q, qd = self.f.qpos[:, 7:][:, BACAK], self.f.qvel[:, 6:][:, BACAK]
        i = self.i
        dq = self.q[i][:, BACAK]
        yh = np.clip(self.yaw - self.rpy[i, 2], -1., 1.)
        kare = np.concatenate((.5 * r(self.gyro, .05), 3 * r(self.dik, .01), self.f.temas, 2 * r(q, .01)), 1)
        self.gecmis = np.roll(self.gecmis, 1, 1)
        self.gecmis[:, 0] = kare
        self.gecmis[self.tazele] = kare[self.tazele][:, None]
        self.tazele[:] = False
        x = np.concatenate((self.gecmis[:, [0, *GECIKME]].reshape(self.n, -1), 4 * r(q - dq, .01), .1 * r(qd, .3), self.a1,
                            2 * yh[:, None], *(self.on[i + k] for k in ILERI)), 1)
        c, s = np.cos(self.yaw_p), np.sin(self.yaw_p)
        v = self.f.qvel[:, :3]
        self.v = np.stack((c * v[:, 0] + s * v[:, 1], -s * v[:, 0] + c * v[:, 1], v[:, 2]), 1)
        c0, s0 = np.cos(self.yaw0), np.sin(self.yaw0)
        p = self.f.qpos[:, :2]
        self.p = np.stack((c0 * p[:, 0] + s0 * p[:, 1], -s0 * p[:, 0] + c0 * p[:, 1]), 1)   # dans çerçevesi
        self.ph = np.concatenate((self.p, self.f.qpos[:, 2:3]), 1) - self.kok[i]
        F = self.itme[:, 2:4] * ((self.t >= self.itme[:, 0]) & (self.t < self.itme[:, 1]))[:, None]
        ay = self._ayak()
        ayr = np.concatenate((3 * self.v, 8 * self.ph, 3 * self.kokh[i], 10 * (ay - self.ayak[i]).reshape(self.n, 6),
                              F, self.surtunme[:, None], (self.t >= self.boy[self.d] - SON_TUT)[:, None]), 1)
        return np.clip(x, -8, 8).astype(np.float32), np.clip(ayr, -8, 8).astype(np.float32)

    def _ayak(self):
        c0, s0 = np.cos(self.yaw0), np.sin(self.yaw0)
        a = np.stack([self.f.sensor[:, self.sens[k]] for k in ("left_foot_pos", "right_foot_pos")], 1)
        return np.stack((c0[:, None] * a[..., 0] + s0[:, None] * a[..., 1], -s0[:, None] * a[..., 0] + c0[:, None] * a[..., 1], a[..., 2]), -1)

    def adim(self, eylem):
        e = np.clip(eylem * OLCEK, -SINIR, SINIR)
        self.t += 1
        i = self.i
        h = self.q[i].copy()
        h[:, BACAK] += .25 * e
        self.hedef = np.clip(np.clip(h, self.hedef - 5.24 * DT, self.hedef + 5.24 * DT), self.lo, self.hi)
        F = self.itme[:, 2:4] * ((self.t >= self.itme[:, 0]) & (self.t < self.itme[:, 1]))[:, None]
        self.f.adim(self.hedef, np.concatenate((np.ones((self.n, 1)) * self.f.m.body("trunk_assembly").id, F, np.zeros((self.n, 1))), 1))
        self.olc()
        c, s = np.cos(self.yaw_p), np.sin(self.yaw_p)
        v = self.f.qvel[:, :3]
        c0, s0 = np.cos(self.yaw0), np.sin(self.yaw0)
        vd = np.stack((c0 * v[:, 0] + s0 * v[:, 1], -s0 * v[:, 0] + c0 * v[:, 1]), 1)
        p = self.f.qpos[:, :2]
        pd = np.stack((c0 * p[:, 0] + s0 * p[:, 1], -s0 * p[:, 0] + c0 * p[:, 1]), 1)
        q = self.f.qpos[:, 7:][:, BACAK]
        R = self.rpy[i]
        dik = np.stack((-np.sin(R[:, 1]), np.cos(R[:, 1]) * np.sin(R[:, 0]), np.cos(R[:, 1]) * np.cos(R[:, 0])), 1)
        eg = ((self.dik - dik) ** 2).sum(1)
        yh = self.yaw - R[:, 2]
        eq = ((q - self.q[i][:, BACAK]) ** 2).mean(1)
        ay, ar = self._ayak(), self.ayak[i]
        ez = ((ay[..., 2] - ar[..., 2]) ** 2).sum(1)
        exy = ((ay[..., :2] - ar[..., :2]) ** 2).sum((1, 2))
        ep = ((pd - self.kok[i, :2]) ** 2).sum(1)
        ev = ((vd - self.kokh[i, :2]) ** 2).sum(1)
        eh = (self.f.qpos[:, 2] - self.kok[i, 2]) ** 2
        uyum = (self.f.temas.astype(bool) == self.tem[i]).mean(1)
        # havada olması gereken ayak: planlanan yüksekliğin ne kadarına çıktı; yerde olması gereken ayak: yerde mi
        havada = ar[..., 2] > .006
        kalkis = np.where(havada, np.clip((ay[..., 2] - .004) / np.maximum(ar[..., 2] - .002, .004), -.2, 1.) - .5 * self.f.temas,
                          .5 * (self.f.temas - 1.) * self.tem[i])
        kalkis = kalkis.sum(1) / np.maximum(havada.sum(1), 1)
        g = np.exp
        da = ((e - self.a1) ** 2).mean(1)
        odul = (.3 + 1. * g(-eq / .03) + .6 * g(-eg / .020) + .5 * g(-yh ** 2 / .06) + .8 * g(-ez / 2e-4) + .8 * g(-exy / .003)
                + .4 * g(-ep / .004) + .4 * g(-ev / .02) + .3 * g(-eh / 1.5e-4) + .6 * uyum + 2.5 * kalkis
                - .10 * da - .01 * (e ** 2).mean(1) - .02 * (self.f.tork ** 2).mean(1)) * .06
        self.a1 = e
        egim = np.degrees(np.arccos(np.clip(self.dik[:, 2], -1, 1)))
        dustu = (self.f.qpos[:, 2] < .115) | (egim > 40) | (ep > .15 ** 2) | (np.abs(yh) > .8)
        odul = odul - 1. * dustu
        zaman = (self.t >= self.boy[self.d] - 1) & ~dustu
        uzun = (self.t - self.t0 >= 400) & ~dustu & ~zaman
        for j in np.flatnonzero(dustu):
            k = min(len(self.zorluk[self.d[j]]) - 1, max(0, self.t[j] - 15) // 50)
            self.zorluk[self.d[j]][k] += .05 * (1 - self.zorluk[self.d[j]][k])
        for j in np.flatnonzero(~dustu & (self.t % 50 == 49) & (self.t - self.t0 > 25)):
            k = self.t[j] // 50
            self.zorluk[self.d[j]][k] *= .97
        for j in np.flatnonzero(dustu | zaman | uzun):
            self.dus[self.d[j]] += .01 * (dustu[j] - self.dus[self.d[j]])
        self.olcum = dict(eq=eq, ez=ez, exy=exy, eg=eg, uyum=uyum, ep=ep, kalkis=np.where(havada.any(1), kalkis, np.nan))
        return odul.astype(np.float32), dustu, zaman | uzun


def kaydet(yol, ajan, ek):
    kat = [x for x in ajan.aktor if isinstance(x, nn.Linear)]
    np.savez_compressed(yol, **{f"aktor.{i}.{k}": getattr(x, k).detach().numpy() for i, x in enumerate(kat) for k in ("weight", "bias")},
                        ayar=json.dumps(ek, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--n", type=int, default=1024)
    p.add_argument("--ufuk", type=int, default=24)
    p.add_argument("--dakika", type=float, default=30)
    p.add_argument("--tohum", type=int, default=7301)
    p.add_argument("--entropi", type=float, default=.002)
    p.add_argument("--danslar", nargs="*")
    p.add_argument("--devam", type=Path)
    p.add_argument("--cikti", type=Path, required=True)
    a = p.parse_args()
    torch.manual_seed(a.tohum)
    o = Ortam(a.n, a.tohum, a.danslar)
    print("referans IK hatası (mm):", {r.ad: round(1000 * r.hata, 2) for r in o.R}, flush=True)
    ajan = Ajan(o.AYRICALIK)
    opt = torch.optim.Adam(ajan.parameters(), 1e-3)
    lr, adim, gecen0 = 1e-3, 0, 0.
    if a.devam:
        k = torch.load(a.devam, weights_only=False)
        ajan.load_state_dict(k["ajan"]); opt.load_state_dict(k["opt"])
        adim, lr, gecen0 = k["adim"], k["lr"], k["gecen"]
    a.cikti.mkdir(parents=True, exist_ok=True)
    x, ayr = o.gozlem()
    t0 = son_kayit = time.time(); tur = 0
    ort = lambda m, s, e: -((e - m) ** 2 / (2 * s.exp() ** 2) + s).sum(-1)
    while time.time() - t0 < a.dakika * 60:
        tur += 1
        X, A, E, L, V, R, D, M, OL = ([] for _ in range(9))
        dusen = biten = 0
        for _ in range(a.ufuk):
            tx, ta = torch.from_numpy(x), torch.from_numpy(ayr)
            with torch.no_grad():
                m = ajan.aktor(tx)
                e = m + ajan.logstd.exp() * torch.randn_like(m)
                v = ajan.kritik(torch.cat((tx, ta), 1))[:, 0]
            X.append(tx); A.append(ta); E.append(e); M.append(m); V.append(v); L.append(ort(m, ajan.logstd.detach(), e))
            r, dustu, zaman = o.adim(e.numpy().astype(np.float64))
            son = dustu | zaman
            if zaman.any():
                r = r + .99 * v.numpy() * zaman
            OL.append([np.nanmean(o.olcum[k]) for k in ("eq", "ez", "exy", "eg", "uyum", "ep", "kalkis")])
            if son.any():
                o.sifirla(np.flatnonzero(son))
            dusen += dustu.sum(); biten += son.sum()
            x, ayr = o.gozlem()
            R.append(torch.from_numpy(r)); D.append(torch.from_numpy(son.astype(np.float32)))
        with torch.no_grad():
            nv = ajan.kritik(torch.cat((torch.from_numpy(x), torch.from_numpy(ayr)), 1))[:, 0]
        adv, g = [], 0.
        for t in reversed(range(a.ufuk)):
            g = R[t] + .99 * nv * (1 - D[t]) - V[t] + .99 * .95 * (1 - D[t]) * g
            nv = V[t]; adv.append(g)
        adv = torch.stack(adv[::-1]).flatten(); don = adv + torch.stack(V).flatten()
        X, A, E, L, M = (torch.cat(z) for z in (X, A, E, L, M))
        adv = (adv - adv.mean()) / (adv.std() + 1e-6)
        s0 = ajan.logstd.detach().clone()
        for _ in range(4):
            for i in torch.randperm(len(X)).split(len(X) // 4):
                m = ajan.aktor(X[i])
                oran = (ort(m, ajan.logstd, E[i]) - L[i]).exp()
                kl = (ajan.logstd - s0 + (s0.exp() ** 2 + (M[i] - m) ** 2) / (2 * ajan.logstd.exp() ** 2) - .5).sum(-1).mean().item()
                lr = max(1e-5, lr / 1.5) if kl > .02 else min(1e-3, lr * 1.5) if kl < .005 else lr
                for q in opt.param_groups:
                    q["lr"] = lr
                v = ajan.kritik(torch.cat((X[i], A[i]), 1))[:, 0]
                loss = (-torch.min(oran * adv[i], oran.clamp(.8, 1.2) * adv[i]).mean() + .5 * ((don[i] - v) ** 2).mean()
                        - a.entropi * ajan.logstd.sum())
                opt.zero_grad(); loss.backward()
                nn.utils.clip_grad_norm_(ajan.parameters(), 1.); opt.step()
                ajan.logstd.data.clamp_(-2.5, 0.)
        adim += len(X)
        if tur % 20 == 0:
            w = np.mean(OL, 0)
            kay = dict(adim=adim, sn=round(gecen0 + time.time() - t0), odul=round(torch.stack(R).mean().item(), 4),
                       dusme=round(float(dusen / max(1, biten)), 3), std=round(ajan.logstd.exp().mean().item(), 3), lr=round(lr, 6),
                       eklem_rms=round(float(w[0] ** .5), 4), ayak_z_mm=round(1000 * float((w[1] / 2) ** .5), 1),
                       ayak_xy_mm=round(1000 * float((w[2] / 2) ** .5), 1), egim_rms=round(float(w[3] ** .5), 4), temas=round(float(w[4]), 3), kalkis=round(float(w[6]), 3),
                       konum_mm=round(1000 * float(w[5] ** .5)), dans_dusme=dict(zip(o.ad, o.dus.round(2).tolist())))
            with (a.cikti / "ilerleme.jsonl").open("a") as f:
                f.write(json.dumps(kay) + "\n")
        if time.time() - son_kayit > 240 or time.time() - t0 >= a.dakika * 60:
            son_kayit = time.time()
            kaydet(a.cikti / f"adim_{adim:010d}.npz", ajan, dict(adim=adim, danslar=o.ad, tohum=a.tohum, n=a.n))
            torch.save(dict(ajan=ajan.state_dict(), opt=opt.state_dict(), adim=adim, lr=lr, gecen=gecen0 + time.time() - t0), a.cikti / "son.pt")


if __name__ == "__main__":
    main()
