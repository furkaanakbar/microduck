"""Dans gösterim ekranı: MuJoCo görüntüsü ve o anki simülasyondan okunan ölçümler (1920x1080)."""
from pathlib import Path
import sys

import mujoco
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "denge-kontrolu"))
from karsilastirma import CIZGI, G, KART, SOLUK, YAZI, Y, ZEMIN, Video, govde_carpismasi, yazi  # noqa: F401
from koreografi import DT

SG, SY = 1300, 800                  # ana görüntü
PG = G - SG                         # sağ panel
AYAK_Y = 300                        # ayak yakın çekimi
BAS = 74
PLAN, OLCUM = (240, 176, 74), (72, 178, 232)
MOTOR = (("left_hip_yaw", "sol kalça dönme"), ("left_hip_roll", "sol kalça yan"), ("left_hip_pitch", "sol kalça ön"),
         ("left_knee", "sol diz"), ("left_ankle", "sol bilek"), ("right_hip_yaw", "sağ kalça dönme"),
         ("right_hip_roll", "sağ kalça yan"), ("right_hip_pitch", "sağ kalça ön"), ("right_knee", "sağ diz"),
         ("right_ankle", "sağ bilek"), ("neck_pitch", "boyun"), ("head_pitch", "baş öne"), ("head_yaw", "baş dönme"), ("head_roll", "baş yana"))
YESIL, KIRMIZI = (36, 140, 88), (196, 40, 52)


def tr(s):
    return s.replace(".", ",")


class Ekran:
    """Tek dansın ekranı. `sahne()` yalnızca 3B görüntüyü, `kare()` bütün ekranı verir."""

    def __init__(self, sim, sahne=(SG, SY), ayak=True):
        self.sim = sim
        m = sim.mj.model
        govde_carpismasi(sim)
        m.vis.global_.offwidth, m.vis.global_.offheight = max(sahne[0], PG), max(sahne[1], AYAK_Y)
        m.vis.rgba.haze[:] = (.86, .89, .93, 1.)
        m.vis.quality.shadowsize = 2048
        self.ciz = mujoco.Renderer(m, sahne[1], sahne[0])
        self.ciz2 = mujoco.Renderer(m, AYAK_Y, PG) if ayak else None
        self.kam, self.kam2 = mujoco.MjvCamera(), mujoco.MjvCamera()
        self.kam.elevation, self.kam.distance = -11, 1.02
        self.kam2.elevation, self.kam2.distance = -10, .50
        self.kam.fixedcamid = self.kam2.fixedcamid = -1

    def basla(self, kosu, baslik, alt, acik=True):
        self.k, self.baslik, self.alt, self.acik = kosu, baslik, alt, acik
        d = self.sim.mj.data
        self.bak = d.xpos[self.sim.govde].copy()
        self.y0 = np.degrees(kosu.y0)
        ref = kosu.ref
        self.zemin = Image.new("RGB", (G, Y), ZEMIN)
        c = ImageDraw.Draw(self.zemin)
        c.rectangle((24, 16, 31, 60), fill=OLCUM)
        c.text((46, 10), baslik, font=yazi(28, True), fill=YAZI)
        c.text((46, 45), alt, font=yazi(16), fill=SOLUK)
        c.rectangle((SG, BAS, G, Y), fill=KART)
        c.text((SG + 22, BAS + AYAK_Y + 12), "MOTORLAR", font=yazi(14, True), fill=OLCUM)
        for x, b in ((330, "plan°"), (415, "ölçülen°"), (500, "tork Nm"), (596, "düzeltme")):
            c.text((SG + x, BAS + AYAK_Y + 14), b, font=yazi(12), fill=SOLUK, anchor="ra")
        # temas çizelgesi: bütün dans boyunca plan, üstüne ölçüm gelecek
        self.tx = (150, SG - 24)
        self.T = len(ref.q) * DT
        y = BAS + SY + 14
        c.text((24, y), "AYAK TEMASLARI", font=yazi(14, True), fill=OLCUM)
        for i, ad in enumerate(("Sol", "Sağ")):
            yy = y + 30 + 42 * i
            c.text((24, yy + 8), f"{ad} ayak", font=yazi(14, True), fill=YAZI)
            for j, (e, renk) in enumerate((("plan", PLAN), ("ölçüm", OLCUM))):
                c.text((142, yy + 1 + 16 * j), e, font=yazi(11), fill=renk, anchor="ra")
            t = ref.temas[:, i]
            self._bant(c, t, yy, PLAN)
        yy = y + 118
        c.text((24, yy + 16), "Eğim", font=yazi(14, True), fill=YAZI)
        for v in (0, 15, 30):
            q = self._ey(v)
            c.line((self.tx[0], q, self.tx[1], q), fill=(38, 46, 58))
            c.text((142, q), f"{v}°", font=yazi(11), fill=SOLUK, anchor="rm")
        for t in range(0, int(self.T) + 1, 2):
            c.text((self._x(t), Y - 20), f"{t} s", font=yazi(11), fill=SOLUK, anchor="ma")

    def _x(self, t):
        return self.tx[0] + min(t / self.T, 1.) * (self.tx[1] - self.tx[0])

    def _ey(self, v):
        return Y - 26 - min(v, 30) / 30 * 48

    def _bant(self, c, t, y, renk):
        """Yerde geçen süreler dolu bant, havada geçenler boşluk."""
        w = np.flatnonzero(np.diff(np.r_[0, np.asarray(t, int), 0]))
        for a, b in zip(w[::2], w[1::2]):
            c.rectangle((self._x(a * DT), y, self._x(b * DT), y + 13), fill=renk)

    def guncelle(self):
        self.bak[:2] += .06 * (self.sim.mj.data.xpos[self.sim.govde][:2] - self.bak[:2])

    def sahne(self, azimut=-28.):
        d = self.sim.mj.data
        self.kam.lookat[:] = (*self.bak[:2], .185)
        self.kam.azimuth = self.y0 + 180 + azimut
        self.ciz.update_scene(d, self.kam)
        return self.ciz.render()

    def kare(self, yavas=""):
        im = self.zemin.copy()
        c = ImageDraw.Draw(im)
        d, k = self.sim.mj.data, self.k
        r = k.satir[-1]
        im.paste(Image.fromarray(self.sahne()), (0, BAS))
        self.kam2.lookat[:] = (*self.bak[:2], .07)
        self.kam2.azimuth = self.y0 + 180
        self.ciz2.update_scene(d, self.kam2)
        im.paste(Image.fromarray(self.ciz2.render()), (SG, BAS))
        c.line((SG, BAS, SG, Y), fill=CIZGI, width=2)
        c.text((SG + 14, BAS + 10), "Ayaklar, önden", font=yazi(14, True), fill=(60, 70, 84))
        # üst şerit: figür, vuruş, durum
        v = r["vurus"]
        olcu = 3 if k.ref.ad == "vals" else 8 if k.ref.ad == "salsa" else 4
        dans = 0 <= v < k.ref.bolum[-1][0] + 99 and r["t"] < len(k.ref.q) * DT - 1.6
        figur = next((ad for t, ad in reversed(k.ref.bolum) if t <= v + 1e-6), "Hazırlık") if dans else ("Hazırlık" if v < 0 else "Kapanış duruşu")
        durum, renk = (("DÜŞTÜ", KIRMIZI) if k.dustu else ("DANS TAMAMLANDI, AYAKTA", YESIL) if r["t"] >= len(k.ref.q) * DT
                       else ("DANS EDİYOR", (24, 112, 178)) if dans else ("AYAKTA", (84, 98, 118)))
        g = c.textlength(durum, font=yazi(22, True))
        c.rounded_rectangle((20, BAS + 18, 48 + g, BAS + 60), 8, fill=renk)
        c.text((34, BAS + 39), durum, font=yazi(22, True), fill=(255, 255, 255), anchor="lm")
        c.rounded_rectangle((20, BAS + 70, 470, BAS + 108), 8, fill=ZEMIN)
        c.text((34, BAS + 89), figur, font=yazi(18, True), fill=YAZI, anchor="lm")
        if dans:
            n = int(v) % olcu
            for j in range(olcu):
                x = SG - 40 - 34 * (olcu - 1 - j)
                c.ellipse((x - 13, BAS + 26, x + 13, BAS + 52), fill=PLAN if j == n else (200, 206, 214))
                c.text((x, BAS + 39), str(j + 1), font=yazi(14, True), fill=(20, 24, 30), anchor="mm")
        if yavas:
            c.rounded_rectangle((SG // 2 - 130, BAS + 20, SG // 2 + 130, BAS + 58), 8, fill=(206, 164, 30))
            c.text((SG // 2, BAS + 39), yavas, font=yazi(18, True), fill=(20, 20, 20), anchor="mm")
        # motorlar
        y = BAS + AYAK_Y + 36
        for i, (ad, tad) in enumerate(MOTOR):
            yy = y + 22 * i
            c.text((SG + 22, yy), tad, font=yazi(15), fill=YAZI)
            for x, q, b, rk in ((330, np.degrees(r[ad + "_ref"]), ".0f", PLAN), (415, np.degrees(r[ad + "_aci"]), ".0f", OLCUM),
                                (500, r[ad + "_tork"], ".1f", YAZI)):
                c.text((SG + x, yy), tr(format(q, b)), font=yazi(15, True), fill=rk, anchor="ra")
            e = np.degrees(k.k.duzeltme[self.sim.mj.actuator_names.index(ad)])
            c.text((SG + 596, yy), tr(f"{e:+.0f}°") if i < 10 and self.acik else "yok", font=yazi(15), fill=YAZI if i < 10 and self.acik else SOLUK, anchor="ra")
        y += 22 * 14 + 14
        c.line((SG + 22, y - 6, G - 22, y - 6), fill=CIZGI)
        c.text((SG + 22, y), "GÖVDE (IMU) VE KONTROL", font=yazi(14, True), fill=OLCUM)
        gy = d.sensor("gyro").data
        bilgi = (("Zaman", f"{r['t']:.2f} s"), ("Roll / Pitch", f"{r['roll']:+.0f}° / {r['pitch']:+.0f}°"), ("Yön (yaw)", f"{r['yaw']:+.0f}°"),
                 ("Gövde eğimi", f"{r['egim']:.1f}°"), ("Gövde yüksekliği", f"{100 * r['z']:.1f} cm"), ("Gövde hızı", f"{100 * r['hiz']:.0f} cm/s"),
                 ("Jiroskop", f"{gy[0]:+.1f} {gy[1]:+.1f} {gy[2]:+.1f} rad/s"))
        for i, (a, b) in enumerate(bilgi):
            c.text((SG + 22, y + 26 + 24 * i), a, font=yazi(16), fill=SOLUK)
            c.text((SG + 596, y + 26 + 24 * i), tr(b), font=yazi(16, True), fill=YAZI, anchor="ra")
        yy = y + 26 + 24 * 7 + 6
        for i, s in enumerate(("Adım planı: elle yazılmış koreografi", "Denge: öğrenilmiş ağ (PPO), 10 bacak motoruna düzeltme" if self.acik else "Denge: yok, motorlara yalnızca plan gidiyor")):
            c.text((SG + 22, yy + 22 * i), s, font=yazi(15, True), fill=(PLAN, OLCUM if self.acik else KIRMIZI)[i])
        # çizelgeler
        y0 = BAS + SY + 14
        for i, ad in enumerate(("sol", "sag")):
            self._bant(c, [q[ad] for q in k.satir][:len(k.ref.q)], y0 + 30 + 42 * i + 16, OLCUM)
        p = [(self._x(q["t"]), self._ey(q["egim"])) for q in k.satir if q["t"] <= self.T]
        if len(p) > 1:
            c.line(p, fill=OLCUM, width=2)
        x = self._x(r["t"])
        c.line((x, y0 + 26, x, Y - 26), fill=YAZI, width=2)
        return np.asarray(im)

    def kapat(self):
        self.ciz.close()
        if self.ciz2:
            self.ciz2.close()
