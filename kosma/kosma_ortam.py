"""Koşma eğitim ortamı: N robotluk toplu fizik, gözlem, saat (faz) ve ödül.

Hazır yürüyüş ağı burada kullanılmaz; koşma ağı 10 bacak motorunun hedef açısını doğrudan verir.
Hazır ağ yalnızca "yürürken koşmaya geç" başlangıç durumlarını üretir.
"""
import ctypes
from pathlib import Path
import subprocess
import sys
import tempfile

import mujoco
import numpy as np

BURASI = Path(__file__).resolve().parent
sys.path.insert(0, str(BURASI.parent / "denge-kontrolu"))
from deney import DT, OrijinalRobot, baslangiclar, sessiz

BACAK = np.array([0, 1, 2, 3, 4, 9, 10, 11, 12, 13])
OLCUM = 13
EYLEM_OLCEK = .35          # 1 birim ağ çıktısı = 0,35 rad
HIZ_SINIRI = 5.24 * DT     # hazır denetleyicideki motor hedefi hız sınırı
KARE = 18                  # geçmişte tutulan ölçüm: jiroskop 3, yerçekimi yönü 3, temas 2, eklem açısı 10
GECMIS = (0, 1, 2, 4, 8)
GOZLEM = KARE * len(GECMIS) + 10 + 10 + 10 + 7   # + eklem hızı, hedef, önceki eylem, saat ve komut
AYRICALIK = 12
AYNA10 = np.array([5, 6, 7, 8, 9, 0, 1, 2, 3, 4])
ISARET10 = np.array([-1, -1, -1, 1, 1] * 2)
AYRICALIK_SIRA = np.array([0, 1, 2, 3, 4, 5, 7, 6, 9, 8, 10, 11])
AYRICALIK_ISARET = np.array([1, -1, 1, 1, -1, 1, 1, 1, 1, 1, 1, 1])
AGIRLIK = 2.1071 * 9.81


def ayna_gozlem():
    """Gözlemi sol-sağ aynalayan (sıra, işaret) çifti. Çevrimin ikinci yarısında gözlem ve eylem
    aynalanır; ağ yalnızca bir yarım çevrimi öğrenir, sol ve sağ adım kendiliğinden simetrik olur."""
    s, i = [], []

    def ekle(sira, isaret):
        b = len(s)
        s.extend(b + np.asarray(sira)); i.extend(isaret)
    for _ in GECMIS:
        ekle([0, 1, 2], [-1, 1, -1]); ekle([0, 1, 2], [1, -1, 1]); ekle([1, 0], [1, 1]); ekle(AYNA10, ISARET10)
    for _ in range(3):
        ekle(AYNA10, ISARET10)
    ekle([0, 1], [-1, -1])      # saat yarım çevrim kayar
    ekle([0, 1, 2, 3], [1, 1, 1, 1]); ekle([0], [-1])
    return np.array(s), np.array(i, np.float32)


def _p(a):
    return a.ctypes.data_as(ctypes.c_void_p)


def derle():
    mj = Path(mujoco.__file__).parent
    kaynak = BURASI / "fizik.cpp"
    lib = Path(tempfile.gettempdir()) / f"microduck_kosma_{kaynak.stat().st_mtime_ns}.so"
    if not lib.exists():
        so = next(p for p in mj.iterdir() if p.name.startswith("libmujoco") and p.suffix != ".py")
        subprocess.run(["g++", "-O3", "-march=native", "-std=c++17", "-shared", "-fPIC", str(kaynak),
                        f"-I{mj/'include'}", str(so), f"-Wl,-rpath,{mj}", "-pthread", "-o", str(lib)], check=True)
    return ctypes.CDLL(str(lib))


def hafif_model(m):
    """Yalnızca görüntüde kullanılan parçaları (çarpışmayan geometri) atar; fizik aynı kalır, bellek azalır."""
    yol = Path.home() / "Open_Duck_Playground/playground/open_duck_mini_v2/xmls/scene_flat_terrain.xml"
    s = mujoco.MjSpec.from_file(str(yol))
    tut = set()
    for g in list(s.geoms):
        if g.contype or g.conaffinity:
            tut.add(g.meshname)
        else:
            s.delete(g)
    for me in list(s.meshes):
        if me.name not in tut:
            s.delete(me)
    for g in s.geoms:
        g.material = ""
    for x in list(s.materials) + list(s.textures):
        s.delete(x)
    h = s.compile()
    h.opt.timestep = m.opt.timestep
    for ad in ("body_mass", "body_inertia", "body_ipos", "dof_damping", "dof_armature", "dof_frictionloss",
               "actuator_gainprm", "actuator_biasprm", "actuator_forcerange", "actuator_ctrlrange", "jnt_range"):
        assert np.array_equal(getattr(h, ad), getattr(m, ad)), ad
    return h


class Fizik:
    def __init__(self, n, is_parcacigi=4):
        self.sim = sessiz(OrijinalRobot)
        m = self.m = hafif_model(self.sim.mj.model)
        self.n = n
        with tempfile.NamedTemporaryFile(suffix=".mjb") as f:
            mujoco.mj_saveModel(m, f.name)
            self.lib = derle()
            self.lib.olustur.restype = ctypes.c_void_p
            self.o = ctypes.c_void_p(self.lib.olustur(
                f.name.encode(), n, is_parcacigi, m.geom("floor").id,
                m.geom("left_foot_bottom_tpu").id, m.geom("right_foot_bottom_tpu").id))
        self.qpos, self.qvel = np.zeros((n, m.nq)), np.zeros((n, m.nv))
        self.sensor, self.tork = np.zeros((n, m.nsensordata)), np.zeros((n, m.nu))
        self.govde, self.olcum = np.zeros((n, 9)), np.zeros((n, OLCUM))
        self.govde_id = m.body("trunk_assembly").id
        self.boy = self.lib.durum_boyu(self.o)

    def adim(self, ctrl, itme):
        self.lib.adim(self.o, _p(np.ascontiguousarray(ctrl, np.float64)), _p(np.ascontiguousarray(itme, np.float64)),
                      _p(self.qpos), _p(self.qvel), _p(self.sensor), _p(self.tork), _p(self.govde), _p(self.olcum))

    def durum_ver(self, i, s):
        self.lib.durum_ver(self.o, int(i), _p(np.ascontiguousarray(s, np.float64)))

    def oku(self, idx):
        idx = np.ascontiguousarray(idx, np.int32)
        self.lib.oku(self.o, _p(idx), len(idx), _p(self.qpos), _p(self.qvel), _p(self.sensor), _p(self.tork), _p(self.govde))

    def degistir(self, i, surtunme, kp_orani, tork, kutle):
        kp = np.ascontiguousarray(self.m.actuator_gainprm[:, 0] * kp_orani)
        self.lib.degistir(self.o, int(i), ctypes.c_double(surtunme), _p(kp), ctypes.c_double(tork),
                          ctypes.c_double(kutle), self.govde_id)


def baslangic_bankasi(sim, tohum, adet):
    """Yarısı hazır ağın yürüyüşünden, yarısı ayakta duruştan: (durum, son motor hedefi)."""
    banka = [(k[0], k[1]["motor_targets"]) for t in range(max(1, adet // 54)) for k in baslangiclar(sim, tohum + t)]
    rng = np.random.default_rng(tohum + 999)
    sim.sifirla(); sim.yeni_kosu()
    for _ in range(len(banka)):
        sim.sifirla(); sim.yeni_kosu()
        sim.run(float(rng.uniform(.4, 1.6)))
        k = sim.kaydet()
        banka.append((k[0], k[1]["motor_targets"]))
    return [(np.array(a), np.array(b, float)) for a, b in banka]


VARSAYILAN_ODUL = dict(hiz=2.5, yanal=.5, donus=.5, dik=.6, temas=1., ucus=1.5, aciklik=2., kuvvet=.6, kayma=.6,
                       kaldirma=1., acisal=.03, tork=.012, eylem=.10, ivme=.05, darbe=.12, durus=.25,
                       aralik=8., eklem_hiz=.02, taban=.3, yasam=.2, dusme=8.)


class Ortam:
    def __init__(self, n, tohum, zorluk=0., komut=(.2, .5), periyot=(.32, .46), salinim=(.56, .66), odul=None,
                 rastgele=True, banka=216):
        self.f, self.n = Fizik(n), n
        self.rng = np.random.default_rng(tohum)
        self.gs, self.gi = ayna_gozlem()
        self.w = {**VARSAYILAN_ODUL, **(odul or {})}
        self.komut_ar, self.periyot_ar, self.salinim_ar = komut, periyot, salinim
        self.zorluk, self.rastgele = zorluk, rastgele
        self.vars = self.f.sim.mj.default_actuator.copy()
        self.lo, self.hi = self.f.m.actuator_ctrlrange.T
        self.banka = baslangic_bankasi(self.f.sim, tohum, banka)
        z = lambda *s: np.zeros((n, *s))
        self.hedef = np.tile(self.vars, (n, 1))
        self.uygulanan = self.hedef.copy()
        self.faz, self.T, self.r, self.komut = z(), z() + .4, z() + .6, z()
        self.eylem, self.eylem2 = z(10), z(10)
        self.gecmis = z(max(GECMIS) + 1, KARE)
        self.tazele = np.ones(n, bool)
        self.yaw, self.yaw_o, self.vf, self.qd_o = z(), z(), z(2), z(10)
        self.t, self.gecikme = np.zeros(n, int), np.zeros(n, bool)
        self.kaldir = z(2)
        r = self.rng
        self.surtunme = z() + .6
        if rastgele:
            z_ = zorluk
            for i in range(n):
                self.surtunme[i] = r.uniform(.6 - .15 * (1 + z_) / 2, .75 + .2 * z_)
                self.f.degistir(i, self.surtunme[i], r.uniform(1 - .08 - .04 * z_, 1 + .08 + .04 * z_, 14),
                                3.23 * r.uniform(1 - .15 * z_, 1.), r.uniform(1 - .1 * z_, 1 + .15 * z_))
            self.gecikme = r.random(n) < .5 * z_     # yarım robotta 20 ms komut gecikmesi
        self.gurultu = 1. if rastgele else 0.
        self.sifirla(np.arange(n))
        self.t[:] = r.integers(0, 400, n)

    def komut_sec(self, idx):
        r, k = self.rng, len(idx)
        self.komut[idx] = r.uniform(*self.komut_ar, k)
        self.T[idx] = r.uniform(*self.periyot_ar, k)
        self.r[idx] = r.uniform(*self.salinim_ar, k)

    def sifirla(self, idx):
        for i in idx:
            s, h = self.banka[self.rng.integers(len(self.banka))]
            self.f.durum_ver(i, s)
            self.hedef[i] = self.uygulanan[i] = h
        self.komut_sec(idx)
        self.faz[idx] = self.rng.random(len(idx))
        for a in (self.eylem, self.eylem2, self.yaw, self.vf, self.t, self.qd_o, self.kaldir):
            a[idx] = 0
        self.eylem[idx] = (self.hedef[idx] - self.vars)[:, BACAK] / EYLEM_OLCEK
        self.eylem2[idx] = self.eylem[idx]
        self.tazele[idx] = True
        self.f.oku(idx)
        self.f.olcum[idx] = 0
        self.f.olcum[idx, 9:11] = 1
        R = self.f.govde[idx].reshape(-1, 3, 3)
        self.yaw_o[idx] = np.arctan2(R[:, 1, 0], R[:, 0, 0])
        self.olc()
        self.vf[idx] = self.v[idx]

    def olc(self):
        f = self.f
        R = f.govde.reshape(-1, 3, 3)
        yaw = np.arctan2(R[:, 1, 0], R[:, 0, 0])
        self.yaw += (yaw - self.yaw_o + np.pi) % (2 * np.pi) - np.pi
        self.yaw_o = yaw
        self.up = R[:, 2, :]
        self.egim = np.degrees(np.arccos(np.clip(R[:, 2, 2], -1, 1)))
        c, s = np.cos(self.yaw), np.sin(self.yaw)          # komut yönü = başlangıçtaki yön
        c0, s0 = np.cos(yaw - self.yaw), np.sin(yaw - self.yaw)
        v = f.qvel[:, :3]
        self.v = np.stack((c0 * v[:, 0] + s0 * v[:, 1], -s0 * v[:, 0] + c0 * v[:, 1]), 1)
        cy, sy = np.cos(yaw), np.sin(yaw)
        self.vb = np.stack((cy * v[:, 0] + sy * v[:, 1], -sy * v[:, 0] + cy * v[:, 1], v[:, 2]), 1)
        self.q = (f.qpos[:, 7:] - self.vars)[:, BACAK]
        self.qd = f.qvel[:, 6:][:, BACAK]
        self.ayak = f.sensor[:, [[40, 41, 42], [43, 44, 45]]]
        self.ayak_v = f.sensor[:, [[31, 32, 33], [28, 29, 30]]]
        fark = self.ayak[:, 0] - self.ayak[:, 1]
        self.aralik = -sy * fark[:, 0] + cy * fark[:, 1]

    def gozlem(self):
        g, rng = self.gurultu, self.rng
        r = lambda a, s: a + g * s * rng.standard_normal(a.shape) if g else a
        gyro = self.f.sensor[:, :3]
        kare = np.concatenate((.25 * r(gyro, .08), 3 * r(self.up, .015), self.f.olcum[:, 9:11], 1.5 * r(self.q, .015)), 1)
        self.gecmis = np.roll(self.gecmis, 1, axis=1)
        self.gecmis[:, 0] = kare
        self.gecmis[self.tazele] = kare[self.tazele][:, None]
        self.tazele[:] = False
        a = 2 * np.pi * self.faz
        x = np.concatenate((self.gecmis[:, GECMIS].reshape(self.n, -1), .1 * r(self.qd, .4),
                            1.5 * (self.hedef - self.vars)[:, BACAK], self.eylem2 * .5,
                            np.stack((np.sin(a), np.cos(a), 4 * self.komut, 10 * (self.T - .4), 10 * (self.r - .6),
                                      0 * a, 2 * np.clip(self.yaw, -1, 1)), 1)), 1)
        self.gercek = 2 * self.vb
        ayr = np.concatenate((self.gercek, 2 * self.vf, 10 * (self.f.qpos[:, 2:3] - .16), self.f.olcum[:, 2:4] / AGIRLIK,
                              10 * self.ayak[:, :, 2], self.surtunme[:, None], 5 * self.f.olcum[:, 6:7]), 1)
        self.ayna = self.faz >= .5
        x[self.ayna] = x[self.ayna][:, self.gs] * self.gi
        ayr[self.ayna] = ayr[self.ayna][:, AYRICALIK_SIRA] * AYRICALIK_ISARET
        self.gercek[self.ayna] *= [1, -1, 1]
        return np.clip(x, -6, 6).astype(np.float32), np.clip(ayr, -6, 6).astype(np.float32)

    def adim(self, eylem):
        w, f = self.w, self.f
        eylem = np.clip(eylem, -4, 4)
        eylem[self.ayna] = eylem[self.ayna][:, AYNA10] * ISARET10
        h = np.tile(self.vars, (self.n, 1))
        h[:, BACAK] += EYLEM_OLCEK * eylem
        yeni = np.clip(np.clip(h, self.hedef - HIZ_SINIRI, self.hedef + HIZ_SINIRI), self.lo, self.hi)
        self.uygulanan = np.where(self.gecikme[:, None], self.hedef, yeni)
        self.hedef = yeni
        itme = np.zeros((self.n, 2))
        if self.zorluk:
            m = self.rng.random(self.n) < DT / 2.5
            itme[m] = self.rng.uniform(-.25, .25, (m.sum(), 2)) * self.zorluk
        self.faz = (self.faz + DT / self.T) % 1.
        f.adim(self.uygulanan, itme)
        self.olc()
        self.t += 1
        o = f.olcum
        # Saat: her ayak çevrimin ilk r bölümünde havada, kalanında yerde; iki ayak yarım çevrim kayık.
        fz = np.stack((self.faz, (self.faz + .5) % 1.), 1)
        r = self.r[:, None]
        k = .035        # geçişlerde yumuşatma
        s = lambda x: 1 / (1 + np.exp(-np.clip(x, -30, 30)))
        sal = s((fz) / k * 2 - 2) * s((r - fz) / k * 2) + s((fz - 1) / k * 2 + 0)
        sal = np.clip(sal, 0, 1)
        self.sal = sal
        yer = 1 - sal
        cift = sal[:, 0] * sal[:, 1]
        self.vf += (self.v - self.vf) * (DT / self.T)[:, None]
        temas = o[:, :2]
        F = np.minimum(o[:, 2:4] / AGIRLIK, 2.)
        av = np.linalg.norm(self.ayak_v[:, :, :2], axis=2)
        p = {}
        ev = self.vf[:, 0] - self.komut
        p["hiz"] = .6 * np.exp(-ev ** 2 / .015) + .4 * np.clip(1 - np.abs(ev) / .3, -1, 1)
        p["yanal"] = np.exp(-self.vf[:, 1] ** 2 / .01)
        p["donus"] = np.exp(-self.yaw ** 2 / .1)
        p["dik"] = np.exp(-(self.egim / 14) ** 2)
        p["temas"] = (np.where(yer > .5, temas, 1 - temas) * 1.4 - .4).sum(1)      # Liang 2026, r_contact
        p["ucus"] = cift * (o[:, 12] * 1.5 - (1 - o[:, 12]) * .8)                  # Liang 2026, r_swing
        taban = f.sensor[:, [[34, 35, 36], [37, 38, 39]]]
        alt = self.ayak[:, :, 2] - .003 - .045 * np.abs(taban[:, :, 2])            # tabanın en alçak ucu
        p["aciklik"] = cift * np.clip(alt.min(1) / .012, 0, 1)
        p["kuvvet"] = -(sal * F).sum(1)                                            # Siekmann 2021
        p["kayma"] = -(yer * np.minimum(av / .5, 2) * temas).sum(1)
        self.kaldir = np.where(temas > 0, 0, np.maximum(self.kaldir, self.ayak[:, :, 2]))
        orta = np.exp(-((fz - r / 2) / .10) ** 2)
        p["kaldirma"] = (orta * np.clip((self.ayak[:, :, 2] - .015) / .03, 0, 1)).sum(1)
        p["acisal"] = -(f.sensor[:, :2] ** 2).sum(1)
        p["tork"] = -(f.tork[:, BACAK] ** 2).sum(1)
        p["eylem"] = -((eylem - self.eylem2) ** 2).sum(1) * .3
        p["ivme"] = -(((self.qd - self.qd_o) / 10) ** 2).sum(1)
        p["darbe"] = -np.maximum(o[:, 4:6] / AGIRLIK - 3., 0).clip(max=6).sum(1)
        p["durus"] = -(self.q[:, [0, 1, 5, 6]] ** 2).sum(1) * 4
        p["aralik"] = -(np.maximum(.10 - self.aralik, 0) + np.maximum(self.aralik - .19, 0))
        p["eklem_hiz"] = -np.maximum(np.abs(self.qd) - 5., 0).sum(1)
        p["taban"] = -(temas * taban[:, :, 2] ** 2).sum(1)
        p["yasam"] = 1.
        dustu = (f.qpos[:, 2] < .105) | (self.egim > 50)
        odul = sum(w[k_] * v for k_, v in p.items()) * .05 - w["dusme"] * .25 * dustu
        self.parca = {k_: float(np.mean(w[k_] * v)) for k_, v in p.items()}
        self.eylem, self.eylem2 = self.eylem2, eylem
        self.qd_o = self.qd.copy()
        bitti = self.t >= 500
        deg = np.flatnonzero((self.t % 200 == 0) & ~bitti & ~dustu)
        if len(deg):       # koşarken komut değişimi
            self.komut_sec(deg)
        return odul.astype(np.float32), dustu, bitti & ~dustu
