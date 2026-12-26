"""Dans denetleyicisi: referans + öğrenilmiş düzeltme. Eğitim dışındaki her yer bunu kullanır.

Girdiler gerçek robotta ölçülebilen büyüklüklerdir: jiroskop, yerçekimi yönü (IMU), eklem açı ve
hızları, ayak anahtarları. Konum bilgisi kullanılmaz.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "denge-kontrolu"))
from koreografi import DT

BACAK = np.array([0, 1, 2, 3, 4, 9, 10, 11, 12, 13])
KARE = 3 + 3 + 2 + 10
GECIKME = (1, 2, 4)
ILERI = (1, 4, 8, 12)              # referansın kaç adım sonrası görülür (20-240 ms)
OLCEK, SINIR = .5, 3.              # ağ çıktısının 1 birimi 0,125 rad; en çok 0,75 rad düzeltme
HIZ_SINIRI = 5.24                  # rad/s, hazır yürüyüşle aynı motor hedef hızı
MODEL = Path(__file__).resolve().parent / "model" / "dans_politikasi.npz"


def gozlem_ref(q, rpy, rpyh, temas):
    """Her kare için ağın gördüğü 28 referans değeri."""
    egim = np.stack((-np.sin(rpy[:, 1]), np.cos(rpy[:, 1]) * np.sin(rpy[:, 0])), 1)
    return np.concatenate((2 * q, 5 * egim, .5 * rpyh, 2. * temas - 1, np.gradient(q, axis=0)[:, [1, 3, 4, 10, 12, 13, 7]] / DT * .1), 1)


class DansKontrol:
    """`acik=False` iken ağ kapalıdır; motorlara yalnızca referans gider (karşılaştırma için)."""

    def __init__(self, sim, ref, model=MODEL, acik=True):
        m = sim.mj.model
        self.sim, self.ref, self.acik = sim, ref, acik
        if acik:
            with np.load(model, allow_pickle=False) as z:
                n = len([k for k in z.files if k.endswith("weight")])
                self.ag = [(z[f"aktor.{i}.weight"].astype(float), z[f"aktor.{i}.bias"].astype(float)) for i in range(n)]
        U = max(ILERI) + 2
        uz = lambda x: np.concatenate((x, np.repeat(x[-1:], U, 0)))
        self.q, self.rpy = uz(ref.q), uz(ref.rpy)
        self.on = gozlem_ref(self.q, self.rpy, np.gradient(self.rpy, DT, axis=0), uz(ref.temas))
        self.T = len(ref.q)
        self.lo, self.hi = m.actuator_ctrlrange.T
        self.gyro = slice(m.sensor("gyro").adr[0], m.sensor("gyro").adr[0] + 3)
        self.basla()

    def basla(self):
        """Dansı robotun o anki yönünden başlatır; motor hedefi o anki hedeften sürer."""
        self.t, self.gecmis, self.a1 = 0, None, np.zeros(10)
        self.hedef = self.sim.mj.data.ctrl.copy()
        self.duzeltme = np.zeros(14)
        self.yaw_p = self._yaw()
        self.yaw = self.rpy[0, 2]

    def _yaw(self):
        R = self.sim.mj.data.xmat[self.sim.govde]
        return np.arctan2(R[3], R[0])

    @property
    def bitti(self):
        return self.t >= self.T - 1

    def eylem(self):
        d = self.sim.mj.data
        y = self._yaw()
        self.yaw += (y - self.yaw_p + np.pi) % (2 * np.pi) - np.pi
        self.yaw_p = y
        t = min(self.t, self.T - 1)
        q, qd = d.qpos[7:][BACAK], d.qvel[6:][BACAK]
        kare = np.concatenate((.5 * d.sensordata[self.gyro], 3 * d.xmat[self.sim.govde][6:9],
                               np.asarray(self.sim.mj.get_feet_contacts(d), float), 2 * q))
        self.gecmis = np.tile(kare, (max(GECIKME) + 1, 1)) if self.gecmis is None else np.vstack((kare, self.gecmis[:-1]))
        x = np.concatenate((self.gecmis[[0, *GECIKME]].ravel(), 4 * (q - self.q[t][BACAK]), .1 * qd, self.a1,
                            [2 * np.clip(self.yaw - self.rpy[t, 2], -1, 1)], *(self.on[t + k] for k in ILERI))).clip(-8, 8)
        for w, b in self.ag[:-1]:
            x = w @ x + b
            x = np.where(x > 0, x, np.expm1(np.minimum(x, 0.)))
        w, b = self.ag[-1]
        return np.clip(OLCEK * (w @ x + b), -SINIR, SINIR)

    def adim(self, fizik):
        """Bir kontrol adımı (0,02 s). `fizik(ctrl)` motor hedefini uygulayıp fiziği ilerletir."""
        self.a1 = self.eylem() if self.acik else np.zeros(10)
        self.t += 1
        h = self.q[min(self.t, self.T - 1)].copy()
        self.duzeltme = np.zeros(14)
        self.duzeltme[BACAK] = .25 * self.a1
        lim = HIZ_SINIRI * DT
        self.hedef = np.clip(np.clip(h + self.duzeltme, self.hedef - lim, self.hedef + lim), self.lo, self.hi)
        fizik(self.hedef)
