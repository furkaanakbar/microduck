"""Karma kuvvetlerle ikinci eğitim turu ve ayrılmış doğrulama koşulları."""
import argparse
import csv
from pathlib import Path
import numpy as np

from microduck_toparlanma_egitimi import OgrenenDuck, kos, DT
from microduck_4N_toparlanma import Toparlanma

TRAIN = (0, 2, 3, 6, 7, 9, 12, 15, 18, 21, 23, 24, 26)
SELECT = (4, 10, 13, 16, 19, 22)
TEST = (1, 5, 8, 11, 14, 17, 20, 25)
SHAPE = (12, 7)
HEADER = ("kontrol", "vx_komut_m_s", "itme_baslangic_s", "kuvvet_N", "odul",
          "ayakta", "toparladi", "sure_s", "son_tepe_egim_deg",
          "son_ortalama_ileri_hiz_m_s", "son_ortalama_mutlak_yanal_hiz_m_s")


class KarmaDuck(OgrenenDuck):
    def __init__(self):
        super().__init__()
        self.agirliklar = np.zeros(SHAPE)

    def step(self, vx=0., vy=0., **kwargs):
        if np.any(self.agirliklar):
            sinyal = self.agirliklar[10:] @ self.hareket()
            # The nominal commands still reach the policy after the disturbance.
            vy = float(np.clip(vy + sinyal[0], -.20, .20))
            vx = float(np.clip(vx + sinyal[1], -.15, .15))
        return super().step(vx=vx, vy=vy, **kwargs)

    def _policy_tick(self):
        # Skip the first experiment's residual, since this variant also learns
        # velocity corrections. Preserve its ONNX policy and motor limits.
        onceki = self.son_komut.copy()
        Toparlanma._policy_tick(self)
        if not np.any(self.agirliklar):
            return
        d, m = self.mj.data, self.mj.model
        hedef = d.ctrl.copy()
        hedef[self.bacak_motorlari] += np.clip(self.agirliklar[:10] @ self.hareket(), -.38, .38)
        lim = self.mj.max_motor_velocity * DT
        d.ctrl[:] = np.clip(np.clip(hedef, onceki-lim, onceki+lim), *m.actuator_ctrlrange.T)
        self.son_komut = d.ctrl.copy()


def durumlar(sim, vx):
    sim.agirliklar = np.zeros(SHAPE)
    sim.run(1.)
    anlar = {round(2.70 + DT * j, 2) for j in (*TRAIN, *SELECT)}
    anlar |= {round(3.78 + DT * j, 2) for j in TEST}
    kayitlar = {}
    for i in range(round(max(anlar)/DT) + 1):
        t = round(i*DT, 2)
        if t in anlar:
            kayitlar[vx, t] = sim.kaydet()
        sim.step(vx=vx, seconds=DT)
    return kayitlar


def kosullar(vx, fazlar, kuvvetler, bas=2.70):
    return [(vx, round(bas + DT * j, 2), f) for j in fazlar for f in kuvvetler]


def hesapla(sim, states, w, kosul_listesi):
    return [(k, kos(sim, states, w, k)) for k in kosul_listesi]


def puan(rows, zorluk):
    p = []
    for (_, _, kuvvet), r in rows:
        boyut = abs(kuvvet)
        if boyut == 0 or boyut == 2:
            # Zero-force and moderate-force regressions are expensive.
            p.append(r[0] - 7. * (1-r[1]) - 2. * (1-r[2]))
        else:
            katsayi = zorluk if boyut == 4 else 1.5 - .35 * zorluk
            p.append(katsayi * r[0])
    return float(np.mean(p))


def guvenli_puan(rows):
    clean = [r for k, r in rows if abs(k[2]) in (0, 2)]
    strong = [r for k, r in rows if abs(k[2]) == 4]
    middle = [r for k, r in rows if abs(k[2]) == 3]
    return (sum(r[1] for r in clean), sum(r[2] for r in clean),
            sum(r[2] for r in strong), sum(r[1] for r in strong),
            sum(r[2] for r in middle), sum(r[1] for r in middle),
            sum(r[0] for _, r in rows))


def yaz(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows((ad, *k, *r) for ad, k, r in rows)


def egit(sim, states, args):
    rng = np.random.default_rng(args.seed)
    vx = args.hiz
    base = np.zeros(SHAPE)
    onceki = Path(__file__).resolve().parent / "egitim" / "deneme-01"
    warm = [base]
    for force in (3, 4):
        arr = np.zeros(SHAPE)
        with np.load(onceki / f"agirliklar_{force}N.npz", allow_pickle=False) as src:
            arr[:10] = src["agirliklar"]
        warm.append(arr)
    policy = (base, warm[1], warm[2])
    select_cases = kosullar(vx, SELECT, (0., -2., 2., -3., 3., -4., 4.))
    selection = [hesapla(sim, states, w, select_cases) for w in policy]
    scores = [guvenli_puan(r) for r in selection]
    en_iyi = policy[max(range(len(scores)), key=scores.__getitem__)].copy()
    champion_score = max(scores)
    center = policy[max(range(len(scores)), key=lambda i: puan(selection[i], 1.4))].copy()
    exploratory_score = max(puan(r, 2.) for r in selection)
    exploratory = policy[max(range(len(scores)), key=lambda i: puan(selection[i], 2.))].copy()
    scale = np.full(SHAPE, args.sigma)
    scale[-2:] *= .55
    with (args.cikti / "karma_egitim_gunlugu.csv").open("w", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f)
        out.writerow(("nesil", "egitim_puani", "guvenli_ayakta", "guvenli_toparladi",
                      "4N_toparladi", "4N_ayakta", "3N_toparladi", "3N_ayakta"))
        for step in range(args.nesil):
            zorluk = 1.2 if step < args.nesil // 3 else 2.0
            sampled = rng.choice(TRAIN, size=3, replace=False)
            k = kosullar(vx, sampled[:1], (0., -2., 2., -3., 3., -4., 4.))
            k += kosullar(vx, sampled[1:2], (-4., 4.))
            k += kosullar(vx, sampled[2:], (-2., 2.))
            eps = rng.standard_normal((args.aday//2, *SHAPE)) * scale
            adaylar = [center, en_iyi, exploratory, *(center+eps), *(center-eps)]
            if step % 4 == 0:
                adaylar.extend(a + rng.normal(size=SHAPE)*scale*.65 for a in warm[1:])
            adaylar = [np.clip(a, -.42, .42) for a in adaylar]
            scored = [(puan(hesapla(sim, states, a, k), zorluk), i)
                      for i, a in enumerate(adaylar)]
            scored.sort(reverse=True)
            elite = np.array([adaylar[i] for _, i in scored[:4]])
            center = .30 * center + .70 * elite.mean(axis=0)
            scale = np.clip(.65 * scale + .35 * elite.std(axis=0), .035, args.sigma)
            short = scored[0][1]
            for a in (adaylar[short], center):
                rows = hesapla(sim, states, a, select_cases)
                metric = guvenli_puan(rows)
                if metric > champion_score:
                    champion_score, en_iyi = metric, a.copy()
                trial_score = puan(rows, 2.)
                if trial_score > exploratory_score:
                    exploratory_score, exploratory = trial_score, a.copy()
            out.writerow((step+1, scored[0][0], *champion_score[:6]))
            f.flush()
            np.savez(args.cikti / "agirliklar_guvenli.npz", agirliklar=en_iyi)
            print(f"KARMA {vx:.2f} {step+1}/{args.nesil} {champion_score[:6]}", flush=True)
    return en_iyi, exploratory


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hiz", type=float, choices=(0., .15), required=True)
    p.add_argument("--cikti", type=Path, required=True)
    p.add_argument("--nesil", type=int, default=12)
    p.add_argument("--aday", type=int, default=12)
    p.add_argument("--sigma", type=float, default=.065)
    p.add_argument("--seed", type=int, default=58)
    args = p.parse_args()
    if args.nesil < 1 or args.aday < 4 or args.sigma <= 0:
        p.error("nesil en az 1, aday en az 4 ve sigma pozitif olmalı")
    args.cikti.mkdir(parents=True, exist_ok=True)
    sim = KarmaDuck()
    states = durumlar(sim, args.hiz)
    safe, trial = egit(sim, states, args)
    np.savez(args.cikti / "agirliklar_deneysel.npz", agirliklar=trial)
    ks = kosullar(args.hiz, TEST, (0., -1., 1., -2., 2., -3., 3., -4., 4.), bas=3.78)
    yaz(args.cikti / "son_dogrulama.csv",
        [(ad, k, r) for ad,w in (("mevcut", np.zeros(SHAPE)), ("guvenli", safe), ("deneysel", trial))
         for k,r in hesapla(sim, states, w, ks)])


if __name__ == "__main__":
    main()
