"""Robot B: hazır ONNX politikası + itme gözleyicisi + öğrenilmiş artık denge katmanı.

Fizik modeli, motor sınırları ve hedef hız sınırı Robot A ile aynıdır; yalnızca 10 bacak
motorunun konum hedefi değişir. Girdiler robotta ölçülebilir büyüklüklerdir: jiroskop,
ivmeölçer, yerçekimi yönü (IMU), eklem açı/hızları, ayak temasları ve kendi komutları.
"""
import json
from pathlib import Path

import numpy as np

from deney import DT, OrijinalRobot

BACAK = np.array([0, 1, 2, 3, 4, 9, 10, 11, 12, 13])
GECIKME = (0, 1, 2, 4, 8)
OLCEK, SINIR = .5, 3.
KAPI_AC, KAPI_KAPA, KAPI_BEKLE = .7, .4, 50   # N, N, kontrol adımı
YAW_SUZGEC = DT / .54                          # bir yürüyüş çevrimi
VARSAYILAN = Path(__file__).resolve().parent / "model" / "denge_politikasi.npz"


def elu(x):
    return np.where(x > 0, x, np.expm1(np.minimum(x, 0.)))


class Ag:
    def __init__(self, z, ad):
        n = len([k for k in z.files if k.startswith(ad + ".") and k.endswith("weight")])
        self.k = [(z[f"{ad}.{i}.weight"].astype(float), z[f"{ad}.{i}.bias"].astype(float)) for i in range(n)]

    def __call__(self, x):
        for w, b in self.k[:-1]:
            x = elu(w @ x + b)
        w, b = self.k[-1]
        return w @ x + b


class GelismisRobot(OrijinalRobot):
    ad = "gelismis"

    def __init__(self, model=VARSAYILAN):
        super().__init__()
        with np.load(model, allow_pickle=False) as z:
            self.gozleyici, self.aktor = Ag(z, "gozleyici"), Ag(z, "aktor")
            ayar = json.loads(str(z["ayar"]))
        self.gozleyici_acik = True          # kapatma yalnızca katkı ayrıştırma deneyi içindir
        self.kapili = bool(ayar["kapi"])
        self.olu = ayar.get("olu", 0.)      # bundan küçük düzeltme sıfır sayılır (ONNX eylem birimi)
        m = self.mj.model
        self._qa = m.jnt_qposadr[m.actuator_trnid[:, 0]]
        self._va = m.jnt_dofadr[m.actuator_trnid[:, 0]]
        self.yeni_kosu()

    def yeni_kosu(self):
        self.gecmis = None
        self.kapi = 0. if self.kapili else 1.
        self.kapi_kalan = 0
        self.yaw_ref = self.yaw_total
        self.kestirim = np.zeros(4)     # dış kuvvet (N, ileri/sol), gövde hızı (m/s, ileri/sol)
        self.duzeltme = np.zeros(14)    # motor hedefi düzeltmesi, rad

    def policy_action(self, gozlem):
        mj = self.mj
        d, v0 = mj.data, mj.default_actuator
        baz = np.asarray(super().policy_action(gozlem), float)
        kare = np.concatenate((.5 * d.sensordata[:3], 3 * d.xmat[self.govde].reshape(3, 3)[2],
                               .1 * d.sensordata[6:9], np.asarray(mj.get_feet_contacts(d), float),
                               2 * (d.qpos[self._qa] - v0)[BACAK]))
        self.gecmis = (np.tile(kare, (max(GECIKME) + 1, 1)) if self.gecmis is None
                       else np.vstack((kare, self.gecmis[:-1])))
        if self.kapili and self.kapi_kalan == 0:
            self.yaw_ref += YAW_SUZGEC * (self.yaw_total - self.yaw_ref)
        self.yaw_ref += mj.commands[2] * DT
        yaw_h = np.clip(self.yaw_total - self.yaw_ref, -1.5, 1.5)
        x = np.concatenate((self.gecmis[list(GECIKME)].ravel(), .1 * d.qvel[self._va][BACAK], baz[BACAK],
                            2 * (mj.prev_motor_targets - v0)[BACAK], mj.imitation_phase,
                            np.asarray(mj.commands[:3]) * [6.67, 5, 1], [2 * yaw_h])).clip(-8, 8)
        k = self.gozleyici(x) * self.gozleyici_acik
        self.kestirim = k * [4, 4, 1 / 3, 1 / 3]
        artik = np.clip(OLCEK * self.aktor(np.concatenate((x, k))), -SINIR, SINIR)
        artik = np.sign(artik) * np.maximum(np.abs(artik) - self.olu, 0.)
        if self.kapili:
            F = np.linalg.norm(self.kestirim[:2])
            if F > KAPI_AC or (F > KAPI_KAPA and self.kapi_kalan > 0):
                self.kapi_kalan = KAPI_BEKLE
            else:
                self.kapi_kalan = max(0, self.kapi_kalan - 1)
            self.kapi += np.clip((self.kapi_kalan > 0) - self.kapi, -.04, .5)
            artik = artik * self.kapi
        self.duzeltme = np.zeros(14)
        self.duzeltme[BACAK] = mj.action_scale * artik
        eylem = baz.copy()
        eylem[BACAK] += artik
        return eylem


class GeriBeslemesiz(GelismisRobot):
    """Katkı ayrıştırma deneyi: katmanın itmesiz yürüyüşteki düzeltmeleri faza göre ortalanır ve ezberden
    oynatılır. Yeni yürüyüş biçimi korunur, ölçümlere tepki kalkar."""
    ad = "geri-beslemesiz"

    def __init__(self, durum, model=VARSAYILAN):
        super().__init__(model)
        self.tablo = None
        topla = np.zeros((27, 14))
        self.yukle(durum)
        self.yeni_kosu()
        for i in range(27 * 25):
            self.step(vx=.15, seconds=DT)
            if i >= 27 * 5:
                topla[int(self.mj.imitation_i) % 27] += self.duzeltme / 20
        self.tablo = topla

    def policy_action(self, gozlem):
        if self.tablo is None:
            return super().policy_action(gozlem)
        self.duzeltme = self.tablo[int(self.mj.imitation_i) % 27].copy()
        return np.asarray(OrijinalRobot.policy_action(self, gozlem), float) + self.duzeltme / self.mj.action_scale
