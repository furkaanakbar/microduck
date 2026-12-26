"""Dansları tek komutla açar, kaydeder veya penceresiz sınar.

    python dans.py --liste
    python dans.py salsa                     canlı pencere
    python dans.py                           bütün danslar, robot sıfırlanmadan art arda
    python dans.py vals --kaydet vals.mp4    aynı ekranı 1080p/50 fps kaydeder
    python dans.py --headless                pencere açmadan sonuçları yazar
    python dans.py salsa --agsiz             öğrenilmiş denge kapalı (karşılaştırma)

Pencere tuşları: Boşluk duraklat, R baştan, N sonraki dans, Esc çıkış.
"""
import argparse
import os
from pathlib import Path
import sys
import time

if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
    os.environ.setdefault("MUJOCO_GL", "egl")

from kontrol import DansKontrol
from kosu import DANSLAR, DansKosu, referanslar, robot, yerlestir
from koreografi import DT


class Gosteri:
    """Dansları sırayla oynatır. `kesintisiz` iken robot danslar arasında sıfırlanmaz."""

    def __init__(self, adlar, acik=True, ekran=True, kesintisiz=True):
        self.sim, self.adlar, self.acik, self.kesintisiz = robot(), list(adlar), acik, kesintisiz
        self.ref = referanslar(self.sim, self.adlar)
        self.kontrol = {ad: DansKontrol(self.sim, self.ref[ad], acik=acik) for ad in self.adlar}
        self.alt = {ad: DANSLAR[ad]().aciklama for ad in self.adlar}
        self.e = None
        if ekran:
            from ekran import Ekran
            self.e = Ekran(self.sim)
        self.sonuclar = []
        self.sec(0)

    def sec(self, sira, yerles=True):
        self.sira = sira % len(self.adlar)
        ad = self.adlar[self.sira]
        bak = self.e.bak.copy() if self.e and hasattr(self.e, "bak") else None
        if yerles:
            yerlestir(self.sim, self.ref[ad])
        self.kosu = DansKosu(self.sim, self.ref[ad], self.kontrol[ad])
        if self.e:
            self.e.basla(self.kosu, self.ref[ad].baslik, self.alt[ad], self.acik)
            if not yerles and bak is not None:
                self.e.bak[:] = bak
            self.kosu.ilerle()

    def ilerle(self):
        """Bir kontrol adımı; bütün danslar bittiyse False."""
        if self.kosu.bitti:
            self.sonuclar.append((self.adlar[self.sira], self.kosu.sonuc()))
            if self.sira + 1 == len(self.adlar):
                return False
            # Düşen robot gizlice kaldırılmaz: sıradaki dans yeni bir koşu olarak baştan başlar.
            self.sec(self.sira + 1, yerles=self.kosu.dustu or not self.kesintisiz)
            return True
        self.kosu.ilerle()
        if self.e:
            self.e.guncelle()
        return True


def pencere(g, bir_kez=False):
    import glfw
    import mujoco
    import numpy as np
    from ekran import G, Y
    if not glfw.init():
        raise SystemExit("Pencere açılamadı")
    glfw.default_window_hints()
    glfw.window_hint(glfw.VISIBLE, glfw.TRUE)
    p = glfw.create_window(1440, 810, "Microduck: danslar", None, None)
    glfw.make_context_current(p)
    glfw.swap_interval(0)
    m = mujoco.MjModel.from_xml_string(f'<mujoco><visual><global offwidth="{G}" offheight="{Y}"/><quality offsamples="0"/></visual></mujoco>')
    con = mujoco.MjrContext(m, mujoco.mjtFontScale.mjFONTSCALE_100)
    dur, bitti, saat = [False], [False], [time.perf_counter()]

    def tus(_, k, __, olay, ___):
        if olay != glfw.PRESS:
            return
        if k == glfw.KEY_ESCAPE:
            glfw.set_window_should_close(p, True)
        elif k == glfw.KEY_SPACE:
            dur[0] = not dur[0]
        elif k in (glfw.KEY_R, glfw.KEY_N):
            g.sec(g.sira + (k == glfw.KEY_N))
            bitti[0] = False
        saat[0] = time.perf_counter()
    glfw.set_key_callback(p, tus)
    while not glfw.window_should_close(p):
        # Bilgisayar yetişemezse kare atlanır, fizik adımı atlanmaz.
        for _ in range(5):
            if dur[0] or bitti[0] or time.perf_counter() < saat[0]:
                break
            bitti[0] = not g.ilerle()
            if bitti[0] and bir_kez:
                glfw.set_window_should_close(p, True)
            saat[0] += DT
        else:
            saat[0] = time.perf_counter()
        if dur[0] or bitti[0]:
            saat[0] = time.perf_counter()
        kare = g.e.kare()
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


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("dans", nargs="*", choices=[*DANSLAR, []], help="boş bırakılırsa bütün danslar")
    p.add_argument("--liste", action="store_true")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--agsiz", action="store_true", help="öğrenilmiş denge kapalı")
    p.add_argument("--kaydet", type=Path)
    p.add_argument("--bir-kez", action="store_true", help="son dans bitince pencere kendiliğinden kapanır")
    a = p.parse_args()
    if a.liste:
        for f in DANSLAR.values():
            d = f()
            print(f"{d.ad:10s} {d.baslik:12s} {60 / d.vurus:3.0f} vuruş/dk  {d.aciklama}")
        return
    g = Gosteri(a.dans or DANSLAR, not a.agsiz, ekran=not a.headless)
    if a.headless or a.kaydet:
        v = None
        if a.kaydet:
            from ekran import Video
            v = Video(a.kaydet, 50)
        while True:
            if v:
                v.yaz(g.e.kare())
            if not g.ilerle():
                break
        if v:
            v.kapat()
        for ad, s in g.sonuclar:
            print(f"{ad:10s}", "BAŞARILI" if s["basari"] else "BAŞARISIZ", s)
    else:
        pencere(g, a.bir_kez)


if __name__ == "__main__":
    main()
