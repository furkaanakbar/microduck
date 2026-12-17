"""Microduck yürüyüş deneyi. Ekranlı kullanım için mjpython ile --goster kullanın."""
import argparse
import csv
import math
import sys
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import mujoco
import numpy as np

DT = 0.02
DUSME_Z = 0.10
ETKI_BASLANGICI = 150
ITME_BITISI = 200
ADIM_SAYISI = 500
BEKLEMELER = (1.00, 1.12, 1.24, 1.36, 1.48)


@dataclass(frozen=True)
class Kosul:
    ad: str
    surtunme: float = 0.60
    itme: float = 0.0
    ruzgar: float | None = None


DEMOLAR = {
    k.ad: k for k in (
        Kosul("normal"),
        Kosul("zemin_030", 0.30),
        Kosul("kaygan", 0.15),
        Kosul("cok_kaygan", 0.08),
        Kosul("itme", itme=2.0),
        Kosul("kaygan_itme", 0.15, itme=2.0),
        Kosul("dusme", itme=4.0),
        Kosul("durgun_hava", ruzgar=0.0),
        Kosul("ruzgar_4", ruzgar=4.0),
        Kosul("ruzgar", ruzgar=8.0),
        Kosul("ters_ruzgar", ruzgar=-8.0),
        Kosul("kaygan_ruzgar", 0.15, ruzgar=8.0),
    )
}


def geometri(sahne, tur, boyut, konum, matris, renk):
    g = sahne.geoms[sahne.ngeom]
    mujoco.mjv_initGeom(g, tur, np.asarray(boyut, dtype=float),
                       np.asarray(konum, dtype=float), matris.ravel(), np.asarray(renk))
    sahne.ngeom += 1
    return g


def baglanti(sahne, tur, a, b, kalinlik, renk):
    g = geometri(sahne, tur, np.zeros(3), np.zeros(3), np.eye(3), renk)
    mujoco.mjv_connector(g, tur, kalinlik, np.asarray(a), np.asarray(b))


class DeneyGorunumu:
    def __init__(self, pencere, kosul, x0, y0, yon):
        self.pencere = pencere
        self.kosul = kosul
        self.baslangic = np.array([x0, y0, 0.0])
        self.ileri = np.array([math.cos(yon), math.sin(yon), 0.0])
        self.yanal = np.array([-self.ileri[1], self.ileri[0], 0.0])
        self.iz = deque([(x0, y0, 0.009)], maxlen=110)
        self.kaygan = kosul.surtunme < DEMOLAR["normal"].surtunme
        self.zemin_matris = np.column_stack((self.ileri, self.yanal, (0, 0, 1)))
        with pencere.lock():
            pencere.cam.lookat[:] = self.baslangic + 0.48 * self.ileri + (0, 0, 0.12)
            pencere.cam.distance = 1.9
            pencere.cam.azimuth = math.degrees(yon) + 65
            pencere.cam.elevation = -48

    def guncelle(self, adim, sure, konum, govde_merkezi, en_cok_sapma, dustu):
        kosul = self.kosul
        itiliyor = bool(kosul.itme) and ETKI_BASLANGICI <= adim < ITME_BITISI
        ruzgar_aktif = bool(kosul.ruzgar) and adim >= ETKI_BASLANGICI
        bitti = dustu or adim == ADIM_SAYISI - 1
        if adim % 5 == 0 or bitti:
            self.iz.append((konum[0], konum[1], 0.009))

        with self.pencere.lock():
            sahne = self.pencere.user_scn
            sahne.ngeom = 0
            if self.kaygan:
                merkez = self.baslangic + 0.54 * self.ileri + (0, 0, 0.002)
                geometri(sahne, mujoco.mjtGeom.mjGEOM_BOX, (0.82, 0.72, 0.001),
                         merkez, self.zemin_matris, (0.28, 0.78, 0.93, 0.46))
            rota = self.baslangic + (0, 0, 0.007)
            baglanti(sahne, mujoco.mjtGeom.mjGEOM_CAPSULE, rota, rota + 1.4 * self.ileri,
                     0.004, (0.03, 0.36, 0.87, 1))
            for a, b in zip(self.iz, list(self.iz)[1:]):
                baglanti(sahne, mujoco.mjtGeom.mjGEOM_CAPSULE, a, b,
                         0.004, (1.0, 0.38, 0.05, 1))
            if itiliyor:
                yon = math.copysign(1, kosul.itme) * self.yanal
                boy = 0.21 + 0.04 * abs(kosul.itme)
                baglanti(sahne, mujoco.mjtGeom.mjGEOM_ARROW, govde_merkezi - boy * yon,
                         govde_merkezi + 0.04 * yon, 0.018, (0.95, 0.07, 0.09, 1))
            if ruzgar_aktif:
                yon = math.copysign(1, kosul.ruzgar) * self.yanal
                for konum_ileri in (-0.20, 0.0, 0.20):
                    uc = np.array([konum[0], konum[1], 0.12]) + konum_ileri * self.ileri
                    baglanti(sahne, mujoco.mjtGeom.mjGEOM_ARROW, uc - 0.46 * yon,
                             uc - 0.14 * yon, 0.009, (0.61, 0.20, 0.87, 1))

        itme_durum = "AKTIF" if itiliyor else "bekliyor" if adim < ETKI_BASLANGICI else "bitti"
        ruzgar_durum = "AKTIF" if ruzgar_aktif else "bekliyor"
        etki = []
        if kosul.itme:
            etki.append(f"Itme: {abs(kosul.itme):g} N | {itme_durum} | kirmizi ok")
        if kosul.ruzgar:
            etki.append(f"Ruzgar: {abs(kosul.ruzgar):g} m/s | {ruzgar_durum} | mor ok")
        zemin = "KAYGAN (acik mavi bolge)" if self.kaygan else "NORMAL"
        sonuc = " | DUSTU" if dustu else " | TAMAMLANDI" if bitti else ""
        self.pencere.set_texts((
            mujoco.mjtFontScale.mjFONTSCALE_150, mujoco.mjtGridPos.mjGRID_TOPLEFT,
            "\n".join([f"{sure:.1f} s{sonuc}",
                       f"Zemin: {zemin} | surtunme {kosul.surtunme:.2f}", *etki,
                       f"En buyuk yanal sapma: {100 * en_cok_sapma:.1f} cm"]),
            "",
        ))
        self.pencere.sync()


def dene(sim, kosul, bekleme, pencere=None, iz=None):
    model, data = sim.mj.model, sim.mj.data
    zemin = model.geom("floor").id
    govde = model.jnt_bodyid[model.joint(sim.mj.floating_base_name).id]
    model.geom_friction[zemin, 0] = kosul.surtunme
    if kosul.ruzgar is not None:
        model.opt.density = 1.2
        model.opt.viscosity = 0.00002
    sim.run(bekleme)
    x0, y0, z, yaw0 = sim.pose()
    bas = sim._yaw()
    cos, sin = math.cos(bas), math.sin(bas)
    yanal_vektor = np.array([-sin, cos, 0])
    en_az_z = z
    ileri = yanal = en_cok_sapma = yon_hatasi = sure = 0.0
    dustu = z < DUSME_Z
    surtunme_etkin = None
    t0 = sim.time
    duvar_t0 = time.monotonic()
    gorunum = DeneyGorunumu(pencere, kosul, x0, y0, bas) if pencere is not None else None

    for adim in range(ADIM_SAYISI):
        if dustu or (pencere is not None and not pencere.is_running()):
            break
        kuvvet = kosul.itme if ETKI_BASLANGICI <= adim < ITME_BITISI else 0
        data.xfrc_applied[govde, :3] = yanal_vektor * kuvvet
        if kosul.ruzgar is not None and adim == ETKI_BASLANGICI:
            model.opt.wind[:] = yanal_vektor * kosul.ruzgar
        sim.step(vx=0.15, seconds=DT)
        x, y, z, yaw = sim.pose()
        dx, dy = x - x0, y - y0
        ileri, yanal = cos * dx + sin * dy, -sin * dx + cos * dy
        en_cok_sapma = max(en_cok_sapma, abs(yanal))
        yon_hatasi = math.degrees((yaw - yaw0 + math.pi) % (2 * math.pi) - math.pi)
        en_az_z = min(en_az_z, z)
        dustu = z < DUSME_Z
        sure = sim.time - t0
        if iz is not None:
            iz.append((sure, ileri, yanal))
        if surtunme_etkin is None:
            for temas in data.contact:
                if zemin in (temas.geom1, temas.geom2):
                    surtunme_etkin = float(temas.friction[0])
                    break
        if gorunum is not None:
            gorunum.guncelle(adim, sure, (x, y, z), data.xipos[govde], en_cok_sapma, dustu)
            time.sleep(max(0.0, duvar_t0 + sure - time.monotonic()))

    data.xfrc_applied[govde] = 0
    return dict(kosul=kosul.ad, surtunme=kosul.surtunme, temas_surtunmesi=surtunme_etkin,
                itme_N=kosul.itme, ruzgar_m_s=kosul.ruzgar, bekleme_s=bekleme,
                yurume_s=round(sure, 2), ileri_m=round(ileri, 4),
                son_yanal_cm=round(100 * yanal, 2), en_cok_yanal_cm=round(100 * en_cok_sapma, 2),
                son_yon_deg=round(yon_hatasi, 2), en_az_govde_m=round(en_az_z, 4),
                dustu=int(dustu))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--goster", choices=DEMOLAR)
    parser.add_argument("--otomatik-kapat", action="store_true")
    parser.add_argument("--cikti", type=Path, default=Path("microduck_denge_sonuclari.csv"))
    parser.add_argument("--proje", type=Path, default=Path.home() / "duck-proje")
    parser.add_argument("--playground", type=Path, default=Path.home() / "Open_Duck_Playground")
    parser.add_argument("--politika", type=Path, default=Path.home() / "Open_Duck_Mini" / "BEST_WALK_ONNX_2.onnx")
    args = parser.parse_args()
    sys.path.insert(0, str(args.proje.expanduser()))
    from duck_sim import DuckSim

    def yeni_sim():
        return DuckSim(str(args.playground.expanduser()), str(args.politika.expanduser()))

    if args.goster:
        from mujoco import viewer

        sim = yeni_sim()
        with viewer.launch_passive(sim.mj.model, sim.mj.data, show_left_ui=False, show_right_ui=False) as pencere:
            print(dene(sim, DEMOLAR[args.goster], BEKLEMELER[0], pencere), flush=True)
            while pencere.is_running() and not args.otomatik_kapat:
                time.sleep(0.05)
        return

    tarama = (
        Kosul("itme_taramasi", mu, yon * yarim / 2)
        for mu in (0.60, 0.15)
        for yon in (-1, 1)
        for yarim in range(1, 13)
    )
    satirlar = []
    for kosul in (*DEMOLAR.values(), *tarama):
        for bekleme in BEKLEMELER:
            sonuc = dene(yeni_sim(), kosul, bekleme)
            satirlar.append(sonuc)
        print(f"Tamamlandı: {kosul}", flush=True)
    with args.cikti.open("w", newline="", encoding="utf-8-sig") as dosya:
        yazici = csv.DictWriter(dosya, fieldnames=satirlar[0])
        yazici.writeheader()
        yazici.writerows(satirlar)


if __name__ == "__main__":
    main()
