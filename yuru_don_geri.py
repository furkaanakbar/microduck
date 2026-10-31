"""yuru_don_geri.py - Hocanin onerisi: bir kosula kadar yuru, don, geri yuru.

Kosul: baslangictan 1.0 m uzaklasana kadar ileri yuru (olcum: simulasyon konumu).
Sonra 180 derece don, sonra baslangica yaklasana kadar geri yuru.

Kullanim:
    python yuru_don_geri.py <Open_Duck_Playground_klasoru> <politika.onnx> [mesafe_m]
"""
import sys
import numpy as np
from duck_sim import DuckSim


def main(playground, onnx, mesafe=1.0):
    sim = DuckSim(playground, onnx)
    sim.run(1.0)                                   # ayaga kalkip dengelensin
    x0, y0, _, yaw0 = sim.pose()
    print(f"{'asama':14s} {'sure':>6s} {'x':>6s} {'y':>6s} {'yon(derece)':>12s}")

    def yaz(ad, t0):
        x, y, z, yaw = sim.pose()
        print(f"{ad:14s} {sim.time - t0:6.1f} {x - x0:6.2f} {y - y0:6.2f} {np.degrees(yaw - yaw0):12.0f}")

    def dustu():
        return sim.pose()[2] < 0.10

    # 1) kosula kadar ileri
    t0 = sim.time
    while np.hypot(sim.pose()[0] - x0, sim.pose()[1] - y0) < mesafe and sim.time - t0 < 30 and not dustu():
        sim.step(vx=0.15)
    yaz("ileri yuru", t0)

    # 2) dur
    t0 = sim.time
    sim.run(1.0)
    yaz("dur", t0)

    # 3) 180 derece don (yon olcumuyle kapali dongu)
    t0 = sim.time
    hedef = sim.pose()[3] + np.pi
    while hedef - sim.pose()[3] > 0.10 and sim.time - t0 < 15 and not dustu():
        kalan = hedef - sim.pose()[3]
        sim.step(wz=float(np.clip(kalan * 2.0, 0.3, 1.0)))
    sim.run(0.5)
    yaz("don (180)", t0)

    # 4) baslangica yaklasana kadar geri yuru
    t0 = sim.time
    while np.hypot(sim.pose()[0] - x0, sim.pose()[1] - y0) > 0.10 and sim.time - t0 < 30 and not dustu():
        sim.step(vx=0.15)
    yaz("geri yuru", t0)
    sim.run(0.5)
    x, y, z, yaw = sim.pose()
    print(f"\ndustu={dustu()}   basa uzaklik={np.hypot(x - x0, y - y0) * 100:.0f} cm")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 1.0)
