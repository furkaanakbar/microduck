"""Yan yana canlı MuJoCo karşılaştırması: aynı itme altında iki kontrol sistemi.

İki bağımsız fizik simülasyonu aynı başlangıç durumundan, aynı kuvvetle ve kilitli adımla
ilerler. Ekrandaki bütün değerler o anki simülasyon durumundan okunur.

    python karsilastirma.py                       canlı pencere
    python karsilastirma.py --yon on --kuvvet 4   başka bir deney
    python karsilastirma.py --sag c2              doğal yürüyüşü koruyan kontrol
    python karsilastirma.py --sol gelismis --sag c2   geniş ve doğal yürüyüş
    python karsilastirma.py --kaydet video.mp4    aynı ekranı 1080p/50 fps kaydeder

Pencere tuşları: Boşluk duraklat, R baştan, ←→↑↓ itme yönü, +/- kuvvet, N sonraki başlangıç, Esc çıkış.
"""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import time

import matplotlib
import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from deney import DT, ITME, ON_YURUYUS, Kosu, OrijinalRobot, baslangiclar, sessiz
from kontrolcu import GelismisRobot
from telemetri import Telemetri

G, Y = 1920, 1080
BAS, SAHNE, PANEL = 84, 556, 236           # başlık, 3B görüntü, sayısal panel yüksekliği
ZEMIN, KART, CIZGI = (17, 21, 28), (26, 32, 42), (52, 62, 78)
YAZI, SOLUK = (236, 240, 246), (150, 162, 178)
_M = Path(__file__).resolve().parent / "model"
# ad: başlık, alt başlık, grafik adı, renk, model dosyası
ROBOTLAR = {
    "orijinal": ("ORİJİNAL YÜRÜYÜŞ POLİTİKASI", "Hazır ONNX modeli, ek denge kontrolü yok", "orijinal", (240, 146, 74), None),
    "gelismis": ("GELİŞTİRİLMİŞ DENGE KONTROLÜ", "Aynı ONNX modeli + denge katmanı, geniş adımlı sürüm", "geniş adımlı", (72, 178, 232), _M / "denge_politikasi.npz"),
    "c1": ("NORMAL YÜRÜYÜŞÜ KORUYAN GELİŞTİRİLMİŞ DENGE KONTROLÜ", "Geçici adım açan sürüm: aynı ONNX modeli + denge katmanı, itilince ayaklarını açabilir", "geçici adım", (95, 196, 138), _M / "dogal_c1.npz"),
    "c2": ("NORMAL YÜRÜYÜŞÜ KORUYAN GELİŞTİRİLMİŞ DENGE KONTROLÜ", "Açıklığı koruyan sürüm: aynı ONNX modeli + denge katmanı, itmede de ayaklarını açmaz", "açıklığı koruyan", (95, 196, 138), _M / "dogal_c2.npz"),
}
RENK = tuple(ROBOTLAR[k][3] for k in ("orijinal", "gelismis"))
KUVVET = (236, 72, 84)
DURUM_RENK = {"NORMAL YÜRÜYÜŞ": (84, 98, 118), "KARARLI YÜRÜYÜŞE DÖNDÜ": (36, 140, 88), "DÜŞTÜ": (196, 40, 52),
              "DENGE BOZULUYOR": (200, 96, 24), "DIŞ KUVVET ETKİSİNDE": (150, 60, 92),
              "DIŞ KUVVET ALGILANDI": (150, 60, 92), "DENGE KONTROLÜ AKTİF": (24, 112, 178), "TOPARLANIYOR": (128, 104, 20)}
YON_AD = {"on": "öne", "arka": "arkaya", "sol": "sola", "sag": "sağa"}
MOTOR_AD = {"left_hip_yaw": "sol kalça dönme", "left_hip_roll": "sol kalça yan", "left_hip_pitch": "sol kalça ön",
            "left_knee": "sol diz", "left_ankle": "sol bilek", "right_hip_yaw": "sağ kalça dönme",
            "right_hip_roll": "sağ kalça yan", "right_hip_pitch": "sağ kalça ön", "right_knee": "sağ diz",
            "right_ankle": "sağ bilek"}
_F = Path(matplotlib.get_data_path()) / "fonts/ttf"
_yazi = {}


def yazi(boy, kalin=False):
    k = (boy, kalin)
    if k not in _yazi:
        _yazi[k] = ImageFont.truetype(str(_F / ("DejaVuSans-Bold.ttf" if kalin else "DejaVuSans.ttf")), boy)
    return _yazi[k]


def govde_carpismasi(sim):
    """Yalnızca gösterim: düşen gövde zemine gömülmesin diye gövde parçaları zemine çarpar.

    Orijinal modelde zemine yalnızca ayaklar çarpar. Düşmemiş robotta gövde zemine
    ulaşmadığından düşme anına kadar fizik birebir aynıdır (dogrula.py denetler).
    """
    m = sim.mj.model
    z = m.geom("floor").id
    m.geom_contype[z] = 3
    for g in range(m.ngeom):
        if g != z and m.geom_contype[g] == 0:
            m.geom_conaffinity[g] = 2
    for b in range(m.nbody):
        a, n = m.body_geomadr[b], m.body_geomnum[b]
        if n:
            m.body_contype[b] = np.bitwise_or.reduce(m.geom_contype[a:a + n])
            m.body_conaffinity[b] = np.bitwise_or.reduce(m.geom_conaffinity[a:a + n])


class Taraf:
    """Bir robot: koşusu, ölçümleri ve kamerası."""

    def __init__(self, sim, tur):
        self.sim, self.renk = sim, ROBOTLAR[tur][3]
        self.egri = ROBOTLAR[tur][2]
        m = sim.mj.model
        m.vis.global_.offwidth, m.vis.global_.offheight = G // 2, SAHNE
        m.vis.rgba.haze[:] = (.86, .89, .93, 1.)
        self.ciz = mujoco.Renderer(m, SAHNE, G // 2)
        self.kam = mujoco.MjvCamera()
        self.kam.azimuth, self.kam.elevation, self.kam.distance = 152, -13, 1.12
        self.bacak = {i: ad for i, ad in enumerate(sim.mj.actuator_names) if ad in MOTOR_AD}
        self.govdeler = {m.jnt_bodyid[m.actuator_trnid[i, 0]]: i for i in self.bacak}

    def basla(self, durum, yon, kuvvet, nokta):
        self.kosu, self.yon = Kosu(self.sim, durum, yon, kuvvet, nokta), yon
        self.tel = Telemetri(self.kosu)
        self.bak = self.sim.mj.data.xpos[self.sim.govde].copy()
        self.son = self.tel.oku()

    def ilerle(self, bol=1, ara=None):
        self.kosu.ilerle(bol, ara)
        self.son = self.tel.oku()
        self.bak[:2] += .10 * (self.sim.mj.data.xpos[self.sim.govde][:2] - self.bak[:2])

    def goruntu(self):
        d, k = self.sim.mj.data, self.kosu
        self.kam.lookat[:] = (*self.bak[:2], .20)
        # Kamera açısı başlangıç yönüne sabittir; iki tarafta aynıdır. Ön/arka itme yandan izlenir.
        self.kam.azimuth = (112 if self.yon in ("on", "arka") else 152) + np.degrees(np.arctan2(k.eksen[0, 1], k.eksen[0, 0]))
        s = self.ciz.scene
        self.ciz.update_scene(d, self.kam)
        duz = getattr(self.sim, "duzeltme", None)
        if duz is not None:
            for g in s.geoms[:s.ngeom]:
                if g.objtype == mujoco.mjtObj.mjOBJ_GEOM and g.objid >= 0:
                    i = self.govdeler.get(self.sim.mj.model.geom_bodyid[g.objid])
                    if i is not None and abs(duz[i]) > .02:
                        o = min(1., abs(duz[i]) / .25)
                        g.matid = -1
                        g.rgba[:] = (.35 + .1 * o, .60 + .1 * o, .82 + .18 * o, 1.)
                        g.emission = .25 * o
        # Ayak açıklığı ölçüsü: gövde yönüne dik eksende, ayakların 11 cm önünde, zeminde.
        ileri = np.cross(self.tel.yan, (0, 0, 1))
        o = np.r_[self.tel.orta[:2], .004] + .11 * ileri
        y = self.son["aciklik_cm"] / 200 * self.tel.yan
        dustu = self.son["durum"] == "DÜŞTÜ"      # düşen robotta ayak açıklığı anlamsızdır
        for p, q in () if dustu else ((o - y, o + y), (o - y - .02 * ileri, o - y + .02 * ileri), (o + y - .02 * ileri, o + y + .02 * ileri)):
            g = s.geoms[s.ngeom]
            mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_CAPSULE, np.zeros(3), np.zeros(3), np.eye(3).ravel(),
                                np.array([.98, .82, .12, 1.], np.float32))
            mujoco.mjv_connector(g, mujoco.mjtGeom.mjGEOM_CAPSULE, .0035, p, q)
            g.emission = .6
            s.ngeom += 1
        self.olcu = None if dustu else self.izdusum(s, o)
        F = k.aktif_F
        if np.linalg.norm(F) > 0:
            p = d.xipos[k.uygulanan_govde]
            uc = p + F / np.linalg.norm(F) * (.10 + .022 * k.kuvvet)
            g = s.geoms[s.ngeom]
            mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_ARROW, np.zeros(3), np.zeros(3), np.eye(3).ravel(),
                                np.array([.93, .16, .22, 1.], np.float32))
            mujoco.mjv_connector(g, mujoco.mjtGeom.mjGEOM_ARROW, .013, p, 2 * uc - p)   # MuJoCo oku verilen boyun yarısı kadar çizer
            g.emission = .4
            s.ngeom += 1
            self.ok_ucu = self.izdusum(s, uc)
        else:
            self.ok_ucu = None
        return self.ciz.render()

    def izdusum(self, s, p):
        c0, c1 = s.camera
        poz = (np.array(c0.pos) + np.array(c1.pos)) / 2
        ileri, yukari = np.array(c0.forward), np.array(c0.up)
        sag = np.cross(ileri, yukari)
        v = p - poz
        o = SAHNE / 2 / c0.frustum_top * c0.frustum_near / (v @ ileri)
        return G // 4 + (v @ sag) * o, SAHNE / 2 - (v @ yukari) * o


class Ekran:
    def __init__(self, a):
        self.a = a
        kur = lambda ad, model: sessiz(OrijinalRobot) if ad == "orijinal" else sessiz(GelismisRobot, model or ROBOTLAR[ad][4])
        sim = kur(a.sol, None), kur(a.sag, a.model)
        self.durumlar = baslangiclar(sessiz(OrijinalRobot), a.tohum)
        self.taraf = []
        for s, ad in zip(sim, (a.sol, a.sag)):
            s.ad = ad
            govde_carpismasi(s)
            self.taraf.append(Taraf(s, ad))
        self.basla()

    def basla(self):
        for t in self.taraf:
            t.basla(self.durumlar[self.a.kosu % 27], self.a.yon, self.a.kuvvet, self.a.nokta)
        self._sabit()

    @property
    def bitti(self):
        return self.taraf[0].kosu.bitti

    def ilerle(self, bol=1, kare=None):
        """Robotları kilitli adımla ilerletir; bol > 1 iken ara kareleri üretir."""
        if bol == 1:
            for t in self.taraf:
                t.ilerle()
            return
        import threading
        engel = threading.Barrier(3)
        def is_(t):
            t.ilerle(bol, lambda: (engel.wait(), engel.wait()))
        isler = [threading.Thread(target=is_, args=(t,)) for t in self.taraf]
        for i in isler:
            i.start()
        for _ in range(bol):
            engel.wait(); kare(); engel.wait()
        for i in isler:
            i.join()

    # --- çizim ------------------------------------------------------------------
    def _sabit(self):
        """Değişmeyen zemin bir kez çizilir."""
        a = self.a
        im = Image.new("RGB", (G, Y), ZEMIN)
        c = ImageDraw.Draw(im)
        for i, (tur, T) in enumerate(zip((a.sol, a.sag), self.taraf)):
            ad, alt = ROBOTLAR[tur][:2]
            x = i * G // 2
            c.rectangle((x + 24, 18, x + 31, 66), fill=T.renk)
            c.text((x + 46, 15), ad, font=yazi(25 if len(ad) < 45 else 23, True), fill=YAZI)
            c.text((x + 46, 47), alt, font=yazi(17), fill=SOLUK)
            y = BAS + SAHNE
            c.rectangle((x, y, x + G // 2, y + PANEL), fill=KART)
            for k, (b, ad2) in enumerate(((24, "IMU"), (290, "YÜRÜYÜŞ"), (610, "BACAK MOTORLARI (hedef düzeltmesi)" if tur != "orijinal" else "BACAK MOTORLARI"))):
                c.text((x + b, y + 12), ad2, font=yazi(14, True), fill=T.renk)
        c.line((G // 2, 0, G // 2, BAS + SAHNE + PANEL), fill=CIZGI, width=2)
        self.gy = (BAS + SAHNE + PANEL + 38, Y - 42)
        self.gx = ((62, 470), (540, 948), (1018, 1426), (1488, 1896))
        self.sinir = ((0, 70), (0, 40), (-.35, .65), (0, max(4., 1.25 * a.kuvvet)))
        for (x0, x1), (lo, hi), ad, isaret in zip(self.gx, self.sinir, (
                "Gövde eğimi (°)", "Ayak açıklığı (cm)", "İleri hız, 0,54 s ort. (m/s)", "Dış kuvvet (N)"),
                ((0, 30, 60), (0, 10, 16, 26, 35), (-.2, 0, .2, .4, .6), None)):
            c.text((x0, self.gy[0] - 28), ad, font=yazi(16, True), fill=YAZI)
            for v in isaret or np.arange(0, hi, 1 if hi < 6 else 2):
                yy = self._y(v, lo, hi)
                c.line((x0, yy, x1, yy), fill=(38, 46, 58))
                c.text((x0 - 8, yy), f"{v:g}".replace(".", ","), font=yazi(13), fill=SOLUK, anchor="rm")
            for t in range(0, 8):
                c.text((self._x(t, x0, x1), self.gy[1] + 6), f"{t}", font=yazi(13), fill=SOLUK, anchor="ma")
            c.text((x1, self.gy[1] + 22), "itme başlangıcından itibaren (s)", font=yazi(12), fill=SOLUK, anchor="ra")
            b0, b1 = self._x(0, x0, x1), self._x(ITME, x0, x1)
            if a.kuvvet:
                ust = Image.new("RGB", (int(b1 - b0), self.gy[1] - self.gy[0]), (60, 32, 42))
                im.paste(ust, (int(b0), self.gy[0]))
        x0, x1 = self.gx[0]
        c.line((x0, self._y(60, 0, 70), x1, self._y(60, 0, 70)), fill=(150, 50, 60))
        c.text((x1, self._y(60, 0, 70) + 3), "düşme eşiği", font=yazi(12), fill=(214, 110, 118), anchor="ra")
        self.zemin = im

    def _x(self, t, x0, x1):
        return x0 + (t + ON_YURUYUS) / (ON_YURUYUS + 7) * (x1 - x0)

    def _y(self, v, lo, hi):
        return self.gy[1] - (min(max(v, lo), hi) - lo) / (hi - lo) * (self.gy[1] - self.gy[0])

    def kare(self, yavas=""):
        a = self.a
        im = self.zemin.copy()
        c = ImageDraw.Draw(im)
        t = self.taraf[0].kosu.t
        for i, T in enumerate(self.taraf):
            x, r = i * G // 2, T.son
            im.paste(Image.fromarray(T.goruntu()), (x, BAS))
            y = BAS + SAHNE
            # durum
            ad = r["durum"]
            g = c.textlength(ad, font=yazi(22, True))
            dx = x + (150 if i else 22)
            c.rounded_rectangle((dx, BAS + 18, dx + 28 + g, BAS + 60), 8, fill=DURUM_RENK[ad])
            c.text((dx + 14, BAS + 39), ad, font=yazi(22, True), fill=(255, 255, 255), anchor="lm")
            if T.ok_ucu is not None:
                s = f"{a.kuvvet:g} N".replace(".", ",")
                px = np.clip(T.ok_ucu[0], 60, G // 2 - 60) + x
                py = np.clip(T.ok_ucu[1] - 34, 80, SAHNE - 30) + BAS
                w = c.textlength(s, font=yazi(24, True)) / 2 + 10
                c.rounded_rectangle((px - w, py - 19, px + w, py + 19), 6, fill=KUVVET)
                c.text((px, py), s, font=yazi(24, True), fill=(255, 255, 255), anchor="mm")
            if T.olcu is not None:
                s = f"{r['aciklik_cm']:.1f} cm".replace(".", ",")
                px, py = np.clip(T.olcu[0], 80, G // 2 - 80) + x, min(T.olcu[1] + 30, SAHNE - 18) + BAS
                w = c.textlength(s, font=yazi(20, True)) / 2 + 9
                c.rounded_rectangle((px - w, py - 15, px + w, py + 15), 5, fill=(250, 210, 40))
                c.text((px, py), s, font=yazi(20, True), fill=(20, 20, 20), anchor="mm")
            self._panel(c, T, x, y)
        c.line((G // 2, 0, G // 2, BAS + SAHNE + PANEL), fill=CIZGI, width=2)
        # orta bilgi
        F = np.linalg.norm(self.taraf[0].kosu.aktif_F)
        s1 = f"t = {max(t, -ON_YURUYUS):+.2f} s".replace(".", ",")
        s2 = f"{a.kuvvet:g} N {YON_AD[a.yon]}, 1 s".replace(".", ",") if a.kuvvet else "itme yok"
        c.rounded_rectangle((G // 2 - 128, BAS + 10, G // 2 + 128, BAS + 82), 8, fill=ZEMIN)
        c.text((G // 2, BAS + 30), s1, font=yazi(23, True), fill=YAZI, anchor="mm")
        c.text((G // 2, BAS + 61), s2, font=yazi(17, True), fill=(255, 120, 130) if F else SOLUK, anchor="mm")
        if yavas:
            c.rounded_rectangle((G // 2 - 128, BAS + 92, G // 2 + 128, BAS + 128), 8, fill=(206, 164, 30))
            c.text((G // 2, BAS + 110), yavas, font=yazi(17, True), fill=(20, 20, 20), anchor="mm")
        self._grafik(c)
        return np.asarray(im)

    def _panel(self, c, T, x, y):
        r, f, fk = T.son, yazi(16), yazi(16, True)
        v = lambda s: s.replace(".", ",")
        def satir(kx, sira, ad, deger, w, renk=YAZI):
            yy = y + 38 + 24 * sira
            c.text((x + kx, yy), ad, font=f, fill=SOLUK)
            c.text((x + kx + w, yy), v(deger), font=fk, fill=renk, anchor="ra")
        for j, (ad, k, b) in enumerate((("Roll", "roll", "°"), ("Pitch", "pitch", "°"), ("Yaw", "yaw", "°"), ("Gövde eğimi", "egim", "°"))):
            satir(24, j, ad, f"{r[k]:.1f}{b}", 236)
        satir(24, 4, "Açısal hız", f"{r['acisal_hiz']:.2f} rad/s", 236)
        c.text((x + 24, y + 38 + 24 * 5), "Jiroskop", font=f, fill=SOLUK)
        c.text((x + 24, y + 38 + 24 * 6 + 0), "İvmeölçer", font=f, fill=SOLUK)
        for q, a_ in enumerate("xyz"):
            c.text((x + 156 + 52 * q, y + 38 + 24 * 5), v(f"{r['gyro_' + a_]:.1f}"), font=yazi(14, True), fill=YAZI, anchor="ra")
            c.text((x + 156 + 52 * q, y + 38 + 24 * 6), v(f"{r['ivme_' + a_]:.1f}"), font=yazi(14, True), fill=YAZI, anchor="ra")
        satir(290, 0, "Ayak açıklığı", "-" if r["durum"] == "DÜŞTÜ" else f"{r['aciklik_cm']:.1f} cm", 280, (250, 210, 40))
        satir(290, 1, "Hız: komut / ölçülen", f"{T.kosu.vx:.2f} / {r['hiz_ort']:.2f}", 280)
        satir(290, 2, "Yürüyüş fazı", f"{r['faz'] + 1}/27", 280)
        satir(290, 3, "Dış kuvvet", f"{r['F']:.1f} N", 280, (255, 120, 130) if r["F"] else YAZI)
        yy = y + 38 + 24 * 4
        for j, (ad, k) in enumerate((("Sol ayak", "sol_temas"), ("Sağ ayak", "sag_temas"))):
            c.text((x + 290, yy + 24 * j), ad, font=f, fill=SOLUK)
            t = r[k]
            c.rounded_rectangle((x + 478, yy + 24 * j - 1, x + 570, yy + 24 * j + 20), 5, fill=(52, 110, 84) if t else (58, 66, 80))
            c.text((x + 524, yy + 24 * j + 10), "destek" if t else "salınım", font=yazi(14, True), fill=YAZI, anchor="mm")
        if hasattr(T.sim, "kestirim"):
            F = np.hypot(r["kestirilen_F_ileri"], r["kestirilen_F_sol"])
            satir(290, 6, "Kestirim / düzeltme", f"{F:.1f} N / {r['etkinlik_deg']:.0f}°", 280, T.renk if r["algi"] else YAZI)
        else:
            satir(290, 6, "Denge katmanı", "yok", 280, SOLUK)
        if T.kosu.kuvvet:
            sure = f"{T.tel.toparlanma:.2f} s" if T.tel.toparlanma else "düştü" if T.kosu.dustu else "sürüyor" if r["t"] > ITME else "-"
            satir(290, 7, "Toparlanma süresi", sure, 280, T.renk if T.tel.toparlanma else YAZI)
        # motorlar: ad, hedef, ölçülen, tork, düzeltme çubuğu
        for kx, b in ((790, "hedef°"), (845, "açı°"), (900, "Nm")):
            c.text((x + kx, y + 34), b, font=yazi(12), fill=SOLUK, anchor="ra")
        duz = getattr(T.sim, "duzeltme", np.zeros(14))
        for j, (i, ad) in enumerate(T.bacak.items()):
            yy = y + 50 + 18 * j
            etkin = abs(duz[i]) > .02
            if etkin:
                g = int(min(1., abs(duz[i]) / .4) * 122)
                c.rectangle((x + 604, yy, x + 604 + g, yy + 15), fill=tuple(int(.5 * q) for q in T.renk))
            c.text((x + 610, yy), MOTOR_AD[ad], font=yazi(13, etkin), fill=YAZI if etkin else SOLUK)
            for kx, val, bicim in ((790, np.degrees(r[ad + "_hedef"]), ".0f"), (845, np.degrees(r[ad + "_aci"]), ".0f"), (900, r[ad + "_tork"], ".1f")):
                c.text((x + kx, yy), v(format(val, bicim)), font=yazi(13), fill=YAZI, anchor="ra")
            if etkin:
                c.text((x + 950, yy), f"{np.degrees(duz[i]):+.0f}°", font=yazi(13, True), fill=T.renk, anchor="ra")

    def _grafik(self, c):
        for gi, ((x0, x1), (lo, hi)) in enumerate(zip(self.gx, self.sinir)):
            seriler = []
            for T in self.taraf:
                s = T.tel.satirlar
                if gi < 3:
                    a = ("egim", "aciklik_cm", "hiz_ort")[gi]
                    # Düşen robotun ayak açıklığı anlamsızdır; eğri düşme anında biter.
                    seriler.append(([(r["t"], r[a]) for r in s if gi != 1 or r["durum"] != "DÜŞTÜ"], T.renk))
                elif T is self.taraf[1]:
                    seriler.append(([(r["t"], r["F"]) for r in s], KUVVET))
                    if hasattr(T.sim, "kestirim"):
                        seriler.append(([(r["t"], np.hypot(r["kestirilen_F_ileri"], r["kestirilen_F_sol"])) for r in s], T.renk))
            for s, renk in seriler:
                p = [(self._x(t, x0, x1), self._y(v, lo, hi)) for t, v in s]
                if len(p) > 1:
                    c.line(p, fill=renk, width=3, joint="curve")
        A, B = self.taraf
        for x0, x1 in self.gx[:2]:
            c.text((x1, self.gy[0] - 27), B.egri, font=yazi(14, True), fill=B.renk, anchor="ra")
            c.text((x1 - 14 - c.textlength(B.egri, font=yazi(14, True)), self.gy[0] - 27), A.egri, font=yazi(14, True), fill=A.renk, anchor="ra")
        x1 = self.gx[3][1]
        c.text((x1 - 90, self.gy[0] - 27), "gerçek", font=yazi(14, True), fill=KUVVET, anchor="ra")
        c.text((x1, self.gy[0] - 27), "kestirim", font=yazi(14, True), fill=B.renk, anchor="ra")

    def csv_yaz(self, yol):
        """14 motor dahil bütün ham ölçümler."""
        satir = [dict(robot=T.sim.ad, **r) for T in self.taraf for r in T.tel.satirlar]
        yol.parent.mkdir(parents=True, exist_ok=True)
        with yol.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=satir[0], lineterminator="\n")
            w.writeheader()
            w.writerows({k: round(v, 5) if isinstance(v, float) else v for k, v in s.items()} for s in satir)


def ffmpeg():
    yol = shutil.which("ffmpeg")
    if yol:
        return yol
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        raise SystemExit("Video kaydı için ffmpeg gerekli (brew install ffmpeg). Canlı pencere ffmpeg istemez.")


class Video:
    def __init__(self, yol, fps=50):
        yol.parent.mkdir(parents=True, exist_ok=True)
        self.p = subprocess.Popen([ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{G}x{Y}",
                                   "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                                   "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(yol)], stdin=subprocess.PIPE)

    def yaz(self, kare, adet=1):
        for _ in range(adet):
            self.p.stdin.write(kare.tobytes())

    def kapat(self):
        self.p.stdin.close()
        if self.p.wait():
            raise RuntimeError("ffmpeg hata verdi")


def pencere(ekran):
    import glfw
    if not glfw.init():
        raise SystemExit("Pencere açılamadı")
    glfw.default_window_hints()
    glfw.window_hint(glfw.VISIBLE, glfw.TRUE)
    p = glfw.create_window(1440, 810, "Microduck: itme karşılaştırması", None, None)
    glfw.make_context_current(p)
    glfw.swap_interval(0)
    m = mujoco.MjModel.from_xml_string(f'<mujoco><visual><global offwidth="{G}" offheight="{Y}"/><quality offsamples="0"/></visual></mujoco>')
    con = mujoco.MjrContext(m, mujoco.mjtFontScale.mjFONTSCALE_100)
    a, dur = ekran.a, [False]
    yonler = {glfw.KEY_UP: "on", glfw.KEY_DOWN: "arka", glfw.KEY_LEFT: "sol", glfw.KEY_RIGHT: "sag"}

    def tus(_, k, __, olay, ___):
        if olay != glfw.PRESS:
            return
        if k == glfw.KEY_ESCAPE:
            glfw.set_window_should_close(p, True)
        elif k == glfw.KEY_SPACE:
            dur[0] = not dur[0]
        else:
            if k in yonler:
                a.yon = yonler[k]
            elif k in (glfw.KEY_EQUAL, glfw.KEY_KP_ADD):
                a.kuvvet = min(12., a.kuvvet + .5)
            elif k in (glfw.KEY_MINUS, glfw.KEY_KP_SUBTRACT):
                a.kuvvet = max(0., a.kuvvet - .5)
            elif k == glfw.KEY_N:
                a.kosu += 1
            elif k != glfw.KEY_R:
                return
            ekran.basla()
            saat[0] = time.perf_counter()
    glfw.set_key_callback(p, tus)
    saat = [time.perf_counter()]
    while not glfw.window_should_close(p):
        # Gerçek zamana yetişemeyen bilgisayarda kare atlanır, fizik adımı atlanmaz.
        for _ in range(5):
            if dur[0] or ekran.bitti or time.perf_counter() < saat[0]:
                break
            ekran.ilerle()
            saat[0] += DT
        else:
            saat[0] = time.perf_counter()
        if ekran.bitti and a.bir_kez and time.perf_counter() > saat[0] + 1.5:
            break
        if dur[0] or ekran.bitti and not a.bir_kez:
            saat[0] = time.perf_counter()
        kare = ekran.kare()
        glfw.make_context_current(p)
        tam = mujoco.MjrRect(0, 0, G, Y)
        mujoco.mjr_setBuffer(mujoco.mjtFramebuffer.mjFB_OFFSCREEN, con)
        mujoco.mjr_drawPixels(np.ascontiguousarray(kare[::-1]).ravel(), None, tam, con)
        w, h = glfw.get_framebuffer_size(p)
        o = min(w / G, h / Y)
        mujoco.mjr_blitBuffer(tam, mujoco.MjrRect(int((w - o * G) / 2), int((h - o * Y) / 2), int(o * G), int(o * Y)), 1, 0, con)
        # macOS: ekran dışı tampon bağlıyken swap yapılırsa pencere siyah kalır.
        mujoco.mjr_setBuffer(mujoco.mjtFramebuffer.mjFB_WINDOW, con)
        glfw.swap_buffers(p)
        glfw.poll_events()
    glfw.terminate()


def ayarlar(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--yon", choices=list(YON_AD), default="sag")
    p.add_argument("--kuvvet", type=float, default=6.)
    p.add_argument("--nokta", choices=("govde", "eski"), default="govde")
    p.add_argument("--tohum", type=int, default=990101)
    p.add_argument("--kosu", type=int, default=0, help="0-26: başlangıç durumu (yürüyüş fazı)")
    p.add_argument("--sol", choices=list(ROBOTLAR), default="orijinal", help="soldaki robot")
    p.add_argument("--sag", choices=list(ROBOTLAR), default="gelismis", help="sağdaki robot")
    p.add_argument("--model", type=Path, help="sağdaki robot için başka bir ağırlık dosyası")
    p.add_argument("--bir-kez", action="store_true", help="koşu bitince pencereyi kapatır")
    p.add_argument("--kaydet", type=Path, help="pencere yerine MP4 üretir")
    p.add_argument("--csv", type=Path, help="ham ölçümleri yazar")
    return p.parse_args(argv)


def main():
    a = ayarlar()
    e = Ekran(a)
    if a.kaydet:
        v = Video(a.kaydet)
        while not e.bitti:
            e.ilerle()
            v.yaz(e.kare())
        v.kapat()
        print(json.dumps({T.sim.ad: T.kosu.sonuc() for T in e.taraf}, ensure_ascii=False, indent=1))
    else:
        print("Pencere açılıyor. Boşluk: duraklat, R: baştan, oklar: itme yönü, +/-: kuvvet, Esc: çıkış", flush=True)
        pencere(e)
    if a.csv:
        e.csv_yaz(a.csv)


if __name__ == "__main__":
    main()
