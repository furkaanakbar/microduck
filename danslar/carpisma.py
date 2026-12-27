"""Robotun kendi parçalarına çarpıp çarpmadığını ölçer.

Fizik modelinde yalnızca ayaklar çarpışır (zemin ve birbirleriyle); bacakların birbirine veya başın
gövdeye değmesi simülasyonda engellenmez. Bu betik dans boyunca parçalar arası en küçük uzaklığı ölçer.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path

import mujoco
import numpy as np

from kontrol import MODEL, DansKontrol
from kosu import DANSLAR, DansKosu, referanslar, robot, yerlestir


def grup(m, kok):
    """Verilen gövde ve altındaki bütün katı parçalar."""
    b = {m.body(kok).id}
    for i in range(m.nbody):
        if m.body_parentid[i] in b:
            b.add(i)
    return [g for g in range(m.ngeom) if m.geom_bodyid[g] in b]


def uzaklik(m, d, A, B):
    en, fr = .10, np.zeros(6)
    for a in A:
        for b in B:
            if np.linalg.norm(d.geom_xpos[a] - d.geom_xpos[b]) - m.geom_rbound[a] - m.geom_rbound[b] < en:
                en = min(en, mujoco.mj_geomDistance(m, d, a, b, en, fr))
    return en


def olc(a):
    ad, model = a
    sim = robot()
    m, d = sim.mj.model, sim.mj.data
    ref = referanslar(sim, [ad])[ad]
    sol, sag, bas = grup(m, "hip_roll_assembly"), grup(m, "hip_roll_assembly_2"), grup(m, "neck_yaw_assembly")
    # kalça parçaları gövdeye zaten bitişik; diz altı alınır
    diz = [grup(m, "knee_and_ankle_assembly"), grup(m, "knee_and_ankle_assembly_3")]
    govde = [g for g in range(m.ngeom) if m.geom_bodyid[g] == m.body("trunk_assembly").id]
    yerlestir(sim, ref)
    k = DansKosu(sim, ref, DansKontrol(sim, ref, model))
    s = []
    while not (k.bitti or k.dustu):
        k.ilerle()
        if k.i % 4 == 0:
            s.append((k.i * .02, uzaklik(m, d, *diz), uzaklik(m, d, bas, govde)))
    s = np.array(s)
    return ad, {n: dict(en_az_mm=round(1000 * float(s[:, j].min()), 1), an_s=float(s[s[:, j].argmin(), 0]), baslangic_mm=round(1000 * float(s[0, j]), 1))
                for j, n in ((1, "sol_bacak_sag_bacak"), (2, "bas_govde"))}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, default=MODEL)
    p.add_argument("--cikti", type=Path)
    a = p.parse_args()
    with ProcessPoolExecutor(os.cpu_count()) as h:
        r = dict(h.map(olc, [(ad, a.model) for ad in DANSLAR]))
    for k, v in r.items():
        print(k, v)
    if a.cikti:
        a.cikti.write_text(json.dumps(r, indent=1))
