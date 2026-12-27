"""Karşılaştırmanın adil ve ölçümün doğru olduğunu denetleyen testler."""
from itertools import product
import unittest

import mujoco
import numpy as np

from deney import Kosu, OrijinalRobot, baslangiclar, kosu, sessiz
from esik_olcum import robot
from karsilastirma import govde_carpismasi
from kontrolcu import GelismisRobot


class Denetim(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.b = sessiz(OrijinalRobot), sessiz(GelismisRobot)
        cls.c = {ad: robot(ad) for ad in ("c1", "c2")}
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
        for r in (self.b, *self.c.values()):
            mujoco.mj_saveModel(r.mj.model, None, y)
            np.testing.assert_array_equal(x, y)

    def test_ayni_kuvvet(self):
        ka, kb = (Kosu(s, self.durum[1], "sol", 4.) for s in (self.a, self.b))
        np.testing.assert_array_equal(ka.F, kb.F)
        self.assertAlmostEqual(np.linalg.norm(ka.F), 4.)
        self.assertEqual((ka.n0, ka.n1), (kb.n0, kb.n1))

    def test_tekrar_uretilebilir(self):
        self.assertEqual(kosu(self.b, self.durum[2], "sol", 5.), kosu(self.b, self.durum[2], "sol", 5.))

    def test_motor_sinirlari(self):
        for robot_, f in product((self.b, *self.c.values()), (4., 8.)):
            r = kosu(robot_, self.durum[0], "sol", f)
            self.assertLessEqual(r["tork_tepe_Nm"], 3.2301)
            self.assertLessEqual(r["hedef_hizi_tepe"], 5.2401)

    def test_disaridan_destek_yok(self):
        """Koşu boyunca robota yalnızca itme kuvveti etki eder; konum ve hız dışarıdan yazılmaz."""
        r = self.c["c2"]
        k = Kosu(r, self.durum[0], "sag", 6.)
        d, onceki = r.mj.data, None
        while not k.bitti:
            k.ilerle(1, lambda: self.assertEqual(np.count_nonzero(np.abs(d.xfrc_applied).sum(1)), int(k.itme)))
            self.assertFalse(d.qfrc_applied.any())
            if onceki is not None:      # 0,02 s'de sıçrama olmamalı
                self.assertLess(np.abs(d.qpos[:3] - onceki).max(), .03)
            onceki = d.qpos[:3].copy()
        self.assertFalse(k.dustu)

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
