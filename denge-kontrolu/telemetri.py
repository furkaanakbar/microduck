"""Koşu sırasında ölçülen büyüklükler. Değerlerin tamamı MuJoCo durumundan okunur."""
import mujoco
import numpy as np

from deney import DT, ITME, ON_YURUYUS, kararli
from yuruyus import eksen


ALGI_ESIGI, ALGI_ADIM = .7, 3   # kestirim 0,7 N'yi art arda 3 ölçümde (60 ms) aşarsa itme algılandı sayılır


def itme_algilandi(kestirimler):
    """Yalnızca gösterim ve ölçüm içindir; denge katmanı bu karardan bağımsız, sürekli çalışır."""
    son = np.asarray(kestirimler[-ALGI_ADIM:])
    return len(son) == ALGI_ADIM and bool((np.hypot(son[:, 0], son[:, 1]) > ALGI_ESIGI).all())


def destek_poligonu(sim, eksen):
    """Yerdeki temas noktalarının dışbükey örtüsü (ileri, sol) ve düşey temas kuvvetleri."""
    m, d = sim.mj.model, sim.mj.data
    zemin = m.geom("floor").id
    p = np.array([eksen @ c.pos for c in d.contact if zemin in (c.geom1, c.geom2)]).reshape(-1, 2)
    if len(p) < 3:
        return p
    sira = p[np.lexsort((p[:, 1], p[:, 0]))]

    def yarim(q):
        h = []
        for r in q:
            while len(h) > 1 and np.cross([*(h[-1] - h[-2]), 0], [*(r - h[-2]), 0])[2] <= 0:
                h.pop()
            h.append(r)
        return h[:-1]
    return np.array(yarim(sira) + yarim(sira[::-1]))


def poligon_payi(nokta, p):
    """Noktanın poligon kenarına işaretli uzaklığı (m); içeride artı, dışarıda eksi."""
    if len(p) < 3:
        return -float(np.linalg.norm(p - nokta, axis=1).min()) if len(p) else np.nan
    a, b = p, np.roll(p, -1, 0)
    e = b - a
    u = np.clip(((nokta - a) * e).sum(1) / (e ** 2).sum(1).clip(1e-12), 0, 1)
    uz = np.linalg.norm(a + u[:, None] * e - nokta, axis=1).min()
    ic = (e[:, 0] * (nokta - a)[:, 1] - e[:, 1] * (nokta - a)[:, 0] >= 0).all()
    return float(uz if ic else -uz)


class Telemetri:
    def __init__(self, kosu):
        self.k, self.satirlar, self.kestirimler = kosu, [], []
        self.motorlar = kosu.sim.mj.actuator_names
        m = kosu.sim.mj.model
        self.qa = m.jnt_qposadr[m.actuator_trnid[:, 0]]
        self.ayak = [m.geom(f"{s}_foot_bottom_tpu").id for s in ("left", "right")]
        self.toparlanma = None       # itme sonundan kararlı yürüyüşe dönüşe kadar geçen süre (s)
        self.va = m.jnt_dofadr[m.actuator_trnid[:, 0]]

    def oku(self):
        k, sim = self.k, self.k.sim
        m, d = sim.mj.model, sim.mj.data
        o = sim.olcum()
        mujoco.mj_subtreeVel(m, d)
        km, kv = d.subtree_com[1].copy(), d.subtree_linvel[1].copy()
        yn = k.eksen @ km + k.eksen @ kv * np.sqrt(max(km[2], .05) / 9.81)
        pol = destek_poligonu(sim, k.eksen)
        temas = sim.mj.get_feet_contacts(d)
        hiz = k.eksen @ d.qvel[k.kok:k.kok + 3]
        konum = k.eksen @ (d.xpos[sim.govde] - k.k0)
        duz = getattr(sim, "duzeltme", np.zeros(14))
        kes = getattr(sim, "kestirim", np.full(4, np.nan))
        self.kestirimler.append(kes[:2].copy())
        (_, e), (sol, sag) = eksen(d, sim.govde), (d.geom_xpos[g] for g in self.ayak)
        self.yan, self.orta = np.r_[e, 0.], (sol + sag) / 2     # açıklık çizgisi için
        r = dict(aciklik_cm=float(100 * (e @ (sol[:2] - sag[:2]))), etkinlik_deg=float(np.degrees(np.abs(duz).max())),
                 t=round(k.t, 4), F=float(np.linalg.norm(k.aktif_F)), roll=o["roll"], pitch=o["pitch"],
                 yaw=float(np.degrees(sim.yaw_total - k.yaw0)), egim=o["egim"],
                 **{f"gyro_{a}": float(v) for a, v in zip("xyz", d.sensor("gyro").data)},
                 **{f"ivme_{a}": float(v) for a, v in zip("xyz", d.sensor("accelerometer").data)},
                 acisal_hiz=float(np.linalg.norm(d.sensor("gyro").data)),
                 hiz_ileri=float(hiz[0]), hiz_yanal=float(hiz[1]), konum_ileri=float(konum[0]),
                 sapma_yanal=float(konum[1]), govde_z=o["z"], km_z=float(km[2]),
                 sol_temas=int(temas[0]), sag_temas=int(temas[1]), faz=int(sim.mj.imitation_i),
                 yakalama_payi_m=poligon_payi(yn, pol),
                 algi=int(itme_algilandi(self.kestirimler)),
                 kestirilen_F_ileri=float(kes[0]), kestirilen_F_sol=float(kes[1]))
        for i, ad in enumerate(self.motorlar):
            r |= {f"{ad}_hedef": float(d.ctrl[i]), f"{ad}_aci": float(d.qpos[self.qa[i]]),
                  f"{ad}_hiz": float(d.qvel[self.va[i]]), f"{ad}_tork": float(d.actuator_force[i]),
                  f"{ad}_duzeltme": float(duz[i])}
        self.satirlar.append(r)
        r["durum"] = self.durum(r)
        # Son 1 s kararlıysa toparlanma o pencerenin sonunda tamamlanmıştır; bozulursa yeniden ölçülür.
        w = np.asarray(k.olcum[-50:])
        if k.dustu or k.kuvvet == 0 or r["t"] < ITME + 1 - 1e-6 or not kararli(w, k.vx):
            self.toparlanma = None
        elif self.toparlanma is None:
            self.toparlanma = r["t"] - ITME
        r["hiz_ort"] = float(np.mean([x["hiz_ileri"] for x in self.satirlar[-27:]]))
        return r

    def durum(self, r):
        """Durum etiketi yalnızca ölçümlerden türetilir."""
        k = self.k
        if k.dustu:
            return "DÜŞTÜ"
        w = np.asarray(k.olcum[-50:])
        sakin = len(w) == 50 and k.t > k.n1 * DT - ON_YURUYUS and kararli(w, k.vx)
        if hasattr(k.sim, "kestirim"):
            # Gözleyicinin kestirdiği kuvvet eşiği aşınca itme "algılandı" sayılır (0,2 s tutulur).
            son = [x["algi"] for x in self.satirlar]
            if any(son[-10:]):
                ilk = max((i for i in range(len(son)) if not any(son[max(0, i - 9):i + 1])), default=-1) + 1
                return "DIŞ KUVVET ALGILANDI" if len(son) - ilk <= 12 else "DENGE KONTROLÜ AKTİF"
        elif r["F"] > 0:
            return "DENGE BOZULUYOR" if r["egim"] > 15 else "DIŞ KUVVET ETKİSİNDE"
        if k.i <= k.n0 or k.kuvvet == 0:
            return "NORMAL YÜRÜYÜŞ"
        if r["F"] > 0:      # itme başladı, gözleyici henüz fark etmedi
            return "DIŞ KUVVET ETKİSİNDE"
        return "KARARLI YÜRÜYÜŞE DÖNDÜ" if sakin else "TOPARLANIYOR" if r["egim"] <= 15 else "DENGE BOZULUYOR"
