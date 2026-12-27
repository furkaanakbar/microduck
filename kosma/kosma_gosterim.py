"""Yan yana gösterim: solda hazır yürüyüş, sağda koşma ağı. Aynı başlangıç, aynı fizik, kilitli zaman.

    python kosma_gosterim.py                          canlı pencere
    python kosma_gosterim.py --kaydet kosma.mp4       1080p/50 fps video: gerçek zamanlı, sonra 10 kat yavaş uçuş
    python kosma_gosterim.py --csv iz.csv             500 Hz ham ölçümler

İki robot ilk 2 s hazır ağla yürür. Sonra sağdakine koşma komutu verilir. Ekrandaki bütün
değerler MuJoCo durumundan okunur. Pencere tuşları: Boşluk duraklat, R baştan, N sonraki başlangıç, Esc çıkış.
"""
import argparse
import csv
from pathlib import Path
import sys
import time

import mujoco
import numpy as np
from PIL import Image, ImageDraw

from kosucu import DT, VARSAYILAN, KosanRobot, zemin_kuvveti
from deney import DUSME_EGIM, MIN_YUKSEKLIK, OrijinalRobot, baslangiclar, sessiz
from karsilastirma import CIZGI, G, KART, RENK, SOLUK, YAZI, Y, ZEMIN, Video, govde_carpismasi, yazi

BAS, SAHNE, PANEL = 84, 540, 190
ISINMA, TOPLAM = 2., 12.
FZ = .002
HAVADA, YERDE = (236, 188, 56), (58, 66, 80)
SOL_R, SAG_R = (86, 196, 148), (190, 140, 240)
ONCE = 1.2      # şeritlerde görünen süre (s)


class Taraf:
    def __init__(self, sim, kosan):
        self.sim, self.kosan = sim, kosan
        m = sim.mj.model
        m.vis.global_.offwidth, m.vis.global_.offheight = G // 2, SAHNE
        m.vis.rgba.haze[:] = (.86, .89, .93, 1.)
        self.ciz = mujoco.Renderer(m, SAHNE, G // 2)
        self.kam = mujoco.MjvCamera()
        self.va = m.jnt_dofadr[m.actuator_trnid[:, 0]]
        self.qa = m.jnt_qposadr[m.actuator_trnid[:, 0]]
        self.ad = list(sim.mj.actuator_names)

    def basla(self, durum):
        s = self.sim
        s.yukle(durum); s.yeni_kosu()
        self.eksen = np.stack(s.eksenler())
        self.p0 = s.mj.data.qpos[:3].copy()
        self.bak = self.p0.copy()
        self.iz, self.dustu, self.n = [], False, 0
        self.havada, self.son_ucus, self.en_uzun, self.ucus_sayisi, self.kos_adim = 0., 0., 0., 0, None

    @property
    def t(self):
        return self.n * FZ

    def adim(self):
        """Bir fizik adımı (2 ms)."""
        s, d = self.sim, self.sim.mj.data
        if self.kosan and not s.kosuyor and self.t >= ISINMA - 1e-9:
            s.kos()
            self.kos_adim = self.n
            self.en_uzun, self.ucus_sayisi = 0., 0
        s.step(vx=.15, seconds=FZ)
        self.n += 1
        fl, fr, yer = zemin_kuvveti(s)
        if yer:
            if self.havada:
                self.son_ucus = self.havada
                self.en_uzun = max(self.en_uzun, self.havada)
                self.ucus_sayisi += self.havada >= .02 - 1e-9
            self.havada = 0.
        else:
            self.havada += FZ
        egim = float(np.degrees(np.arccos(np.clip(d.xmat[s.govde, 8], -1, 1))))
        p = self.eksen @ (d.qpos[:3] - self.p0)
        self.iz.append((self.t, fl, fr, int(not yer), egim, p[0], p[1], d.qpos[2], *(d.xpos[1:].min(0)[2:]),
                        abs(d.actuator_force).max(), *d.qpos[self.qa], *d.ctrl, *d.actuator_force))
        if d.qpos[2] < MIN_YUKSEKLIK or egim >= DUSME_EGIM:
            self.dustu = True
        self.bak += .02 * (d.qpos[:3] - self.bak)

    def hiz(self, pencere=.5):
        k = min(len(self.iz) - 1, round(pencere / FZ))
        return (self.iz[-1][5] - self.iz[-1 - k][5]) / (k * FZ) if k > 0 else 0.

    def durum(self):
        if self.dustu:
            return "DÜŞTÜ", (196, 40, 52)
        if self.havada >= .004:
            return "UÇUŞ: İKİ AYAK HAVADA", (176, 128, 10)
        if self.kosan and self.sim.kosuyor:
            return "KOŞUYOR", (24, 112, 178)
        return "YÜRÜYOR", (84, 98, 118)

    def goruntu(self, yakin):
        a = np.degrees(np.arctan2(self.eksen[0, 1], self.eksen[0, 0]))
        k = self.kam
        d = self.sim.mj.data
        if yakin:
            k.lookat[:] = (*d.qpos[:2], .10)
            k.azimuth, k.elevation, k.distance = a + 95, -3, .62
        else:
            k.lookat[:] = (*self.bak[:2], .17)
            k.azimuth, k.elevation, k.distance = a + 112, -9, 1.05
        self.ciz.update_scene(d, k)
        s = self.ciz.scene
        # Yalnızca görüntü: ilerleme fark edilsin diye her 25 cm'de zemine çizgi
        x = self.eksen[0] @ (d.qpos[:3] - self.p0)
        for i in range(int(x / .25) - 5, int(x / .25) + 7):
            p = self.p0 + self.eksen[0] * i * .25
            g = s.geoms[s.ngeom]
            R = np.array([[self.eksen[0][0], self.eksen[1][0], 0], [self.eksen[0][1], self.eksen[1][1], 0], [0, 0, 1.]])
            mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_BOX, np.array([.004 if i % 4 else .010, 1.2, .0004]),
                                np.array([p[0], p[1], 0.]), R.ravel(), np.array([.55, .60, .68, 1.], np.float32))
            s.ngeom += 1
        return self.ciz.render()


class Ekran:
    def __init__(self, a):
        self.a = a
        A, B = sessiz(OrijinalRobot), sessiz(KosanRobot, a.model)
        self.durumlar = baslangiclar(A, a.tohum)
        for s in (A, B):
            govde_carpismasi(s)
        self.taraf = [Taraf(A, False), Taraf(B, True)]
        self.basla()

    def basla(self):
        for t in self.taraf:
            t.basla(self.durumlar[self.a.kosu % 27])

    @property
    def bitti(self):
        return self.taraf[0].t >= TOPLAM - 1e-9

    def ilerle(self, fizik_adimi=10):
        for t in self.taraf:
            for _ in range(fizik_adimi):
                t.adim()

    def kare(self, yavas="", yakin=False):
        im = Image.new("RGB", (G, Y), ZEMIN)
        c = ImageDraw.Draw(im)
        vir = lambda s: s.replace(".", ",")
        for i, (T, ad, alt) in enumerate(zip(self.taraf, ("NORMAL YÜRÜYÜŞ", "KOŞMA"),
                ("Hazır ONNX yürüyüş ağı", "Sıfırdan PPO ile eğitilen koşma ağı (ilk 2 s hazır yürüyüş)"))):
            x = i * G // 2
            c.rectangle((x + 24, 18, x + 31, 66), fill=RENK[i])
            c.text((x + 46, 14), ad, font=yazi(25, True), fill=YAZI)
            c.text((x + 46, 47), alt, font=yazi(17), fill=SOLUK)
            im.paste(Image.fromarray(T.goruntu(yakin)), (x, BAS))
            s, renk = T.durum()
            dx = x + (150 if i else 22)
            c.rounded_rectangle((dx, BAS + 18, dx + 28 + c.textlength(s, font=yazi(22, True)), BAS + 60), 8, fill=renk)
            c.text((dx + 14, BAS + 39), s, font=yazi(22, True), fill=(255, 255, 255), anchor="lm")
            y = BAS + SAHNE
            c.rectangle((x, y, x + G // 2, y + PANEL), fill=KART)
            r = T.iz[-1]
            q = r[10:24]; h = r[24:38]; tq = r[38:52]
            sut = [[("İleri hız (0,5 s ort.)", f"{T.hiz():.2f} m/s"), ("Gövde eğimi", f"{r[4]:.1f}°"),
                    ("Gövde yüksekliği", f"{100 * r[7]:.1f} cm"), ("Alınan yol", f"{r[5]:.2f} m")],
                   [("Süren uçuş", f"{1e3 * T.havada:.0f} ms"), ("Son uçuş", f"{1e3 * T.son_ucus:.0f} ms"),
                    ("En uzun uçuş", f"{1e3 * T.en_uzun:.0f} ms"), ("20 ms üstü uçuş", f"{T.ucus_sayisi}")]]
            for k, (kx, w, b) in enumerate(((24, 280, "GÖVDE"), (340, 236, "UÇUŞ (500 Hz)"))):
                c.text((x + kx, y + 12), b, font=yazi(14, True), fill=RENK[i])
                for j, (a_, v) in enumerate(sut[k]):
                    c.text((x + kx, y + 42 + 32 * j), a_, font=yazi(18), fill=SOLUK)
                    c.text((x + kx + w, y + 42 + 32 * j), vir(v), font=yazi(18, True), fill=YAZI, anchor="ra")
            c.text((x + 612, y + 12), "MOTORLAR", font=yazi(14, True), fill=RENK[i])
            for kx, b in ((810, "hedef°"), (870, "açı°"), (930, "Nm")):
                c.text((x + kx, y + 14), b, font=yazi(13), fill=SOLUK, anchor="ra")
            for j, (m, a_) in enumerate((("left_hip_pitch", "sol kalça"), ("left_knee", "sol diz"), ("left_ankle", "sol bilek"),
                                         ("right_hip_pitch", "sağ kalça"), ("right_knee", "sağ diz"), ("right_ankle", "sağ bilek"))):
                k = T.ad.index(m); yy = y + 40 + 23 * j
                c.text((x + 612, yy), a_, font=yazi(16), fill=SOLUK)
                for kx, v, f in ((810, np.degrees(h[k]), ".0f"), (870, np.degrees(q[k]), ".0f"), (930, tq[k], ".1f")):
                    c.text((x + kx, yy), vir(format(v, f)), font=yazi(16, True), fill=YAZI, anchor="ra")
            self._serit(c, T, x, y + PANEL)
        c.line((G // 2, 0, G // 2, Y), fill=CIZGI, width=2)
        t = self.taraf[0].t
        c.rounded_rectangle((G // 2 - 128, BAS + 10, G // 2 + 128, BAS + 82), 8, fill=ZEMIN)
        c.text((G // 2, BAS + 30), vir(f"t = {t:.3f} s" if yavas else f"t = {t:.2f} s"), font=yazi(23, True), fill=YAZI, anchor="mm")
        k = t - ISINMA
        c.text((G // 2, BAS + 61), "yürüyüş" if k < 0 else "koşma komutu verildi" if k < 1 else vir(f"koşma: {k:.1f} s"),
               font=yazi(17, True), fill=RENK[1] if k >= 0 else SOLUK, anchor="mm")
        if yavas:
            c.rounded_rectangle((G // 2 - 128, BAS + 92, G // 2 + 128, BAS + 128), 8, fill=(206, 164, 30))
            c.text((G // 2, BAS + 110), yavas, font=yazi(17, True), fill=(20, 20, 20), anchor="mm")
        return np.asarray(im)

    def _serit(self, c, T, x, y):
        """Son 1,2 s: ayak temasları, uçuş anları, gövde yüksekliği ve hız."""
        x0, x1 = x + 130, x + G // 2 - 24
        n = round(ONCE / FZ)
        a = T.iz[-n:]
        px = lambda k: x0 + (k + n - len(a)) / n * (x1 - x0)
        c.text((x0, y + 10), "Ayak temasları, son 1,2 s", font=yazi(15, True), fill=YAZI)
        for q, (ad, r) in enumerate((("sol ayak", SOL_R), ("sağ ayak", SAG_R), ("uçuş", HAVADA))):
            yy = y + 36 + 30 * q
            c.text((x0 - 10, yy + 11), ad, font=yazi(15), fill=SOLUK, anchor="rm")
            c.rectangle((x0, yy, x1, yy + 22), fill=(30, 37, 48))
            v = np.array([s[1 + q] > 0 for s in a], int)
            d = np.diff(np.r_[0, v, 0])
            for i, j in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
                c.rectangle((px(i), yy, max(px(i) + 1, px(j) - 1), yy + 22), fill=r)
                if q == 2 and (j - i) * FZ >= .02 - 1e-9 and j < len(a):
                    c.text(((px(i) + px(j)) / 2, yy + 34), f"{1e3 * (j - i) * FZ:.0f}", font=yazi(13), fill=HAVADA, anchor="mm")
        y0, y1 = y + 158, y + 238
        c.text((x0 - 10, (y0 + y1) / 2 - 9), "gövde", font=yazi(15), fill=SOLUK, anchor="rm")
        c.text((x0 - 10, (y0 + y1) / 2 + 9), "yüksekliği", font=yazi(15), fill=SOLUK, anchor="rm")
        lo, hi = .13, .19
        for h in (.14, .16, .18):
            yy = y1 - (h - lo) / (hi - lo) * (y1 - y0)
            c.line((x0, yy, x1, yy), fill=(38, 46, 58))
            c.text((x1, yy - 1), f"{100 * h:.0f} cm", font=yazi(12), fill=SOLUK, anchor="rb")
        p = [(px(k), y1 - (np.clip(s[7], lo, hi) - lo) / (hi - lo) * (y1 - y0)) for k, s in enumerate(a)][::3]
        if len(p) > 1:
            c.line(p, fill=RENK[int(T.kosan)], width=3, joint="curve")

    def csv_yaz(self, yol):
        yol.parent.mkdir(parents=True, exist_ok=True)
        ad = self.taraf[0].ad
        with yol.open("w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["robot", "t", "sol_N", "sag_N", "havada", "egim_deg", "ileri_m", "yanal_m", "govde_z", "en_alcak_govde_z",
                        "tepe_tork", *(f"{a}_aci" for a in ad), *(f"{a}_hedef" for a in ad), *(f"{a}_tork" for a in ad)])
            for T in self.taraf:
                w.writerows([("kosma" if T.kosan else "yuruyus"), *(round(float(v), 5) for v in r)] for r in T.iz)


def kart(baslik, satirlar):
    im = Image.new("RGB", (G, Y), ZEMIN)
    c = ImageDraw.Draw(im)
    c.text((140, 250), baslik, font=yazi(50, True), fill=YAZI)
    for i, s in enumerate(satirlar):
        c.text((140, 360 + 56 * i), s, font=yazi(29), fill=YAZI if i < 6 else SOLUK)
    return np.asarray(im)


def kaydet(a):
    e, v = Ekran(a), Video(a.kaydet, 50)
    while not e.bitti:
        e.ilerle()
        v.yaz(e.kare())
    if a.csv:
        e.csv_yaz(a.csv)
    son = [(T.hiz(8.), T.ucus_sayisi, T.en_uzun, T.dustu) for T in e.taraf]
    # Ağır çekim: aynı başlangıç yeniden koşulur, her 2 ms'lik fizik adımı bir karedir.
    e.basla()
    while e.taraf[0].t < a.yavas_bas - 1e-9:
        e.ilerle()
    for _ in range(round(a.yavas_sure / FZ)):
        e.ilerle(1)
        v.yaz(e.kare("YAVAŞ ÇEKİM 10×", True))
    if a.kart:
        v.yaz(kart(a.kart[0], a.kart[1:]), 350)
    v.kapat()
    print("hız, 20 ms üstü uçuş, en uzun uçuş, düştü:", son)


def pencere(ekran):
    import glfw
    if not glfw.init():
        raise SystemExit("Pencere açılamadı")
    p = glfw.create_window(1440, 810, "Microduck: yürüyüş ve koşma", None, None)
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
            ekran.a.kosu += k == glfw.KEY_N
            ekran.basla(); ekran.ilerle()
        saat[0] = time.perf_counter()
    glfw.set_key_callback(p, tus)
    ekran.ilerle()
    while not glfw.window_should_close(p) and not (ekran.a.bir_kez and ekran.bitti):
        for _ in range(5):       # yetişemeyen bilgisayarda kare atlanır, fizik adımı atlanmaz
            if dur[0] or ekran.bitti or time.perf_counter() < saat[0]:
                break
            ekran.ilerle()
            saat[0] += DT
        else:
            saat[0] = time.perf_counter()
        if dur[0] or ekran.bitti:
            saat[0] = time.perf_counter()
        kare = ekran.kare()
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
    p.add_argument("--model", type=Path, default=VARSAYILAN)
    p.add_argument("--tohum", type=int, default=881201)
    p.add_argument("--kosu", type=int, default=0, help="0-26: başlangıç durumu (yürüyüş fazı)")
    p.add_argument("--bir-kez", action="store_true", help="gösterim bitince pencere kapanır")
    p.add_argument("--kaydet", type=Path)
    p.add_argument("--csv", type=Path)
    p.add_argument("--yavas-bas", type=float, default=6.)
    p.add_argument("--yavas-sure", type=float, default=.9)
    p.add_argument("--kart", nargs="+", help="videonun sonundaki yazılar: başlık ve satırlar")
    a = p.parse_args()
    if a.kaydet:
        return kaydet(a)
    e = Ekran(a)
    if a.csv:
        while not e.bitti:
            e.ilerle()
        return e.csv_yaz(a.csv)
    print("Pencere açılıyor. Boşluk: duraklat, R: baştan, N: sonraki başlangıç, Esc: çıkış", flush=True)
    pencere(e)


if __name__ == "__main__":
    main()
