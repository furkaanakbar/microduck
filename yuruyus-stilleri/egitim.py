"""Stil politikasının PPO ile eğitimi.

    python egitim.py --stil manken --dakika 20 --cikti /tmp/egitim/manken

Hazır ONNX politikası kullanılmaz. Politika sıfırdan öğrenir; ağa verilen tek ön bilgi referans harekettir.
"""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import time

import numpy as np
import torch
from torch import nn

from kontrol import GOZLEM
from stil_ortam import Ortam
from stiller import STILLER

AYRICALIK = 13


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
    def __init__(self):
        super().__init__()
        self.aktor = agla(GOZLEM, 10, (256, 128, 128), .01)
        self.kritik = agla(GOZLEM + AYRICALIK, 1, (256, 128, 128), 1.)
        self.logstd = nn.Parameter(torch.full((10,), -.7))


def kaydet(yol, ajan, ek):
    d = {f"aktor.{i}.{k}": getattr(kat, k).detach().numpy()
         for i, kat in enumerate(x for x in ajan.aktor if isinstance(x, nn.Linear)) for k in ("weight", "bias")}
    np.savez_compressed(yol, **d, ayar=json.dumps(ek))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--stil", choices=STILLER, required=True)
    p.add_argument("--n", type=int, default=768)
    p.add_argument("--ufuk", type=int, default=24)
    p.add_argument("--dakika", type=float, default=10)
    p.add_argument("--tohum", type=int, default=7101)
    p.add_argument("--entropi", type=float, default=.002)
    p.add_argument("--itme", type=float, default=.35, help="eğitimde rastgele hız darbesi üst sınırı (m/s)")
    p.add_argument("--is", dest="isp", type=int, default=4, help="iş parçacığı")
    p.add_argument("--agirlik", default="{}", help="ödül ağırlıkları (JSON)")
    p.add_argument("--devam", type=Path)
    p.add_argument("--cikti", type=Path, required=True)
    a = p.parse_args()
    torch.manual_seed(a.tohum); torch.set_num_threads(a.isp)
    s = STILLER[a.stil]
    o = Ortam(s, a.n, a.tohum, json.loads(a.agirlik), a.itme, a.isp)
    ajan = Ajan()
    opt = torch.optim.Adam(ajan.parameters(), 1e-3)
    lr, adim, gecen0 = 1e-3, 0, 0.
    if a.devam:
        k = torch.load(a.devam, weights_only=False)
        ajan.load_state_dict(k["ajan"]); opt.load_state_dict(k["opt"])
        adim, lr, gecen0 = k["adim"], k["lr"], k["gecen"]
    a.cikti.mkdir(parents=True, exist_ok=True)
    x, ayr = o.gozlem()
    t0 = son_kayit = time.time(); tur = 0
    lp = lambda m, ls, e: -((e - m) ** 2 / (2 * ls.exp() ** 2) + ls).sum(-1)
    T = torch.from_numpy
    while time.time() - t0 < a.dakika * 60:
        tur += 1
        X, A, E, L, V, R, D, mu = ([] for _ in range(8))
        dusen = biten = 0; sure = []
        for _ in range(a.ufuk):
            tx, ta = T(x), T(ayr)
            with torch.no_grad():
                m = ajan.aktor(tx)
                e = m + ajan.logstd.exp() * torch.randn_like(m)
                v = ajan.kritik(torch.cat((tx, ta), 1))[:, 0]
            X.append(tx); A.append(ta); E.append(e); mu.append(m); V.append(v); L.append(lp(m, ajan.logstd.detach(), e))
            r, dustu, zaman = o.adim(e.numpy().astype(np.float64))
            son = dustu | zaman
            r = r + .99 * v.numpy() * zaman
            if son.any():
                i = np.flatnonzero(son)
                sure += list(o.t[i]); o.sifirla(i); o.yenile(i)
            dusen += dustu.sum(); biten += son.sum()
            x, ayr = o.gozlem()
            R.append(T(r.astype(np.float32))); D.append(T(son.astype(np.float32)))
        with torch.no_grad():
            nv = ajan.kritik(torch.cat((T(x), T(ayr)), 1))[:, 0]
        adv, g = [], 0.
        for t in reversed(range(a.ufuk)):
            g = R[t] + .99 * nv * (1 - D[t]) - V[t] + .99 * .95 * (1 - D[t]) * g
            nv = V[t]; adv.append(g)
        adv = torch.stack(adv[::-1]).flatten(); don = adv + torch.stack(V).flatten()
        X, A, E, L, mu = (torch.cat(z) for z in (X, A, E, L, mu))
        adv = (adv - adv.mean()) / (adv.std() + 1e-6)
        s0 = ajan.logstd.detach().clone()
        for _ in range(4):
            for i in torch.randperm(len(X)).split(len(X) // 4):
                m = ajan.aktor(X[i])
                oran = (lp(m, ajan.logstd, E[i]) - L[i]).exp()
                kl = (ajan.logstd - s0 + (s0.exp() ** 2 + (mu[i] - m) ** 2) / (2 * ajan.logstd.exp() ** 2) - .5).sum(-1).mean().item()
                lr = max(1e-5, lr / 1.5) if kl > .02 else min(1e-3, lr * 1.5) if kl < .005 else lr
                for q in opt.param_groups:
                    q["lr"] = lr
                v = ajan.kritik(torch.cat((X[i], A[i]), 1))[:, 0]
                kayip = (-torch.min(oran * adv[i], oran.clamp(.8, 1.2) * adv[i]).mean() + .5 * ((don[i] - v) ** 2).mean()
                         - a.entropi * ajan.logstd.sum())
                opt.zero_grad(); kayip.backward()
                nn.utils.clip_grad_norm_(ajan.parameters(), 1.); opt.step()
                ajan.logstd.data.clamp_(-2.5, 0.)
        adim += len(X)
        if tur % 20 == 0:
            kay = dict(adim=adim, sn=round(gecen0 + time.time() - t0), odul=round(torch.stack(R).mean().item(), 4),
                       dusme=round(float(dusen / max(1, biten)), 3), omur=round(float(np.mean(sure)) if sure else 0., 1),
                       std=round(ajan.logstd.exp().mean().item(), 3), lr=round(lr, 6), olculen_hiz=round(float(o.vf[o.siddet == 1, 0].mean()), 3),
                       **{k: round(v, 2) for k, v in o.terim.items() if k != "yasam"})
            with (a.cikti / "ilerleme.jsonl").open("a") as f:
                f.write(json.dumps(kay) + "\n")
        if time.time() - son_kayit > 240 or time.time() - t0 >= a.dakika * 60:
            son_kayit = time.time()
            ek = dict(adim=adim, stil={k: v for k, v in asdict(s).items()}, odul=o.w, tohum=a.tohum, itme=a.itme,
                      sure_s=round(gecen0 + time.time() - t0))
            kaydet(a.cikti / "son.npz", ajan, ek)
            torch.save(dict(ajan=ajan.state_dict(), opt=opt.state_dict(), adim=adim, lr=lr, gecen=gecen0 + time.time() - t0),
                       a.cikti / "son.pt")


if __name__ == "__main__":
    main()
