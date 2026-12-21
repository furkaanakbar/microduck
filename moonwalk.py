"""MuJoCo'da guvenli bir Michael Jackson tarzi dans koreografisi.

Bu ilk surum mevcut yuru-me policy'sini kullanir; yeni bir RL modeli egitmez.
Ritmi ileri/yanal kucuk adimlar, diz/kalca offset'leri ve bas eklemleriyle
olusturur. Modelde kol eklemi olmadigi icin kol koreografisi yoktur; gercek
bir moonwalk veya tek ayak dengesi uygulamaz.

Mac'te gorsel calistirma:
    PYTHONPATH=. mjpython moonwalk.py <Playground> <policy.onnx>

Olcum notu (simulasyonda, offsetli ve offsetsiz ayni komutlarla karsilastirildi):
    Politika zaten alcak adimli, surtunmeye yakin bir yuruyus uretiyor (ayaklar
    ~%80-90 zeminle temasta). Dans offsetleri bu temas oranini ve ayak kaldirmayi
    anlamli degistirmiyor; gorunen ana fark final one egilme (~16 derece govde egimi).
    Offsetler DuckSim icinde hiz sinirlanir ve guvenlik denetleyicisinden gecer.
"""
import argparse
import time
from collections import deque

import mujoco
import mujoco.viewer
import numpy as np

from duck_sim import DuckSim


def thriller_pozu(*, sway=0.0, crouch=0.0, left_knee=0.0, right_knee=0.0):
    """Policy hedeflerine eklenecek kucuk bacak/govde offset'leri.

    Aktuator sirasi Open Duck Mini v2 XML'indeki 14 motordur:
    sol bacak, bas, sag bacak. Degerler kucuk tutulur; policy dengeyi korur.
    """
    offsets = np.zeros(14, dtype=float)
    # Kalca roll eksenleri: ayni isaret = govde yana kayar (gercek sallanma);
    # ters isaret = ayak araligi acilir/kapanir (olculdu). Sallanma icin ayni isaret.
    offsets[1] = 0.045 * sway       # left_hip_roll
    offsets[2] = 0.025 * crouch     # left_hip_pitch
    offsets[3] = 0.055 * crouch + left_knee
    offsets[4] = -0.025 * crouch    # left_ankle
    offsets[10] = 0.045 * sway      # right_hip_roll (ayni isaret: govde yana kayar)
    offsets[11] = 0.025 * crouch    # right_hip_pitch
    offsets[12] = 0.055 * crouch + right_knee
    offsets[13] = -0.025 * crouch   # right_ankle
    return offsets


def _gait_phase(sim):
    """ONNX yurume politikasinin 0..1 araligindaki gait fazini dondurur."""
    period = max(1, int(sim.mj.PRM.nb_steps_in_period))
    return float((sim.mj.imitation_i % period) / period)


def moonwalk_pozu(*, left_dragging, crouch=0.0, phase=0.0):
    """Bir ayagi desteklerken digerini daha duz ve surter goruntusu verir.

    phase 0..1 gait fazidir; offset genligi bu fazla yumusak sekilde
    modulenir. Bu, sabit offset yerine adimla senkronlu bir "surme" hissi
    verir ve ani degisimleri azaltir.
    """
    # Hip yaw/roll/pitch'e dokunmuyoruz: bu eklemler yanal sapmayi buyutuyor.
    # Farkli goruntu yalnizca diz ve ayak bilegi offset'lerinden geliyor.
    offsets = np.zeros(14, dtype=float)
    # Yumusatma: tek sinus zarfı; faz bilinmediginde de yumusak ama belirgin
    # bir profil verir (0.45..1.0 arasi). Genlikler bewusst kucuk tutuldu.
    pulse = 0.45 + 0.55 * (0.5 + 0.5 * np.sin(2 * np.pi * phase))
    offsets[3] = 0.040 * crouch
    offsets[4] = -0.018 * crouch
    offsets[12] = 0.040 * crouch
    offsets[13] = -0.018 * crouch
    if left_dragging:
        # Sol ayak: diz acik, ayak bilegi daha yatay -> suruyen ayak.
        offsets[3] -= 0.065 * pulse
        offsets[4] += 0.034 * pulse
        # Sag ayak: destek ayagi, cok az kirik.
        offsets[12] += 0.038 * pulse
        offsets[13] -= 0.015 * pulse
    else:
        offsets[12] -= 0.065 * pulse
        offsets[13] += 0.034 * pulse
        offsets[3] += 0.038 * pulse
        offsets[4] -= 0.015 * pulse
    return offsets


# Final one egilme genligi. Simulasyonda 0.95 ve uzeri derinlikte robot dengeyi kaybedebiliyor
# (egilme 12 dereceden 20+ dereceye "kirilir" ve geri donuste arkaya devrilir; sonuc baslarin
# hareket hizi gibi kucuk farklara bagli). 0.90 ve alti her denemede guvenliydi.
ONE_EGILME_DERINLIK = 0.90


def moonwalk_one_egilme(depth=1.0):
    """Moonwalk icindeki kontrollu one egilme pozu (ONE_EGILME_DERINLIK ile olceklenir)."""
    depth = depth * ONE_EGILME_DERINLIK
    offsets = np.zeros(14, dtype=float)
    # Aynali kalca pitch offset'leri govdeyi one tasir; diz/ankle
    # offset'leri agirlik merkezini ayaklarin uzerinde tutmaya yardim eder.
    # Modelin aynali eklem eksenleri nedeniyle sol + / sag - yonu one egilir.
    # Daha belirgin bir govde acisi icin kalca pitch artirildi; diz ve bilek
    # kompanzasyonu da birlikte artirilarak ayaklar zeminden koparilmiyor.
    offsets[2] = 0.14 * depth         # left_hip_pitch
    offsets[3] = 0.045 * depth        # left_knee
    offsets[4] = 0.032 * depth        # left_ankle
    offsets[11] = -0.14 * depth       # right_hip_pitch
    offsets[12] = 0.045 * depth       # right_knee
    offsets[13] = -0.032 * depth      # right_ankle
    return offsets


class RotaGosterimi:
    """Referans duz yolu ve robotun gercek izini MuJoCo ekraninda cizer."""

    def __init__(self, sim):
        x, y, _, _ = sim.pose()
        yon = sim._yaw()
        self.baslangic = np.array([x, y, 0.008], dtype=float)
        self.ileri = np.array([np.cos(yon), np.sin(yon), 0.0], dtype=float)
        # Referans cizgisine dik sol-yonlu birim vektor (XY duzleminde).
        self.sol = np.array([-self.ileri[1], self.ileri[0], 0.0], dtype=float)
        self.iz = deque([tuple(self.baslangic)], maxlen=220)

    @staticmethod
    def _ciz(sahne, a, b, renk, kalinlik=0.006):
        geom = sahne.geoms[sahne.ngeom]
        mujoco.mjv_initGeom(
            geom, mujoco.mjtGeom.mjGEOM_CAPSULE,
            np.zeros(3), np.zeros(3), np.eye(3).ravel(), renk,
        )
        mujoco.mjv_connector(
            geom, mujoco.mjtGeom.mjGEOM_CAPSULE, kalinlik,
            np.asarray(a, dtype=float), np.asarray(b, dtype=float),
        )
        sahne.ngeom += 1

    def capraz_hata(self, sim):
        """Robotun referans cizgisinden sol(+) / sag(-) capraz sapmasi (m)."""
        x, y, _, _ = sim.pose()
        konum = np.array([x, y, 0.0], dtype=float)
        return float(np.dot(konum - self.baslangic, self.sol))

    def guncelle(self, sim, pencere):
        x, y, _, _ = sim.pose()
        konum = np.array([x, y, 0.010], dtype=float)
        # Her 0.02 saniyede yeni nokta eklemek izi kalin bir lekeye
        # donusturuyordu. Yalnizca anlamli mesafe alindiginda yeni nokta ekle.
        son_nokta = np.asarray(self.iz[-1])
        if np.linalg.norm(konum[:2] - son_nokta[:2]) >= 0.025:
            self.iz.append(tuple(konum))
        with pencere.lock():
            sahne = pencere.user_scn
            sahne.ngeom = 0

            # Mavi: kesikli ve ince referans yolu. Moonwalk geri gittigi icin
            # referans geriye dogru daha uzun tutulur.
            for mesafe in np.arange(-1.60, 0.20, 0.18):
                a = self.baslangic + mesafe * self.ileri
                b = self.baslangic + (mesafe + 0.10) * self.ileri
                a[2] = 0.012
                b[2] = 0.012
                self._ciz(sahne, a, b, (0.10, 0.45, 0.95, 0.60), 0.0035)

            # Turuncu: robotun gercek izi.
            iz = list(self.iz)
            for a, b in zip(iz, iz[1:]):
                aa = np.array(a, dtype=float)
                bb = np.array(b, dtype=float)
                aa[2] = 0.010
                bb[2] = 0.010
                self._ciz(sahne, aa, bb, (1.0, 0.30, 0.05, 0.95), 0.003)

            # Gri: o anki robot konumunun referans cizgisine dik izdüşümü.
            hata = float(np.dot(konum - self.baslangic, self.sol))
            referans_noktasi = konum - hata * self.sol
            referans_noktasi[2] = 0.011
            self._ciz(sahne, konum, referans_noktasi, (0.45, 0.45, 0.45, 0.85), 0.0025)


class DurumPaneli:
    """MuJoCo sol ust panelinde anlik dans ve eklem bilgilerini gosterir."""

    def __init__(self, baslik="MOONWALK"):
        self.baslik = baslik
        self.faz = "Hazirlik"
        self.aktif_ayak = "-"

    @staticmethod
    def _govde_pitch(sim):
        q = sim.mj.data.qpos
        w, x, y, z = q[sim._qadr + 3:sim._qadr + 7]
        return float(np.degrees(np.arctan2(2 * (w * y - z * x), 1 - 2 * (x * x + y * y))))

    @staticmethod
    def _eklem(sim, ad):
        return float(np.degrees(sim.mj.data.qpos[sim.mj.model.joint(ad).qposadr[0]]))

    def guncelle(self, sim, pencere):
        rota = getattr(sim, "rota_gosterimi", None)
        sapma = 0.0 if rota is None else 100.0 * abs(rota.capraz_hata(sim))
        kafa = sim.head()
        metin = "\n".join((
            self.baslik,
            f"Sure: {sim.time:5.1f} s",
            f"Faz: {self.faz}",
            f"Suruyen ayak: {self.aktif_ayak}",
            f"Sol diz: {self._eklem(sim, 'left_knee'):6.1f}°",
            f"Sag diz: {self._eklem(sim, 'right_knee'):6.1f}°",
            f"Govde egimi: {self._govde_pitch(sim):6.1f}°",
            f"Kafa pitch: {np.degrees(kafa['head_pitch']):6.1f}°",
            f"Kafa yaw: {np.degrees(kafa['head_yaw']):6.1f}°",
            f"Yol sapmasi: {sapma:5.1f} cm",
            f"Guvenlik: {sim.guvenlik_durum} (ofset x{sim.dance_scale:.2f})",
        ) + tuple(getattr(sim, "panel_ek_satirlar", lambda: ())()))
        pencere.set_texts((
            mujoco.mjtFontScale.mjFONTSCALE_150,
            mujoco.mjtGridPos.mjGRID_TOPLEFT,
            metin,
            "",
        ))


def hareket(sim, seconds, *, pencere=None, vx=0.0, vy=0.0, wz=0.0,
            neck=0.0, head_pitch=0.0, head_yaw=0.0, head_roll=0.0,
            dance_offsets=None, offset_ramp=0.0, offset_fn=None,
            kamera_takip=True):
    """Bir koreografi parcasi calistir.

    Bas offset'leri DuckSim tarafindan policy'nin motor hedeflerine eklenir.
    Kucuk degerler kullanmak, ilk denemede denge icin daha guvenlidir.

    offset_fn verilirse her sim adiminda cagirilir ve gait fazina gore
    dinamik offset uretebilir. Bu, statik hedefe ramp ile gecisten farkli
    olarak adim senkronlu "surme" hissi verir.
    """
    sim.head_offsets = np.array([neck, head_pitch, head_yaw, head_roll], dtype=float)
    offset_hedefi = np.zeros(14, dtype=float) if dance_offsets is None else np.asarray(dance_offsets, dtype=float)
    offset_baslangici = np.zeros(14, dtype=float) if sim.dance_offsets is None else np.asarray(sim.dance_offsets, dtype=float).copy()
    bitis = sim.time + seconds
    duvar_baslangici = time.monotonic()
    sim_baslangici = sim.time
    while sim.time < bitis - 1e-9:
        if offset_fn is not None:
            # Dinamik offset'ler de yumusak baslasin: ilk offset_ramp suresinde
            # genligi 0'dan 1'e tasiyoruz. offset_ramp verilmezse 0.35s varsay.
            ramp_s = offset_ramp if offset_ramp > 0 else 0.35
            blend = min(1.0, max(0.0, (sim.time - sim_baslangici) / ramp_s))
            dinamik = np.asarray(offset_fn(sim), dtype=float)
            sim.dance_offsets = offset_baslangici + (dinamik - offset_baslangici) * blend
        elif offset_ramp > 0:
            oran = min(1.0, max(0.0, (sim.time - sim_baslangici) / offset_ramp))
            sim.dance_offsets = offset_baslangici + (offset_hedefi - offset_baslangici) * oran
        else:
            sim.dance_offsets = offset_hedefi
        # Uzun moonwalk sekansinda policy'nin kucuk yanal/yaw drift'ini
        # biriktirmemek icin, sadece koreografi bunu istiyorsa ufak duzeltme.
        command_vy = vy
        command_wz = wz
        target_yaw = getattr(sim, "straight_target_yaw", None)
        if target_yaw is not None:
            # Capraz hata: baslangic yonune dik mesafe. Global Y hatasi degil;
            # bu sayede referans cizgisi ile kontrol ayni koordinat sisteminde.
            rota = getattr(sim, "rota_gosterimi", None)
            if rota is not None:
                capraz = rota.capraz_hata(sim)
            else:
                target_y = getattr(sim, "straight_target_y", None)
                capraz = float(target_y - sim.pose()[1]) if target_y is not None else 0.0

            # Kucuk deadband salinimi azaltir; geri yuruyuste vy etkisi sinirli.
            if abs(capraz) > 0.01:
                command_vy += float(np.clip(-1.10 * capraz, -0.06, 0.06))

            yaw_hatasi = float(target_yaw - sim.yaw_total)
            if abs(yaw_hatasi) > 0.02:
                command_wz += float(np.clip(1.60 * yaw_hatasi, -0.25, 0.25))
        if pencere is not None:
            # Viewer ayni veriyi okudugu icin adim kilit altinda atilir
            # (iceride ikinci bir lock() acilmaz: kilit yeniden girilebilir olmayabilir).
            with pencere.lock():
                sim.step(vx=vx, vy=command_vy, wz=command_wz)
        else:
            sim.step(vx=vx, vy=command_vy, wz=command_wz)
        if pencere is not None:
            if not pencere.is_running():
                raise SystemExit("pencere kapatildi")
            if kamera_takip:
                with pencere.lock():
                    # Yakin yan kadraj: robotun govdesi ve ayaklari birlikte gorunsun.
                    pencere.cam.lookat[:] = sim.mj.data.qpos[sim._qadr:sim._qadr + 3] + np.array([0.0, 0.0, 0.10])
            rota = getattr(sim, "rota_gosterimi", None)
            if rota is not None:
                rota.guncelle(sim, pencere)
            panel = getattr(sim, "durum_paneli", None)
            if panel is not None:
                panel.guncelle(sim, pencere)
            pencere.sync()
            # Simulasyonu gercek zamana yaklastir; aksi halde koreografi
            # goz kirpmasi kadar kisa surer ve sadece final pozu gorunur.
            hedef_duvar_zamani = duvar_baslangici + (sim.time - sim_baslangici)
            kalan = hedef_duvar_zamani - time.monotonic()
            if kalan > 0:
                time.sleep(kalan)


def _dans_durumunu_temizle(sim):
    """Dans bitince/kesilince offset ve duz-cizgi hedeflerini sifirlar."""
    sim.head_offsets = np.zeros(4)
    sim.dance_offsets = np.zeros(14)
    sim.straight_target_y = None
    sim.straight_target_yaw = None


def thriller_dansi(sim, pencere=None):
    """Yaklasik 15 saniyelik, robota uyarlanmis Thriller koreografisi."""
    try:
        _thriller_icerik(sim, pencere)
    finally:
        _dans_durumunu_temizle(sim)


def _thriller_icerik(sim, pencere=None):
    print("Thriller koreografisi basliyor", flush=True)
    hareket(sim, 1.0, pencere=pencere)  # Policy'nin ayaga kalkip dengeye gelmesi

    # 1) Donuk / zombi baslangic pozu.
    print("1/5 - Baslangic pozu", flush=True)
    hareket(sim, 1.0, pencere=pencere, head_pitch=-0.16, head_roll=0.10,
            dance_offsets=thriller_pozu(crouch=0.55))
    hareket(sim, 0.35, pencere=pencere)

    # 2) Zombi yuruyusu: kucuk ileri adimlar ve belirgin bas ritmi.
    print("2/5 - Zombi adimlari", flush=True)
    hareket(sim, 0.75, pencere=pencere, vx=0.085, head_yaw=-0.32, head_roll=0.12,
            dance_offsets=thriller_pozu(sway=1.0, crouch=0.65, left_knee=0.025))
    hareket(sim, 0.75, pencere=pencere, vx=0.085, head_yaw=0.32, head_roll=-0.12,
            dance_offsets=thriller_pozu(sway=-1.0, crouch=0.65, right_knee=0.025))
    hareket(sim, 0.75, pencere=pencere, vx=0.085, head_yaw=-0.32, head_roll=0.12,
            dance_offsets=thriller_pozu(sway=1.0, crouch=0.65, left_knee=0.025))
    hareket(sim, 0.75, pencere=pencere, vx=0.085, head_yaw=0.32, head_roll=-0.12,
            dance_offsets=thriller_pozu(sway=-1.0, crouch=0.65, right_knee=0.025))

    # 3) Thriller tarzi saga-sola shuffle.
    print("3/5 - Saga-sola shuffle", flush=True)
    hareket(sim, 0.65, pencere=pencere, vy=0.050, head_yaw=-0.38,
            dance_offsets=thriller_pozu(sway=1.0, crouch=0.45, left_knee=0.03))
    hareket(sim, 0.65, pencere=pencere, vy=-0.050, head_yaw=0.38,
            dance_offsets=thriller_pozu(sway=-1.0, crouch=0.45, right_knee=0.03))
    hareket(sim, 0.65, pencere=pencere, vy=0.050, head_yaw=-0.38,
            dance_offsets=thriller_pozu(sway=1.0, crouch=0.45, left_knee=0.03))
    hareket(sim, 0.65, pencere=pencere, vy=-0.050, head_yaw=0.38,
            dance_offsets=thriller_pozu(sway=-1.0, crouch=0.45, right_knee=0.03))

    # 4) Kontrollu donus ve geri cekilme.
    print("4/5 - Donus ve geri cekilme", flush=True)
    hareket(sim, 1.10, pencere=pencere, wz=0.55, head_yaw=-0.35,
            dance_offsets=thriller_pozu(crouch=0.35))
    hareket(sim, 0.85, pencere=pencere, vx=-0.075, head_pitch=0.12, head_roll=-0.12,
            dance_offsets=thriller_pozu(sway=-0.8, crouch=0.55))
    hareket(sim, 0.85, pencere=pencere, vx=-0.075, head_pitch=-0.12, head_roll=0.12,
            dance_offsets=thriller_pozu(sway=0.8, crouch=0.55))

    # 5) Final: bir an sabit kal ve bas hareketiyle bitir.
    print("5/5 - Final pozu", flush=True)
    hareket(sim, 0.55, pencere=pencere, head_yaw=-0.35, head_pitch=-0.10,
            dance_offsets=thriller_pozu(sway=-0.7, crouch=0.45))
    hareket(sim, 0.55, pencere=pencere, head_yaw=0.35, head_pitch=0.10,
            dance_offsets=thriller_pozu(sway=0.7, crouch=0.45))
    hareket(sim, 1.0, pencere=pencere, head_yaw=0.0, head_pitch=0.0,
            dance_offsets=thriller_pozu(crouch=0.25))
    sim.head_offsets = np.zeros(4)
    sim.dance_offsets = np.zeros(14)
    hareket(sim, 0.60, pencere=pencere, dance_offsets=np.zeros(14))
    print("Thriller koreografisi tamamlandi", flush=True)


def moonwalk(sim, pencere=None):
    """Moonwalk koreografisi; hata/kapatma durumunda da durumu temizler."""
    try:
        _moonwalk_icerik(sim, pencere)
    finally:
        _dans_durumunu_temizle(sim)


def _moonwalk_icerik(sim, pencere=None):
    """Microduck icin agirlik aktarmali, guvenli moonwalk uyarlamasi.

    Bu, insan moonwalk'unun birebir kopyasi degildir: mevcut yurume policy'si
    dengeyi korurken bir ayagi daha duz/sabit, digerini daha kirik tutarak
    ayak surume illuzyonu olusturur. Geri hiz bilerek dusuk tutulur ve hareket
    daha uzun bir koreografi olarak oynatilir.
    """
    print("Moonwalk koreografisi basliyor", flush=True)
    sim.straight_target_y = sim.pose()[1]
    sim.straight_target_yaw = sim.yaw_total
    if pencere is not None:
        sim.rota_gosterimi = RotaGosterimi(sim)
        sim.durum_paneli = DurumPaneli()
    hareket(sim, 1.0, pencere=pencere)

    # Hazirlik: dizleri hafif kir, baslangic pozunda sabitlen.
    hareket(
        sim, 1.2, pencere=pencere, head_pitch=-0.12, head_roll=0.06,
        dance_offsets=moonwalk_pozu(left_dragging=True, crouch=0.30, phase=0.0),
        offset_ramp=0.8,
    )

    # Ilerleme ekseni sadece geri yon. Her turda bir ayak sururken digeri
    # destek olur; sonra roller degisir. vy ve wz sifir tutulur.
    for tur in range(4):
        print(f"Moonwalk {tur + 1}/4", flush=True)
        if hasattr(sim, "durum_paneli"):
            sim.durum_paneli.faz = f"Kayma {tur + 1}/4"
            sim.durum_paneli.aktif_ayak = "Sol"
        # Sol ayak suruyor, sag ayak destekliyor. Offset, gait fazina gore
        # yumusak sekilde modulenir; ani eklem atlamasi olmaz.
        hareket(
            sim, 1.15, pencere=pencere, vx=-0.15, vy=0.0,
            head_pitch=-0.04, head_yaw=-0.20,
            offset_fn=lambda s: moonwalk_pozu(left_dragging=True, crouch=0.18, phase=_gait_phase(s)),
            offset_ramp=0.45,
        )
        # Kisa merkezlenme ve bas ritmi: ayni ayak rolu korunur, genlik dusurulur.
        hareket(
            sim, 0.35, pencere=pencere, vx=-0.10, vy=0.0,
            head_pitch=0.08, head_yaw=0.0,
            offset_fn=lambda s: moonwalk_pozu(left_dragging=True, crouch=0.16, phase=_gait_phase(s)),
            offset_ramp=0.20,
        )
        if hasattr(sim, "durum_paneli"):
            sim.durum_paneli.aktif_ayak = "Sag"
        # Sag ayak suruyor, sol ayak destekliyor.
        hareket(
            sim, 1.15, pencere=pencere, vx=-0.15, vy=0.0,
            head_pitch=-0.04, head_yaw=0.20,
            offset_fn=lambda s: moonwalk_pozu(left_dragging=False, crouch=0.18, phase=_gait_phase(s)),
            offset_ramp=0.45,
        )
        hareket(
            sim, 0.35, pencere=pencere, vx=-0.10, vy=0.0,
            head_pitch=0.08, head_yaw=0.0,
            offset_fn=lambda s: moonwalk_pozu(left_dragging=False, crouch=0.16, phase=_gait_phase(s)),
            offset_ramp=0.20,
        )

    # Final 1: dansin sonunda one egilme. Bu kez poz daha uzun tutulur ki
    # govde egimi izleyici tarafindan net gorulebilsin.
    print("Final - One egilme", flush=True)
    if hasattr(sim, "durum_paneli"):
        sim.durum_paneli.faz = "Final: One egilme"
        sim.durum_paneli.aktif_ayak = "Destek"
    # Egilme sirasinda ileri itme yok (vx=0.0): dengeyi sade tutar.
    hareket(
        sim, 0.9, pencere=pencere, vx=0.0,
        head_pitch=-0.14,
        dance_offsets=moonwalk_one_egilme(0.45), offset_ramp=0.8,
    )
    hareket(
        sim, 1.6, pencere=pencere, vx=0.0,
        head_pitch=-0.28,
        dance_offsets=moonwalk_one_egilme(1.0), offset_ramp=0.9,
    )
    # Toparlanma: eski surumde govde bu adimlarda one-arkaya sert salinip dusme siniri
    # civarina geliyordu (olculdu); rampalar uzatilarak yumusatildi.
    hareket(
        sim, 1.3, pencere=pencere, vx=0.0,
        head_pitch=-0.16,
        dance_offsets=moonwalk_one_egilme(0.50), offset_ramp=1.1,
    )
    # Selamdan once govdeyi notr pozisyona yumusak dondur.
    hareket(
        sim, 1.0, pencere=pencere, vx=0.0,
        head_pitch=-0.08,
        dance_offsets=moonwalk_one_egilme(0.15), offset_ramp=0.9,
    )

    # Final 2: govdeyi toparla ve kafayla selam ver.
    print("Final - Bas selami", flush=True)
    if hasattr(sim, "durum_paneli"):
        sim.durum_paneli.faz = "Final: Bas selami"
        sim.durum_paneli.aktif_ayak = "-"
    hareket(
        sim, 0.6, pencere=pencere, head_pitch=-0.06, head_yaw=0.0,
        dance_offsets=np.zeros(14), offset_ramp=0.4,
    )
    hareket(
        sim, 0.8, pencere=pencere, head_pitch=-0.28, head_yaw=-0.08,
        dance_offsets=np.zeros(14),
    )
    hareket(
        sim, 0.35, pencere=pencere, head_pitch=-0.30, head_yaw=-0.08,
        dance_offsets=np.zeros(14),
    )
    hareket(
        sim, 0.7, pencere=pencere, head_pitch=-0.05, head_yaw=0.0,
        dance_offsets=np.zeros(14), offset_ramp=0.4,
    )
    hareket(sim, 0.6, pencere=pencere, head_pitch=0.0,
            dance_offsets=np.zeros(14), offset_ramp=0.3)
    sim.head_offsets = np.zeros(4)
    sim.dance_offsets = np.zeros(14)
    sim.straight_target_y = None
    sim.straight_target_yaw = None
    print("Moonwalk koreografisi tamamlandi", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("playground")
    parser.add_argument("politika")
    parser.add_argument("--otomatik-kapat", action="store_true")
    parser.add_argument("--dans", choices=("moonwalk", "thriller"), default="moonwalk")
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    sim = DuckSim(args.playground, args.politika)
    if args.headless:
        (moonwalk if args.dans == "moonwalk" else thriller_dansi)(sim)
        print(sim.pose())
        return

    with mujoco.viewer.launch_passive(
        sim.mj.model, sim.mj.data,
        show_left_ui=False,
        show_right_ui=False,
    ) as pencere:
        # Referans goruntuye benzer yakin yan kadraj.
        pencere.cam.distance = 1.05
        pencere.cam.azimuth = 90
        pencere.cam.elevation = -8
        if args.dans == "moonwalk":
            moonwalk(sim, pencere)
        else:
            thriller_dansi(sim, pencere)

        if not args.otomatik_kapat:
            while pencere.is_running():
                with pencere.lock():
                    pencere.cam.lookat[:] = sim.mj.data.qpos[sim._qadr:sim._qadr + 3] + np.array([0.0, 0.0, 0.10])
                pencere.sync()
                time.sleep(0.05)


if __name__ == "__main__":
    main()
