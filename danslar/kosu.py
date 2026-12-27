"""Bir dansın fizik simülasyonunda koşulması, ölçümü ve kabul ölçütleri.

Kabul ölçütleri (doğrulamadan önce belirlendi):
  ayakta   : dans boyunca ve sonrasındaki 2 s'de düşme yok (gövde < 10 cm veya eğim >= 60 derece düşmedir)
  figür    : planlanan ayak kaldırmaların en az %90'ı gerçekleşti. Bir kaldırma, ayak planlanan
             yüksekliğin en az yarısına çıkmış ve planlanan basma anının en çok 0,10 s uzağında
             yere değmişse gerçekleşmiş sayılır.
  durus    : son 1 s'de eğim <= 10,5 derece ve ortalama gövde hızı <= 0,05 m/s
  basari   : üçü birden
"""
from pathlib import Path
import sys

import mujoco
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "denge-kontrolu"))
from deney import DUSME_EGIM, MIN_YUKSEKLIK, OrijinalRobot, sessiz
from koreografi import DANSLAR, DT
from kontrol import BACAK, DansKontrol
from referans import kuat, uret

DURUS = 2.                   # s, danstan sonra ayakta izleme
ZEMIN_PAY = .004             # m


def robot():
    return sessiz(OrijinalRobot)


def referanslar(sim, adlar=None):
    return {ad: uret(DANSLAR[ad](), sim) for ad in (adlar or DANSLAR)}


def yerlestir(sim, ref, rng=None):
    """Robotu dansın başlangıç duruşuna koyar; rng verilirse duruş bozulur (bağımsız başlangıç)."""
    sim.sifirla()
    d = sim.mj.data
    q, rpy, yaw = ref.q[0].copy(), ref.rpy[0].copy(), 0.
    if rng is not None:
        q += rng.normal(0, .035, 14)
        rpy = rpy + rng.normal(0, .02, 3)
        yaw = rng.uniform(-np.pi, np.pi)
    d.qpos[:2], d.qpos[2] = 0., ref.kok[0, 2] + .002
    d.qpos[3:7] = kuat(rpy[0], rpy[1], rpy[2] + yaw)
    d.qpos[7:] = q
    if rng is not None:
        d.qvel[:3], d.qvel[3:6] = rng.normal(0, .03, 3), rng.normal(0, .15, 3)
    d.ctrl[:] = np.clip(ref.q[0], *sim.mj.model.actuator_ctrlrange.T)
    mujoco.mj_forward(sim.mj.model, d)
    sim._yaw_prev, sim.yaw_total = sim._yaw(), 0.


class DansKosu:
    def __init__(self, sim, ref, kontrol, itme=None):
        self.sim, self.ref, self.k = sim, ref, kontrol
        m, d = sim.mj.model, sim.mj.data
        kontrol.basla()
        self.site = [m.site(a).id for a in ("left_foot", "right_foot")]
        self.va = m.jnt_dofadr[m.actuator_trnid[:, 0]]
        self.qa = m.jnt_qposadr[m.actuator_trnid[:, 0]]
        self.N = len(ref.q) + round(DURUS / DT)
        self.i, self.dustu, self.satir = 0, False, []
        self.itme = itme                       # (başlangıç s, süre s, Fx, Fy) dünya ekseninde
        self.F = np.zeros(3)
        self.p0, self.y0 = d.qpos[:2].copy(), sim._yaw()

    @property
    def bitti(self):
        return self.i >= self.N

    def ilerle(self, bol=1, ara=None):
        sim = self.sim
        m, d = sim.mj.model, sim.mj.data
        self.F[:] = 0.
        if self.itme and self.itme[0] <= self.i * DT < self.itme[0] + self.itme[1]:
            self.F[:2] = self.itme[2:]
        temas500 = np.zeros((10, 2), bool)

        def fizik(ctrl):
            d.ctrl[:] = ctrl
            d.xfrc_applied[sim.mj.model.body("trunk_assembly").id, :3] = self.F
            for j in range(10):
                mujoco.mj_step(m, d)
                temas500[j] = sim.mj.get_feet_contacts(d)
                if ara and (j + 1) % (10 // bol) == 0:
                    ara()
            d.xfrc_applied[:] = 0.
        self.k.adim(fizik)
        self.i += 1
        t = min(self.i, len(self.ref.q) - 1)
        R = d.xmat[sim.govde].reshape(3, 3)
        c, s = np.cos(self.y0), np.sin(self.y0)
        p = d.qpos[:2] - self.p0
        r = dict(t=self.i * DT, vurus=float(self.ref.vurus_t[t]), egim=float(np.degrees(np.arccos(np.clip(R[2, 2], -1, 1)))),
                 roll=float(np.degrees(np.arctan2(R[2, 1], R[2, 2]))), pitch=float(np.degrees(np.arcsin(np.clip(-R[2, 0], -1, 1)))),
                 yaw=float(np.degrees(self.k.yaw - self.ref.rpy[0, 2])), z=float(d.qpos[2]), x=float(c * p[0] + s * p[1]), y=float(-s * p[0] + c * p[1]),
                 hiz=float(np.linalg.norm(d.qvel[:2])), sol=int(temas500[-1, 0]), sag=int(temas500[-1, 1]),
                 sol_plan=int(self.ref.temas[t, 0]), sag_plan=int(self.ref.temas[t, 1]),
                 sol_z=float(d.site_xpos[self.site[0], 2]), sag_z=float(d.site_xpos[self.site[1], 2]),
                 kuvvet=float(np.linalg.norm(self.F)))
        r["ref_x"], r["ref_y"] = (float(self.ref.kok[t, j] - self.ref.kok[0, j]) for j in (0, 1))
        for i, ad in enumerate(sim.mj.actuator_names):
            r |= {f"{ad}_ref": float(self.ref.q[t, i]), f"{ad}_hedef": float(d.ctrl[i]), f"{ad}_aci": float(d.qpos[self.qa[i]]),
                  f"{ad}_tork": float(d.actuator_force[i]), f"{ad}_hiz": float(d.qvel[self.va[i]])}
        self.satir.append(r)
        if not self.dustu and (r["z"] < MIN_YUKSEKLIK or r["egim"] >= DUSME_EGIM):
            self.dustu, self.dusme_s = True, r["t"]
        return r

    def kaldirmalar(self):
        """Her planlı ayak kaldırma için (ayak, plan basma anı, plan yükseklik, ölçülen yükseklik, zaman hatası, oldu mu)."""
        c = []
        n = len(self.satir)
        for a, ad in enumerate(("sol", "sag")):
            pl = self.ref.temas[:, a].astype(int)
            kalk, bas = np.flatnonzero(np.diff(pl) < 0) + 1, np.flatnonzero(np.diff(pl) > 0) + 1
            z = np.array([r[ad + "_z"] for r in self.satir])
            te = np.array([r[ad] for r in self.satir])
            for k, b in zip(kalk, bas):
                if b + 8 >= n:
                    c.append((ad, b * DT, 0., 0., np.nan, 0))
                    continue
                # satir[i] = (i+1). adım; referans kare numarası adım numarasıdır
                plan = float(self.ref.ayak[k:b, a, 2].max())
                tepe_i = k - 1 + int(z[k - 1:b + 2].argmax())
                olc = float(z[tepe_i] - ZEMIN_PAY)
                ilk = next((j for j in range(tepe_i, min(n, b + 25)) if te[j]), None)
                hata = np.nan if ilk is None else (ilk + 1 - b) * DT
                c.append((ad, b * DT, plan, olc, hata, int(olc >= .5 * plan and abs(hata) <= .10 + 1e-9)))
        return c

    def sonuc(self):
        S = self.satir
        kal = self.kaldirmalar()
        w = S[-round(1 / DT):]
        durus = not self.dustu and self.bitti and max(r["egim"] for r in w) <= 10.5 and np.mean([r["hiz"] for r in w]) <= .05
        oran = np.mean([k[5] for k in kal]) if kal else 1.
        ad = np.array(self.sim.mj.actuator_names)[BACAK]
        e = np.array([[r[a + "_aci"] - r[a + "_ref"] for a in ad] for r in S])
        son = S[-1]
        f = np.array([[r["x"] - r["ref_x"], r["y"] - r["ref_y"]] for r in S])
        h = [abs(k[4]) for k in kal if np.isfinite(k[4])]
        return dict(ayakta=int(not self.dustu), figur=int(not self.dustu and oran >= .9), durus=int(durus),
                    basari=int(durus and oran >= .9), dusme_s=round(self.dusme_s, 2) if self.dustu else None,
                    kaldirma=f"{sum(k[5] for k in kal)}/{len(kal)}", basma_hatasi_ms=round(1000 * float(np.mean(h))) if h else None,
                    eklem_rms_deg=round(float(np.degrees(np.sqrt((e ** 2).mean()))), 2), tepe_egim_deg=round(max(r["egim"] for r in S), 1),
                    konum_sapma_cm=round(100 * float(np.linalg.norm(f[-1])), 1),
                    yon_sapma_deg=round(son["yaw"] - float(np.degrees(self.ref.rpy[-1, 2] - self.ref.rpy[0, 2])), 1),
                    tork_tepe_Nm=round(max(abs(r[a + "_tork"]) for r in S for a in ad), 2),
                    eklem_hizi_tepe=round(max(abs(r[a + "_hiz"]) for r in S for a in ad), 2))


def kos(sim, ref, kontrol, rng=None, itme=None):
    yerlestir(sim, ref, rng)
    k = DansKosu(sim, ref, kontrol, itme)
    while not (k.bitti or k.dustu):
        k.ilerle()
    return k
