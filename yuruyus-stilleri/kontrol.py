"""Stil yürüyüşü denetleyicisi: referans hareket + öğrenilmiş geri beslemeli düzeltme.

Motor hedefi = referans açı (faza göre, elle tasarlanmış) + EYLEM x politika çıktısı (PPO ile öğrenilmiş).
Politika yalnızca robotta ölçülebilen büyüklükleri görür: jiroskop, ivmeölçer, yerçekimi yönü (IMU),
eklem açı/hızları, ayak temasları, kendi komutları, faz ve başlangıca göre yön.
"""
import json
from pathlib import Path
import sys

import numpy as np

BURASI = Path(__file__).resolve().parent
sys.path.insert(0, str(BURASI.parent / "denge-kontrolu"))
from deney import OrijinalRobot
from kontrolcu import Ag
from referans import BACAK, DT, Referans, Stil

GECIKME = (0, 1, 2, 4)
EYLEM = .20                 # rad / birim eylem
HIZ_SINIR = 5.24 * DT       # hazır denetleyiciyle aynı hedef hız sınırı (5,24 rad/s)
RAMPA = 1.2                 # duruştan tam stile geçiş süresi (s)


def gozlem_kur(gecmis, qd, hedef, vars_, r, a1, a2, faz, siddet, yaw_h):
    f = 2 * np.pi * faz
    n = len(faz)
    return np.concatenate((gecmis[:, list(GECIKME), :21].reshape(n, -1), .1 * qd[:, BACAK],
                           2 * (hedef - vars_)[:, BACAK], 2 * (r[:, :14] - vars_)[:, BACAK], .5 * a1, .5 * a2,
                           np.stack((np.cos(f), np.sin(f), np.cos(2 * f), np.sin(2 * f), siddet,
                                     2 * np.clip(yaw_h, -1.5, 1.5)), 1)), 1)


GOZLEM = 21 * len(GECIKME) + 50 + 6
MODEL = BURASI / "model"


class StilRobot(OrijinalRobot):
    """Dururken ve normal yürüyüşte hazır ONNX politikası, stil açıkken stil politikası çalışır.

    `stil_ac()` robot dururken çağrılır; `stil_kapat()` hareketi söndürür ve robotu durdurur.
    """
    ad = "stil"

    def __init__(self, stil, model=None):
        super().__init__()
        self.stil = stil
        with np.load(model or MODEL / f"{stil.ad}.npz", allow_pickle=False) as z:
            self.aktor = Ag(z, "aktor")
            self.bilgi = json.loads(str(z["ayar"]))
        m = self.mj.model
        self.ref = Referans(m, Stil(**{k: tuple(map(tuple, v)) if k == "salinim" else tuple(v) if isinstance(v, list) else v
                                       for k, v in self.bilgi["stil"].items()}))
        self._qa = m.jnt_qposadr[m.actuator_trnid[:, 0]]
        self._va = m.jnt_dofadr[m.actuator_trnid[:, 0]]
        self.ogrenilmis = True      # False: yalnızca referans (katkı ayrıştırma deneyi)
        self.yeni_kosu()

    def yeni_kosu(self):
        self.acik, self.siddet, self.siddet_hedef, self.faz = False, 0., 0., 0.
        self.duzeltme = np.zeros(14)
        self.gecmis = None

    def stil_ac(self):
        self.acik, self.siddet_hedef, self.siddet, self.faz = True, 1., 0., 0.
        self.gecmis, self.a1, self.a2 = None, np.zeros(10), np.zeros(10)
        self.hedef, self.yaw0 = self.mj.data.ctrl.copy(), self.yaw_total

    def stil_kapat(self):
        self.siddet_hedef = 0.

    def _policy_tick(self):
        if not self.acik:
            return super()._policy_tick()
        mj, d = self.mj, self.mj.data
        v0 = mj.default_actuator
        kare = np.concatenate((.5 * d.sensordata[:3], 3 * d.xmat[self.govde].reshape(3, 3)[2], .1 * d.sensordata[6:9],
                               np.asarray(mj.get_feet_contacts(d), float), 2 * (d.qpos[self._qa] - v0)[BACAK]))
        self.gecmis = np.tile(kare, (max(GECIKME) + 1, 1)) if self.gecmis is None else np.vstack((kare, self.gecmis[:-1]))
        f, s = np.array([self.faz]), np.array([self.siddet])
        r = self.ref.al(f, s)
        x = gozlem_kur(self.gecmis[None], d.qvel[self._va][None], self.hedef[None], v0, r, self.a1[None], self.a2[None],
                       f, s, np.array([self.yaw_total - self.yaw0 - r[0, 18]]))[0].clip(-8, 8)
        a = np.clip(self.aktor(x), -4, 4) if self.ogrenilmis else np.zeros(10)
        self.siddet += float(np.clip(self.siddet_hedef - self.siddet, -DT / RAMPA, DT / RAMPA))
        if self.siddet > 0:
            self.faz = (self.faz + DT / self.ref.s.periyot) % 1.
        h = self.ref.al(np.array([self.faz]), np.array([self.siddet]))[0, :14].copy()
        self.duzeltme = np.zeros(14)
        self.duzeltme[BACAK] = EYLEM * a
        h += self.duzeltme
        self.hedef = np.clip(np.clip(h, self.hedef - HIZ_SINIR, self.hedef + HIZ_SINIR), self._ctrl_lo, self._ctrl_hi)
        self.a2, self.a1 = self.a1, a
        d.ctrl[:] = self.hedef
