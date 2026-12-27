"""Koreografiden fiziksel olarak izlenebilir eklem referansına.

1. Ayak temaslarından istenen basınç merkezi (ZMP) çıkarılır.
2. Doğrusal ters sarkaç modeliyle bu ZMP'yi izleyen kütle merkezi yolu en küçük karelerle bulunur
   (Kajita vd. 2003'teki önizlemeli ZMP takibinin toplu çözümü).
3. Her karede bacakların ters kinematiği çözülür; sonuç 10 bacak ve 4 baş motorunun açılarıdır.
"""
from dataclasses import dataclass

import mujoco
import numpy as np
from scipy.sparse import diags, identity, vstack
from scipy.sparse.linalg import spsolve

from koreografi import DANSLAR, DT

BACAK = np.array([0, 1, 2, 3, 4, 9, 10, 11, 12, 13])
KM_YUKSEKLIK, G = .20, 9.81
ZMP_ICE = .010          # tek destekte ZMP ayak merkezinden bu kadar içeridedir (m)
TABAN_ON = .014         # taban ortası, ayak ölçüm noktasının bu kadar önündedir (m)


@dataclass
class Referans:
    ad: str
    baslik: str
    vurus: float
    q: np.ndarray        # T×14 eklem açısı
    kok: np.ndarray      # T×3 gövde konumu
    rpy: np.ndarray      # T×3 gövde yönelimi (rad)
    temas: np.ndarray    # T×2
    ayak: np.ndarray     # T×2×3 ayak (site) konumu, dans çerçevesi
    vurus_t: np.ndarray  # T, vuruş sayacı
    bolum: list
    hata: float          # ters kinematikte kalan en büyük ayak konum hatası (m)


def donme(r, p, y):
    cr, sr, cp, sp, cy, sy = np.cos(r), np.sin(r), np.cos(p), np.sin(p), np.cos(y), np.sin(y)
    return np.array([[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
                     [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr], [-sp, cp * sr, cp * cr]])


def kuat(r, p, y):
    q = np.zeros(4)
    mujoco.mju_mat2Quat(q, donme(r, p, y).ravel())
    return q


def km_yolu(ayak, temas):
    """ZMP referansını izleyen kütle merkezi: min |c - (h/g) c'' - zmp|² + küçük sarsım cezası."""
    T = len(temas)
    yon = np.radians(ayak[:, :, 3])
    mrk = ayak[:, :, :2] + TABAN_ON * np.stack((np.cos(yon), np.sin(yon)), -1)
    orta = mrk.mean(1)
    for i in (0, 1):                       # içe kaydırma
        v = orta - mrk[:, i]
        mrk[:, i] += v / np.linalg.norm(v, axis=1, keepdims=True).clip(1e-6) * ZMP_ICE
    w = np.where(temas, 1., 0.)
    w[~temas.any(1)] = 1.
    zmp = (mrk * w[:, :, None]).sum(1) / w.sum(1)[:, None]
    I = identity(T, format="csr")
    D2 = diags([1., -2., 1.], [-1, 0, 1], shape=(T, T)).tolil()
    D2[0, :3] = [-1, 1, 0]
    D2[-1, -3:] = [0, 1, -1]
    D2 = D2.tocsr() / DT ** 2
    D3 = diags([-1., 1.], [0, 1], shape=(T - 1, T)) @ D2 / DT
    A = vstack((I - KM_YUKSEKLIK / G * D2, 2e-5 * D3)).tocsc()
    return np.stack([spsolve(A.T @ A, A.T @ np.concatenate((zmp[:, j], np.zeros(T - 1)))) for j in (0, 1)], 1), zmp


def uret(d, sim):
    """`sim`: OrijinalRobot; yalnızca modeli kullanılır."""
    m, v0 = sim.mj.model, np.asarray(sim.mj.default_actuator, float)
    data = mujoco.MjData(m)
    vurus_t, s, ayak, temas = d.ornekle()
    T = len(temas)
    site = [m.site(a).id for a in ("left_foot", "right_foot")]
    dof = [np.arange(6, 11), np.arange(15, 20)]
    # ev duruşu: gövde yüksekliği ve gövdeye göre kütle merkezi
    data.qpos[:3], data.qpos[3:7], data.qpos[7:] = 0., (1, 0, 0, 0), v0
    mujoco.mj_kinematics(m, data)
    mujoco.mj_comPos(m, data)
    p0 = np.array([data.site_xpos[k] for k in site])
    km0 = data.subtree_com[0].copy()   # gövdeye göre kütle merkezi
    km, zmp = km_yolu(ayak, temas)
    yon_ort = np.radians(ayak[:, :, 3].mean(1))
    rpy = np.stack((np.radians(s["roll"]), np.radians(s["pitch"]), yon_ort + np.radians(s["yaw"])), 1)
    kok = np.zeros((T, 3))
    c, k = np.cos(yon_ort), np.sin(yon_ort)
    govde_km = np.array([km0[0], km0[1]])
    kok[:, 0] = km[:, 0] - c * govde_km[0]
    kok[:, 1] = km[:, 1] - k * govde_km[0]
    kok[:, 2] = -p0[:, 2].mean() + s["z"] / 100
    q = np.zeros((T, 14))
    q[:, 5:9] = np.radians(np.stack((s["boyun"], s["bas_pitch"], s["bas_yaw"], s["bas_roll"]), 1))
    lo, hi = m.actuator_ctrlrange.T.copy()
    lo[[3, 12]] = .30          # diz ters tarafa katlanmasın
    simdi, enb, konum = v0.copy(), 0., np.zeros((T, 2, 3))
    jp, jr = np.zeros((3, m.nv)), np.zeros((3, m.nv))
    for t in range(T):
        data.qpos[:3], data.qpos[3:7] = kok[t], kuat(*rpy[t])
        simdi[5:9] = q[t, 5:9]
        for it in range(60 if t == 0 else 12):
            data.qpos[7:] = simdi
            mujoco.mj_kinematics(m, data)
            mujoco.mj_comPos(m, data)
            for i in (0, 1):
                hedef = np.array([ayak[t, i, 0], ayak[t, i, 1], ayak[t, i, 2]])
                e = hedef - data.site_xpos[site[i]]
                R = data.site_xmat[site[i]].reshape(3, 3)
                Rh = donme(0, np.radians(ayak[t, i, 4]), np.radians(ayak[t, i, 3]))      # düz taban: ayak ekseni dünya ile hizalı
                w = .5 * sum(np.cross(R[:, a], Rh[:, a]) for a in range(3))
                mujoco.mj_jacSite(m, data, jp, jr, site[i])
                yv = np.array([np.cos(rpy[t, 2]), np.sin(rpy[t, 2]), 0.])
                yan = np.array([-yv[1], yv[0], 0.])
                # ayak bileğinde yan eksen yoktur: taban yana yatıklığı serbest kalır
                J = np.vstack((jp[:, dof[i]], .05 * (yan @ jr[:, dof[i]]), .05 * jr[2, dof[i]]))
                b = np.concatenate((e, [.05 * (yan @ w), .05 * w[2]]))
                dq = J.T @ np.linalg.solve(J @ J.T + 1e-7 * np.eye(5), b)
                simdi[BACAK[5 * i:5 * i + 5]] += np.clip(dq, -.3, .3)
            simdi = np.clip(simdi, lo + .01, hi - .01)
        data.qpos[7:] = simdi
        mujoco.mj_kinematics(m, data)
        for i in (0, 1):
            konum[t, i] = data.site_xpos[site[i]]
        enb = max(enb, float(np.abs(konum[t] - ayak[t, :, :3]).max()))
        q[t] = simdi
    return Referans(d.ad, d.baslik, d.vurus, q, kok, rpy, temas, konum, vurus_t, d.bolum, enb)


def hepsi(sim):
    return {ad: uret(f(), sim) for ad, f in DANSLAR.items()}
