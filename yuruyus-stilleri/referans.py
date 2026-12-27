"""Yürüyüş stillerinin referans hareketi: ayak ve gövde yörüngesinden ters kinematikle eklem açıları.

Bu dosyadaki hareketler elle tanımlanmıştır; öğrenilen kısım `egitim.py` içindeki politikadır.
Yörünge, robotun ilerleme yönüne bağlı ve robotla birlikte ilerleyen eksende yazılır
(x ileri, y sol, z yukarı; zemin z = 0). Her ayak için 5 hedef (konum, taban eğimi, ayak yönü)
5 bacak eklemiyle çözülür. Ayak bileğinde yana yatma eklemi yoktur: ayak gövdeye göre
içeri alındıkça taban da yana yatar; gövde salınımı bu yüzden referansın parçasıdır.
"""
from dataclasses import dataclass

import mujoco
import numpy as np
from scipy.interpolate import PchipInterpolator

DT = .02
TARAF = ("left", "right")
EKLEM = ("hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle")
BACAK = np.array([0, 1, 2, 3, 4, 9, 10, 11, 12, 13])
BAS = np.array([5, 6, 7, 8])      # boyun ön, baş ön, baş dönme, baş yatma
HARMONIK = 6
FAZ_N, SIDDET = 64, np.linspace(0., 1., 6)


@dataclass(frozen=True)
class Stil:
    ad: str
    baslik: str
    periyot: float                # iki adımın süresi (s)
    hiz: float                    # ileri hız (m/s)
    aciklik: float                # basan ayakların merkezleri arası yanal uzaklık (m)
    destek: float = .58           # bir ayağın yerde kalma oranı
    # salınım düğümleri: (salınım oranı, basma noktasına göre x [m], yükseklik [m], dışa kaçış [m], taban eğimi [rad])
    salinim: tuple = ((.5, None, .03, 0., 0.),)
    ayak_acik: float = 0.         # ayak uçlarının dışa açıklığı (rad)
    yukselme: float = 0.          # normal duruşa göre gövde yüksekliği farkı (m)
    one_egim: float = 0.          # gövdenin öne eğimi (rad)
    govde_x: float = 0.           # gövdenin destek ortasına göre ileri kayması (m)
    yanal: float = 0.             # gövdenin destek ayağına doğru kayması (m)
    yatma: float = 0.             # gövdenin destek ayağı tarafına yatması (rad)
    donme: float = 0.             # öndeki ayağın tarafının ileri dönmesi (rad)
    ziplama: float = 0.           # adım başına dikey salınım (m)
    faz_kaymasi: float = 0.       # yanal/yatma salınımının faz kayması (çevrim)
    boyun: tuple = (0., 0., 0.)   # sabit, genlik (adım frekansı), faz (rad)
    bas_on: tuple = (0., 0., 0.)
    bas_donme: tuple = (0., 0., 0.)   # genlikler çevrim frekansında
    bas_yatma: tuple = (0., 0., 0.)


class Kinematik:
    """MuJoCo modelinin kendisiyle ileri/ters kinematik; ayrı bir robot modeli yazılmaz."""

    def __init__(self, model):
        m = self.m = model
        self.d = mujoco.MjData(m)
        self.ev = m.keyframe("home").qpos.copy()
        self.site = [m.site(f"{t}_foot").id for t in TARAF]
        jid = [[m.joint(f"{t}_{e}").id for e in EKLEM] for t in TARAF]
        self.qa = [m.jnt_qposadr[j] for j in jid]
        self.va = [m.jnt_dofadr[j] for j in jid]
        self.sinir = [m.jnt_range[j].T for j in jid]
        self.taban = [m.geom(f"{t}_foot_bottom_tpu").id for t in TARAF]
        self.kose = []
        for g in self.taban:
            k = m.geom_dataid[g]
            self.kose.append(m.mesh_vert[m.mesh_vertadr[k]:m.mesh_vertadr[k] + m.mesh_vertnum[k]])
        q = self.ev.copy()
        q[:7] = 0, 0, 0, 1, 0, 0, 0
        self.ileri(q)
        self.site_yuk = [float(self.d.site_xpos[s][2] - (self.d.geom_xpos[g] + v @ self.d.geom_xmat[g].reshape(3, 3).T)[:, 2].min())
                         for s, g, v in zip(self.site, self.taban, self.kose)]
        self.ev_ayak = np.array([self.d.site_xpos[s] for s in self.site])
        self.ev_z = float(np.mean(self.site_yuk) - self.ev_ayak[:, 2].mean())

    def ileri(self, q):
        self.d.qpos[:] = q
        mujoco.mj_kinematics(self.m, self.d)
        mujoco.mj_comPos(self.m, self.d)

    def ters(self, govde_p, govde_q, ayak_p, ayak_egim, ayak_yon, bas, adim=60):
        q = bas.copy()
        q[:3], q[3:7] = govde_p, govde_q
        J, Jr = np.zeros((3, self.m.nv)), np.zeros((3, self.m.nv))
        for _ in range(adim):
            self.ileri(q)
            en = 0.
            for i, s in enumerate(self.site):
                R = self.d.site_xmat[s].reshape(3, 3)
                x = R[:, 0]
                mujoco.mj_jacSite(self.m, self.d, J, Jr, s)
                yon = np.array([np.cos(ayak_yon[i]), np.sin(ayak_yon[i])])
                e = np.r_[ayak_p[i] - self.d.site_xpos[s],
                          .06 * (np.sin(ayak_egim[i]) - x[2]),
                          .06 * (yon[1] * x[0] - yon[0] * x[1])]
                Jx = np.cross(Jr.T, x).T
                A = np.vstack((J, .06 * Jx[2], .06 * (yon[0] * Jx[1] - yon[1] * Jx[0])))[:, self.va[i]]
                dq = A.T @ np.linalg.solve(A @ A.T + 1e-6 * np.eye(5), e)
                q[self.qa[i]] = np.clip(q[self.qa[i]] + np.clip(dq, -.2, .2), *self.sinir[i])
                en = max(en, float(np.linalg.norm(e[:3])))
            if en < 1e-5:
                break
        return q, en


def rpy(roll, pitch, yaw):
    q = np.zeros(4)
    mujoco.mju_euler2Quat(q, np.array([yaw, pitch, roll]), "ZYX")
    return q


def ayak_yolu(s, i, faz, a):
    """Ayağın ilerleme eksenindeki yeri (gövde merkezi x = 0): x, y, z, taban eğimi."""
    isaret = 1 if i == 0 else -1
    u = (faz - (0. if i == 0 else .5)) % 1.
    yari = a * s.hiz * s.periyot * s.destek / 2
    y = isaret * (1 - a) * .081 + isaret * a * s.aciklik / 2
    if u < s.destek:
        return yari * (1 - 2 * u / s.destek), y, 0., 0.
    w = (u - s.destek) / (1 - s.destek)
    v = -2 * yari / s.destek * (1 - s.destek)          # salınım süresiyle ölçekli basma hızı
    k = sorted(s.salinim)
    t = np.array([0., *(n[0] for n in k), 1.])
    def egri(ilk, orta, son, hiz0, hiz1):
        # Kalkış ve inişte ayak zemine göre durur: uçlara basma hızında kısa ek düğümler konur.
        T = np.r_[0., .04, t[1:-1], .96, 1.]
        V = np.r_[ilk, ilk + .04 * hiz0, orta, son - .04 * hiz1, son]
        return float(PchipInterpolator(T, V)(w))
    x = egri(-yari, [a * n[1] if n[1] is not None else 0. for n in k], yari, v, v)
    z = egri(0., [a * n[2] for n in k], 0., 0., 0.)
    yy = egri(0., [a * n[3] for n in k], 0., 0., 0.)
    e = egri(0., [a * n[4] for n in k], 0., 0., 0.)
    return x, y + isaret * yy, z, e


def govde_yolu(s, faz, a):
    """Sol ayak [0, destek) aralığında basar; salınım sol desteğin ortasında en soldadır."""
    c = np.cos(2 * np.pi * (faz - (s.destek - .5) / 2 - .25 + s.faz_kaymasi))
    ileri = np.cos(2 * np.pi * faz)                    # sol ayak faz 0'da en önde
    zz = np.cos(4 * np.pi * (faz - (s.destek - .5) / 2 - .25))
    # rpy'de + yatma sağa, + eğim öne, + dönme sola yöneltir
    return (np.array([a * s.govde_x, a * s.yanal * c, a * (s.yukselme + s.ziplama * zz)]),
            (-a * s.yatma * c, a * s.one_egim, -a * s.donme * ileri))


def bas_acilari(s, faz, a):
    f = 2 * np.pi * faz
    return a * np.array([s.boyun[0] + s.boyun[1] * np.sin(2 * f + s.boyun[2]),
                         s.bas_on[0] + s.bas_on[1] * np.sin(2 * f + s.bas_on[2]),
                         s.bas_donme[0] + s.bas_donme[1] * np.sin(f + s.bas_donme[2]),
                         s.bas_yatma[0] + s.bas_yatma[1] * np.sin(f + s.bas_yatma[2])])


class Referans:
    """Şiddet (0 = duruş, 1 = tam stil) ve faz üzerinde önceden çözülmüş tablo."""
    # sütunlar: 14 motor açısı, gövde yüksekliği, gövde yukarı vektörü (gövde ekseninde 3), dönme,
    # ayak konumları (yön ekseninde, gövdeye göre 2x3), temaslar (2)
    BOY = 14 + 1 + 3 + 1 + 6 + 2

    def __init__(self, model, stil):
        self.s, k = stil, Kinematik(model)
        self.k = k
        qa = model.jnt_qposadr[model.actuator_trnid[:, 0]]
        self.tablo = np.zeros((len(SIDDET), FAZ_N, self.BOY))
        self.hata = 0.
        self.qpos = np.zeros((len(SIDDET), FAZ_N, model.nq))
        self.hiz_tepe = np.zeros(14)
        for ia, a in enumerate(SIDDET):
            q = k.ev.copy()
            for tur in range(2):
                for n in range(FAZ_N):
                    faz = n / FAZ_N
                    dp, (r, p, y) = govde_yolu(stil, faz, a)
                    ay = [ayak_yolu(stil, i, faz, a) for i in range(2)]
                    # basma merkezi, normal duruştaki ayak yerine göre
                    hedef = np.array([[k.ev_ayak[i, 0] + ay[i][0], ay[i][1], ay[i][2] + k.site_yuk[i]] for i in range(2)])
                    q, e = k.ters(np.array([0., 0., k.ev_z]) + dp, rpy(r, p, y), hedef, [b[3] for b in ay],
                                  [a * stil.ayak_acik, -a * stil.ayak_acik], q)
                    q[qa[BAS]] = k.ev[qa[BAS]] + bas_acilari(stil, faz, a)
                    self.hata = max(self.hata, e * tur)
                    self.qpos[ia, n] = q
            # Eklem hızlarını yumuşatmak için ilk HARMONIK bileşen tutulur; ayak yerleri yeniden hesaplanır.
            f = np.fft.rfft(self.qpos[ia][:, 7:], axis=0)
            f[HARMONIK + 1:] = 0
            self.qpos[ia][:, 7:] = np.fft.irfft(f, FAZ_N, axis=0)
            for n in range(FAZ_N):
                faz, q = n / FAZ_N, self.qpos[ia, n]
                k.ileri(q)
                R = k.d.xmat[1].reshape(3, 3)
                self.tablo[ia, n] = np.r_[q[qa], q[2], R[2], govde_yolu(stil, faz, a)[1][2],
                                          np.concatenate([k.d.site_xpos[s] - q[:3] for s in k.site]),
                                          [float((faz - (0, .5)[i]) % 1. < stil.destek or a == 0) for i in range(2)]]
        t = self.tablo[-1][:, :14]
        self.hiz_tepe = abs(np.roll(t, -1, 0) - t).max(0) * FAZ_N / stil.periyot

    def al(self, faz, siddet):
        """faz, siddet: (n,) diziler. Döner: (n, BOY)."""
        f = np.asarray(faz) % 1. * FAZ_N
        i = f.astype(int) % FAZ_N
        w = (f - np.floor(f))[:, None]
        g = np.clip(np.asarray(siddet), 0, 1) * (len(SIDDET) - 1)
        j = np.minimum(g.astype(int), len(SIDDET) - 2)
        u = (g - j)[:, None]
        T, i2 = self.tablo, (i + 1) % FAZ_N
        r = ((1 - u) * ((1 - w) * T[j, i] + w * T[j, i2]) + u * ((1 - w) * T[j + 1, i] + w * T[j + 1, i2]))
        r[:, -2:] = r[:, -2:] > .5
        return r
