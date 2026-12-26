"""Denge kontrol sistemlerinin blok diyagramı (geniş adımlı ve doğal yürüyüşlü). Sayılar modelden okunur."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch

from deney import sessiz
from kontrolcu import BACAK, KAPI_AC, GelismisRobot

GRI, YENI, YENI_ZEMIN, YAZI, SOLUK = "#44566a", "#0f6cbd", "#e8f2fc", "#16232f", "#5d6b7a"


def ciz(yol, model=None):
    r = sessiz(GelismisRobot, *([model] if model else []))
    dogal = r.olu > 0
    m, mj = r.mj.model, r.mj
    adlar = mj.actuator_names
    assert len(adlar) == 14 and m.actuator_forcerange[0, 1] == 3.23
    n_goz = r.gozleyici.k[0][0].shape[1]
    ag = lambda a: "-".join(str(w.shape[0]) for w, _ in a.k)
    fizik, kontrol = round(1 / mj.sim_dt), round(1 / (mj.sim_dt * mj.decimation))
    fig, ax = plt.subplots(figsize=(16, 10.2))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 16), ylim=(0, 10.2))
    ax.axis("off")

    def kutu(x, y, w, h, baslik, satirlar, yeni=False, boy=10.6):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=.1", lw=2 if yeni else 1.2,
                                    ec=YENI if yeni else GRI, fc=YENI_ZEMIN if yeni else "white", zorder=2))
        ax.text(x + .18, y + h - .17, baslik, va="top", fontsize=12.5, fontweight="bold", color=YENI if yeni else YAZI, zorder=3)
        ax.text(x + .18, y + h - .55, "\n".join(satirlar), va="top", fontsize=boy, color=YAZI, linespacing=1.45, zorder=3)

    def ok(noktalar, yeni=False, etiket=None, yer=None):
        renk = YENI if yeni else GRI
        x, y = zip(*noktalar)
        ax.plot(x[:-1], y[:-1], color=renk, lw=2.2 if yeni else 1.6, zorder=1, solid_capstyle="round")
        ax.annotate("", noktalar[-1], noktalar[-2], zorder=4, arrowprops=dict(arrowstyle="-|>", color=renk, lw=2.2 if yeni else 1.6, shrinkA=0, shrinkB=0, mutation_scale=16))
        if etiket:
            ax.text(*yer, etiket, fontsize=9.6, color=renk, ha="center", va="center", fontweight="bold", zorder=5,
                    bbox=dict(fc="white", ec="none", pad=1.5))

    ax.text(.4, 9.78, "Microduck: normal yürüyüşü koruyan denge kontrolü" if dogal else "Microduck: geliştirilmiş denge kontrol sistemi", fontsize=20, fontweight="bold", color=YAZI, va="center")
    ax.add_patch(FancyBboxPatch((10.35, 9.62), .34, .26, boxstyle="round,pad=0,rounding_size=.05", ec=GRI, fc="white", lw=1.2))
    ax.text(10.82, 9.75, "orijinal sistem", va="center", fontsize=11, color=YAZI)
    ax.add_patch(FancyBboxPatch((12.7, 9.62), .34, .26, boxstyle="round,pad=0,rounding_size=.05", ec=YENI, fc=YENI_ZEMIN, lw=2))
    ax.text(13.17, 9.75, "bu çalışmada eklenen", va="center", fontsize=11, color=YENI, fontweight="bold")

    kutu(.4, 7.35, 3.1, 1.75, "Hareket komutu", ["ileri hız vx = 0,15 m/s", "yanal hız vy, dönme wz", "yürüyüş fazı (27 adım = 0,54 s)"])
    kutu(.4, 2.35, 3.1, 4.4, "Sensör ölçümleri", ["IMU jiroskop: 3 eksen (rad/s)", "IMU ivmeölçer: 3 eksen (m/s²)", "IMU yönelimi: yerçekimi yönü,", "  yön açısı", "14 eklem açısı", "14 eklem hızı", "sol / sağ ayak teması", "", f"Okuma: {kontrol} Hz"])
    kutu(4.5, 7.35, 4.0, 1.75, "Hazır ONNX yürüyüş politikası", ["101 girdi → 512-256-128 → 14 eylem", "dondurulmuş, değiştirilmedi", "normal yürüyüşü üretir"])
    kutu(4.5, 4.7, 4.0, 2.05, "1  Gözleyici ağ (itme algılama)", [f"{n_goz} girdi: son 0,16 s ölçüm geçmişi", f"ağ: {ag(r.gozleyici)}", "çıkış: dış kuvvet (ileri, sol) ve", "gövde hızı kestirimi"], True)
    kutu(4.5, 2.35, 4.0, 1.8, "2  Denge politikası (PPO)", [f"{n_goz + 4} girdi, ağ: {ag(r.aktor)}", f"çıkış: {len(BACAK)} bacak motoruna", "hedef açı düzeltmesi Δq"], True)
    if dogal:
        kutu(9.15, 2.35, 2.9, 1.8, "3  Ölü bölge", ["küçük düzeltme sıfırlanır:", f"|Δq| < {np.degrees(.25 * r.olu):.1f}° ise Δq = 0".replace(".", ","), "itme yokken düzeltmeyi azaltır"], True)
    if r.kapili:
        kutu(9.15, 3.35, 2.35, 2.3, "3  Kapı g", [f"kuvvet > {KAPI_AC:g} N: açılır", "1 s sakin: yumuşak", "kapanır", "0 ≤ g ≤ 1"], True)
    kutu(9.15, 7.0, 2.9, 2.1, "Motor hedefi", ["q* = q₀ + 0,25·a + g·Δq" if r.kapili else "q* = q₀ + 0,25·a + Δq", f"hedef hız sınırı {mj.max_motor_velocity:g} rad/s".replace(".", ","), "(iki robotta aynı)"])
    kutu(12.7, 4.95, 2.95, 4.15, "Konum servoları (14)", ["τ = kp·(q* − q) − sönüm·q̇", "kp = 13,37 N·m/rad", "|τ| ≤ 3,23 N·m", "", *(f"{a}" for a in ("left / right_hip_yaw", "left / right_hip_roll", "left / right_hip_pitch", "left / right_knee", "left / right_ankle", "neck_pitch, head_pitch", "head_yaw, head_roll"))], boy=10)
    kutu(12.7, 2.35, 2.95, 1.95, "MuJoCo fiziği", [f"{fizik} Hz, 2,11 kg", "zemin sürtünmesi 0,6", "dış kuvvet: 1 s"])

    ok([(3.5, 8.25), (4.5, 8.25)])
    ok([(2.6, 6.75), (2.6, 7.05), (4.0, 7.05), (4.0, 7.75), (4.5, 7.75)])
    ok([(3.5, 5.7), (4.5, 5.7)], True)
    ok([(4.0, 5.7), (4.0, 3.2), (4.5, 3.2)], True)
    ok([(6.5, 4.7), (6.5, 4.15)], True, "kestirim", (7.05, 4.43))
    ok([(8.5, 8.25), (9.15, 8.25)], etiket="a", yer=(8.82, 8.45))
    if r.kapili:
        ok([(8.5, 5.3), (9.15, 5.3)], True)
        ok([(8.5, 3.7), (9.15, 3.7)], True, "Δq", (8.82, 3.92))
        ok([(10.3, 5.65), (10.3, 7.0)], True, "g·Δq", (10.3, 6.3))
    elif dogal:
        ok([(8.5, 3.2), (9.15, 3.2)], True)
        ok([(10.6, 4.15), (10.6, 7.0)], True, "Δq", (10.6, 5.5))
    else:
        ok([(8.5, 3.2), (10.3, 3.2), (10.3, 7.0)], True, "Δq", (10.3, 5.0))
    ok([(12.05, 8.05), (12.7, 8.05)], etiket="q*", yer=(12.37, 8.27))
    ok([(14.15, 4.95), (14.15, 4.3)], etiket="τ", yer=(14.38, 4.63))
    ok([(14.15, 2.35), (14.15, 1.7), (1.95, 1.7), (1.95, 2.35)], etiket="kapalı çevrim geri besleme", yer=(8, 1.7))
    ax.text(.4, 1.05, "Fark yalnızca denetimdedir: robot modeli, motor kazancı, tork sınırı, hedef hız sınırı, kütle ve zemin iki robotta aynıdır.\n"
            "PPO yalnızca eğitimde kullanıldı; çalışırken ağların ağırlıkları sabittir."
            + (" Ayak açıklığı, ayak kaldırma, temas düzeni ve eklem açıları eğitimde kısıt ve cezayla korundu." if dogal else ""), fontsize=11, color=SOLUK, va="center", linespacing=1.5)
    yol.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(yol, dpi=150, facecolor="white")
    fig.savefig(yol.with_suffix(".pdf"), facecolor="white")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cikti", type=Path, default=Path(__file__).resolve().parents[1] / "belgeler/diyagram/Denge_Kontrol_Diyagrami.png")
    p.add_argument("--model", type=Path)
    a = p.parse_args()
    ciz(a.cikti, a.model)
