"""yuru_don_geri_pencere.py - yuru_don_geri.py'yi MuJoCo penceresinde izletir.

Mac'te 'python' degil 'mjpython' ile calistirilir:
    PYTHONPATH=. mjpython yuru_don_geri_pencere.py <Playground_klasoru> <politika.onnx> [mesafe_m]
Pencereyi kapatinca betik biter.
"""
import sys
import time
import mujoco.viewer
from duck_sim import DuckSim
import yuru_don_geri

_init, _step = DuckSim.__init__, DuckSim.step


def init(self, *a, **k):
    _init(self, *a, **k)
    DuckSim.son = self
    self._v = mujoco.viewer.launch_passive(self.mj.model, self.mj.data)
    self._v.cam.distance, self._v.cam.azimuth, self._v.cam.elevation = 1.6, 135, -20
    self._w0, self._s0 = time.time(), self.time


def step(self, *a, **k):
    _step(self, *a, **k)
    if not self._v.is_running():
        raise SystemExit("pencere kapatildi")
    with self._v.lock():
        self._v.cam.lookat[:] = self.mj.data.qpos[self._qadr:self._qadr + 3]
    self._v.sync()
    gecen = time.time() - self._w0
    ileri = self.time - self._s0
    if ileri > gecen:                       # gercek zamana yavasla
        time.sleep(ileri - gecen)


DuckSim.__init__, DuckSim.step = init, step

if __name__ == "__main__":
    mesafe = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    yuru_don_geri.main(sys.argv[1], sys.argv[2], mesafe)
    print("Bitti. Pencereyi kapatinca betik de kapanir.")
    while DuckSim.son._v.is_running():
        time.sleep(0.2)
