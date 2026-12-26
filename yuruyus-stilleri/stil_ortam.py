"""Stil eğitimi ortamı: N robotluk toplu fizik, referans takibi gözlemi ve ödülü."""
import ctypes
from pathlib import Path
import subprocess
import sys
import tempfile

import mujoco
import numpy as np

BURASI = Path(__file__).resolve().parent
sys.path.insert(0, str(BURASI.parent / "denge-kontrolu"))
import ortam as toplu                      # denge-kontrolu/ortam.py: çok iş parçacıklı MuJoCo adımlayıcı
from referans import BACAK, DT, Referans
from kontrol import EYLEM, GECIKME, HIZ_SINIR, RAMPA, gozlem_kur

p_ = toplu.p_


def derle():
    mj = Path(mujoco.__file__).parent
    kaynak = BURASI / "fizik_ek.cpp"
    lib = Path(tempfile.gettempdir()) / f"microduck_stil_{int(kaynak.stat().st_mtime)}.so"
    if not lib.exists():
        so = next(p for p in mj.iterdir() if p.name.startswith("libmujoco") and p.suffix != ".py")
        subprocess.run(["g++", "-O3", "-march=native", "-std=c++17", "-shared", "-fPIC", str(kaynak),
                        f"-I{mj/'include'}", str(so), f"-Wl,-rpath,{mj}", "-pthread", "-o", str(lib)], check=True)
    return ctypes.CDLL(str(lib))


class Fizik(toplu.Fizik):
    def __init__(self, n, is_parcacigi=4):
        eski, toplu.derle = toplu.derle, derle
        try:
            super().__init__(n, is_parcacigi)
        finally:
            toplu.derle = eski
        self.site = [self.m.site(f"{t}_foot").id for t in ("left", "right")]
        self.yer, self.eksen = np.zeros((n, 2, 3)), np.zeros((n, 2, 3, 3))
        self.carpisma = np.zeros(n, np.uint8)

    def ayak(self):
        self.lib.ayaklar(self.o, *self.site, p_(self.yer), p_(self.eksen), p_(self.carpisma))


def us(x, olcek):
    return np.exp(-x / olcek)


class Ortam:
    """Ödül, referans harekete benzerliği (DeepMimic yaklaşımı) ve yürüyüş ölçütlerini puanlar."""

    def __init__(self, stil, n, tohum, agirlik=None, itme=.35, is_parcacigi=4):
        self.f, self.n, self.s = Fizik(n, is_parcacigi), n, stil
        self.rng = np.random.default_rng(tohum)
        self.ref = Referans(self.f.m, stil)
        m = self.f.m
        self.vars = m.keyframe("home").ctrl.copy()
        self.lo, self.hi = m.actuator_ctrlrange.T
        self.itme_hizi = itme
        self.w = dict(eklem=1.2, egim=1.2, yukseklik=.4, hiz=1.2, yon=1.0, ayak=1.2, temas=1.4, yasam=.5,
                      eylem=.03, degisim=.10, tork=.015, carpisma=.6, kayma=.6) | (agirlik or {})
        z = lambda *b: np.zeros((n, *b))
        self.faz, self.siddet, self.siddet_hedef = z(), z(), np.ones(n)
        self.hedef, self.a1, self.a2 = np.tile(self.vars, (n, 1)), z(10), z(10)
        self.yaw, self.yaw_onceki, self.vf = z(), z(), z(2)
        self.gecmis = np.zeros((n, max(GECIKME) + 1, 21))
        self.tazele = np.ones(n, bool)
        self.t, self.sonraki_itme, self.sonraki_dur = (np.zeros(n, int) for _ in range(3))
        self.sure = np.zeros(n, int)
        self.surtunme = np.full(n, .6)
        for i in range(n // 2, n):
            self.surtunme[i] = self.rng.uniform(.45, .95)
            self.f.degistir(i, self.surtunme[i], self.rng.uniform(.9, 1.1, m.nu))
        self.ev = self.f.sim.kaydet()[0]
        self.nq, self.nv = m.nq, m.nv
        self.sifirla(np.arange(n))
        self.yenile()

    # --- durum ------------------------------------------------------------------------
    def sifirla(self, idx):
        """Başlangıçların çoğu referans üzerinde (hareket içinden), kalanı durarak başlar."""
        r = self.rng
        for i in idx:
            u = r.random()
            faz = r.random()
            s = self.ev.copy()
            # mjSTATE_INTEGRATION: zaman, qpos, qvel, ...
            if u < .65:
                son = len(self.ref.tablo) - 1
                j = son if u < .5 else int(r.integers(1, son + 1))
                sd = j / son
                k = int(faz * 64)
                faz = k / 64
                q = self.ref.qpos[j, k].copy()
                q2 = self.ref.qpos[j, (k + 1) % 64]
                dt = self.s.periyot / 64
                v = np.zeros(self.nv)
                mujoco.mj_differentiatePos(self.f.m, v, dt, q, q2)
                v[0] += sd * self.s.hiz
                q[7:] += r.normal(0, .03, self.nq - 7)
                v[:6] += r.normal(0, .08, 6)
                q[2] += .003
                s[1:1 + self.nq], s[1 + self.nq:1 + self.nq + self.nv] = q, v
                self.siddet[i] = sd
                self.hedef[i] = self.ref.tablo[j, k, :14]
            else:
                s[1 + 7:1 + self.nq] += r.normal(0, .03, self.nq - 7)
                self.siddet[i] = 0.
                self.hedef[i] = self.vars
            self.f.durum_ver(i, s)
            self.faz[i] = faz
        k = len(idx)
        self.siddet_hedef[idx] = 1.
        self.a1[idx] = self.a2[idx] = 0
        self.t[idx] = 0
        self.sure[idx] = r.integers(300, 600, k)
        self.sonraki_itme[idx] = r.integers(60, 200, k)
        self.sonraki_dur[idx] = np.where(r.random(k) < .3, r.integers(150, 400, k), 10 ** 9)
        self.vf[idx] = np.stack((self.siddet[idx] * self.s.hiz, np.zeros(k)), 1)
        self.yaw[idx] = 0
        self.tazele[idx] = True

    def yenile(self, idx=None):
        idx = np.arange(self.n) if idx is None else idx
        self.f.oku(idx)
        self.f.ayak()
        R = self.f.govde[idx, :9].reshape(-1, 3, 3)
        self.yaw_onceki[idx] = np.arctan2(R[:, 1, 0], R[:, 0, 0])
        self.olc()
        self.yaw[idx] = 0
        self.son_yer = self.f.yer.copy()

    def olc(self):
        f = self.f
        f.ayak()
        R = self.R = f.govde[:, :9].reshape(-1, 3, 3)
        yaw = np.arctan2(R[:, 1, 0], R[:, 0, 0])
        self.yaw += (yaw - self.yaw_onceki + np.pi) % (2 * np.pi) - np.pi
        self.yaw_onceki = yaw
        self.yukari = R[:, 2].copy()
        # ilerleme ekseni: gövdenin salınımsız yönü (yaw - referans dönmesi)
        self.r = self.ref.al(self.faz, self.siddet)
        yy = yaw - self.r[:, 18]
        c, s = self.c, self.sn = np.cos(yy), np.sin(yy)
        v = f.qvel[:, :3]
        self.v = np.stack((c * v[:, 0] + s * v[:, 1], -s * v[:, 0] + c * v[:, 1]), 1)
        d = f.yer - f.govde[:, None, 9:12]
        self.ayak = np.stack((c[:, None] * d[..., 0] + s[:, None] * d[..., 1],
                              -s[:, None] * d[..., 0] + c[:, None] * d[..., 1], d[..., 2]), -1)
        self.yaw_h = self.yaw - self.r[:, 18]

    def gozlem(self):
        g, f = self.rng, self.f
        gr = lambda a, s: a + s * g.standard_normal(a.shape)
        kare = np.concatenate((.5 * gr(f.sensor[:, :3], .05), 3 * gr(self.yukari, .01), .1 * gr(f.sensor[:, 6:9], .3),
                               f.temas, 2 * gr(f.qpos[:, 7:] - self.vars, .01)[:, BACAK]), 1)
        self.gecmis = np.roll(self.gecmis, 1, 1)
        self.gecmis[:, 0] = kare
        self.gecmis[self.tazele] = kare[self.tazele][:, None]
        self.tazele[:] = False
        x = gozlem_kur(self.gecmis, gr(f.qvel[:, 6:], .3), self.hedef, self.vars, self.r, self.a1, self.a2,
                       self.faz, self.siddet, gr(self.yaw_h, .01))
        vh = self.siddet * self.s.hiz
        ayr = np.concatenate((3 * self.v, 3 * self.vf, 3 * vh[:, None], 10 * (f.govde[:, 11:12] - self.r[:, 14:15]),
                              self.surtunme[:, None], (20 * (self.ayak - self.r[:, 19:25].reshape(-1, 2, 3))).reshape(self.n, 6)), 1)
        return x.clip(-8, 8).astype(np.float32), ayr.clip(-8, 8).astype(np.float32)

    # --- adım ve ödül -------------------------------------------------------------------
    def adim(self, eylem):
        f, w, r0 = self.f, self.w, self.rng
        a = np.clip(eylem, -4, 4)
        self.siddet += np.clip(self.siddet_hedef - self.siddet, -DT / RAMPA, DT / RAMPA)
        self.faz = (self.faz + DT / self.s.periyot * (self.siddet > 0)) % 1.
        r = self.ref.al(self.faz, self.siddet)
        h = r[:, :14].copy()
        h[:, BACAK] += EYLEM * a
        self.hedef = np.clip(np.clip(h, self.hedef - HIZ_SINIR, self.hedef + HIZ_SINIR), self.lo, self.hi)
        f.adim(self.hedef, np.zeros((self.n, 4)))
        self.t += 1
        self.olc()
        r = self.r
        # hız: bir çevrimin ortalamasına yakın süzgeç
        self.vf += (self.v - self.vf) * DT / (.5 * self.s.periyot)
        vh = self.siddet * self.s.hiz
        q = f.qpos[:, 7:]
        e_eklem = ((q - r[:, :14])[:, BACAK] ** 2).mean(1)
        e_egim = ((self.yukari - r[:, 15:18]) ** 2).sum(1)
        e_ayak = ((self.ayak - r[:, 19:25].reshape(-1, 2, 3)) ** 2 * [1., 2., 1.]).sum((1, 2))
        e_hiz = (self.vf[:, 0] - vh) ** 2 + self.vf[:, 1] ** 2
        temas = (f.temas == r[:, 25:27]).mean(1)
        # yerdeki ayağın kayması
        kay = np.linalg.norm((f.yer - self.son_yer)[..., :2], axis=-1) / DT
        self.son_yer = f.yer.copy()
        kay = (np.minimum(kay, .5) * f.temas).sum(1)
        terim = dict(eklem=us(e_eklem, .02), egim=us(e_egim, .008), yukseklik=us((f.govde[:, 11] - r[:, 14]) ** 2, 1.5e-4),
                     hiz=us(e_hiz, .004), yon=us(self.yaw_h ** 2, .03), ayak=us(e_ayak, .0025), temas=temas,
                     yasam=np.ones(self.n), eylem=-(a ** 2).mean(1),
                     degisim=-((a - 2 * self.a1 + self.a2) ** 2).mean(1) - ((a - self.a1) ** 2).mean(1),
                     tork=-(f.tork ** 2).mean(1), carpisma=-f.carpisma.astype(float), kayma=-kay)
        self.terim = {k: float(v.mean()) for k, v in terim.items()}
        self.a2, self.a1 = self.a1, a
        egim = np.degrees(np.arccos(np.clip(self.R[:, 2, 2], -1, 1)))
        dustu = (f.govde[:, 11] < .11) | (egim > 45)
        odul = .1 * sum(w[k] * v for k, v in terim.items()) - 1.5 * dustu
        zaman = (self.t >= self.sure) & ~dustu
        # hafif itme: gövde hızına ani darbe (dayanıklılık için)
        for i in np.flatnonzero(self.t == self.sonraki_itme):
            s = f.durum_al(i)
            aci, b = r0.uniform(0, 2 * np.pi), r0.uniform(0, self.itme_hizi)
            s[1 + self.nq:3 + self.nq] += b * np.array([np.cos(aci), np.sin(aci)])
            f.durum_ver(i, s)
            self.sonraki_itme[i] += r0.integers(80, 220)
        dur = self.t == self.sonraki_dur
        self.siddet_hedef[dur] = 0.
        return odul.astype(np.float32), dustu, zaman
