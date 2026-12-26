"""Beş özgün dansın adım planı. Müzik ölçüsü, ayak hedefleri, gövde ve baş eğrileri burada tanımlıdır.

Bu dosyadaki her şey elle yazılmış koreografidir; öğrenme içermez. Konumlar metre, açılar
derece, zamanlar vuruştur. x ileri, y sol; ayak hedefleri dansın başlangıç yönüne göredir.
"""
import numpy as np

DT = .02
HAZIRLIK, BITIS = 1.0, 1.6      # s: dans öncesi ve sonrası sabit duruş


def yumusak(s):
    """Uçlarında hız ve ivmesi sıfır olan 0-1 geçişi (en küçük sarsımlı eğri)."""
    s = np.clip(s, 0., 1.)
    return s ** 3 * (10 - 15 * s + 6 * s ** 2)


class Dans:
    def __init__(self, ad, baslik, vurus, aciklama, acik=.058):
        self.ad, self.baslik, self.vurus, self.aciklama = ad, baslik, vurus, aciklama
        self.acik = acik                      # ayak merkezinin gövde ortasına yanal uzaklığı
        self.son = 0.
        self.olay = ([], [])                  # ayak hareketleri: (t0, t1, x, y, yaw, yükseklik, uç eğimi, tür)
        self.konum = [np.array([0., acik, 0.]), np.array([0., -acik, 0.])]
        self.egri = {k: [(0., v)] for k, v in dict(z=1.2, roll=0., pitch=0., yaw=0., boyun=0., bas_pitch=0.,
                                                   bas_yaw=0., bas_roll=0.).items()}
        self.bolum = []

    # --- ayaklar ------------------------------------------------------------------
    def adim(self, ayak, t, x=None, y=None, yaw=None, sure=.85, yuk=.024):
        """Ayağı kaldırıp yeni yere basar. `sure` ve `t` vuruş cinsindendir; ayak t + sure anında yere değer."""
        i = "LR".index(ayak)
        k = self.konum[i].copy()
        for j, v in enumerate((x, y, yaw)):
            if v is not None:
                k[j] = v
        self.olay[i].append((t, t + sure, *k, yuk, 0., "adim"))
        self.konum[i] = k
        self.son = max(self.son, t + sure)

    def tekme(self, ayak, t, dx, sure=1., yuk=.05, uc=0., dy=0.):
        """Ayağı havada (dx, dy) kadar uzatır ve kalktığı yere geri basar."""
        i = "LR".index(ayak)
        self.olay[i].append((t, t + sure, dx, dy, 0., yuk, uc, "tekme"))
        self.son = max(self.son, t + sure)

    def don(self, t, derece, sure=.5):
        """İki ayak yerdeyken tabanları aynı yöne döndürür (twist)."""
        for i in (0, 1):
            self.konum[i] = self.konum[i] + [0, 0, derece[i]]
            self.olay[i].append((t, t + sure, *self.konum[i], 0., 0., "kaydir"))
        self.son = max(self.son, t + sure)

    # --- gövde ve baş ------------------------------------------------------------
    def govde(self, t, **k):
        """Verilen vuruşta ulaşılacak gövde/baş değerleri; aradaki geçiş yumuşaktır."""
        for ad, v in k.items():
            self.egri[ad].append((t, v))
        self.son = max(self.son, t)

    def etiket(self, t, ad):
        self.bolum.append((t, ad))

    # --- zaman serileri ------------------------------------------------------------
    def ornekle(self):
        T = round((HAZIRLIK + self.son * self.vurus + BITIS) / DT)
        t = (np.arange(T) * DT - HAZIRLIK) / self.vurus
        s = {}
        for ad, n in self.egri.items():
            n = sorted(n, key=lambda q: q[0])
            v = np.full(T, float(n[0][1]))
            for (t0, v0), (t1, v1) in zip(n, n[1:]):
                v[t >= t0] = v0
                m = (t >= t0) & (t <= t1)
                v[m] = v0 + (v1 - v0) * yumusak((t[m] - t0) / max(t1 - t0, 1e-9))
            v[t > n[-1][0]] = n[-1][1]
            s[ad] = v
        ayak = np.zeros((T, 2, 5))            # x, y, z, yaw, uç eğimi
        for i in (0, 1):
            k = np.array([0., (self.acik, -self.acik)[i], 0.])
            ayak[:, i, [0, 1, 3]] = k
            for (t0, t1, x, y, yaw, yuk, uc, tur) in sorted(self.olay[i]):
                m = (t > t0) & (t < t1)
                u = (t[m] - t0) / (t1 - t0)
                if tur == "tekme":
                    zarf = np.sin(np.pi * u) ** 2
                    c, d = np.cos(np.radians(k[2])), np.sin(np.radians(k[2]))
                    ayak[m, i, 0] = k[0] + zarf * (c * x - d * y)
                    ayak[m, i, 1] = k[1] + zarf * (d * x + c * y)
                    ayak[m, i, 2], ayak[m, i, 4] = yuk * zarf, uc * zarf
                else:
                    y_ = np.array([x, y, yaw])
                    ayak[np.ix_(m, [i], [0, 1, 3])] = (k + (y_ - k) * yumusak(u)[:, None])[:, None]
                    if tur == "adim":
                        ayak[m, i, 2] = yuk * np.sin(np.pi * u) ** 2
                    k = y_
                    ayak[np.ix_(t >= t1, [i], [0, 1, 3])] = k
        temas = ayak[:, :, 2] < .003          # planda taban yerden 3 mm'den az yüksekse ayak basıyor sayılır
        return t, s, ayak, temas


def salsa():
    d = Dans("salsa", "SALSA", .34, "Öne ve arkaya kırma adımı, 1-2-3 ve 5-6-7 vuruşları, 4 ve 8'de bekleme")
    a, b = d.acik, 0.
    for o in range(6):
        t = 8. * o
        yan = o in (2, 5)
        d.etiket(t, "Yana açılma" if yan else "Öne-arkaya temel adım")
        for h, (il, ge, s) in enumerate((("L", "R", 1), ("R", "L", -1))):
            q = t + 4 * h
            y0 = s * a
            if yan:
                d.adim(il, q, y=y0 + s * .065)
            else:
                d.adim(il, q, x=(.075 if h == 0 else -.06))
            d.adim(ge, q + 1, yuk=.02)
            d.adim(il, q + 2, x=0., y=y0)
            # ağırlık değişirken kalça salınımı, baş karşı yöne döner
            d.govde(q + .9, roll=-8 * s, yaw=15 * s, bas_yaw=-26 * s, bas_roll=9 * s, z=1.5)
            d.govde(q + 1.9, roll=8 * s, yaw=0., bas_yaw=-8 * s, z=2.1)
            d.govde(q + 2.9, roll=-8 * s, yaw=-13 * s, bas_yaw=24 * s, bas_roll=-9 * s, z=1.5)
            d.govde(q + 3.6, roll=5 * s, yaw=0., bas_yaw=0., bas_roll=0., z=2.0)
    d.govde(d.son + 1.5, roll=0., z=1.2)
    return d


def vals():
    d = Dans("vals", "VALS", .36, "3/4 ölçü; 1'de alçalıp uzun adım, 2-3'te yükselme; ölçü başına 30° sola dönüş")
    m = np.zeros(2)
    yon = 0.
    ay = [None, None]

    def kutu(yx, yy, aci):
        c, s = np.cos(np.radians(aci)), np.sin(np.radians(aci))
        return m + [c * yx - s * yy, s * yx + c * yy]
    d.govde(-.8, z=1.2)
    for o in range(12):
        t = 3. * o
        d.etiket(t, f"Dönüş {o + 1}/12")
        il, ge = ("L", "R") if o % 2 == 0 else ("R", "L")
        s, ileri = (1, 1) if o % 2 == 0 else (-1, -1)
        yeni = yon + 30
        # 1: uzun adım (ileri/geri), 2: yana ve dönüş, 3: ayakları kapat
        p = kutu(.07 * ileri, s * d.acik, yon + 15)
        d.adim(il, t, *p, yon + 18)
        m = kutu(.07 * ileri, -s * .045, yon)
        p = kutu(0., -s * d.acik, yeni)
        d.adim(ge, t + 1, *p, yeni)
        p = kutu(0., s * d.acik, yeni)
        d.adim(il, t + 2, *p, yeni, yuk=.02)
        d.govde(t + .8, z=.8, roll=0., pitch=5 * ileri, bas_yaw=22., bas_roll=0.)
        d.govde(t + 2., z=2.3, roll=7 * s, pitch=0., bas_yaw=22., bas_roll=12 * s)
        d.govde(t + 2.6, z=2.3)
        yon = yeni
    d.govde(d.son + 1.5, z=1.2, roll=0., bas_yaw=0., bas_roll=0.)
    return d


def carliston():
    d = Dans("carliston", "ÇARLİSTON", .40, "Swing ailesi; her vuruşta diz yaylanması, öne ve arkaya tekme, taban döndürme")
    for o in range(4):
        t = 10. * o
        d.etiket(t, "Öne ve arkaya tekmeler")
        for h, (a, b, s) in enumerate((("R", "L", 1), ("L", "R", -1))):
            q = t + 4 * h
            d.tekme(a, q + .1, .08, 1.2, .05, uc=-18)
            d.govde(q + .75, pitch=-7., roll=-4 * s, bas_yaw=24 * s, bas_pitch=-10, z=1.9)
            d.govde(q + 1.6, pitch=0., roll=0., z=.4)
            d.tekme(b, q + 2.1, -.065, 1.2, .045, uc=20)
            d.govde(q + 2.75, pitch=10., roll=4 * s, bas_yaw=-24 * s, bas_pitch=12, z=1.9)
            d.govde(q + 3.6, pitch=0., roll=0., bas_yaw=0., bas_pitch=0., z=.4)
        d.etiket(t + 8, "Taban döndürme")
        for k, y in enumerate((18, -18, 18, 0)):
            onceki = (0, 18, -18, 18)[k]
            d.don(t + 8 + .5 * k, (y - onceki, -(y - onceki)), .42)
            d.govde(t + 8.25 + .5 * k, z=.4 if k % 2 else 1.6)
    d.govde(d.son + 1.5, z=1.2)
    return d


def hiphop():
    d = Dans("hiphop", "HIP-HOP", .60, "100 vuruş/dk; her vuruşta çöküş, yana adım-dokun, gövde dalgası")
    a = d.acik
    def yaylan(t, n, **k):
        for i in range(n):
            d.govde(t + i + .30, z=0., bas_pitch=14, **k)
            d.govde(t + i + .85, z=3., bas_pitch=-14)
    d.etiket(0., "Yaylanma")
    yaylan(0., 4)
    for i in range(4):
        d.govde(i + .45, roll=(7, -7)[i % 2], bas_roll=(-16, 16)[i % 2])
    for tur in range(2):
        t = 4. + 10 * tur
        d.etiket(t, "Yana adım-dokun")
        d.govde(t, roll=0., bas_roll=0.)
        kay = 0.
        for i in range(4):
            s = 1 if i % 2 == 0 else -1
            il, ge = ("L", "R") if s > 0 else ("R", "L")
            kay += s * .08
            d.adim(il, t + i, y=kay + s * a, sure=.48, yuk=.025)
            d.adim(ge, t + i + .5, y=kay - s * a, sure=.48, yuk=.025)
            d.govde(t + i + .45, roll=-6 * s, bas_yaw=32 * s, z=1.2)
            d.govde(t + i + .95, roll=2 * s, bas_yaw=10 * s, z=2.2)
        t += 4
        d.etiket(t, "Gövde dalgası")
        d.govde(t + .2, roll=0., bas_yaw=0.)
        for i in range(3):
            d.govde(t + i + .30, pitch=14, boyun=8, bas_pitch=14, z=.2)
            d.govde(t + i + .60, pitch=2, boyun=0, bas_pitch=-4, z=1.4)
            d.govde(t + i + .90, pitch=-8, boyun=-8, bas_pitch=-20, z=2.3)
        d.govde(t + 3.4, pitch=0., boyun=0., bas_pitch=0., z=1.2)
        t += 3.5
        d.etiket(t, "Yan salınım ve donma")
        for i in range(4):
            s = (1, -1)[i % 2]
            d.govde(t + .5 * i + .25, roll=8 * s, yaw=14 * s, bas_roll=20 * s, z=.2)
        d.govde(t + 2.2, roll=0., yaw=0., bas_roll=0., z=1.2)
        d.govde(t + 2.5, z=1.2)
    d.govde(d.son + .5, z=1.2)
    return d


def robot():
    d = Dans("robot", "ROBOT DANSI", .50, "Popping: 0,16-0,3 s'lik keskin geçişler ve kilitlenen pozlar, baş ayrı hareket eder")
    B = dict(z=1.2, roll=0., pitch=0., yaw=0., boyun=0., bas_pitch=0., bas_yaw=0., bas_roll=0.)

    def poz(t, gec=.32, **k):
        """Önceki pozu t anına kadar tutar, sonra kısa sürede yenisine geçer."""
        for ad, v in {**B, **k}.items():
            onceki = d.egri[ad][-1][1]
            hiz = 0. if ad == "z" else 1.875 * np.radians(abs(v - onceki)) / 4.8     # motor hız sınırının altında kal
            d.govde(t, **{ad: onceki})
            d.govde(t + max(gec, hiz / d.vurus), **{ad: v})
    d.etiket(0., "Baş kilitleri")
    for i, k in enumerate((dict(bas_yaw=35), dict(bas_yaw=35, bas_pitch=18), dict(bas_yaw=-35), dict(bas_yaw=-35, bas_roll=20),
                           dict(bas_roll=-20), dict(boyun=18, bas_pitch=-20))):
        poz(i, **k)
    d.etiket(6., "Gövde kilitleri")
    for i, k in enumerate((dict(yaw=20, bas_yaw=-35), dict(yaw=20, bas_yaw=-35, z=.1), dict(yaw=-20, bas_yaw=35, z=.1),
                           dict(yaw=-20, bas_yaw=35, z=2.4), dict(pitch=13, bas_pitch=-18, z=2.0), dict(pitch=-8, bas_pitch=18, z=.4),
                           dict(roll=8, bas_roll=-18), dict(roll=-8, bas_roll=18))):
        poz(6 + i, **k)
    d.etiket(14., "Mekanik dönüş")
    yon = 0.
    for i in range(6):
        yon += 15
        t = 14 + 2 * i
        c, s = np.cos(np.radians(yon)), np.sin(np.radians(yon))
        poz(t, bas_yaw=25, z=1.4)
        d.adim("L", t + .1, -s * d.acik, c * d.acik, yon, sure=.62, yuk=.024)
        d.adim("R", t + 1.1, s * d.acik, -c * d.acik, yon, sure=.62, yuk=.024)
        poz(t + 1, bas_yaw=-10, z=1.4)
    d.etiket(26., "Kapanış")
    for i, k in enumerate((dict(z=0., bas_pitch=20), dict(z=2.5, bas_pitch=-15), dict(bas_yaw=35, bas_roll=15), dict(bas_yaw=-35, bas_roll=-15), {})):
        poz(26 + i, **k)
    return d


DANSLAR = {f.__name__: f for f in (salsa, vals, carliston, hiphop, robot)}
