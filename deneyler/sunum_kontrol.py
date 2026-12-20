"""Penceresiz 15 bölüm ve fizik sırasında kuvvet oku doğrulaması."""
import json
from pathlib import Path
import subprocess
import sys

import mujoco
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from sunum import DEFAULT,arrow
from toparlanma import CaptureDuck,DIRECTIONS,initial_states,trial

OUT=ROOT/"sonuclar"/"ucuncu"


def run_trial(sim,state,direction):
    scene=mujoco.MjvScene(sim.mj.model,maxgeom=4)
    active=inactive=0
    def sample(force,_fallen):
        nonlocal active,inactive
        arrow(scene,sim.mj.data.xipos[sim.govde],force)
        norm=np.linalg.norm(force)
        if norm>0:
            assert scene.ngeom==1
            geom=scene.geoms[0]
            assert geom.type==mujoco.mjtGeom.mjGEOM_ARROW
            np.testing.assert_allclose(geom.mat.reshape(3,3)[:,2],force/norm,atol=1e-6)
            active+=1
        else:
            assert scene.ngeom==0
            inactive+=1
        return True
    result=trial(sim,state,0.,direction,4.,draw=sample)
    assert active>0
    sample(np.zeros(3),False)
    return dict(direction=direction,arrow_frames=active,cleared_frames=inactive,**result)


def launch(argv,timeout):
    try:
        p=subprocess.run(argv,cwd=ROOT,text=True,capture_output=True,timeout=timeout)
        def public_log(text):
            return text.replace(str(ROOT),"$MICRODUCK_ROOT").replace(str(Path.home()),"~")
        return dict(returncode=p.returncode,stdout=public_log(p.stdout),stderr=public_log(p.stderr))
    except subprocess.TimeoutExpired:
        return dict(returncode=None,stdout="",stderr=f"{timeout} s timeout")


def main():
    OUT.mkdir(exist_ok=True)
    sim=CaptureDuck()
    state=next(iter(initial_states(sim,0.,273101,1).values()))
    arrows=[run_trial(sim,state,d) for d in DIRECTIONS]
    headless=launch([sys.executable,"sunum.py","--headless"],90)
    sections=[s.strip()[4:-4] for s in headless["stdout"].splitlines()
              if s.strip().startswith("--- ") and s.strip().endswith(" ---")]
    assert headless["returncode"]==0 and sections==list(DEFAULT)
    runtime=Path(sys.executable).with_name("mjpython")
    gl_probe=launch([sys.executable,"-c",
        "import mujoco; m=mujoco.MjModel.from_xml_string('<mujoco/>'); mujoco.Renderer(m,32,32).close()"],15)
    viewer=launch([str(runtime),"sunum.py","--sure",".2","normal"],8)
    (OUT/"sunum_ucuncu.json").write_text(json.dumps(dict(
        sections=sections,arrow=arrows,headless_returncode=headless["returncode"],
        empty_model_renderer=gl_probe,mjpython_viewer=viewer),indent=2))
    print(len(sections),[r["arrow_frames"] for r in arrows],gl_probe["returncode"],viewer["returncode"])


if __name__=="__main__":
    main()
