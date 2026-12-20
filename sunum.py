"""Microduck için ekranlı veya penceresiz ortak gösterim girişi."""
import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import sys
import time

import mujoco
import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"deneyler"))
from cevre_motor import source
from durus_denge import StandDuck, TEST as STAND_TEST, poses
from hareketler import STYLES, Profile, create, setting
from parkur import COURSES, inputs, line, start
from toparlanma import DIRECTIONS, Gains, CaptureDuck, YanAdim, initial_states, old_parameters, trial
from microduck_gorsel_deney import DEMOLAR, baglanti, dene
from moonwalk import moonwalk,thriller_dansi
from robot_shuffle import robot_shuffle
from yuru_don_geri import main as walking_macro

SECTIONS=("makro","normal","yavas","hizli","subay","subay-uzanma-deneyi","sener-sen","don","dur","kosma-deneyi",
          "cizgi","itme","moonwalk","thriller","robot-shuffle","pasif-prova")
DEFAULT=("makro","normal","yavas","hizli","don","dur","subay","sener-sen","cizgi",
         "zemin:kaygan","zemin:ruzgar","itme","moonwalk","thriller","kosma-deneyi")


def arrow(scene, center, force):
    scene.ngeom=0
    norm=float(np.linalg.norm(force))
    if norm:
        direction=force/norm
        baglanti(scene,mujoco.mjtGeom.mjGEOM_ARROW,
                 center-direction*(.14+.02*norm),center+direction*.035,
                 .013,(.95,.10,.12,1.))


def passive_window(model,data):
    from mujoco import viewer

    try:
        return viewer.launch_passive(model,data,show_left_ui=False,show_right_ui=False)
    except RuntimeError as error:
        raise RuntimeError(
            "Pasif MuJoCo penceresi açılamadı. Etkileşimli Mac Terminal'de "
            "Microduck_Sunum.command pasif-prova ile ekran bağlamını kontrol et."
        ) from error


def window(sim, headless):
    if headless:
        return nullcontext(None)
    return passive_window(sim.mj.model,sim.mj.data)


def playback_probe(headless,seconds):
    model=mujoco.MjModel.from_xml_string("""
    <mujoco model="Pasif pencere provası">
      <worldbody>
        <geom type="plane" size="1 1 .1"/>
        <body pos="0 0 .6">
          <freejoint/>
          <geom type="sphere" size=".08" rgba=".9 .08 .10 1"/>
        </body>
      </worldbody>
    </mujoco>
    """)
    data=mujoco.MjData(model)
    ticks=0
    start=time.monotonic()
    context=nullcontext(None) if headless else passive_window(model,data)
    with context as viewer:
        if viewer:
            with viewer.lock():
                viewer.cam.lookat[:]=(0.,0.,.3)
                viewer.cam.distance=1.8
        while data.time<seconds:
            if viewer and not viewer.is_running():
                break
            mujoco.mj_step(model,data)
            ticks+=1
            if viewer and (ticks%8==0 or data.time>=seconds):
                viewer.sync()
                time.sleep(max(0.,start+data.time-time.monotonic()))
    print(f"pasif-prova adım={ticks} süre={data.time:.3f}s z={data.qpos[2]:.3f}m")


def draw(view,sim,start_time,sim_start,label=None,overlay=None):
    if view is None:
        return True
    if not view.is_running():
        return False
    with view.lock():
        x,y,z,_=sim.pose()
        view.cam.lookat[:]=(x+.06,y,max(.12,z))
        if overlay is not None:
            overlay(view.user_scn)
    if label is not None:
        view.set_texts((mujoco.mjtFontScale.mjFONTSCALE_150,
                        mujoco.mjtGridPos.mjGRID_TOPLEFT,label,""))
    view.sync()
    time.sleep(max(0.,start_time+sim.time-sim_start-time.monotonic()))
    return True


def configuration():
    path=ROOT/"sonuclar"/"hareket_ayar.json"
    return json.loads(path.read_text()) if path.exists() else {}


def gait(name,a):
    config=configuration()
    key="kosma" if name=="kosma-deneyi" else "subay"
    raw=config.get(key) if name in ("kosma-deneyi","subay-uzanma-deneyi") else None
    if name=="kosma-deneyi" and raw is None:
        raise SystemExit("Koşma deneyi ayarı bulunamadı. hareketler.py çalıştırılmalı.")
    style={"kosma-deneyi":"kosma","subay-uzanma-deneyi":"subay"}.get(name,name)
    profile=Profile(**raw) if raw else None
    sim=create(style,profile)
    sim.run(1.16)
    vx,wz,tempo=setting(style)
    if style=="dur":
        sim.run(2.,vx=.15)
    sim.yuruyor=True
    sim.mj.phase_frequency_factor=profile.tempo if profile else tempo
    label="Koşma deneyi: kabulü geçmedi" if name=="kosma-deneyi" else name
    fallen=False
    with window(sim,a.headless) as v:
        if v is not None:
            v.cam.distance=.95
        t=time.monotonic()
        t0=sim.time
        for _ in range(round(a.sure/.02)):
            sim.step(vx=vx,wz=wz,seconds=.02)
            tilt=sim.mj.data.xmat[sim.govde,8]
            fallen=sim.pose()[2]<.10 or tilt<.5
            if not draw(v,sim,t,t0,label) or fallen:
                break
    print(name,"dustu",fallen,"son",sim.pose())


def route(a):
    sim=start(a.parkur,a.ofset,np.deg2rad(a.aci))
    def overlay(scene):
        scene.ngeom=0
        xx=np.linspace(-.1,2.2,80)
        pts=np.column_stack((xx,line(xx,a.parkur),xx*0+.004))
        for l,r in zip(pts,pts[1:]):
            baglanti(scene,mujoco.mjtGeom.mjGEOM_CAPSULE,l,r,.004,(.08,.08,.09,1.))
    with window(sim,a.headless) as v:
        t=time.monotonic()
        t0=sim.time
        for _ in range(round(a.sure/.10)):
            vx,wz,visible=inputs(sim,a.parkur,a.algilama)
            sim.step(vx=vx,wz=wz,seconds=.10)
            if not draw(v,sim,t,t0,f"Çizgi: {a.parkur} / {a.algilama}",overlay) or sim.pose()[2]<.1:
                break
    print("cizgi",sim.pose())


def push(a):
    vx=0. if a.durus else .15
    if a.kontrol=="durus-adaptif":
        sim=StandDuck()
        sim.run(1.)
        anchor=sim.kaydet()
        config=json.loads((ROOT/"sonuclar"/"durus_ayar.json").read_text())
        wait=np.random.default_rng(STAND_TEST[0]).uniform(1.1,3.1,27)
        state=poses(sim,anchor,np.array(config["parameter"]),wait[a.faz:a.faz+1])[0]
    else:
        sim=YanAdim() if a.kontrol=="onceki" else CaptureDuck()
        states=initial_states(sim,vx,927131,27)
        state=next(value for value in states.values() if value[1]["imitation_i"]==a.faz)
    if a.kontrol=="onceki":
        sim.agirliklar,sim.param=old_parameters(vx)
    if a.kontrol=="capture":
        config=json.loads((ROOT/"sonuclar"/"toparlanma_ayar.json").read_text())
        sim.gains=Gains(**config["gains"][str(vx)])
    sim.yukle(state)
    with window(sim,a.headless) as v:
        t=time.monotonic()
        t0=sim.time
        def show(force,fallen):
            label=f"Itme: {a.yon} | {np.linalg.norm(force):g} N"
            if fallen:
                label+=" | DUSME ESIGI"
            return draw(v,sim,t,t0,label,
                        lambda scene:arrow(scene,sim.mj.data.xipos[sim.govde],force))
        result=trial(sim,state,vx,a.yon,draw=show if v is not None else None)
    print("itme",a.kontrol,a.yon,result)


def section(name,a):
    print(f"\n--- {name} ---",flush=True)
    if name=="pasif-prova":
        playback_probe(a.headless,a.sure)
    elif name.startswith("zemin:"):
        sim=source()
        with window(sim,a.headless) as v:
            print(dene(sim,DEMOLAR[name[6:]],1.,v))
    elif name in ("moonwalk","thriller","robot-shuffle"):
        sim=source()
        dance={"moonwalk":moonwalk,"thriller":thriller_dansi,"robot-shuffle":robot_shuffle}[name]
        with window(sim,a.headless) as v:
            dance(sim,v)
        print("son",sim.pose())
    elif name=="itme":
        push(a)
    elif name=="cizgi":
        route(a)
    elif name=="makro":
        args=[str(Path.home()/"Open_Duck_Playground"),
              str(Path.home()/"Open_Duck_Mini"/"BEST_WALK_ONNX_2.onnx")]
        if a.headless:
            walking_macro(*args)
        else:
            import subprocess
            # The legacy macro viewer patches DuckSim; isolate it from later demos.
            environment=Path(os.environ.get("MICRODUCK_ENV",Path.home()/"duck-env"))
            subprocess.run([str(environment/"bin"/"mjpython"),
                            str(ROOT/"yuru_don_geri_pencere.py"),*args],check=True)
    else:
        gait(name,a)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bolum",nargs="*",choices=(*SECTIONS,*(f"zemin:{x}" for x in DEMOLAR)))
    p.add_argument("--headless",action="store_true")
    p.add_argument("--liste",action="store_true")
    p.add_argument("--sure",type=float,default=7.)
    p.add_argument("--yon",choices=tuple(DIRECTIONS),default="sol")
    p.add_argument("--durus",action="store_true")
    p.add_argument("--kontrol",choices=("baz","onceki","capture","durus-adaptif"),default="baz")
    p.add_argument("--faz",type=int,choices=range(27),default=0)
    p.add_argument("--parkur",choices=COURSES,default="viraj")
    p.add_argument("--algilama",choices=("goruntu","konum"),default="konum")
    p.add_argument("--ofset",type=float,default=.045)
    p.add_argument("--aci",type=float,default=12.)
    a=p.parse_args()
    if a.sure<=0:
        p.error("--sure pozitif olmalı")
    if a.kontrol=="durus-adaptif" and not a.durus:
        p.error("--kontrol durus-adaptif için --durus gerekli")
    if a.liste:
        print("\n".join(DEFAULT))
        return
    for name in a.bolum or DEFAULT:
        section(name,a)


if __name__=="__main__":
    main()
