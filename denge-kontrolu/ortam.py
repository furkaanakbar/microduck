"""Eğitim ortamı: N robotluk toplu fizik, ONNX politikasının toplu kopyası ve gözlemler."""
import ctypes
from pathlib import Path
import subprocess
import tempfile

import mujoco
import numpy as np
import onnx
from onnx import numpy_helper

from deney import DT, OrijinalRobot, sessiz

BURASI = Path(__file__).resolve().parent
BACAK = np.array([0, 1, 2, 3, 4, 9, 10, 11, 12, 13])
KARE = 21           # geçmişte saklanan ölçüm sayısı
GECIKME = (1, 2, 4, 8)  # geçmiş kareler (kontrol adımı)


def derle():
    mj = Path(mujoco.__file__).parent
    kaynak = BURASI / "fizik.cpp"
    lib = Path(tempfile.gettempdir()) / f"microduck_fizik_{int(kaynak.stat().st_mtime)}.so"
    if not lib.exists():
        so = next(p for p in mj.iterdir() if p.name.startswith("libmujoco") and p.suffix != ".py")
        subprocess.run(["g++", "-O3", "-march=native", "-std=c++17", "-shared", "-fPIC", str(kaynak),
                        f"-I{mj/'include'}", str(so), f"-Wl,-rpath,{mj}", "-pthread", "-o", str(lib)], check=True)
    return ctypes.CDLL(str(lib))


def onnx_katmanlari():
    g = onnx.load(str(Path.home() / "Open_Duck_Mini/BEST_WALK_ONNX_2.onnx")).graph
    w = {i.name: numpy_helper.to_array(i) for i in g.initializer}
    ort = next(v for k, v in w.items() if k.endswith("/sub/ReadVariableOp:0"))
    carpan = next(v for k, v in w.items() if "truediv_recip" in k)
    katman = [(next(v for k, v in w.items() if f"hidden_{i}_1/Cast" in k),
               next(v for k, v in w.items() if f"hidden_{i}_1/BiasAdd" in k)) for i in range(4)]
    return ort, carpan, katman


def p_(a):
    return a.ctypes.data_as(ctypes.c_void_p)


class Fizik:
    def __init__(self, n, is_parcacigi=4):
        self.sim = sessiz(OrijinalRobot)
        m = self.sim.mj.model
        self.n, self.m = n, m
        with tempfile.NamedTemporaryFile(suffix=".mjb") as f:
            mujoco.mj_saveModel(m, f.name)
            self.lib = derle()
            self.lib.olustur.restype = ctypes.c_void_p
            self.o = ctypes.c_void_p(self.lib.olustur(f.name.encode(), n, is_parcacigi, m.geom("floor").id,
                m.geom("left_foot_bottom_tpu").id, m.geom("right_foot_bottom_tpu").id, n // 2))
        self.qpos, self.qvel = np.zeros((n, m.nq)), np.zeros((n, m.nv))
        self.sensor, self.tork = np.zeros((n, m.nsensordata)), np.zeros((n, m.nu))
        self.govde, self.temas = np.zeros((n, 12)), np.zeros((n, 2), np.uint8)
        self.kp0 = m.actuator_gainprm[:, 0].copy()

    def adim(self, ctrl, kuvvet, alt=10):
        self.lib.adim(self.o, alt, p_(np.ascontiguousarray(ctrl, np.float64)),
                      p_(np.ascontiguousarray(kuvvet, np.float64)), p_(self.qpos), p_(self.qvel),
                      p_(self.sensor), p_(self.tork), p_(self.govde), p_(self.temas))

    def oku(self, idx):
        idx = np.ascontiguousarray(idx, np.int32)
        self.lib.oku(self.o, p_(idx), len(idx), p_(self.qpos), p_(self.qvel), p_(self.sensor),
                     p_(self.tork), p_(self.govde), p_(self.temas))

    def ayak_konumu(self):
        m = self.m
        x = np.zeros((self.n, 6))
        self.lib.geom_konum(self.o, m.geom("left_foot_bottom_tpu").id, m.geom("right_foot_bottom_tpu").id, p_(x))
        return x.reshape(-1, 2, 3)

    def durum_al(self, i):
        s = np.zeros(self.lib.durum_boyu(self.o))
        self.lib.durum_al(self.o, int(i), p_(s))
        return s

    def durum_ver(self, i, s):
        self.lib.durum_ver(self.o, int(i), p_(s))

    def degistir(self, i, surtunme, kp_orani):
        kp = np.ascontiguousarray(self.kp0 * kp_orani)
        self.lib.degistir(self.o, int(i), ctypes.c_double(surtunme), p_(kp))
