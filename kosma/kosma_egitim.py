"""Koşma politikasının PPO ile sıfırdan eğitimi (hazır yürüyüş ağı kullanılmaz).

    python kosma_egitim.py --cikti CIKTI --dakika 60
    python kosma_egitim.py --cikti CIKTI2 --devam CIKTI/son.pt --zorluk 1 --dakika 60

Aktör yalnızca robotta ölçülebilen büyüklükleri görür. Kritik ve hız kestiricinin hedefi, eğitimde
simülasyonun bildiği gerçek hız ve temas kuvvetini de kullanır; çalışma anında bunlar gerekmez.
"""
import argparse
import json
from pathlib import Path
import time

import numpy as np
import torch
from torch import nn

from kosma_ortam import AYRICALIK, GOZLEM, Ortam

GAMA, LAMBDA = .985, .95


def agla(giris, cikis, katman, kazanc):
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
    def __init__(self):
        super().__init__()
        self.kestirici = agla(GOZLEM, 3, (128, 64), .1)       # gövde hızı: ileri, sol, yukarı
        self.aktor = agla(GOZLEM + 3, 10, (256, 128, 128), .01)
        self.kritik = agla(GOZLEM + AYRICALIK, 1, (256, 128, 128), 1.)
        self.logstd = nn.Parameter(torch.full((10,), -.5))

    def ortalama(self, x):
        with torch.no_grad():
            k = self.kestirici(x)
        return self.aktor(torch.cat((x, k), -1))


def kaydet(yol, ajan, ek):
    d = {f"{ad}.{i}.{k}": getattr(kat, k).detach().numpy() for ad in ("kestirici", "aktor")
         for i, kat in enumerate(x for x in getattr(ajan, ad) if isinstance(x, nn.Linear)) for k in ("weight", "bias")}
    np.savez_compressed(yol, **d, ayar=json.dumps(ek))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--n", type=int, default=2560)
    p.add_argument("--ufuk", type=int, default=24)
    p.add_argument("--tekrar", type=int, default=2)
    p.add_argument("--parti", type=int, default=6)
    p.add_argument("--dakika", type=float, default=30)
    p.add_argument("--tohum", type=int, default=7101)
    p.add_argument("--zorluk", type=float, default=0., help="0-1: gecikme, itme, kütle ve tork rastgeleleştirmesi")
    p.add_argument("--komut", type=float, nargs=2, default=(.2, .5))
    p.add_argument("--periyot", type=float, nargs=2, default=(.32, .46))
    p.add_argument("--salinim", type=float, nargs=2, default=(.56, .66))
    p.add_argument("--entropi", type=float, default=.003)
    p.add_argument("--odul", type=json.loads, default={}, help='ağırlık değişikliği, örn. {"ucus":2}')
    p.add_argument("--devam", type=Path)
    p.add_argument("--cikti", type=Path, required=True)
    a = p.parse_args()
    torch.manual_seed(a.tohum)
    torch.set_num_threads(4)
    torch.set_flush_denormal(True)
    o = Ortam(a.n, a.tohum, a.zorluk, a.komut, a.periyot, a.salinim, a.odul)
    ajan = Ajan()
    # Adım boyu yalnızca aktörde KL'ye göre ayarlanır; kritik ve kestirici sabit hızla öğrenir.
    opt = torch.optim.Adam([dict(params=[*ajan.aktor.parameters(), ajan.logstd], lr=1e-3),
                            dict(params=[*ajan.kritik.parameters(), *ajan.kestirici.parameters()], lr=1e-3)])
    lr, adim, gecen0 = 1e-3, 0, 0.
    if a.devam:
        k = torch.load(a.devam, weights_only=False)
        ajan.load_state_dict(k["ajan"]); opt.load_state_dict(k["opt"])
        adim, lr, gecen0 = k["adim"], k["lr"], k["gecen"]
    a.cikti.mkdir(parents=True, exist_ok=True)
    ayar = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items()} | dict(odul=o.w)
    (a.cikti / "ayar.json").write_text(json.dumps(ayar, indent=1))
    olas = lambda m, s, e: -((e - m) ** 2 / (2 * s.exp() ** 2) + s).sum(-1)
    x, ayr = o.gozlem()
    t0 = son_kayit = time.time(); tur = 0
    ist = []
    while time.time() - t0 < a.dakika * 60:
        tur += 1
        X, A, E, L, V, R, D, G, M = ([] for _ in range(9))
        for _ in range(a.ufuk):
            tx, ta = torch.from_numpy(x), torch.from_numpy(ayr)
            with torch.no_grad():
                m = ajan.ortalama(tx)
                e = m + ajan.logstd.exp() * torch.randn_like(m)
                v = ajan.kritik(torch.cat((tx, ta), 1))[:, 0]
            X.append(tx); A.append(ta); E.append(e); M.append(m); V.append(v); L.append(olas(m, ajan.logstd.detach(), e))
            G.append(torch.from_numpy(o.gercek.astype(np.float32)))
            r, dustu, zaman = o.adim(e.numpy().astype(np.float64))
            son = dustu | zaman
            r = r + GAMA * v.numpy() * zaman       # süre dolması düşme değildir
            oc = o.f.olcum
            ist.append((dustu.mean(), o.v[:, 0].mean(), o.komut.mean(), oc[:, 12].mean(), (oc[:, 7] >= .0195).mean(), r.mean()))
            if son.any():
                o.sifirla(np.flatnonzero(son))
            x, ayr = o.gozlem()
            R.append(torch.from_numpy(r.astype(np.float32))); D.append(torch.from_numpy(son.astype(np.float32)))
        with torch.no_grad():
            nv = ajan.kritik(torch.cat((torch.from_numpy(x), torch.from_numpy(ayr)), 1))[:, 0]
        adv, g = [], 0.
        for t in reversed(range(a.ufuk)):
            g = R[t] + GAMA * nv * (1 - D[t]) - V[t] + GAMA * LAMBDA * (1 - D[t]) * g
            nv = V[t]; adv.append(g)
        adv = torch.stack(adv[::-1]).flatten(); don = adv + torch.stack(V).flatten()
        X, A, E, L, G, M = (torch.cat(z) for z in (X, A, E, L, G, M))
        adv = (adv - adv.mean()) / (adv.std() + 1e-6)
        s0 = ajan.logstd.detach().clone()
        for _ in range(a.tekrar):
            for i in torch.randperm(len(X)).split(len(X) // a.parti):
                m = ajan.ortalama(X[i])
                oran = (olas(m, ajan.logstd, E[i]) - L[i]).exp()
                kl = (ajan.logstd - s0 + (s0.exp() ** 2 + (M[i] - m) ** 2) / (2 * ajan.logstd.exp() ** 2) - .5).sum(-1).mean().item()
                lr = max(1e-4, lr / 1.3) if kl > .03 else min(1.2e-3, lr * 1.3) if kl < .012 else lr
                opt.param_groups[0]["lr"] = lr
                v = ajan.kritik(torch.cat((X[i], A[i]), 1))[:, 0]
                kayip = (-torch.min(oran * adv[i], oran.clamp(.8, 1.2) * adv[i]).mean() + .5 * ((don[i] - v) ** 2).mean()
                         - a.entropi * ajan.logstd.sum() + ((ajan.kestirici(X[i]) - G[i]) ** 2).mean())
                opt.zero_grad(); kayip.backward()
                nn.utils.clip_grad_norm_([*ajan.aktor.parameters(), ajan.logstd], .5)
                nn.utils.clip_grad_norm_([*ajan.kritik.parameters(), *ajan.kestirici.parameters()], 1.); opt.step()
                ajan.logstd.data.clamp_(-2.5, 0.)
        adim += len(X)
        if tur % 20 == 0:
            z = np.mean(ist, 0); ist = []
            kay = dict(adim=adim, sn=round(gecen0 + time.time() - t0), odul=round(z[5], 4), omur_s=round(.02 / max(z[0], 1e-6), 2),
                       hiz=round(z[1], 3), komut=round(z[2], 3), ucus_orani=round(z[3], 3), ucus20_hz=round(50 * z[4], 2),
                       std=round(ajan.logstd.exp().mean().item(), 3), lr=round(lr, 6), parca={k: round(v, 3) for k, v in o.parca.items()})
            with (a.cikti / "ilerleme.jsonl").open("a") as f:
                f.write(json.dumps(kay) + "\n")
        if time.time() - son_kayit > 300 or time.time() - t0 >= a.dakika * 60:
            son_kayit = time.time()
            kaydet(a.cikti / f"adim_{adim:010d}.npz", ajan, dict(adim=adim, **{k: ayar[k] for k in ("komut", "periyot", "salinim", "zorluk")}))
            torch.save(dict(ajan=ajan.state_dict(), opt=opt.state_dict(), adim=adim, lr=lr, gecen=gecen0 + time.time() - t0), a.cikti / "son.pt")


if __name__ == "__main__":
    main()
