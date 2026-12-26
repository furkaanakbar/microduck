"""Hazır yürüyüşün biçimini koruyan denge politikalarının eğitimi (C1 ve C2).

Kısıtlar ödülün içinde tartılmaz, koşuyu sonlandırır: ayak açıklığı bandın dışına çıktıkça
koşunun ihlalle bitme olasılığı artar (Chane-Sane vd. 2024, "Constraints as Terminations").

    C1: bant yalnızca itme yokken geçerlidir; itmede ve toparlanmada geniş adım serbesttir.
    C2: bant her an geçerlidir.
"""
import numpy as np

from egitim import Ortam, main

SAKIN_BANT = (15.0, 17.0)      # cm; hazır yürüyüşte ölçülen aralık 15,3-16,6
ITME_BANT = (13.0, 17.2)       # cm; hazır robot dayanabildiği itmelerde 12,8-16,9
DONUS = 100                    # itmenin bitiminden sonra normal yürüyüşe dönüş süresi (adım)


class DogalOrtam(Ortam):
    def __init__(self, *a, tur="c2", olu=.1, sakin_ceza=1., **k):
        self.tur, self.olu, self.sakin_ceza = tur, olu, sakin_ceza
        self.ist = np.zeros(4)
        super().__init__(*a, **k)

    def suz(self, artik):
        return np.sign(artik) * np.maximum(np.abs(artik) - self.olu, 0.)

    def aciklik(self):
        f = self.f.ayak_konumu()
        fark = f[:, 0] - f[:, 1]
        c, s = np.cos(self.yaw_onceki), np.sin(self.yaw_onceki)
        return 100 * (-s * fark[:, 0] + c * fark[:, 1])

    def ek_odul(self, artik, sakin, aktif):
        a = self.a_simdi = self.aciklik()
        normal = (self.guc == 0) | (self.t < self.bas) | (self.t > self.bas + self.sure + DONUS)
        duz = (self.komut[:, 1] == 0) & (self.komut[:, 2] == 0)
        dis = lambda b: np.maximum(np.maximum(b[0] - a, a - b[1]), 0.)
        ihlal = np.where(normal, dis(SAKIN_BANT), dis(ITME_BANT) if self.tur == "c2" else 0.) * duz
        biten = self.rng.random(self.n) < np.clip(.06 * ihlal, 0, .25)
        ceza = .4 * np.minimum(ihlal, 5.) + normal * self.sakin_ceza * np.abs(artik).mean(1)
        if normal.any():
            self.ist += .01 * (np.array([np.abs(artik[normal]).mean(), a[normal].mean(), a[~normal].max(initial=0),
                                         (ihlal > 0).mean()]) - self.ist)
        return -ceza, biten

    def bicim_uygun(self):
        return (self.a_simdi > SAKIN_BANT[0] - .5) & (self.a_simdi < SAKIN_BANT[1] + .5)

    def izle(self):
        return dict(zip(("sakin_duzeltme", "sakin_aciklik", "itme_aciklik_maks", "ihlal"), self.ist.round(3).tolist()))


def secenekler(p):
    p.add_argument("--tur", choices=("c1", "c2"), required=True)
    p.add_argument("--olu", type=float, default=.1, help="düzeltmenin ölü bölgesi (ONNX eylem birimi)")
    p.add_argument("--sakin-ceza", type=float, default=1.)


if __name__ == "__main__":
    main(DogalOrtam, secenekler, lambda a: dict(tur=a.tur, olu=a.olu, sakin_ceza=a.sakin_ceza))
