"""Uçuşun gerçekliğini fizikle denetler: iki ayak havadayken kütle merkezi serbest düşmeli (ivme = -9,81 m/s²).

    python ucus_denetimi.py [--model ADAY.npz]
"""
import argparse
from pathlib import Path

import mujoco
import numpy as np

from dogrula import araliklar, durumlar
from kosucu import VARSAYILAN, KosanRobot, zemin_kuvveti
from deney import OrijinalRobot, sessiz


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", type=Path, default=VARSAYILAN)
    a = p.parse_args()
    s = sessiz(KosanRobot, a.model)
    m, d = s.mj.model, s.mj.data
    s.yukle(durumlar(sessiz(OrijinalRobot), "yuruyus", 660101, 1)[0]); s.yeni_kosu(); s.kos()
    ayak = [m.geom(f"{t}_foot_bottom_tpu").id for t in ("left", "right")]
    kose = [m.mesh_vert[m.mesh_vertadr[k]:m.mesh_vertadr[k] + m.mesh_vertnum[k]] for k in (m.geom_dataid[g] for g in ayak)]
    iz = []
    for i in range(3000):
        s.step(seconds=.002)
        mujoco.mj_kinematics(m, d); mujoco.mj_comPos(m, d); mujoco.mj_subtreeVel(m, d)
        alt = min((v @ d.geom_xmat[g].reshape(3, 3).T + d.geom_xpos[g])[:, 2].min() for g, v in zip(ayak, kose))
        iz.append((not zemin_kuvveti(s)[2], d.subtree_com[1, 2], d.subtree_linvel[1, 2], alt))
    iz = np.array(iz, float)
    ivme, bos, tepe = [], [], []
    for i, j in araliklar(iz[:, 0] > 0):
        if i > 1000 and j - i >= 10 and j < len(iz):
            ivme.append(np.polyfit(np.arange(i, j) * .002, iz[i:j, 2], 1)[0])
            bos.append(iz[i:j, 3].max() * 1e3); tepe.append((j - i) * 2)
    print(f"{len(ivme)} uçuş (en az 20 ms): süre {np.mean(tepe):.0f} ms, düşey ivme {np.mean(ivme):.2f} ± {np.std(ivme):.2f} m/s², "
          f"alçak ayağın zeminden en büyük açıklığı {np.mean(bos):.1f} mm (en az {np.min(bos):.1f})")


if __name__ == "__main__":
    main()
