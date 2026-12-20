"""Normal yürüyüş ve havadaki ayağı yükselten MuJoCo prototipi."""
import argparse
import csv
import math
import sys
import time
from pathlib import Path

import mujoco
import numpy as np

EV = Path.home()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from duck_sim import DuckSim

AYAKLAR = ("left", "right")
BEKLEMELER = (1.00, 1.12, 1.24)
ILERI_HIZ = 0.15
SALINIM_S = 0.14


class AyakKaldirmaSim(DuckSim):
    def __init__(self, ek_mm):
        super().__init__(str(EV / "Open_Duck_Playground"),
                         str(EV / "Open_Duck_Mini" / "BEST_WALK_ONNX_2.onnx"))
        self.ek_m = ek_mm / 1000
        self.yuruyor = False
        m = self.mj.model
        self.tabanlar = []
        for taraf in AYAKLAR:
            taban = m.geom(f"{taraf}_foot_bottom_tpu").id
            mesh = m.geom_dataid[taban]
            bas = m.mesh_vertadr[mesh]
            vertices = m.mesh_vert[bas:bas + m.mesh_vertnum[mesh]].astype(float)
            eklemler = [f"{taraf}_{ad}" for ad in ("hip_pitch", "knee", "ankle")]
            dofs = [m.joint(ad).dofadr[0] for ad in eklemler]
            motorlar = [m.actuator(ad).id for ad in eklemler]
            self.tabanlar.append((taban, vertices, dofs, motorlar))
        self.hava_suresi = np.zeros(2)
        self.jac = np.zeros((3, m.nv))
        self.onceki_komut = None

    def _policy_tick(self):
        super()._policy_tick()
        if not self.yuruyor or not self.ek_m:
            return
        m, d = self.mj.model, self.mj.data
        dt = self.mj.sim_dt * self.mj.decimation
        temas = self.mj.get_feet_contacts(d)
        for i, (taban, _, dofs, motorlar) in enumerate(self.tabanlar):
            if temas[i]:
                self.hava_suresi[i] = 0
                continue
            self.hava_suresi[i] += dt
            oran = min(self.hava_suresi[i] / SALINIM_S, 1)
            ek_yukseklik = self.ek_m * math.sin(math.pi * oran) ** 2
            # Jacobian: küçük eklem değişimlerini tabanın XYZ hareketine eşler.
            mujoco.mj_jacGeom(m, d, self.jac, None, taban)
            j = self.jac[:, dofs]
            hedef = np.array([0., 0., ek_yukseklik])
            fark = j.T @ np.linalg.solve(j @ j.T + 0.0002 * np.eye(3), hedef)
            d.ctrl[motorlar] += np.clip(fark, -0.10, 0.10)
        if self.onceki_komut is not None:
            limit = self.mj.max_motor_velocity * dt
            d.ctrl[:] = np.clip(d.ctrl, self.onceki_komut - limit, self.onceki_komut + limit)
        aralik = m.actuator_ctrlrange
        d.ctrl[:] = np.clip(d.ctrl, aralik[:, 0], aralik[:, 1])
        self.onceki_komut = d.ctrl.copy()

    def taban_mm(self):
        data = self.mj.data
        zemin_z = data.geom_xpos[self.mj.model.geom("floor").id, 2]
        return [1000 * (data.geom_xpos[g, 2] - zemin_z
                       + np.min(vertices @ data.geom_xmat[g].reshape(3, 3)[2]))
                for g, vertices, _, _ in self.tabanlar]


def tepeler(yukseklik, temas, dt):
    degisim = np.diff(~temas.astype(bool), prepend=False, append=False)
    kenarlar = np.flatnonzero(degisim)
    return [max(yukseklik[bas:son]) for bas, son in zip(kenarlar[::2], kenarlar[1::2])
            if bas > 0 and son < len(temas) and (son - bas) * dt >= 0.05]


def dene(sim, bekleme, viewer=None):
    sim.run(bekleme)
    sim.yuruyor = True
    x0, y0, _, _ = sim.pose()
    yon = sim._yaw()
    dt = sim.mj.sim_dt
    rows = []
    dustu = False
    duvar_baslangici = time.monotonic()
    for i in range(round(10 / dt)):
        if viewer is not None and not viewer.is_running():
            break
        sim.step(vx=ILERI_HIZ, seconds=dt)
        x, y, z, _ = sim.pose()
        sol, sag = sim.taban_mm()
        sol_temas, sag_temas = sim.mj.get_feet_contacts(sim.mj.data)
        yanal = (y-y0)*math.cos(yon) - (x-x0)*math.sin(yon)
        ileri = (x-x0)*math.cos(yon) + (y-y0)*math.sin(yon)
        rows.append((i*dt, sol, sag, sol_temas, sag_temas, ileri, yanal, z))
        dustu = z < 0.10
        if viewer is not None and (i % 10 == 0 or dustu):
            ad = "NORMAL" if not sim.ek_m else "YUKSEK ADIM PROTOTIPI"
            viewer.set_texts((None, None, f"{ad}\nIleri hiz komutu: {ILERI_HIZ:.2f} m/s\n"
                                         f"Taban: sol {sol:.1f} mm | sag {sag:.1f} mm", ""))
            viewer.sync()
            time.sleep(max(0, duvar_baslangici + i*dt - time.monotonic()))
        if dustu:
            break
    if not rows:
        return None, np.empty((0, 8))
    a = np.asarray(rows)
    medianlar = [np.median(p) if p else float("nan")
                 for p in (tepeler(a[:, 1], a[:, 3], dt), tepeler(a[:, 2], a[:, 4], dt))]
    return (sim.ek_m * 1000, bekleme, *medianlar, a[-1, 5], 100 * np.max(np.abs(a[:, 6])),
            int(dustu)), a


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--goster", choices=("normal", "subay"))
    p.add_argument("--ek-mm", type=float, nargs="+")
    args = p.parse_args()
    if any(not 0 <= ek <= 15 for ek in (args.ek_mm or [])):
        p.error("ek-mm 0 ile 15 arasında olmalı")
    if args.goster:
        from mujoco import viewer
        ek = 0. if args.goster == "normal" else (args.ek_mm or [4.])[-1]
        sim = AyakKaldirmaSim(ek)
        with viewer.launch_passive(sim.mj.model, sim.mj.data, show_left_ui=False, show_right_ui=False) as gorunum:
            print(dene(sim, 1.0, gorunum)[0], flush=True)
            while gorunum.is_running():
                time.sleep(.05)
        return

    cases, ornekler = [], {}
    for ek in args.ek_mm or (0., 4., 8.):
        for bekleme in BEKLEMELER:
            sonuc, seri = dene(AyakKaldirmaSim(ek), bekleme)
            cases.append(sonuc)
            if bekleme == BEKLEMELER[0]:
                ornekler[ek] = seri
            print(sonuc, flush=True)
    out = Path(__file__).resolve().parent
    with (out / "microduck_subay_sonuclari.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(("ek_hedef_mm", "bekleme_s", "sol_tepe_mm", "sag_tepe_mm",
                    "ileri_m", "en_buyuk_yanal_cm", "dustu"))
        w.writerows(cases)
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    for i, ax in enumerate(axes):
        for ek, a in ornekler.items():
            ax.plot(a[:, 0], a[:, i+1], label="Normal" if not ek else f"Hedefe +{ek:g} mm",
                    linewidth=1.6)
        ax.set(xlim=(4.4, 6.02), ylabel="Taban yüksekliği (mm)",
               title=("Sol ayak", "Sağ ayak")[i])
        ax.axhline(0, color="#aaa", lw=.8)
        ax.grid(alpha=.18)
    axes[0].legend(frameon=False, ncol=3)
    axes[-1].set_xlabel("Yürüyüş başlangıcından itibaren süre (s)")
    fig.suptitle("Microduck · Yüksek adım prototipi", fontsize=17, weight="bold")
    fig.tight_layout()
    fig.savefig(out / "microduck_subay_karsilastirma.png", dpi=150)


if __name__ == "__main__":
    main()
