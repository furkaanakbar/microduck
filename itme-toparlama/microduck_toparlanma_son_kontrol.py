"""Eğitilen adayları, aşamalı devreye almayı ve ayrılmış fazları karşılaştırır."""
import argparse
import csv
from pathlib import Path

import numpy as np

from microduck_toparlanma_kapsamli import (
    KarmaDuck, SELECT, SHAPE, TEST, durumlar, guvenli_puan, kosullar, hesapla, yaz,
)


class EsikliDuck(KarmaDuck):
    esik = 0.

    def step(self, vx=0., vy=0., **kwargs):
        agirliklar = self.agirliklar
        if self.esik and np.any(agirliklar):
            g = self.hareket()
            # Predict lateral tilt using the current tilt and angular velocity.
            tahmin = abs(.20*g[0] + .20*g[1])
            etki = np.clip((tahmin-self.esik)/.12, 0., 1.)
            self.agirliklar = agirliklar * etki
        try:
            return super().step(vx=vx, vy=vy, **kwargs)
        finally:
            self.agirliklar = agirliklar


def al(path):
    with np.load(path, allow_pickle=False) as f:
        w = f["agirliklar"]
    if w.shape != SHAPE or not np.isfinite(w).all():
        raise ValueError(f"Geçersiz ağırlık dosyası {path}")
    return w


def main():
    p = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parent / "egitim"
    p.add_argument("--durus", type=Path, default=root / "karma-durus-dogrulama")
    p.add_argument("--yuruyus", type=Path, default=root / "karma-yuruyus")
    p.add_argument("--cikti", type=Path, default=root / "son-kontrol")
    args = p.parse_args()
    args.cikti.mkdir(parents=True, exist_ok=True)
    rows = []
    updates = []
    for vx, dirname in ((0., args.durus), (.15, args.yuruyus)):
        sim = EsikliDuck()
        states = durumlar(sim, vx)
        base = np.zeros(SHAPE)
        policy = (("mevcut", base, 0.),
                  ("karma", al(dirname / "agirliklar_guvenli.npz"), 0.),
                  ("deneysel", al(dirname / "agirliklar_deneysel.npz"), 0.))
        adaylar = list(policy)
        adaylar += [(ad, w, t) for ad, w, _ in policy[1:] for t in (.08, .14, .20, .26)]
        sec = kosullar(vx, SELECT, (0., -2., 2., -3., 3., -4., 4.))
        test = kosullar(vx, TEST, (0., -1., 1., -2., 2., -3., 3., -4., 4.), bas=3.78)
        skor = []
        secim_kaydi = {}
        for ad, w, esik in adaylar:
            sim.esik = esik
            key = (w.tobytes(), esik)
            if key not in secim_kaydi:
                secim_kaydi[key] = guvenli_puan(hesapla(sim, states, w, sec))
            skor.append((secim_kaydi[key], ad, esik, w))
        metric, ad, esik, selected = max(skor, key=lambda r: r[0])
        updates.append((vx, ad, esik, *metric[:6]))
        np.savez(args.cikti / (f"secilen_vx_{vx:.2f}.npz"), agirliklar=selected, esik=esik)
        test_kaydi = {}
        for label, w, t in (*policy, ("secilen", selected, esik)):
            sim.esik = t
            key = (w.tobytes(), t)
            if key not in test_kaydi:
                test_kaydi[key] = hesapla(sim, states, w, test)
            rows.extend((label, k, r) for k, r in test_kaydi[key])
        print(f"SON KONTROL {vx:.2f}: {ad}, eşik {esik:.2f}, seçim {metric[:6]}", flush=True)
    yaz(args.cikti / "microduck_son_dogrulama.csv", rows)
    with (args.cikti / "microduck_aday_secimi.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(("vx_komut_m_s", "aday", "esik_rad", "0_2N_ayakta", "0_2N_toparladi",
                    "4N_toparladi", "4N_ayakta", "3N_toparladi", "3N_ayakta"))
        w.writerows(updates)


if __name__ == "__main__":
    main()
