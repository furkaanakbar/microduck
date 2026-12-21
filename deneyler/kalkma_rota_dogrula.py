"""Kontrol ve gösterim regresyonları. Grafik bağlamı gerektirmez."""
import json
from unittest import TestCase, main

import mujoco
import numpy as np

from etkenli_rota import CASES, ImageSearch, initial, route_trial
from kalkma import ARTIFACT, OUT, RecoveryDuck, run_recovery
from kalkma_rota_sunum import render_layers
from kontrol_diyagrami import verify


class Checks(TestCase):
    def test_xml_runtime(self):
        data = verify()
        self.assertEqual((data["gozlem"],data["eylem"],data["policy_hz"],data["physics_hz"]),
                         (101,14,50,500))
        self.assertEqual(len({m["eklem"] for m in data["motorlar"]}),14)

    def test_shell_startup_and_fall(self):
        original, hull = RecoveryDuck("orijinal"), RecoveryDuck()
        np.testing.assert_allclose(original.initial[0],hull.initial[0])
        np.testing.assert_allclose(hull.model.body_mass,original.model.body_mass)
        np.testing.assert_allclose(hull.model.actuator_forcerange,original.model.actuator_forcerange)
        self.assertEqual(hull.shell_ids.intersection(hull.soles),set())
        data = []
        targets=json.loads((OUT/ARTIFACT).read_text())
        result=run_recovery(hull,"sag",.06,targets,True,data)
        self.assertEqual(result["dustu"],1)
        self.assertTrue(any(r["kabuk_temas"] for r in data))
        np.testing.assert_allclose(np.diff([r["t_s"] for r in data]),.02,atol=1e-8)
        self.assertTrue(all(abs(float(v))<=3.23+1e-7 for r in data
                            for k,v in r.items() if k.endswith("_tork_Nm")))

    def test_lost_line_modes(self):
        visible=np.full((64,96),226,np.uint8)
        visible[:,42:45]=20
        blank=np.full_like(visible,226)
        tracker=ImageSearch()
        self.assertTrue(tracker.step(visible,0.)[2])
        self.assertEqual(tracker.step(blank,0.)[3],"kisa-hafiza")
        for _ in range(5):
            got=tracker.step(blank,0.)
        self.assertEqual(got[3],"ara")
        self.assertNotEqual(got[1],0.)
        self.assertTrue(tracker.step(visible,0.)[2])

    def test_route_examples(self):
        sim=RecoveryDuck("orijinal")
        state=initial(sim,"duz",(0.,0.,0.))
        good,_=route_trial(sim,state,"duz","goruntu-arama",CASES["itme2"])
        bad,_=route_trial(sim,state,"duz","goruntu-arama",CASES["itme4"])
        self.assertEqual((good["dondu_ve_yurudu"],good["hedefe_vardi"],bad["dustu"]),(1,1,1))
        state=initial(sim,"duz",(.12,-.23,-16.))
        simple,_=route_trial(sim,state,"duz","goruntu",CASES["goruntu-disi"])
        found,_=route_trial(sim,state,"duz","goruntu-arama",CASES["goruntu-disi"])
        self.assertIsNone(simple["ilk_bulma_s"])
        self.assertEqual((found["dondu"],found["hedefe_vardi"]),(1,1))

    def test_viewer_layers(self):
        scene=mujoco.MjvScene(mujoco.MjModel.from_xml_string("<mujoco/>"),maxgeom=10)
        target=[(0,0,.006),(.5,0,.006),(1.,0,.006)]
        trace=[(0,0,.012),(.1,.1,.012)]
        render_layers(scene,np.zeros(3),np.array([0.,4.,0.]),target,trace)
        self.assertEqual(scene.ngeom,4)
        self.assertEqual(scene.geoms[0].type,mujoco.mjtGeom.mjGEOM_ARROW)
        self.assertGreater(scene.geoms[0].mat.reshape(3,3)[1,2],.99)
        self.assertGreater(scene.geoms[1].rgba[2],.7)
        self.assertGreater(scene.geoms[3].rgba[0],.9)
        render_layers(scene,np.zeros(3),np.zeros(3),target,trace)
        self.assertEqual(scene.ngeom,3)


if __name__=="__main__":
    main(verbosity=2)
