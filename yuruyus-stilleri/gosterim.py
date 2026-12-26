"""Yürüyüş stillerinin yan yana gösterimi: canlı pencere veya MP4.

    python gosterim.py normal manken                          canlı pencere
    python gosterim.py normal manken --kaydet manken.mp4      1080p, 50 fps kayıt
    python gosterim.py normal subay mizahi manken             dörtlü karşılaştırma

Bütün robotlar aynı başlangıç durumundan, aynı anda başlar. Görüntü ve sayılar o anki MuJoCo
durumundan okunur. Pencere tuşları: Boşluk duraklat, R baştan, N sonraki başlangıç, Esc çıkış.
"""
import argparse
import csv
from pathlib import Path
import time

import mujoco
import numpy as np
from PIL import Image, ImageDraw

from olcum import DT, ESKI, Bicim, Surucu, dustu
from stiller import STILLER
from deney import OrijinalRobot, baslangiclar, sessiz
from karsilastirma import CIZGI, G, KART, SOLUK, YAZI, Y, ZEMIN, Video, yazi

RENK = {"normal": (201, 206, 214), "subay": (51, 140, 237), "mizahi": (210, 142, 5), "manken": (226, 77, 139),
        "subay-eski": (51, 140, 237), "mizahi-eski": (210, 142, 5)}
BASLIK = {"normal": ("NORMAL YÜRÜYÜŞ", "Hazır ONNX politikası"),
          "subay-eski": ("ESKİ SUBAY DENEMESİ", "Hazır ONNX + elle ayarlı ayak kaldırma"),
          "mizahi-eski": ("ESKİ MİZAHİ DENEME", "Hazır ONNX + elle ayarlı baş hareketi"),
          **{k: (s.baslik, "Referans hareket + PPO politikası") for k, s in STILLER.items()}}
UST, SAHNE, PANEL = 78, 590, 170
DUR0, DUR1 = 1.5, 2.5


def tr(x, b=".1f"):
    return format(x, b).replace(".", ",").replace("-", "−")


class Kutu:
    def __init__(self, ad, en, boy, model=None):
        self.ad, self.en, self.boy = ad, en, boy
        self.sur = Surucu(ad, model)
        self.sim = self.sur.sim
        m = self.m = self.sim.mj.model
        m.vis.global_.offwidth, m.vis.global_.offheight = max(en), boy
        m.vis.rgba.haze[:] = (.86, .89, .93, 1.)
        self.ciz = [mujoco.Renderer(m, boy, e) for e in en]
        self.kam = mujoco.MjvCamera()
        self.b = Bicim(self.sim)
        self.ij = {k: i for i, k in enumerate(self.b.adlar)}

    def basla(self, durum):
        self.sur.baslat(durum)
        d = self.sim.mj.data
        self.yaw0 = self.sim.yaw_total
        self.taban_yaw = float(self.sim._yaw())
        self.bak, self.onceki = d.xpos[self.b.govde].copy(), [True, True]
        self.hava = [0, 0]
        self.izler, self.kayit, self.aciklik, self.dustu = [], [], np.nan, False
        self.b.x = []
        self.oku(0.)

    def oku(self, t):
        self.b.oku()
        a, d = self.b.x[-1], self.sim.mj.data
        self.b.x = self.b.x[-1:]
        # ilerleme yönü: gövde yönünün yavaş süzgeci
        self.yon = getattr(self, "yon", self.taban_yaw) if t else self.taban_yaw
        self.yon += .03 * ((float(self.sim._yaw()) - self.yon + np.pi) % (2 * np.pi) - np.pi)
        e = np.array([np.cos(self.yon), np.sin(self.yon)])
        n = np.array([-e[1], e[0]])
        F = (a[3:6], a[6:9])
        temas = a[11:13].astype(bool)
        for i in range(2):
            if temas[i] and self.hava[i] >= 3:
                self.izler.append((i, F[i].copy(), d.site_xmat[self.b.site[i]].reshape(3, 3).copy()))
                if (F[0] - F[1])[:2] @ e * (1 if i == 0 else -1) > -.05:
                    self.aciklik = 100 * float((F[0] - F[1])[:2] @ n)
            self.hava[i] = 0 if temas[i] else self.hava[i] + 1
        q, tork = a[18:32], a[32:46]
        v = d.qvel[self.sur.kok:self.sur.kok + 2]
        sim = self.sim
        faz = sim.faz if getattr(sim, "acik", False) else sim.mj.imitation_i / 27
        self.dustu |= dustu(sim)
        r = dict(t=t, hiz=float(v @ e), yatma=a[14], egilme=a[15], sapma=a[16] - np.degrees(self.yaw0), egim=a[17],
                 sol_temas=int(temas[0]), sag_temas=int(temas[1]), sol_yuk_mm=1000 * a[9], sag_yuk_mm=1000 * a[10],
                 anlik_aciklik_cm=100 * float((F[0] - F[1])[:2] @ n), basis_aciklik_cm=self.aciklik, faz=float(faz),
                 govde_z_cm=100 * a[2], tork_tepe=float(abs(tork).max()),
                 **{f"{k}_aci": q[i] for k, i in self.ij.items()},
                 **{f"{k}_hedef": float(np.degrees(d.ctrl[i])) for k, i in self.ij.items()},
                 **{f"{k}_tork": tork[i] for k, i in self.ij.items()})
        self.kayit.append(r)
        self.bak[:2] += .08 * (d.xpos[self.b.govde][:2] - self.bak[:2])
        r["hiz_ort"] = float(np.mean([x["hiz"] for x in self.kayit[-50:]]))
        return r

    def goruntu(self, k, acilar, uzak):
        d = self.sim.mj.data
        self.kam.lookat[:] = (*(self.bak[:2]), .175)
        self.kam.azimuth = np.degrees(self.taban_yaw) + acilar[0]
        self.kam.elevation, self.kam.distance = acilar[1], uzak
        R = self.ciz[k]
        R.update_scene(d, self.kam)
        s = R.scene
        def ekle(tur, boy, yer, eks, renk):
            if s.ngeom >= s.maxgeom:
                return
            g = s.geoms[s.ngeom]
            mujoco.mjv_initGeom(g, tur, np.asarray(boy, float), np.asarray(yer, float), np.asarray(eks, float).ravel(),
                                np.asarray(renk, np.float32))
            g.emission = .3
            s.ngeom += 1
        for i, p, E in self.izler[-16:]:
            x = E[:, 0] * [1, 1, 0]
            x /= np.linalg.norm(x)
            ekle(mujoco.mjtGeom.mjGEOM_BOX, (.045, .017, .0006), (*p[:2], .0006),
                 np.c_[x, np.cross([0, 0, 1.], x), [0, 0, 1.]], (.95, .75, .2, .9) if i == 0 else (.35, .75, .95, .9))
        return R.render()


class Ekran:
    def __init__(self, a):
        self.a, self.n = a, len(a.stil)
        self.g = G // self.n
        if self.n <= 2:
            en = (self.g // 2 - 1, self.g - self.g // 2 - 1)
            self.yerler, boy = ((0, 0), (self.g // 2 + 1, 0)), SAHNE
        else:
            en = (self.g - 2, self.g - 2)
            boy = SAHNE // 2 - 1
            self.yerler = ((1, 0), (1, SAHNE // 2 + 1))
        self.kutular = [Kutu(s, en, boy, a.model if s in STILLER and len(a.stil) <= 2 else None) for s in a.stil]
        self.durumlar = baslangiclar(sessiz(OrijinalRobot), a.tohum)
        self.toplam = DUR0 + a.sure + DUR1
        self.basla()

    def basla(self):
        self.i = 0
        for k in self.kutular:
            k.basla(self.durumlar[self.a.kosu % 27])
        self._sabit()

    @property
    def t(self):
        return self.i * DT

    @property
    def bitti(self):
        return self.t >= self.toplam - 1e-9

    def ilerle(self):
        if self.i == round(DUR0 / DT):
            for k in self.kutular:
                k.sur.yuru()
        if self.i == round((DUR0 + self.a.sure) / DT):
            for k in self.kutular:
                k.sur.dur()
        self.i += 1
        for k in self.kutular:
            k.sur.adim()
            k.oku(self.t)

    GRAFIK = (("Basış anında ayak açıklığı (cm)", "basis_aciklik_cm", (0, 20), (0, 5, 10, 15, 20)),
              ("Gövdenin yana yatması (derece)", "yatma", (-16, 16), (-10, 0, 10)),
              ("Sol diz açısı (derece, 0 = düz)", "left_knee_aci", (15, 105), (30, 60, 90)))

    def _sabit(self):
        im = Image.new("RGB", (G, Y), ZEMIN)
        c = ImageDraw.Draw(im)
        kb = 25 if self.n <= 2 else 20
        for i, k in enumerate(self.kutular):
            x = i * self.g
            c.rectangle((x + 18, 16, x + 25, 62), fill=RENK[k.ad])
            c.text((x + 38, 12), BASLIK[k.ad][0], font=yazi(kb, True), fill=YAZI)
            c.text((x + 38, 45), BASLIK[k.ad][1], font=yazi(16 if self.n <= 2 else 14), fill=SOLUK)
            y = UST + SAHNE
            c.rectangle((x, y, x + self.g, y + PANEL), fill=KART)
            if i:
                c.line((x, 0, x, y + PANEL), fill=CIZGI, width=2)
        self.gy = (UST + SAHNE + PANEL + 40, Y - 40)
        self.gx = ((62, 620), (700, 1258), (1338, 1896))
        for (x0, x1), (ad, _, (lo, hi), isaret) in zip(self.gx, self.GRAFIK):
            c.text((x0, self.gy[0] - 30), ad, font=yazi(16, True), fill=YAZI)
            for v in isaret:
                yy = self._y(v, lo, hi)
                c.line((x0, yy, x1, yy), fill=(38, 46, 58))
                c.text((x0 - 8, yy), tr(v, "g"), font=yazi(13), fill=SOLUK, anchor="rm")
            for t in range(0, int(self.toplam) + 1, 2):
                c.text((self._x(t, x0, x1), self.gy[1] + 5), str(t), font=yazi(13), fill=SOLUK, anchor="ma")
            c.text((x1, self.gy[1] + 21), "süre (s)", font=yazi(12), fill=SOLUK, anchor="ra")
        self.zemin = im
        self.iz = Image.new("RGB", (G, Y - self.gy[0] + 8))
        self.iz.paste(im.crop((0, self.gy[0] - 8, G, Y)))
        self.son = {}

    def _x(self, t, x0, x1):
        return x0 + t / self.toplam * (x1 - x0)

    def _y(self, v, lo, hi):
        return self.gy[1] - (min(max(v, lo), hi) - lo) / (hi - lo) * (self.gy[1] - self.gy[0])

    def kare(self):
        c = ImageDraw.Draw(self.iz)
        for k in self.kutular:                     # grafik çizgileri kalıcı katmana eklenir
            for (x0, x1), (_, alan, (lo, hi), _) in zip(self.gx, self.GRAFIK):
                r = k.kayit[-1]
                if alan == "basis_aciklik_cm" and not DUR0 + 1 <= self.t <= DUR0 + self.a.sure:
                    continue
                if np.isfinite(r[alan]):
                    p = (self._x(r["t"], x0, x1), self._y(r[alan], lo, hi) - self.gy[0] + 8)
                    e = self.son.get((k.ad, alan))
                    if e and p[0] > e[0]:
                        c.line((*e, *p), fill=RENK[k.ad], width=2)
                    self.son[k.ad, alan] = p
        im = self.zemin.copy()
        im.paste(self.iz, (0, self.gy[0] - 8))
        c = ImageDraw.Draw(im)
        iki = self.n <= 2
        for i, k in enumerate(self.kutular):
            x, r = i * self.g, k.kayit[-1]
            for j, (aci, ad) in enumerate((((180, -7), "önden"), ((112, -9), "yandan"))):
                g = k.goruntu(j, aci, .86 if iki else .98)
                xx, yy = x + self.yerler[j][0], UST + self.yerler[j][1]
                im.paste(Image.fromarray(g), (xx, yy))
                c.text((xx + 12, yy + k.boy - 28), ad, font=yazi(15, True), fill=(40, 48, 60))
            durum = ("DÜŞTÜ" if k.dustu else "DURUYOR" if self.t <= DUR0 else
                     "YÜRÜYOR" if self.t <= DUR0 + self.a.sure else "DURUYOR" if abs(r["hiz_ort"]) < .03 else "DURUŞA GEÇİYOR")
            f = yazi(18 if iki else 15, True)
            w = c.textlength(durum, font=f)
            c.rounded_rectangle((x + 12, UST + 12, x + 32 + w, UST + 44), 7,
                                fill=(196, 40, 52) if k.dustu else (36, 120, 84) if durum == "YÜRÜYOR" else (84, 98, 118))
            c.text((x + 22, UST + 28), durum, font=f, fill=(255, 255, 255), anchor="lm")
            y = UST + SAHNE + 10
            sut = [[("Süre", f"{tr(self.t, '.2f')} s"), ("İleri hız", f"{tr(100 * r['hiz_ort'])} cm/s"),
                    ("Ayak açıklığı", f"{tr(r['basis_aciklik_cm'])} cm" if np.isfinite(r["basis_aciklik_cm"]) else "–"),
                    ("Yana yatma", f"{tr(r['yatma'])}°"), ("Öne eğim", f"{tr(r['egilme'])}°"), ("Yürüyüş fazı", f"%{100 * r['faz']:.0f}")]]
            if iki:
                sut.append([(a, f"{tr(r[m + '_hedef'], '.0f')}° / {tr(r[m + '_aci'], '.0f')}°") for a, m in (
                    ("Sol kalça yan", "left_hip_roll"), ("Sol kalça ön", "left_hip_pitch"), ("Sol diz", "left_knee"),
                    ("Sağ diz", "right_knee"), ("Baş dönme", "head_yaw"))])
                sut.append([("Ayak yüksekliği sol / sağ", f"{r['sol_yuk_mm']:.0f} / {r['sag_yuk_mm']:.0f} mm"),
                            ("En büyük motor torku", f"{tr(r['tork_tepe'])} N·m"), ("Gövde yüksekliği", f"{tr(r['govde_z_cm'])} cm")])
            for j, s in enumerate(sut):
                xs = x + (20, 300, 590)[j]
                en = (240, 260, 340)[j] if iki else self.g - 40
                if j == 1:
                    c.text((xs + en, y - 4), "hedef / ölçülen", font=yazi(13), fill=SOLUK, anchor="ra")
                for h, (a, b) in enumerate(s):
                    yy = y + (18 if j == 1 else 0) + h * 25
                    c.text((xs, yy), a, font=yazi(16), fill=SOLUK)
                    c.text((xs + en, yy), b, font=yazi(16, True), fill=YAZI, anchor="ra")
            xs, yy = (x + 590, y + 88) if iki else (x + self.g - 150, UST + 14)
            for h, (a, v) in enumerate((("sol", r["sol_temas"]), ("sağ", r["sag_temas"]))):
                xx = xs + h * (110 if iki else 72)
                c.rounded_rectangle((xx, yy, xx + (100 if iki else 64), yy + 26), 6, fill=(36, 140, 88) if v else (70, 80, 96))
                c.text((xx + (50 if iki else 32), yy + 13), f"{a} {'yerde' if v else 'havada'}" if iki else a, font=yazi(14, True),
                       fill=(255, 255, 255), anchor="mm")
        return np.asarray(im)

    def csv_yaz(self, yol):
        yol.parent.mkdir(parents=True, exist_ok=True)
        with yol.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(("stil", *self.kutular[0].kayit[0]))
            for k in self.kutular:
                w.writerows((k.ad, *(round(float(v), 4) for v in r.values())) for r in k.kayit)


def pencere(e):
    import glfw
    if not glfw.init():
        raise SystemExit("Pencere açılamadı")
    glfw.default_window_hints()
    p = glfw.create_window(1440, 810, "Microduck: yürüyüş stilleri", None, None)
    glfw.make_context_current(p)
    glfw.swap_interval(0)
    m = mujoco.MjModel.from_xml_string(f'<mujoco><visual><global offwidth="{G}" offheight="{Y}"/><quality offsamples="0"/></visual></mujoco>')
    con = mujoco.MjrContext(m, mujoco.mjtFontScale.mjFONTSCALE_100)
    dur, saat = [False], [time.perf_counter()]

    def tus(_, k, __, olay, ___):
        if olay != glfw.PRESS:
            return
        if k == glfw.KEY_ESCAPE:
            glfw.set_window_should_close(p, True)
        elif k == glfw.KEY_SPACE:
            dur[0] = not dur[0]
        elif k in (glfw.KEY_R, glfw.KEY_N):
            e.a.kosu += k == glfw.KEY_N
            e.basla()
    glfw.set_key_callback(p, tus)
    while not glfw.window_should_close(p):
        for _ in range(5):       # yavaş bilgisayarda kare atlanır, fizik adımı atlanmaz
            if dur[0] or e.bitti or time.perf_counter() < saat[0]:
                break
            e.ilerle()
            saat[0] += DT
        else:
            saat[0] = time.perf_counter()
        if dur[0] or e.bitti:
            saat[0] = time.perf_counter()
        if e.bitti and e.a.bir_kez:
            break
        kare = e.kare()
        glfw.make_context_current(p)
        tam = mujoco.MjrRect(0, 0, G, Y)
        mujoco.mjr_setBuffer(mujoco.mjtFramebuffer.mjFB_OFFSCREEN, con)
        mujoco.mjr_drawPixels(np.ascontiguousarray(kare[::-1]).ravel(), None, tam, con)
        w, h = glfw.get_framebuffer_size(p)
        o = min(w / G, h / Y)
        mujoco.mjr_blitBuffer(tam, mujoco.MjrRect(int((w - o * G) / 2), int((h - o * Y) / 2), int(o * G), int(o * Y)), 1, 0, con)
        mujoco.mjr_setBuffer(mujoco.mjtFramebuffer.mjFB_WINDOW, con)   # macOS: yoksa pencere siyah kalır
        glfw.swap_buffers(p)
        glfw.poll_events()
    glfw.terminate()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("stil", nargs="*", default=["normal", "manken"], metavar="stil", help=", ".join(BASLIK))
    p.add_argument("--sure", type=float, default=14., help="yürüyüş süresi (s)")
    p.add_argument("--tohum", type=int, default=880101)
    p.add_argument("--kosu", type=int, default=0)
    p.add_argument("--model", type=Path)
    p.add_argument("--kaydet", type=Path)
    p.add_argument("--csv", type=Path)
    p.add_argument("--bir-kez", action="store_true", help="koşu bitince pencereyi kapatır")
    p.add_argument("--kareler", type=Path, help="yalnızca birkaç kareyi PNG yazar (denetim)")
    a = p.parse_args()
    if not all(s in BASLIK for s in a.stil) or not 1 <= len(a.stil) <= 4:
        p.error("stil adları: " + ", ".join(BASLIK))
    e = Ekran(a)
    if a.kaydet or a.kareler:
        v = Video(a.kaydet) if a.kaydet else None
        while not e.bitti:
            e.ilerle()
            if v:
                v.yaz(e.kare())
            elif e.i % 12 == 0:
                kare = e.kare()
                if e.i % 180 == 0:
                    Image.fromarray(kare).save(a.kareler.with_name(f"{a.kareler.stem}_{e.i:04d}.png"))
        if v:
            v.kapat()
    else:
        pencere(e)
    if a.csv:
        e.csv_yaz(a.csv)


if __name__ == "__main__":
    main()
