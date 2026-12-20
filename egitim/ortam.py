"""Record CPU training readiness and upstream import blockers."""
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys

import jax
import mujoco
import onnxruntime
import psutil

home=Path.home()
sys.path.insert(0,str(home/"Open_Duck_Playground"))
session=onnxruntime.InferenceSession(str(home/"Open_Duck_Mini/BEST_WALK_ONNX_2.onnx"),
                                     providers=["CPUExecutionProvider"])
m=mujoco.MjModel.from_xml_string('<mujoco><worldbody><body pos="0 0 1"><freejoint/>'
                                 '<geom type="sphere" size=".1"/></body></worldbody></mujoco>')
d=mujoco.MjData(m)
mujoco.mj_step(m,d)
checks={}
for name in ("jax","optax","brax","mujoco.mjx","mujoco_playground","tensorflow","tf2onnx",
             "framesviewer","playground.open_duck_mini_v2.runner",
             "playground.open_duck_mini_v2.joystick"):
    try:
        importlib.import_module(name)
        checks[name]="ok"
    except (ImportError,RuntimeError) as exc:
        checks[name]=f"{type(exc).__name__}: {str(exc).replace(str(home),'~')}"
pins=("numpy","mujoco","mujoco-mjx","playground","onnxruntime","jax","jaxlib","optax","flax","brax")
print(json.dumps(dict(python=platform.python_version(),arch=platform.machine(),logical_cpu=os.cpu_count(),
    memory_bytes=psutil.virtual_memory().total,devices=[str(x) for x in jax.devices()],
    jit_result=int(jax.jit(lambda x:x*x+1)(3)),mujoco_sim_time=d.time,
    inputs={x.name:x.shape for x in session.get_inputs()},outputs={x.name:x.shape for x in session.get_outputs()},
    custom_metadata_keys=sorted(session.get_modelmeta().custom_metadata_map),
    packages={k:importlib.metadata.version(k) for k in pins},imports=checks),indent=2))
