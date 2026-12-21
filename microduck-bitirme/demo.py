"""Microduck'ın fizik açık yürüyüş ve çizgi izleme gösterimleri."""
import argparse
from dataclasses import replace
import time

import mujoco
import numpy as np

from cizgi_izleme import command,image,line
from yuruyus_stilleri import Mizahi,STYLE
from yuruyus_olcum import NORMAL,Yuruyus
from microduck_toren_yuruyusu import SECILEN


def draw_line(scene):
    xs=np.linspace(-.1,2.1,100)
    ys=line(xs,0.)
    for i in range(len(xs)-1):
        geom=scene.geoms[i]
        mujoco.mjv_initGeom(geom,mujoco.mjtGeom.mjGEOM_CAPSULE,np.zeros(3),
                           np.zeros(3),np.eye(3).ravel(),np.array([.08,.08,.1,1.]))
        mujoco.mjv_connector(geom,mujoco.mjtGeom.mjGEOM_CAPSULE,.006,
                             np.array([xs[i],ys[i],.004]),
                             np.array([xs[i+1],ys[i+1],.004]))
    scene.ngeom=len(xs)-1


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stil",choices=("normal","subay","sener-sen","hizli","cizgi"))
    p.add_argument("--headless",action="store_true")
    p.add_argument("--sure",type=float,default=12.)
    a=p.parse_args()
    if a.sure<=0:
        p.error("Süre pozitif olmalı")
    setting={"subay":SECILEN,"sener-sen":STYLE,"hizli":replace(NORMAL,tempo=1.40)}.get(a.stil,NORMAL)
    sim=(Mizahi if a.stil=="sener-sen" else Yuruyus)(setting)
    sim.run(1.)
    sim.yuruyor=True
    sim.mj.phase_frequency_factor=setting.tempo
    m,d=sim.mj.model,sim.mj.data
    def tick():
        vx,wz=setting.hiz,0.
        if a.stil=="cizgi":
            im=image(d.xpos[sim.govde],d.xmat[sim.govde].reshape(3,3),0.)
            vx,wz,_,_=command(im)
        sim.step(vx=vx,wz=wz,seconds=.02)
    if a.headless:
        for _ in range(round(a.sure/.02)):
            tick()
        print(sim.pose())
        return
    from mujoco import viewer
    with viewer.launch_passive(m,d,show_left_ui=False,show_right_ui=False) as v:
        with v.lock():
            v.cam.azimuth=90
            v.cam.distance=.85
            v.cam.elevation=-17
            if a.stil=="cizgi":
                draw_line(v.user_scn)
        for _ in range(round(a.sure/.02)):
            if not v.is_running():
                return
            t=time.monotonic()
            tick()
            with v.lock():
                x,y,_,_=sim.pose()
                v.cam.lookat[:]=(x+.10,y,.15)
            v.sync()
            time.sleep(max(0.,.02-(time.monotonic()-t)))
        while v.is_running():
            time.sleep(.05)


if __name__=="__main__":
    main()
