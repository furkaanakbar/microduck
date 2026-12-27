"""Eğitilen koşma ağını, eğitim kodundan bağımsız olarak projenin asıl simülasyonunda çalıştırır.

`KosanRobot` hazır yürüyüşle başlar; `kos(hiz)` denince motor hedeflerini koşma ağı üretir,
`yuru()` denince hazır ağ geri gelir. Robot modeli, tork sınırı ve hedef hız sınırı değişmez.
"""
import json
from pathlib import Path
import sys

import mujoco
import numpy as np

KOK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(KOK), str(KOK / "denge-kontrolu")]
from deney import DT, OrijinalRobot

BACAK = np.array([0, 1, 2, 3, 4, 9, 10, 11, 12, 13])
EYLEM_OLCEK = .35
GECMIS = (0, 1, 2, 4, 8)
VARSAYILAN = Path(__file__).resolve().parent / "model" / "kosma_politikasi.npz"


AYNA10, ISARET10 = np.array([5, 6, 7, 8, 9, 0, 1, 2, 3, 4]), np.array([-1, -1, -1, 1, 1] * 2)


def _ayna():
    """Gözlemin sol-sağ aynası: (yeni sıra, işaret). Düzen kosma_ortam.py ile aynıdır."""
    kare = ([0, 1, 2, 3, 4, 5, 7, 6, *(8 + AYNA10)], [-1, 1, -1, 1, -1, 1, 1, 1, *ISARET10])
    s, i = [], []
    for sira, isaret in [kare] * len(GECMIS) + [(AYNA10, ISARET10)] * 3 + [(range(7), [-1, -1, 1, 1, 1, 1, -1])]:
        b = len(s)
        s += [b + j for j in sira]; i += list(isaret)
    return np.array(s), np.array(i, float)


AYNA_SIRA, AYNA_ISARET = _ayna()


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


class KosmaKatmani:
    """Herhangi bir DuckSim türevine koşma ağını ekler."""

    def kosma_yukle(self, model=VARSAYILAN):
        with np.load(model, allow_pickle=False) as z:
            self.kestirici, self.aktor = Ag(z, "kestirici"), Ag(z, "aktor")
            self.ayar_kosma = json.loads(str(z["ayar"]))
        m = self.mj.model
        self._qa = m.jnt_qposadr[m.actuator_trnid[:, 0]]
        self._va = m.jnt_dofadr[m.actuator_trnid[:, 0]]
        c = self.ayar_kosma.get("calisma", {})
        self.varsayilan_kosma = dict(hiz=c.get("hiz", .35), periyot=c.get("periyot", .40), salinim=c.get("salinim", .61))
        self.kosuyor = False
        self.kosma_fazi, self.hiz_kestirimi = 0., np.zeros(3)

    def kos(self, hiz=None, periyot=None, salinim=None, faz=0.):
        v = self.varsayilan_kosma
        self.kosma_komutu = np.array([hiz or v["hiz"], periyot or v["periyot"], salinim or v["salinim"]])
        if not self.kosuyor:
            self.kosma_fazi, self.gecmis, self.yaw_ref = faz, None, self.yaw_total
            self.son_eylem = (self.mj.prev_motor_targets - self.mj.default_actuator)[BACAK] / EYLEM_OLCEK
        self.kosuyor = True

    def yuru(self):
        """Hazır yürüyüş ağına döner; ağın eylem belleği o anki motor hedefinden doldurulur."""
        if self.kosuyor:
            mj = self.mj
            a = np.clip((mj.prev_motor_targets - mj.default_actuator) / mj.action_scale, -1, 1)
            mj.last_action, mj.last_last_action, mj.last_last_last_action = a.copy(), a.copy(), a.copy()
            mj.imitation_i = 0
        self.kosuyor = False

    def _policy_tick(self):
        if not self.kosuyor:
            return super()._policy_tick()
        mj = self.mj
        d, v0 = mj.data, mj.default_actuator
        q = (d.qpos[self._qa] - v0)[BACAK]
        kare = np.concatenate((.25 * d.sensordata[:3], 3 * d.xmat[self.govde].reshape(3, 3)[2],
                               np.asarray(mj.get_feet_contacts(d), float), 1.5 * q))
        self.gecmis = (np.tile(kare, (max(GECMIS) + 1, 1)) if self.gecmis is None
                       else np.vstack((kare, self.gecmis[:-1])))
        v, T, r = self.kosma_komutu
        a = 2 * np.pi * self.kosma_fazi
        yaw = np.clip(self.yaw_total - self.yaw_ref, -1, 1)
        x = np.concatenate((self.gecmis[list(GECMIS)].ravel(), .1 * d.qvel[self._va][BACAK],
                            1.5 * (mj.prev_motor_targets - v0)[BACAK], .5 * self.son_eylem,
                            [np.sin(a), np.cos(a), 4 * v, 10 * (T - .4), 10 * (r - .6), 0., 2 * yaw])).clip(-6, 6)
        ayna = self.kosma_fazi >= .5      # çevrimin ikinci yarısı, ilk yarının sol-sağ aynasıdır
        if ayna:
            x = x[AYNA_SIRA] * AYNA_ISARET
        k = self.kestirici(x)
        self.hiz_kestirimi = k / 2 * [1, -1 if ayna else 1, 1]
        eylem = np.clip(self.aktor(np.concatenate((x, k))), -4, 4)
        if ayna:
            eylem = eylem[AYNA10] * ISARET10
        hedef = v0.copy()
        hedef[BACAK] += EYLEM_OLCEK * eylem
        lim = mj.max_motor_velocity * DT
        hedef = np.clip(np.clip(hedef, mj.prev_motor_targets - lim, mj.prev_motor_targets + lim), *mj.model.actuator_ctrlrange.T)
        mj.motor_targets = hedef
        mj.prev_motor_targets = hedef.copy()
        d.ctrl[:] = hedef
        self.son_eylem = eylem
        self.kosma_fazi = (self.kosma_fazi + DT / T) % 1.


class KosanRobot(KosmaKatmani, OrijinalRobot):
    ad = "kosma"

    def __init__(self, model=VARSAYILAN):
        super().__init__()
        self.kosma_yukle(model)

    def yeni_kosu(self):
        self.kosuyor = False


def zemin_kuvveti(sim):
    """(sol, sağ düşey kuvvet N, zemine herhangi bir temas var mı)."""
    m, d = sim.mj.model, sim.mj.data
    if not hasattr(sim, "_zemin"):
        sim._zemin = m.geom("floor").id
        sim._ayak = [m.geom(f"{t}_foot_bottom_tpu").id for t in ("left", "right")]
    f, var, w = [0., 0.], False, np.zeros(6)
    for i in range(d.ncon):
        c = d.contact[i]
        if sim._zemin in (c.geom1, c.geom2):
            var = True
            mujoco.mj_contactForce(m, d, i, w)
            for j in (0, 1):
                if sim._ayak[j] in (c.geom1, c.geom2):
                    f[j] += w[0]
    return f[0], f[1], var
