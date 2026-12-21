"""Mac pasif MuJoCo penceresinde kalkma ve çizgi takibi deneyleri."""
import argparse
from collections import deque
from contextlib import nullcontext
import json
import time

import mujoco
import numpy as np

from etkenli_rota import CASES, COURSES, MODES, SECONDS, STARTS, initial, route_trial
from kalkma import ARTIFACT, OUT, RecoveryDuck, run_recovery
from microduck_gorsel_deney import baglanti
from parkur import line
from sunum import arrow, passive_window, playback_probe
from toparlanma import DIRECTIONS

PRESETS = {
    "rota-basari": ("itme2","goruntu-arama","duz",0),
    "rota-dusme": ("itme4","goruntu-arama","duz",0),
    "rota-kayip": ("goruntu-disi","goruntu-arama","duz",1),
}


def render_layers(scene, center, force, target, trail):
    arrow(scene, center, force)
    for track,width,color in ((target,.009,(.03,.23,.78,1.)),
                              (trail,.006,(1.,.38,.05,1.))):
        for a,b in zip(track,list(track)[1:]):
            if scene.ngeom >= scene.maxgeom:
                return
            baglanti(scene,mujoco.mjtGeom.mjGEOM_CAPSULE,a,b,width,color)


class Playback:
    def __init__(self, viewer, course=None):
        self.viewer = viewer
        self.trail = deque(maxlen=220)
        self.start = None
        self.caption = ""
        self.course = course
        self.target = ()
        if viewer:
            with viewer.lock():
                viewer.cam.azimuth = 103.
                viewer.cam.elevation = -38. if course else -23.
                viewer.cam.distance = 1.55 if course else .95
        if course:
            x = np.linspace(-.25, 1.95, 100)
            self.target = np.column_stack((x, line(x,course), np.full(len(x), .006)))

    def update(self, sim, elapsed, status, force):
        view = self.viewer
        if view is None:
            return True
        if not view.is_running():
            return False
        if self.start is None:
            self.start = time.monotonic() - elapsed
        x,y,z,_ = sim.pose()
        if self.course and (not self.trail or np.hypot(x-self.trail[-1][0],y-self.trail[-1][1])>.008):
            self.trail.append((x,y,.012))
        with view.lock():
            scene = view.user_scn
            render_layers(scene,sim.data.xipos[sim.govde],force,self.target,self.trail)
            view.cam.lookat[:] = (x+.08,y,max(.12,z))
        self.caption = status
        view.set_texts((mujoco.mjtFontScale.mjFONTSCALE_150,mujoco.mjtGridPos.mjGRID_TOPLEFT,
                        status, ""))
        view.sync()
        time.sleep(max(0.,self.start+elapsed-time.monotonic()))
        return True

    def conclude(self,label):
        if self.viewer is None:
            return
        end = time.monotonic()+2.4
        while self.viewer.is_running() and time.monotonic()<end:
            self.viewer.set_texts((mujoco.mjtFontScale.mjFONTSCALE_150,
                                   mujoco.mjtGridPos.mjGRID_TOPLEFT,self.caption+"\n"+label,""))
            self.viewer.sync()
            time.sleep(.05)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("kalkma","rota","pasif-prova",*PRESETS))
    p.add_argument("--headless",action="store_true")
    p.add_argument("--sahne",choices=("orijinal","kabuk"),default="kabuk")
    p.add_argument("--yon",choices=tuple(DIRECTIONS),default="sag")
    p.add_argument("--faz",type=float,default=.06)
    p.add_argument("--kosul",choices=tuple(CASES),default="itme2")
    p.add_argument("--parkur",choices=COURSES,default="duz")
    p.add_argument("--denetleyici",choices=MODES,default="goruntu-arama")
    p.add_argument("--baslangic",type=int,choices=range(len(STARTS)),default=0)
    p.add_argument("--sure",type=float)
    a = p.parse_args()
    if a.sure is not None and a.sure < .02:
        p.error("--sure en az .02 olmalı")
    if a.mode == "pasif-prova":
        playback_probe(a.headless,a.sure or 3.)
        return
    route = a.mode != "kalkma"
    sim = RecoveryDuck("orijinal" if route else a.sahne)
    if a.mode in PRESETS:
        a.kosul,a.denetleyici,a.parkur,a.baslangic = PRESETS[a.mode]
    context = nullcontext(None) if a.headless else passive_window(sim.model,sim.data)
    with context as viewer:
        playback = Playback(viewer,a.parkur if route else None)
        if route:
            case = CASES[a.kosul]
            start = STARTS[a.baslangic]
            if case.outside_view:
                start = (start[0],(.23,-.23,.27)[a.baslangic],(16.,-16.,13.)[a.baslangic])
            state = initial(sim,a.parkur,start)

            def draw_route(duck, frame):
                magnitude = np.linalg.norm(frame.force)
                return playback.update(duck,frame.t,
                    f"{a.parkur} | {a.kosul} | {a.denetleyici} | {frame.state}\n"
                    f"cizgi uzakligi: {abs(frame.error)*100:.1f} cm | yon hatasi: {frame.yaw:+.1f} deg\n"
                    f"itme {magnitude:.1f} N | Fx {frame.force[0]:+.1f}, Fy {frame.force[1]:+.1f} N\n"
                    f"ruzgar {frame.wind:.1f} m/s | goruntu: {frame.visible} | t={frame.t:.2f} s",
                    frame.force)

            result,_ = route_trial(sim,state,a.parkur,a.denetleyici,case,
                                    None if a.headless else draw_route,a.sure or SECONDS)
            status = ("DUSTU" if result["dustu"] else "KESILDI" if result["kesildi"]
                      else "ROTA + HEDEF BASARILI" if result["takip_basari"]
                      else "HEDEF / TAKIP OLCUTU SAGLANMADI")
            status += f" | Dondu: {result['dondu']} | RMS {result['rms_cm']:.1f} cm"
        else:
            target_file = OUT/ARTIFACT
            targets = json.loads(target_file.read_text()) if target_file.exists() else {}

            def draw_rise(duck,elapsed,phase,force):
                z,tilt,gyro = duck.sense()
                return playback.update(duck,elapsed,
                    f"Kalkma | {a.sahne} | Itme: {a.yon} | {phase}\n"
                    f"z={z:.3f} m | egim={tilt:.1f} deg | gyro={gyro:.2f} rad/s\n"
                    f"Itme: {np.linalg.norm(force):.1f} N | Fx {force[0]:+.1f}, Fy {force[1]:+.1f} N",
                    force)

            result = run_recovery(sim,a.yon,a.faz,targets,True,draw=None if a.headless else draw_rise)
            status = (f"A kalkma: {result['duruma_dondu']} | B denge: {result['dengede']}"
                      f" | C yurume: {result['yurudu']}")
        print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
        playback.conclude(status)


if __name__=="__main__":
    main()
