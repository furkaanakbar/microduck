"""Hazır yürüyüşün biçimini koruyan denge politikalarının eğitimi.

Kısıtlar ödülün içinde tartılmaz, koşuyu sonlandırır: ayak açıklığı bandın dışına çıktıkça
koşunun ihlalle bitme olasılığı artar (Chane-Sane vd. 2024, "Constraints as Terminations").

    c1, geçici adım açan sürüm: bant yalnızca itme yokken geçerlidir; itmede ve toparlanmada geniş adım serbesttir.
    c2, açıklığı koruyan sürüm: bant her an geçerlidir.
"""
import csv

import numpy as np

from egitim import Ortam, main
from olcut import referans
from ortam import BACAK
from yuruyus import CIKTI, PERIYOT

SAKIN_BANT = (15.0, 17.0)      # cm; hazır yürüyüşte ölçülen aralık 15,3-16,6
ITME_BANT = (13.0, 17.2)       # cm; hazır robot dayanabildiği itmelerde 12,8-16,9
YON_PAY = (.19, .25, .19, .37)  # ön, arka, sol, sağ: zayıf kalan yönler daha sık çalışılır
NOKTA_PAY = (.65, .35)         # kütle merkezi, eski deney noktası
DONUS = 100                    # itmenin bitiminden sonra normal yürüyüşe dönüş süresi (adım)


def ayak_referansi(olcum="z"):
    """Hazır yürüyüşte her fazdaki sol ve sağ ayak yüksekliği (cm) ya da teması (0-1)."""
    z = np.zeros((PERIYOT, 2))
    with (CIKTI / "yuruyus_faz.csv").open() as f:
        for r in csv.DictReader(f):
            if r["kontrol"] == "orijinal" and r["olcum"] in (f"sol_{olcum}", f"sag_{olcum}"):
                z[int(r["faz"]), int(r["olcum"] == f"sag_{olcum}")] = float(r["ort"])
    # Eğitim ortamındaki faz sayacı ölçümdekinden yarım adım öndedir.
    return (z + np.roll(z, -1, 0)) / 2


class DogalOrtam(Ortam):
    def __init__(self, *a, tur="c2", olu=.1, sakin_ceza=1., ayak_ceza=3., temas_ceza=1., eklem_ceza=.5, yon_pay=YON_PAY, kuvvet_alt=.35, **k):
        self.tur, self.olu, self.sakin_ceza = tur, olu, sakin_ceza
        self.ayak_ceza, self.z_ref = ayak_ceza, ayak_referansi()
        self.temas_ceza, t = temas_ceza, ayak_referansi("temas")
        self.temas_ref, self.temas_kesin = t > .5, (t < .02) | (t > .98)
        self.yon_pay, self.kuvvet_alt = yon_pay, kuvvet_alt
        q = referans()
        self.eklem_ceza, self.eklem_ref = eklem_ceza, (q + np.roll(q, -1, 0)) / 2
        self.ist = np.zeros(6)
        super().__init__(*a, **k)

    def suz(self, artik):
        return np.sign(artik) * np.maximum(np.abs(artik) - self.olu, 0.)

    def hucre_sec(self, n, k):
        return self.rng.choice(n, k, p=self.yon_pay if n == 4 else NOKTA_PAY)

    def aciklik(self):
        f = self.f.ayak_konumu()
        self.ayak_z = 100 * f[:, :, 2]
        fark = f[:, 0] - f[:, 1]
        c, s = np.cos(self.yaw_onceki), np.sin(self.yaw_onceki)
        return 100 * (-s * fark[:, 0] + c * fark[:, 1])

    def ek_odul(self, artik, sakin, aktif):
        a = self.a_simdi = self.aciklik()
        normal = (self.guc == 0) | (self.t < self.bas) | (self.t > self.bas + self.sure + DONUS)
        duz = (self.komut[:, 1] == 0) & (self.komut[:, 2] == 0)
        dis = lambda b: np.maximum(np.maximum(b[0] - a, a - b[1]), 0.)
        ihlal = np.where(normal, dis(SAKIN_BANT), dis(ITME_BANT) if self.tur == "c2" else 0.) * duz
        ceza = .4 * np.minimum(ihlal, 5.) + normal * self.sakin_ceza * np.abs(artik).mean(1)
        # Salınan ayak hazır yürüyüşteki kadar kalkmalı: eksik kalan yükseklik (cm) cezalandırılır.
        z = self.z_ref[self.faz.astype(int) % PERIYOT]
        z_fark = (np.maximum(z - .08 - self.ayak_z, 0.) * (z > .9)).sum(1)
        eksik = normal * duz * (self.komut[:, 0] == .15) * z_fark
        ceza += self.ayak_ceza * eksik
        # Fazladan basış ya da erken kalkış, adım sıklığını bozar.
        i = self.faz.astype(int) % PERIYOT
        uyumsuz = ((self.f.temas > .5) != self.temas_ref[i]) & self.temas_kesin[i]
        ceza += normal * duz * (self.komut[:, 0] == .15) * self.temas_ceza * uyumsuz.sum(1)
        biten = self.rng.random(self.n) < np.clip(.06 * ihlal, 0, .25)
        # Bacak eklemlerinin aynı fazdaki hazır açıdan sapması (derece, RMS); 2 dereceye kadar serbest.
        rms = np.sqrt(((np.degrees(self.f.qpos[:, 7:][:, BACAK]) - self.eklem_ref[i]) ** 2).mean(1))
        ceza += normal * duz * (self.komut[:, 0] == .15) * self.eklem_ceza * np.maximum(rms - 2., 0.)
        if normal.any():
            self.ist += .01 * (np.array([np.abs(artik[normal]).mean(), a[normal].mean(), a[~normal].max(initial=0),
                                         (ihlal > 0).mean(), z_fark[normal & (self.komut[:, 0] == .15)].mean(),
                                         rms[normal & duz & (self.komut[:, 0] == .15)].mean()]) - self.ist)
        return -ceza, biten

    def bicim_uygun(self):
        return (self.a_simdi > SAKIN_BANT[0] - .5) & (self.a_simdi < SAKIN_BANT[1] + .5)

    def izle(self):
        return dict(zip(("sakin_duzeltme", "sakin_aciklik", "itme_aciklik_maks", "ihlal", "ayak_z_fark", "eklem_rms"), self.ist.round(3).tolist()))


def secenekler(p):
    p.add_argument("--tur", choices=("c1", "c2"), required=True)
    p.add_argument("--olu", type=float, default=.1, help="düzeltmenin ölü bölgesi (ONNX eylem birimi)")
    p.add_argument("--sakin-ceza", type=float, default=1., help="itme yokken düzeltme cezası")
    p.add_argument("--ayak-ceza", type=float, default=3., help="itme yokken ayak yüksekliği sapması cezası (1/cm)")
    p.add_argument("--temas-ceza", type=float, default=1., help="itme yokken hazır temas düzeninden sapma cezası")
    p.add_argument("--eklem-ceza", type=float, default=.5, help="itme yokken eklem açısı sapması cezası (1/derece)")
    p.add_argument("--yon-pay", type=float, nargs=4, default=YON_PAY, help="ön, arka, sol, sağ itmelerin payı (toplam 1)")
    p.add_argument("--kuvvet-alt", type=float, default=.35, help="koşu kuvvetinin sınıra göre alt oranı")


if __name__ == "__main__":
    main(DogalOrtam, secenekler, lambda a: dict(tur=a.tur, olu=a.olu, sakin_ceza=a.sakin_ceza, ayak_ceza=a.ayak_ceza, temas_ceza=a.temas_ceza, eklem_ceza=a.eklem_ceza,
                                           yon_pay=a.yon_pay, kuvvet_alt=a.kuvvet_alt))
