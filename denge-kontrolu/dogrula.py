"""Karşılaştırmanın adil ve ölçümün doğru olduğunu denetleyen testler."""
import unittest

import mujoco
import numpy as np

from deney import Kosu, OrijinalRobot, baslangiclar, kosu, sessiz
from karsilastirma import govde_carpismasi
from kontrolcu import GelismisRobot


class Denetim(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.b = sessiz(OrijinalRobot), sessiz(GelismisRobot)
        cls.durum = baslangiclar(cls.a, 31, 3)

    def iz(self, sim, kuvvet, adim, bol=1, yon="sag"):
        k, q = Kosu(sim, self.durum[0], yon, kuvvet), []
        for _ in range(adim):
            k.ilerle(bol)
            q.append(sim.mj.data.qpos.copy())
        return np.array(q), k

    def test_fizik_modeli_ayni(self):
        n = mujoco.mj_sizeModel(self.a.mj.model)
        x, y = np.empty(n, np.uint8), np.empty(n, np.uint8)
        mujoco.mj_saveModel(self.a.mj.model, None, x)
        mujoco.mj_saveModel(self.b.mj.model, None, y)
        np.testing.assert_array_equal(x, y)

    def test_ayni_kuvvet(self):
        ka, kb = (Kosu(s, self.durum[1], "sol", 4.) for s in (self.a, self.b))
        np.testing.assert_array_equal(ka.F, kb.F)
        self.assertAlmostEqual(np.linalg.norm(ka.F), 4.)
        self.assertEqual((ka.n0, ka.n1), (kb.n0, kb.n1))

    def test_tekrar_uretilebilir(self):
        self.assertEqual(kosu(self.b, self.durum[2], "sol", 5.), kosu(self.b, self.durum[2], "sol", 5.))

    def test_motor_sinirlari(self):
        for f in (4., 8.):
            r = kosu(self.b, self.durum[0], "sol", f)
            self.assertLessEqual(r["tork_tepe_Nm"], 3.2301)
            self.assertLessEqual(r["hedef_hizi_tepe"], 5.2401)

    def test_yavas_cekim_ayni_fizik(self):
        np.testing.assert_array_equal(self.iz(self.b, 5., 100)[0], self.iz(self.b, 5., 100, bol=5)[0])

    def test_gosterim_carpismasi_dusmeyi_degistirmez(self):
        x, k = self.iz(self.a, 6., 150)
        s = sessiz(OrijinalRobot)
        govde_carpismasi(s)
        y, _ = self.iz(s, 6., 150)
        self.assertTrue(k.dustu)
        np.testing.assert_array_equal(x[:k.dusme_adimi], y[:k.dusme_adimi])


if __name__ == "__main__":
    unittest.main()
