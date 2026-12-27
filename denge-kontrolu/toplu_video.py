"""Bütün başarılı hareketlerin toplu karşılaştırma videosu.

    python toplu_video.py --cikti toplu.mp4 --kayitlar /yol/project-files [--itme en_buyuk.mp4]

Önce on iki hareket aynı anda, aynı kamera açısı, uzaklık ve zaman ölçeğiyle gösterilir. Her hareket
kendi kontrolcüsüyle MuJoCo'da koşulur, 50 Hz durumları kaydedilir ve kareler bu durumlardan çizilir.
Ardından hareketlerin kendi 1080p kayıtları bölüm kartlarıyla art arda eklenir; kayıtlar yeniden çizilmez.
Stil, dans ve koşma dalları birleştirilmiş olmalıdır.
"""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

KOK = Path(__file__).resolve().parents[1]
SURE = 1100                                       # kare (22 s)
HUCRE = (("normal", "NORMAL YÜRÜYÜŞ", "itmesiz 54/54 ayakta"), ("gelismis", "GENİŞ ADIMLI DENGE", "sağa 6 N: 54/54"),
         ("c2", "DOĞAL DENGE (C2)", "sağa 6 N: 54/54"), ("kosma", "KOŞMA", "108/108"),
         ("manken", "MANKEN YÜRÜYÜŞÜ", "54/54 ayakta"), ("subay", "SUBAY YÜRÜYÜŞÜ", "54/54 ayakta"),
         ("mizahi", "MİZAHİ YÜRÜYÜŞ", "54/54 ayakta"), ("salsa", "SALSA", "53/54"),
         ("vals", "VALS", "54/54"), ("carliston", "ÇARLİSTON", "54/54"), ("hiphop", "HİP-HOP", "54/54"), ("robot", "ROBOT DANSI", "54/54"))
GRUP = {"denge": ("normal", "gelismis", "c2"), "kosma": ("kosma",), "stil": ("manken", "subay", "mizahi"),
        "dans": ("salsa", "vals", "carliston", "hiphop", "robot")}
KLASOR = {"stil": "yuruyus-stilleri", "dans": "danslar", "kosma": "kosma"}


def iz(grup, cikti):
    """Ayrı süreçte çalışır: klasörlerde aynı adlı modüller vardır."""
    if grup in KLASOR:
        sys.path.insert(0, str(KOK / KLASOR[grup]))
    from deney import Kosu, OrijinalRobot, baslangiclar, sessiz
    durum = baslangiclar(sessiz(OrijinalRobot), 990101)[0]
    veri = {}
    for ad in GRUP[grup]:
        kuvvet = lambda: np.zeros(3)
        if grup == "denge":
            from kontrolcu import GelismisRobot
            from karsilastirma import ROBOTLAR, govde_carpismasi
            sim = sessiz(OrijinalRobot) if ad == "normal" else sessiz(GelismisRobot, ROBOTLAR[ad][4])
            govde_carpismasi(sim)
            k = Kosu(sim, durum, "sag", 0. if ad == "normal" else 6., devam=40.)
            adim, kuvvet = k.ilerle, lambda: k.aktif_F
        elif grup == "kosma":
            from kosucu import KosanRobot
            sim = sessiz(KosanRobot)
            sim.yukle(durum); sim.yeni_kosu()
            n = [0]

            def adim():
                if n[0] == 100:
                    sim.kos()
                n[0] += 1
                sim.step(vx=.15, seconds=.02)
        elif grup == "stil":
            from olcum import Surucu
            s = Surucu(ad)
            s.baslat(durum); s.yuru()
            sim, adim = s.sim, s.adim
        else:
            from dans import DansKontrol, DansKosu, referanslar, robot, yerlestir
            sim = robot()
            ref = referanslar(sim, [ad])[ad]
            yerlestir(sim, ref)
            d = DansKosu(sim, ref, DansKontrol(sim, ref))
            adim = lambda: None if d.bitti else d.ilerle()
        q, t, F = [], [], []
        for _ in range(SURE):
            adim()
            q.append(sim.mj.data.qpos.copy())
            t.append(sim.mj.get_feet_contacts(sim.mj.data))
            F.append(kuvvet().copy())
        veri |= {f"{ad}_q": q, f"{ad}_t": t, f"{ad}_F": F}
        if grup == "dans":
            veri[f"{ad}_n"] = d.N
    np.savez(cikti, **veri)


def izgara(v, yolu):
    import mujoco
    from PIL import Image, ImageDraw
    from deney import DUSME_EGIM, MIN_YUKSEKLIK, OrijinalRobot, sessiz
    from karsilastirma import G, KART, SOLUK, YAZI, Y, ZEMIN, yazi
    veri = {k: d for y in yolu for k, d in np.load(y).items()}
    W, H, UST, ALT = G // 4, 328, 60, 58          # hücre; altta ölçüm şeridi
    sim = sessiz(OrijinalRobot)
    m, d = sim.mj.model, mujoco.MjData(sim.mj.model)
    m.vis.global_.offwidth, m.vis.global_.offheight = W - 2, H - ALT
    m.vis.rgba.haze[:] = (.86, .89, .93, 1.)
    itilen = m.body("trunk_assembly").id
    R, kam = mujoco.Renderer(m, H - ALT, W - 2), mujoco.MjvCamera()
    kam.elevation, kam.distance = -11, .9
    bak, yaw0, dustu = {}, {}, set()
    for i in range(SURE):
        im = Image.new("RGB", (G, Y), ZEMIN)
        c = ImageDraw.Draw(im)
        c.text((20, 14), "On iki hareket aynı anda: aynı robot, kamera açısı, uzaklık ve zaman ölçeği", font=yazi(25, True), fill=YAZI)
        c.text((G - 20, 30), f"t = {(i + 1) / 50:.2f} s   gerçek zaman".replace(".", ","), font=yazi(20, True), fill=SOLUK, anchor="rm")
        for h, (ad, baslik, sonuc) in enumerate(HUCRE):
            q = veri[ad + "_q"]
            d.qpos[:] = q[i]
            mujoco.mj_forward(m, d)
            M = d.xmat[sim.govde].reshape(3, 3)
            p = d.xpos[sim.govde]
            if not i:
                bak[ad], yaw0[ad] = p.copy(), np.arctan2(M[1, 0], M[0, 0])
            bak[ad][:2] += .1 * (p[:2] - bak[ad][:2])
            kam.lookat[:] = (*bak[ad][:2], .185)
            kam.azimuth = np.degrees(yaw0[ad]) + 140
            R.update_scene(d, kam)
            F = veri[ad + "_F"][i]
            if np.linalg.norm(F):
                g, o = R.scene.geoms[R.scene.ngeom], d.xipos[itilen]
                mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_ARROW, np.zeros(3), np.zeros(3), np.eye(3).ravel(), np.array([.93, .16, .22, 1.], np.float32))
                mujoco.mjv_connector(g, mujoco.mjtGeom.mjGEOM_ARROW, .013, o, o + F / np.linalg.norm(F) * .46)
                g.emission = .4
                R.scene.ngeom += 1
            x, y = h % 4 * W, UST + h // 4 * (H + 9)
            im.paste(Image.fromarray(R.render()), (x + 1, y))
            egim = np.degrees(np.arccos(np.clip(M[2, 2], -1, 1)))
            if q[i][2] < MIN_YUKSEKLIK or egim >= DUSME_EGIM:
                dustu.add(ad)
            hiz = np.linalg.norm(q[i][:2] - q[max(0, i - 25)][:2]) / .5 if i >= 25 else 0.
            c.rectangle((x + 1, y + H - ALT, x + W - 2, y + H), fill=KART)
            c.text((x + 12, y + H - ALT + 5), baslik, font=yazi(18, True), fill=YAZI)
            c.text((x + W - 12, y + H - ALT + 7), sonuc, font=yazi(15, True), fill=(110, 200, 150), anchor="ra")
            c.text((x + 12, y + H - 26), f"hız {100 * hiz:3.0f} cm/s   eğim {egim:2.0f}°", font=yazi(15), fill=SOLUK)
            for j, (a, te) in enumerate(zip(("sol", "sağ"), veri[ad + "_t"][i])):
                xx = x + W - 128 + 60 * j
                c.rounded_rectangle((xx, y + H - 28, xx + 54, y + H - 7), 5, fill=(36, 140, 88) if te else (70, 80, 96))
                c.text((xx + 27, y + H - 18), a, font=yazi(13, True), fill=(255, 255, 255), anchor="mm")
            etiket = ("DÜŞTÜ", (196, 40, 52)) if ad in dustu else ("6 N sağa itme", (196, 40, 52)) if np.linalg.norm(F) else \
                ("DANS BİTTİ", (84, 98, 118)) if f"{ad}_n" in veri and i >= veri[ad + "_n"] else None
            if etiket:
                w = c.textlength(etiket[0], font=yazi(16, True))
                c.rounded_rectangle((x + 10, y + 10, x + 30 + w, y + 40), 6, fill=etiket[1])
                c.text((x + 20, y + 25), etiket[0], font=yazi(16, True), fill=(255, 255, 255), anchor="lm")
        v.yaz(np.asarray(im))
    print("ızgarada düşen:", sorted(dustu) or "yok", flush=True)


def ekle(v, yol, bas, son):
    """Var olan 1080p50 kaydın [bas, son) aralığını olduğu gibi aktarır."""
    from karsilastirma import G, Y, ffmpeg
    p = subprocess.Popen([ffmpeg(), "-loglevel", "error", "-ss", str(bas), "-i", str(yol), "-t", str(son - bas), "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    n = 0
    while len(b := p.stdout.read(G * Y * 3)) == G * Y * 3:
        v.p.stdin.write(b)
        n += 1
    if p.wait() or abs(n - 50 * (son - bas)) > 2:
        raise RuntimeError(f"{yol}: {n} kare okundu")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--iz", nargs=2, metavar=("GRUP", "NPZ"), help=argparse.SUPPRESS)
    p.add_argument("--kayitlar", type=Path, help="tek tek videoların kök klasörü; verilmezse yalnızca ızgara")
    p.add_argument("--itme", type=Path, help="C2 en büyük itme videosu")
    p.add_argument("--cikti", type=Path)
    a = p.parse_args()
    if a.iz:
        return iz(*a.iz)
    from karsilastirma import Video
    from video import baslik_karti
    with tempfile.TemporaryDirectory() as g:
        yollar = [Path(g) / f"{k}.npz" for k in GRUP]
        isler = [subprocess.Popen([sys.executable, __file__, "--iz", k, str(y)]) for k, y in zip(GRUP, yollar)]
        if any([i.wait() for i in isler]):
            sys.exit("Koşulardan biri tamamlanamadı")
        v = Video(a.cikti, 50)
        v.yaz(baslik_karti("Microduck: başarılı hareketlerin toplu karşılaştırması", [
            "Önce on iki hareket yan yana, sonra her hareketin kendi kaydı gösterilir.",
            "Bütün görüntüler MuJoCo fizik koşularından üretildi; yalnızca simülasyon.",
            "Sayılar bağımsız doğrulama koşularının sonucudur."]), 250)
        izgara(v, yollar)
    if a.kayitlar:
        K = a.kayitlar
        for baslik, satirlar, yol, bas, son in (
                ("1. Normal yürüyüşü koruyan denge kontrolü", ["Dört yönde C2'nin 54/54 dayandığı en büyük kuvvet; solda orijinal robot."], a.itme, 3, 35),
                ("2. Manken yürüyüşü", ["Solda normal yürüyüş. 54/54 ayakta; sağa 2 N itmede 1/54."], K / "yuruyus-stilleri/Normal_ve_Manken_1080p50.mp4", 0, 18),
                ("3. Subay yürüyüşü", ["Solda normal yürüyüş. 54/54 ayakta; sağa 2 N itmede 23/54."], K / "yuruyus-stilleri/Normal_ve_Subay_1080p50.mp4", 0, 18),
                ("4. Mizahi yürüyüş", ["Solda normal yürüyüş. 54/54 ayakta; sağa 2 N itmede 54/54."], K / "yuruyus-stilleri/Normal_ve_Mizahi_1080p50.mp4", 0, 18),
                ("5. Beş dans", ["Koreografi elle yazıldı, dengeyi öğrenilmiş ağ sağlıyor. Öğrenilmiş denge açık 269/270, kapalı 0/270."], K / "danslar/Microduck_Toplu_Gosterim.mp4", None, None),
                ("6. Koşma", ["Solda normal yürüyüş. Önce gerçek zamanlı, sonra 10 kat yavaş çekim."], K / "kosma/video/microduck-kosma-karsilastirma.mp4", 0, 21)):
            v.yaz(baslik_karti(baslik, satirlar), 125)
            if bas is None:
                bas, son = DANS
            ekle(v, yol, bas, son)
            print(baslik, flush=True)
    v.kapat()


DANS = (3, 102.64)     # açılış kartı ve sondaki tablo hariç

if __name__ == "__main__":
    main()
