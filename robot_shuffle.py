"""MicroDuck icin ayak ve kafa odakli Robot Shuffle dansi.

Kullanim:
    PYTHONPATH=. "$HOME/duck-env/bin/mjpython" robot_shuffle.py \
        "$HOME/Open_Duck_Playground" \
        "$HOME/Open_Duck_Mini/BEST_WALK_ONNX_2.onnx"
"""
import argparse
import time

import mujoco.viewer
import numpy as np

from duck_sim import DuckSim
from moonwalk import DurumPaneli, hareket, _dans_durumunu_temizle


def shuffle_pozu(sol_aktif=True, kuvvet=1.0):
    """Siradaki ayagi hafif yukselten, kucuk ve dengeli offsetler.

    Olcum notu: iki ayak da yerdeyken bu offsetler ayagi zeminden KALDIRMIYOR
    (ayak temasi %100 kaliyor); gorunen etki ayagin yerde kayarak ilerlemesi.
    Gercek ayak kaldirma icin once govde ayak ustune aktarilmali (ayni isaretli
    kalca roll) ve politika tek ayak fazini kabul etmeli.
    """
    offset = np.zeros(14, dtype=float)
    kuvvet = float(np.clip(kuvvet, 0.0, 1.0))

    if sol_aktif:
        # Sol ayak: diz ve ayak bilegi belirgin sekilde yukari gelir.
        # Govdeyi sola aktararak ayagin havaya cikmasi daha okunur olur.
        offset[1] = -0.040 * kuvvet
        offset[3] = 0.100 * kuvvet
        offset[4] = -0.080 * kuvvet
        # Sag ayak destekleyici olarak sabitlenir.
        offset[12] = -0.025 * kuvvet
    else:
        offset[10] = 0.040 * kuvvet
        offset[12] = 0.100 * kuvvet
        offset[13] = -0.080 * kuvvet
        offset[3] = -0.025 * kuvvet

    return offset


def twerk_pozu(yana=0.0, itis=0.0, bacak=0.0, kuvvet=1.0):
    """Kalca sallama ve belirgin kaldir-indir fazi icin robotik twerk pozu."""
    offset = np.zeros(14, dtype=float)
    kuvvet = float(np.clip(kuvvet, 0.0, 1.0))
    yana *= kuvvet
    itis *= kuvvet
    bacak *= kuvvet

    # Kalca roll: AYNI isaret govdeyi sag-sola kaydirir (olculdu). Ters isaret
    # ayak araligini acip kapatir, sallanma yapmaz.
    offset[1] = 0.075 * yana
    offset[10] = 0.075 * yana
    # Kalca pitch: eksenler aynali (sol aralik [-1.22, 0.52], sag [-0.52, 1.22]);
    # iki bacagin ayni yone gitmesi icin isaretler ZIT olmali. Ayni isaret
    # bir kalcayi one, digerini arkaya iterdi.
    offset[2] = 0.060 * itis
    offset[11] = -0.060 * itis
    # Negatif diz offseti bacagi uzatir: govde ~9 mm yukselir, ayaklar zeminde
    # kalir (olculdu). "Kalkip inme" govdenin yukselip alcalmasidir.
    offset[3] = -0.105 * bacak
    offset[12] = -0.105 * bacak
    offset[4] = 0.045 * bacak
    offset[13] = 0.045 * bacak
    return offset


def heel_toe_pozu(sol_aktif=True, kuvvet=1.0):
    """Bir ayagin topugunu, digerinin parmak ucunu vurgulayan poz."""
    offset = np.zeros(14, dtype=float)
    kuvvet = float(np.clip(kuvvet, 0.0, 1.0))
    if sol_aktif:
        offset[3] = -0.060 * kuvvet
        offset[4] = 0.075 * kuvvet
        offset[13] = -0.045 * kuvvet
        offset[10] = -0.030 * kuvvet
    else:
        offset[12] = -0.060 * kuvvet
        offset[13] = 0.075 * kuvvet
        offset[4] = -0.045 * kuvvet
        offset[1] = 0.030 * kuvvet
    return offset


def capraz_pozu(sol_onden=True, kuvvet=1.0):
    """Capraz adimda kalca yaw/roll hareketini belirginlestirir."""
    offset = np.zeros(14, dtype=float)
    kuvvet = float(np.clip(kuvvet, 0.0, 1.0))
    yon = 1.0 if sol_onden else -1.0
    offset[0] = 0.075 * yon * kuvvet
    offset[9] = -0.075 * yon * kuvvet
    offset[1] = 0.040 * yon * kuvvet
    offset[10] = -0.040 * yon * kuvvet
    return offset


def robot_shuffle(sim, pencere=None):
    """Robot Shuffle dansi; hata/kapatma durumunda da offsetleri temizler."""
    try:
        _robot_shuffle_icerik(sim, pencere)
    finally:
        _dans_durumunu_temizle(sim)


def _robot_shuffle_icerik(sim, pencere=None):
    """Yaklasik 20 saniyelik, ayak ve kafa odakli Robot Shuffle dansi."""
    print("Robot Shuffle basliyor", flush=True)

    # Baslangicta robotun dengeye oturmasi icin kisa bekleme.
    if pencere is not None:
        sim.durum_paneli = DurumPaneli("ROBOT SHUFFLE")
        sim.durum_paneli.faz = "Hazirlik"
    hareket(sim, 1.0, pencere=pencere)

    # Hafif ritim: kafa saga-sola giderken ayaklar sirayla calisir.
    for tur in range(4):
        print(f"Shuffle {tur + 1}/4", flush=True)
        if hasattr(sim, "durum_paneli"):
            sim.durum_paneli.faz = f"Shuffle {tur + 1}/4"
            sim.durum_paneli.aktif_ayak = "Sol" if tur % 2 == 0 else "Sag"

        # Sol ayak aktif: kamera duzleminde gorunen kucuk ileri adim.
        hareket(
            sim, 0.75, pencere=pencere, vx=0.130,
            head_yaw=-0.25, head_pitch=-0.05,
            dance_offsets=shuffle_pozu(sol_aktif=True, kuvvet=1.0),
            offset_ramp=0.25,
        )
        # Ayagi yere indirirken kafa diger yone doner.
        hareket(
            sim, 0.35, pencere=pencere, vx=-0.045,
            head_yaw=0.18, head_pitch=0.04,
            dance_offsets=np.zeros(14), offset_ramp=0.20,
        )

        # Sag ayak aktif: kamera duzleminde gorunen kucuk geri adim.
        hareket(
            sim, 0.75, pencere=pencere, vx=-0.130,
            head_yaw=0.25, head_pitch=-0.05,
            dance_offsets=shuffle_pozu(sol_aktif=False, kuvvet=1.0),
            offset_ramp=0.25,
        )
        hareket(
            sim, 0.35, pencere=pencere, vx=0.045,
            head_yaw=-0.18, head_pitch=0.04,
            dance_offsets=np.zeros(14), offset_ramp=0.20,
        )

    # Ileri yuruyus bolumu: dansin ortasinda robot gercekten sahnede ilerler.
    # Kamera bu kisa kisimda sabit kalir; boylece yol alindigi gozle gorulur.
    print("Ileri yuruyus bolumu", flush=True)
    if hasattr(sim, "durum_paneli"):
        sim.durum_paneli.faz = "Ileri yuruyus"
        sim.durum_paneli.aktif_ayak = "Sirali"
    for tur in range(4):
        hareket(
            sim, 0.62, pencere=pencere, vx=0.135,
            head_yaw=-0.20 if tur % 2 == 0 else 0.20,
            head_pitch=-0.04,
            dance_offsets=shuffle_pozu(sol_aktif=(tur % 2 == 0), kuvvet=0.75),
            offset_ramp=0.18, kamera_takip=False,
        )
        hareket(
            sim, 0.18, pencere=pencere, vx=0.030,
            dance_offsets=np.zeros(14), offset_ramp=0.10,
            kamera_takip=False,
        )

    # Ozgun ayak figurleri: heel-toe, capraz adim, toe tap ve stomp.
    print("Heel-toe ve capraz ayak figurleri", flush=True)
    if hasattr(sim, "durum_paneli"):
        sim.durum_paneli.faz = "Heel-toe / Capraz"
        sim.durum_paneli.aktif_ayak = "Sirali"
    for tur in range(2):
        hareket(
            sim, 0.38, pencere=pencere, vx=0.075, head_yaw=-0.22,
            dance_offsets=heel_toe_pozu(sol_aktif=True), offset_ramp=0.16,
        )
        hareket(
            sim, 0.38, pencere=pencere, vx=-0.075, head_yaw=0.22,
            dance_offsets=heel_toe_pozu(sol_aktif=False), offset_ramp=0.16,
        )

        # Capraz adimlar: kalca yaw degisimi adimin capraz oldugunu vurgular.
        hareket(
            sim, 0.48, pencere=pencere, vx=0.105, head_yaw=-0.18,
            dance_offsets=capraz_pozu(sol_onden=True), offset_ramp=0.18,
        )
        hareket(
            sim, 0.48, pencere=pencere, vx=-0.105, head_yaw=0.18,
            dance_offsets=capraz_pozu(sol_onden=False), offset_ramp=0.18,
        )

        # Toe tap: kisa ayak ucu dokunusu.
        hareket(
            sim, 0.24, pencere=pencere, head_yaw=-0.16,
            dance_offsets=heel_toe_pozu(sol_aktif=True, kuvvet=0.65),
            offset_ramp=0.10,
        )
        hareket(
            sim, 0.24, pencere=pencere, head_yaw=0.16,
            dance_offsets=heel_toe_pozu(sol_aktif=False, kuvvet=0.65),
            offset_ramp=0.10,
        )

        # Stomp + freeze: govde kisa yukselir (ayak yerden kalkmaz), sonra notr pozda kisa donar.
        hareket(
            sim, 0.22, pencere=pencere, vx=0.055, head_pitch=-0.10,
            dance_offsets=twerk_pozu(bacak=1.0), offset_ramp=0.10,
        )
        hareket(
            sim, 0.22, pencere=pencere, vx=-0.035, head_pitch=0.05,
            dance_offsets=np.zeros(14), offset_ramp=0.10,
        )
        hareket(
            sim, 0.45, pencere=pencere, head_yaw=0.0, head_pitch=0.0,
            dance_offsets=np.zeros(14),
        )

    # Robotik twerk: kalca roll ve pitch hareketleri, dizlerde kucuk ritim.
    # Hareket kamera duzleminde okunabilsin diye arka arkaya yavas baslatilir.
    print("Twerk bolumu", flush=True)
    if hasattr(sim, "durum_paneli"):
        sim.durum_paneli.faz = "Twerk"
        sim.durum_paneli.aktif_ayak = "Iki ayak"
    for tur in range(6):
        hareket(
            sim, 0.30, pencere=pencere, vx=0.120, head_yaw=-0.14,
            dance_offsets=twerk_pozu(yana=1.0, itis=0.0, bacak=1.0), offset_ramp=0.12,
        )
        hareket(
            sim, 0.30, pencere=pencere, vx=-0.075, head_yaw=0.14,
            dance_offsets=twerk_pozu(yana=-1.0, itis=0.0, bacak=0.0), offset_ramp=0.12,
        )
        hareket(
            sim, 0.30, pencere=pencere, vx=-0.120, head_pitch=-0.08,
            dance_offsets=twerk_pozu(yana=0.0, itis=1.0, bacak=1.0), offset_ramp=0.12,
        )
        hareket(
            sim, 0.30, pencere=pencere, vx=0.075, head_pitch=0.05,
            dance_offsets=twerk_pozu(yana=0.0, itis=-1.0, bacak=0.0), offset_ramp=0.12,
        )

    # Final: iki ayak sabit, kafa ile belirgin ritmik selam.
    print("Robot Shuffle finali", flush=True)
    if hasattr(sim, "durum_paneli"):
        sim.durum_paneli.faz = "Final / Selam"
        sim.durum_paneli.aktif_ayak = "-"
    hareket(
        sim, 0.55, pencere=pencere, head_yaw=-0.30, head_pitch=-0.12,
        dance_offsets=np.zeros(14), offset_ramp=0.30,
    )
    hareket(
        sim, 0.55, pencere=pencere, head_yaw=0.30, head_pitch=0.08,
        dance_offsets=np.zeros(14),
    )
    hareket(
        sim, 0.55, pencere=pencere, head_yaw=0.0, head_pitch=-0.22,
        dance_offsets=np.zeros(14),
    )
    hareket(
        sim, 0.70, pencere=pencere, head_yaw=0.0, head_pitch=0.0,
        dance_offsets=np.zeros(14), offset_ramp=0.35,
    )
    sim.head_offsets = np.zeros(4)
    sim.dance_offsets = np.zeros(14)
    print("Robot Shuffle tamamlandi", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("playground")
    parser.add_argument("politika")
    args = parser.parse_args()

    sim = DuckSim(args.playground, args.politika)
    with mujoco.viewer.launch_passive(
        sim.mj.model, sim.mj.data,
        show_left_ui=False,
        show_right_ui=False,
    ) as pencere:
        pencere.cam.distance = 1.05
        pencere.cam.azimuth = 90
        pencere.cam.elevation = -8
        robot_shuffle(sim, pencere)

        # Dans bittikten sonra son pozu pencerede tut.
        while pencere.is_running():
            with pencere.lock():
                pencere.cam.lookat[:] = (
                    sim.mj.data.qpos[sim._qadr:sim._qadr + 3]
                    + np.array([0.0, 0.0, 0.10])
                )
            pencere.sync()
            time.sleep(0.05)


if __name__ == "__main__":
    main()
