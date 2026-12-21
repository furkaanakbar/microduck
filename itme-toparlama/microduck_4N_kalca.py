"""Kalça yuvarlanma eklemleriyle IMU destekli toparlanma taraması."""
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import numpy as np

from microduck_4N_toparlanma import (
    Ayar, DT, NORMAL, Toparlanma, baslangiclar, dene, puan, tablo_yaz,
    FAZ_TARAMA, FAZ_DOGRULAMA,
)


@dataclass(frozen=True)
class KalcaAyar(Ayar):
    kalca: float = 0.
    salinim: float = 0.
    yan_hiz: float = .7


class KalcaToparlanma(Toparlanma):
    def step(self, *args, **kwargs):
        if self.ayar != NORMAL:
            kwargs["vy"] = kwargs.get("vy", 0.) * self.ayar.yan_hiz
        return super().step(*args, **kwargs)

    def _policy_tick(self):
        eski = self.son_komut.copy()
        super()._policy_tick()
        if self.ayar == NORMAL:
            return
        a = self.ayar
        mj = self.mj
        m, d = mj.model, mj.data
        ileri, _ = self.eksenler()
        temas = mj.get_feet_contacts(d)
        for taraf, yerde in zip(("left", "right"), temas):
            ad = taraf + "_hip_roll"
            isaret = np.sign(ileri @ d.xaxis[m.joint(ad).id])
            kazanc = a.kalca if yerde else a.salinim
            d.ctrl[m.actuator(ad).id] += np.clip(isaret * kazanc * self.etki, -.3, .3)
        lim = mj.max_motor_velocity * DT
        d.ctrl[:] = np.clip(d.ctrl, eski-lim, eski+lim)
        d.ctrl[:] = np.clip(d.ctrl, *m.actuator_ctrlrange.T)
        self.son_komut = d.ctrl.copy()


def adaylar(vx):
    for kp, kd, kalca, salinim, yan_hiz, ileri in product(
            (.8, 1.6), (.10, .30), (-1.8, -.75, .75, 1.8),
            (-.8, 0., .8), (.5,), ((-.12, 0.) if vx == 0 else (.5, 1.))):
        yield KalcaAyar(kp, kd, ileri=ileri, esik=.035, kalca=kalca,
                        salinim=salinim, yan_hiz=yan_hiz)


def main():
    out = Path(__file__).resolve().parent
    sim = KalcaToparlanma()
    sim.run(1.)
    ilk = sim.kaydet()
    tarama, dogrulama = [], []
    for vx in (0., .15):
        sim.tarama_vx = vx
        bas = baslangiclar(sim, ilk)
        kosullar = list(product(FAZ_TARAMA, (-4., 4.)))
        skorlar = []
        for i, a in enumerate(adaylar(vx), start=1):
            testler = [dene(sim, bas, t, f, a)[0] for t, f in kosullar]
            tarama.extend((vx, t, f, a, r) for (t, f), r in zip(kosullar, testler))
            skorlar.append((puan(testler), a))
            if i % 24 == 0:
                print(f"KALÇA vx={vx:.2f}, {i} aday, en iyi {max(s for s, _ in skorlar)[:2]}", flush=True)
        en_iyi = sorted(skorlar, key=lambda row: row[0], reverse=True)[:5]
        for _, a in en_iyi:
            for t, f in product(FAZ_DOGRULAMA, (0., -4., 4.)):
                r, _ = dene(sim, bas, t, f, a)
                dogrulama.append((vx, t, f, a, r))
        print(f"KALÇA SEÇİM {vx} {en_iyi[0]}", flush=True)
        tablo_yaz(out / "microduck_kalca_tarama.csv", tarama)
        tablo_yaz(out / "microduck_kalca_dogrulama.csv", dogrulama)


if __name__ == "__main__":
    main()
