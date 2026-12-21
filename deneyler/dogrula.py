"""Sabit kabul ölçütleri ve başlatıcı için fizik açık regresyon kontrolleri."""
from pathlib import Path
from unittest import TestCase, main
import sys

import mujoco
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from aynalama import MirrorDuck
from cevre_motor import source
from moonwalk import moonwalk,thriller_dansi
from parkur import cross_track,line
from sunum import arrow
from toparlanma import stable


class Denetimler(TestCase):
    def test_imu_kalibrasyonu_ve_ham_veri(self):
        sim=source()
        sim.run(1.)
        expected=sim.mj.data.sensor("accelerometer").data.copy()
        call=sim.policy_action
        samples=[]
        def record(obs):
            samples.append(obs[3:6].copy())
            return call(obs)
        sim.policy_action=record
        sim._policy_tick()
        np.testing.assert_allclose(sim.mj.data.sensor("accelerometer").data,expected)
        np.testing.assert_allclose(samples[0],expected+[1.3,0.,0.])

    def test_dans_tam_fizik(self):
        for dance in (moonwalk,thriller_dansi):
            with self.subTest(dance=dance.__name__):
                sim=source()
                original=sim.step
                records=[]
                def observe(*args,**kwargs):
                    original(*args,**kwargs)
                    d=sim.mj.data
                    b=sim.mj.model.jnt_bodyid[sim.mj.model.joint(sim.mj.floating_base_name).id]
                    legs=[i for i,key in enumerate(sim.mj.actuator_names) if key.startswith(("left_","right_"))]
                    records.append((sim.pose()[2],float(d.xmat[b,8]),float(np.max(np.abs(
                        d.ctrl[legs]-sim.mj.motor_targets[legs])))))
                sim.step=observe
                dance(sim)
                a=np.asarray(records)
                self.assertGreaterEqual(a[:,0].min(),.10)
                self.assertGreater(a[:,1].min(),.5)
                self.assertGreater(a[:,2].max(),.01)
                print("DANS KANITI",dance.__name__,len(a),float(a[:,0].min()),
                      float(np.degrees(np.arccos(a[:,1].min()))),float(a[:,2].max()))

    def test_kuvvet_oku_ve_sinirlar(self):
        sim=source()
        scene=mujoco.MjvScene(sim.mj.model,maxgeom=3)
        for xyz in ([4.,0.,0.],[-4.,0.,0.],[0.,4.,0.],[0.,-4.,0.]):
            arrow(scene,np.zeros(3),np.array(xyz))
            self.assertEqual(scene.ngeom,1)
            self.assertEqual(scene.geoms[0].type,mujoco.mjtGeom.mjGEOM_ARROW)
            axis=scene.geoms[0].mat.reshape(3,3)[:,2]
            self.assertGreater(axis@xyz,3.9)
        arrow(scene,np.zeros(3),np.zeros(3))
        self.assertEqual(scene.ngeom,0)

    def test_aynalama_iki_kez_ayni(self):
        sim=MirrorDuck(1.)
        data=np.linspace(-.16,.16,14)
        np.testing.assert_allclose(sim.action(sim.action(data)),data)

    def test_toparlanma_sureklilik_kosulu(self):
        upright=np.tile([4.,.10,.02],(50,1))
        self.assertTrue(stable(upright,.15))
        self.assertFalse(stable(upright,0.))
        upright[0,0]=11.
        self.assertFalse(stable(upright,.15))

    def test_geometrik_kontrol_kamera_girdisine_gerek_duymaz(self):
        for route in ("duz","egik","viraj"):
            with self.subTest(route=route):
                self.assertAlmostEqual(cross_track(.25,line(.25,route),route),0.,places=6)
                self.assertGreater(cross_track(.25,line(.25,route)+.04,route),.03)


if __name__=="__main__":
    main(verbosity=2)
