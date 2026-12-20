"""4 N yanal itme için IMU geri beslemeli toparlanma taraması."""
import argparse
import copy
import csv
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path

import mujoco
import numpy as np

from microduck_4N_imu import DuckSim, HOME, DT

DURUM = mujoco.mjtState.mjSTATE_INTEGRATION
POLITIKA_DURUMU = ("last_action", "last_last_action", "last_last_last_action",
                   "motor_targets", "prev_motor_targets", "imitation_i", "imitation_phase")


@dataclass(frozen=True)
class Ayar:
    kp: float = 0.
    kd: float = 0.
    adim: float = 0.
    ileri: float = 1.
    sure: float = .4
    esik: float = .035


NORMAL = Ayar()
FAZ_TARAMA = (3., 3.18, 3.36)
FAZ_DOGRULAMA = (2.88, 3.06, 3.24, 3.42, 3.60, 3.78)


class Toparlanma(DuckSim):
    def __init__(self):
        super().__init__(str(HOME / "Open_Duck_Playground"),
                         str(HOME / "Open_Duck_Mini" / "BEST_WALK_ONNX_2.onnx"))
        m, d = self.mj.model, self.mj.data
        self.govde = m.jnt_bodyid[m.joint(self.mj.floating_base_name).id]
        self.imu = m.site("imu").id
        self.jac = np.empty((3, m.nv))
        self.jac_rot = np.empty_like(self.jac)
        self.ayaklar = []
        for taraf in ("left", "right"):
            adlar = [f"{taraf}_{eklem}" for eklem in
                     ("hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle")]
            self.ayaklar.append((m.geom(f"{taraf}_foot_bottom_tpu").id,
                                 [m.joint(ad).dofadr[0] for ad in adlar],
                                 [m.actuator(ad).id for ad in adlar]))
        self.ayar = NORMAL
        self.etki = 0.
        self.son_komut = d.ctrl.copy()

    def kaydet(self):
        mj = self.mj
        state = np.empty(mujoco.mj_stateSize(mj.model, DURUM))
        mujoco.mj_getState(mj.model, mj.data, state, DURUM)
        politika = {ad: copy.deepcopy(getattr(mj, ad)) for ad in POLITIKA_DURUMU}
        return state, politika, self._counter, self._yaw_prev, self.yaw_total

    def yukle(self, kayit):
        state, politika, self._counter, self._yaw_prev, self.yaw_total = kayit
        mj = self.mj
        for ad, deger in politika.items():
            setattr(mj, ad, copy.deepcopy(deger))
        mujoco.mj_setState(mj.model, mj.data, state, DURUM)
        mujoco.mj_forward(mj.model, mj.data)
        self.son_komut = mj.data.ctrl.copy()
        self.etki = self.kalan = 0.

    def eksenler(self):
        yaw = self._yaw()
        return np.array([np.cos(yaw), np.sin(yaw), 0.]), np.array([-np.sin(yaw), np.cos(yaw), 0.])

    def kontrol(self, vx, referans_egim):
        d = self.mj.data
        ileri, sol = self.eksenler()
        up = d.xmat[self.govde].reshape(3, 3)[:, 2]
        egim = np.arctan2(up @ sol, up[2]) - referans_egim
        gyro = ileri @ d.site_xmat[self.imu].reshape(3, 3) @ d.sensor("gyro").data
        a = self.ayar
        tahmin = egim - .10 * gyro
        if abs(tahmin) > a.esik:
            self.kalan = a.sure
        self.etki = a.kp * egim - a.kd * gyro if self.kalan > 0 else 0.
        self.kalan = max(0., self.kalan - DT)
        # Positive vy moves toward the left in the robot's command frame.
        vy = np.clip(self.etki, -.20, .20)
        aktif = self.kalan > 0 and a != NORMAL
        komut = vx * a.ileri if aktif and vx else vx
        if aktif and vx == 0 and a.ileri < 0:
            komut = -a.ileri
        self.step(vx=komut, vy=float(vy), seconds=DT)
        return egim, gyro, vy, komut

    def _policy_tick(self):
        super()._policy_tick()
        mj = self.mj
        m, d = mj.model, mj.data
        adim = self.ayar.adim
        if adim and abs(self.etki) > .003:
            ileri, sol = self.eksenler()
            temas = mj.get_feet_contacts(d)
            for i, (geom, dofs, motor) in enumerate(self.ayaklar):
                # Extra lateral placement for the swing foot. Negative settings
                # test a stance-foot correction instead.
                if temas[i] != (adim < 0):
                    continue
                mujoco.mj_jacGeom(m, d, self.jac, self.jac_rot, geom)
                j = np.stack((ileri @ self.jac[:, dofs], sol @ self.jac[:, dofs],
                              self.jac[2, dofs], .035 * (ileri @ self.jac_rot[:, dofs])))
                dy = np.clip(adim * self.etki, -.045, .045)
                du = j.T @ np.linalg.solve(j @ j.T + .0005 * np.eye(4),
                                           [0., dy, 0., 0.])
                d.ctrl[motor] += np.clip(du, -.26, .26)
        if adim:
            lim = mj.max_motor_velocity * DT
            d.ctrl[:] = np.clip(d.ctrl, self.son_komut - lim, self.son_komut + lim)
            d.ctrl[:] = np.clip(d.ctrl, *m.actuator_ctrlrange.T)
        self.son_komut = d.ctrl.copy()


def baslangiclar(sim, ilk):
    sim.yukle(ilk)
    kayitlar, egimler = {}, {}
    d = sim.mj.data
    for i in range(round(max((*FAZ_TARAMA, *FAZ_DOGRULAMA)) / DT) + 1):
        t = round(i * DT, 2)
        _, sol = sim.eksenler()
        up = d.xmat[sim.govde].reshape(3, 3)[:, 2]
        egimler[t] = np.arctan2(up @ sol, up[2])
        if t in (*FAZ_TARAMA, *FAZ_DOGRULAMA):
            kayitlar[t] = sim.kaydet()
        sim.step(vx=sim.tarama_vx, seconds=DT)
    return kayitlar, egimler


def dene(sim, bas, bekleme, kuvvet, ayar, iz=False):
    kayit, egimler = bas
    sim.yukle(kayit[bekleme])
    sim.ayar = ayar
    d = sim.mj.data
    _, sol = sim.eksenler()
    z_min = float("inf")
    tepe = 0.
    izler = []
    son = []
    t0 = d.time
    for i in range(round(4. / DT)):
        kuv = kuvvet if i < round(1. / DT) else 0.
        d.xfrc_applied[sim.govde, :3] = kuv * sol
        if ayar == NORMAL:
            sim.step(vx=sim.tarama_vx, seconds=DT)
            vx, vy = sim.tarama_vx, 0.
        else:
            _, _, vy, vx = sim.kontrol(sim.tarama_vx, egimler[bekleme] if not sim.tarama_vx else 0.)
        z = d.qpos[sim._qadr + 2]
        tilt = np.degrees(np.arccos(np.clip(d.xmat[sim.govde, 8], -1., 1.)))
        dustu = z < .10 or tilt >= 60.
        z_min = min(z_min, z)
        tepe = max(tepe, tilt)
        if i >= round(3. / DT):
            son.append(tilt)
        if iz:
            gyro = sim.eksenler()[0] @ d.site_xmat[sim.imu].reshape(3, 3) @ d.sensor("gyro").data
            ileri, _ = sim.eksenler()
            linvel = d.qvel[sim._qadr:sim._qadr+3]
            izler.append((d.time-t0, kuv, tilt, np.degrees(gyro), vx, vy,
                          float(ileri @ linvel), float(sol @ linvel), z,
                          *np.degrees(d.ctrl)))
        if dustu:
            break
    d.xfrc_applied[sim.govde] = 0.
    ayakta = not dustu
    # Return to within five degrees of the undisturbed peak (about 5.5 degrees).
    toparladi = ayakta and max(son) <= 10.5
    return (int(ayakta), int(toparladi), round((i+1)*DT, 3), float(tepe), z_min), izler


def adaylar():
    yield NORMAL
    for kp, kd, ileri, esik in product((-1.4, -.65, .45, 1.1, 2.1), (.07, .24, .48),
                                       (0., .5, 1.), (.025, .065)):
        yield Ayar(kp, np.copysign(kd, kp), ileri=ileri, esik=esik)
    for kp, adim, ileri in product((-.75, .85, 1.85), (-.28, -.12, .14, .32),
                                   (-.12, 0., 1.)):
        yield Ayar(kp, np.copysign(.22, kp), adim=adim, ileri=ileri, esik=.025)


def puan(sonuc):
    return (sum(r[0] for r in sonuc), sum(r[1] for r in sonuc),
            sum(r[2] for r in sonuc), -np.mean([r[3] for r in sonuc]))


def tablo_yaz(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(("vx_komut_m_s", "itme_baslangic_s", "kuvvet_N", *asdict(rows[0][3]),
                    "ayakta", "egim_toparladi", "izlem_s", "tepe_egim_deg", "min_z_m"))
        for vx, t, f, a, sonuc in rows:
            w.writerow((vx, t, f, *asdict(a).values(), *sonuc))


def tara(sim, ilk, out):
    tarama, dogrulama = [], []
    secimler = {}
    for vx in (0., .15):
        sim.tarama_vx = vx
        bas = baslangiclar(sim, ilk)
        kosullar = list(product(FAZ_TARAMA, (-4., 4.)))
        skorlar = []
        for i, a in enumerate(adaylar(), 1):
            testler = [dene(sim, bas, t, f, a)[0] for t, f in kosullar]
            tarama.extend((vx, t, f, a, r) for (t, f), r in zip(kosullar, testler))
            skorlar.append((puan(testler), a))
            if i % 25 == 0:
                print(f"Tarama vx={vx:.2f}, {i} aday, en iyi {max(s for s, _ in skorlar)[:2]}", flush=True)
        en_iyi = sorted(skorlar, key=lambda r: r[0], reverse=True)[:8]
        secimler[vx] = en_iyi[0][1]
        for a in dict.fromkeys((NORMAL, *(a for _, a in en_iyi))):
            kosullar = product(FAZ_DOGRULAMA, (0., -4., 4.)) if a in (NORMAL, en_iyi[0][1]) else product(FAZ_DOGRULAMA, (-4., 4.))
            for t, f in kosullar:
                r, _ = dene(sim, bas, t, f, a)
                dogrulama.append((vx, t, f, a, r))
        print(f"SEÇİM {vx} {en_iyi[0]}", flush=True)
        tablo_yaz(out / "microduck_toparlanma_tarama.csv", tarama)
        tablo_yaz(out / "microduck_toparlanma_dogrulama.csv", dogrulama)
    with (out / "microduck_toparlanma_secilen_izler.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(("vx_kosul", "kuvvet_kosul", "kontrol", "itme_baslangic_s", "zaman_s", "kuvvet_N",
                    "govde_egim_deg", "gyro_deg_s", "vx_komut", "vy_komut",
                    "ileri_hiz_m_s", "yanal_hiz_m_s", "govde_z_m",
                    *(ad + "_hedef_deg" for ad in sim.mj.actuator_names)))
        for vx, ayar in secimler.items():
            sim.tarama_vx = vx
            bas = baslangiclar(sim, ilk)
            for t, f in product(FAZ_DOGRULAMA, (-4., 4.)):
                for ad, a in (("mevcut", NORMAL), ("adim", ayar)):
                    r, iz = dene(sim, bas, t, f, a, iz=True)
                    w.writerows((vx, f, ad, t, *row) for row in iz)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cikti", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    args.cikti.mkdir(parents=True, exist_ok=True)
    sim = Toparlanma()
    sim.run(1.)
    tara(sim, sim.kaydet(), args.cikti)


if __name__ == "__main__":
    main()
