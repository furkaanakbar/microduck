"""klavye_pencere.py - Robotu ok tuslariyla MuJoCo penceresinde yuruttur.

Mac'te:
    PYTHONPATH=. mjpython klavye_pencere.py <Playground_klasoru> <politika.onnx>

Tuslar (komut KILITLENIR: tusu birakinca robot yuruyusune devam eder):
    yukari ok : ileri      (ileri giderken tekrar basma = ileri hizi korur; geri giderken basma = durdurur)
    asagi ok  : geri       (ileri giderken basma = durdurur)
    sol ok    : sola don   (iki kez basinca daha hizli)
    sag ok    : saga don
    Z         : HEPSINI DURDUR
Pencereyi kapatinca betik biter.
"""
import sys
import time
import numpy as np
import mujoco.viewer
from duck_sim import DuckSim

UP, DOWN, LEFT, RIGHT, Z = 265, 264, 263, 262, 90
cmd = dict(vx=0.0, wz=0.0)


def tus(key):
    if key == UP:
        cmd["vx"] = min(cmd["vx"] + 0.15, 0.15)
    elif key == DOWN:
        cmd["vx"] = max(cmd["vx"] - 0.15, -0.15)
    elif key == LEFT:
        cmd["wz"] = min(cmd["wz"] + 0.5, 1.0)
    elif key == RIGHT:
        cmd["wz"] = max(cmd["wz"] - 0.5, -1.0)
    elif key == Z:
        cmd["vx"], cmd["wz"] = 0.0, 0.0
    else:
        return
    print(f"komut: ileri/geri={cmd['vx']:+.2f}  don={cmd['wz']:+.1f}")


def main(playground, onnx, max_sn=None):
    sim = DuckSim(playground, onnx)
    v = mujoco.viewer.launch_passive(sim.mj.model, sim.mj.data, key_callback=tus)
    v.cam.distance, v.cam.azimuth, v.cam.elevation = 1.6, 135, -20
    w0, s0 = time.time(), sim.time
    uyardi = False
    while v.is_running() and (max_sn is None or sim.time - s0 < max_sn):
        sim.step(vx=cmd["vx"], wz=cmd["wz"])
        if sim.pose()[2] < 0.10 and not uyardi:
            print("Robot dustu. Pencereyi kapatip betigi yeniden calistirin.")
            uyardi = True
        with v.lock():
            v.cam.lookat[:] = sim.mj.data.qpos[sim._qadr:sim._qadr + 3]
        v.sync()
        fark = (sim.time - s0) - (time.time() - w0)
        if fark > 0:
            time.sleep(fark)
    return sim


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
