"""duck_sim.py - Open Duck Mini v2 icin goruntusuz (headless) simulasyon yardimcisi.

Hazir ONNX yurume politikasini MuJoCo'da calistirir ve BETIKLE komut vermeyi saglar.
Durum makinesi/PD denetleyici bu sinifin `step()` fonksiyonuna (vx, vy, wz) verir.

Kullanim:
    python duck_sim.py <Open_Duck_Playground_klasoru> <politika.onnx>

Komutlar (politikanin egitildigi araliklar):
    vx : ileri/geri hiz      [-0.15, 0.15]  (m/s cinsinden komut)
    vy : yana hiz            [-0.20, 0.20]
    wz : donme hizi          [-1.0, 1.0]
    neck_pitch, head_pitch, head_yaw, head_roll : bas komutlari (varsayilan 0)

Dans offsetleri (dance_offsets / head_offsets):
    Politikanin motor hedeflerinin USTUNE eklenen radyan cinsinden kucuk sapmalar.
    - Her politika adiminda OFSET_HIZ / BAS_HIZ ile hiz sinirlanir (ani sicrama yok).
    - `guvenlik` aciksa govde egimi / gyro / yukseklik esigi asilinca offsetler
      dance_scale ile hizla sifira cekilir, robot sakinlesince geri acilir.
    - Politika offseti gozlemde GORMEZ; bozucu gibi algilar. Genlikleri kucuk tut.

Itme (disaridan kuvvet):
    sim.itme_baslat(kuvvet_N, yon_dunya, sure_s)       dunya ekseninde
    sim.itme_baslat_yerel(kuvvet_N, (x, y), sure_s)    robotun yonune gore (x ileri, y sol)

Istege bagli denge destegi (varsayilan KAPALI): denge_kp / denge_kd > 0 yapilirsa
ayak bilegi (pitch) ve kalca roll'una gyro + egim geri beslemesi eklenir.
(Simulasyonda bu geri besleme yan itmeyi iyilestirmedi; deneysel.)

Itme korumasi (varsayilan KAPALI): itme_koruma=True ise IMU (gyro, egim, ivme)
beklenmedik bir itme algilayinca politika ciktisi kisa surede sifira cekilir ve robot
sabit home pozunda durur; itme bitip robot sakinlesince politika yumusakca geri gelir.
Sabit home pozu yan itmeye politikadan daha dayanikli (simulasyonda olculdu).
"""
import sys
import numpy as np


class DuckSim:
    # Offset degisim hizi sinirlari (rad/s). Politikanin 5.24 rad/s sinirindan dusuk.
    OFSET_HIZ = 2.5   # bacak / govde offsetleri
    BAS_HIZ = 2.0     # bas offsetleri (indeks 5:9)

    def __init__(self, playground_dir, onnx_path, standing=False):
        sys.path.insert(0, playground_dir)
        from playground.open_duck_mini_v2.mujoco_infer import MjInfer

        base = f"{playground_dir}/playground/open_duck_mini_v2"
        self.mj = MjInfer(
            f"{base}/xmls/scene_flat_terrain.xml",
            f"{base}/data/polynomial_coefficients.pkl",
            onnx_path,
            bool(standing),  # False -> yurume modu (varsayilan)
        )
        import mujoco

        self._mujoco = mujoco
        m = self.mj
        nu = m.model.nu
        self._qadr = m.model.jnt(m.floating_base_name).qposadr[0]
        jid = m.model.joint(m.floating_base_name).id
        self._dofadr = m.model.jnt_dofadr[jid]
        self._govde_id = int(m.model.jnt_bodyid[jid])
        self._yaw_prev = self._yaw()
        self.yaw_total = 0.0  # sarmasiz (unwrapped) toplam donus, radyan
        self._counter = 0
        self.head_joint_ids = {
            n: m.model.joint(n).qposadr[0]
            for n in ("neck_pitch", "head_pitch", "head_yaw", "head_roll")
        }

        # --- dans offsetleri -------------------------------------------------
        # Koreografi artigi (aktuator sirasinda 14 deger); politika dengeyi korur.
        self._dance_offsets = None
        self.head_offsets = None
        self.dance_scale = 1.0           # guvenlik denetleyicisi bunu 0..1 arasi surer
        dt = m.sim_dt * m.decimation
        self._ofs_etkin = np.zeros(nu)   # fiilen uygulanan (hiz sinirli) offset
        self._ofs_lim = np.full(nu, self.OFSET_HIZ * dt)
        self._ofs_lim[5:9] = self.BAS_HIZ * dt
        self._ctrl_lo = m.model.actuator_ctrlrange[:, 0].copy()
        self._ctrl_hi = m.model.actuator_ctrlrange[:, 1].copy()

        # --- guvenlik denetleyicisi -------------------------------------------
        self.guvenlik = True
        self.guvenlik_egim_deg = 20.0    # govde z-ekseni dikeyden sapma esigi
        self.guvenlik_gyro = 5.0         # rad/s, gyro buyuklugu esigi
        self.guvenlik_z_min = 0.12       # m, govde yuksekligi alt esigi
        self.guvenlik_sondurme_s = 0.15  # offset 1 -> 0 suresi
        self.guvenlik_bekleme_s = 0.8    # sakin kalma suresi (tekrar acmadan once)
        self.guvenlik_acilma_s = 0.6     # offset 0 -> 1 suresi
        self.guvenlik_tetik_sayisi = 0
        self._tehlike = False
        self._sakin_s = 99.0

        # --- istege bagli denge destegi (varsayilan kapali) -------------------
        self.denge_kp = 0.0              # rad/rad (egim -> ayak bilegi / kalca roll)
        self.denge_kd = 0.0              # rad/(rad/s) (gyro -> ...)
        self.denge_isaret_pitch = 1.0
        self.denge_isaret_roll = 1.0
        self.denge_maks = 0.12           # rad, toplam duzeltme siniri

        # --- itme korumasi (IMU ile politika sondurme; varsayilan kapali) -------
        self.itme_koruma = False
        self.koruma_egim_esik = 2.5      # derece: egimin EMA tabanindan sapmasi
        self.koruma_gyro_esik = 0.4      # rad/s
        self.koruma_ivme_esik = 0.6      # m/s^2: yatay ivmenin EMA tabanindan sapmasi
        self.koruma_min_s = 1.5          # tetikten sonra en az bu kadar sabit dur
        self.koruma_sakin_egim = 3.0     # derece: devam icin egim bu degerin altinda
        self.koruma_sakin_gyro = 0.25    # rad/s
        self.koruma_sakin_s = 0.4        # sakin kalma suresi
        self.koruma_sondurme_s = 0.30    # politika 1 -> 0 (0.1 s olursa mu<0.6 zeminde kayip dusuyor)
        self.koruma_acilma_s = 0.6       # politika 0 -> 1
        self.koruma_taban_kazanc = 0.0   # korumada politikadan kalan pay (0 = tam sabit poz)
        self.koruma_sayisi = 0
        self.politika_kazanci = 1.0
        self._koruma_aktif = False
        self._koruma_t0 = 0.0
        self._koruma_sakin = 0.0
        self._ema = None

        # --- itme ---------------------------------------------------------------
        self._itme_istek = None          # (vektor_N, sure_s); baska is parcacigindan guvenli
        self._itme_vec = np.zeros(3)
        self._itme_kalan = 0.0
        self._itme_impuls = 0.0
        self._itme_bitis = -1e9
        self.itme_son = (0.0, 0.0)       # son itmenin (kuvvet N, sure s)
        self.itme_komut_sustur = False   # itme sirasinda ve sonrasinda vx/vy/wz = 0
        self.itme_sustur_sonrasi_s = 0.5
        self.adim_kancalari = []         # her step() sonunda cagrilir: kanca(sim)

    # ---- dans offseti (sekil dogrulamasi atama aninda) -------------------------
    @property
    def dance_offsets(self):
        return self._dance_offsets

    @dance_offsets.setter
    def dance_offsets(self, deger):
        if deger is None:
            self._dance_offsets = None
            return
        a = np.asarray(deger, dtype=float)
        nu = self.mj.model.nu
        if a.shape != (nu,):
            raise ValueError(f"dance_offsets {a.shape} must match controls {(nu,)}")
        self._dance_offsets = a.copy()

    # ---- olcumler -------------------------------------------------------
    def _yaw(self):
        w, x, y, z = self.mj.data.qpos[self._qadr + 3 : self._qadr + 7]
        return np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))

    @property
    def time(self):
        return self.mj.data.time

    def pose(self):
        """(x, y, z, yaw_total) -> metre, metre, metre, radyan"""
        p = self.mj.data.qpos[self._qadr : self._qadr + 3]
        return float(p[0]), float(p[1]), float(p[2]), float(self.yaw_total)

    def head(self):
        q = self.mj.data.qpos
        return {k: float(q[i]) for k, i in self.head_joint_ids.items()}

    def olcum(self):
        """Govde durumu: roll, pitch, egim (dikeyden sapma) derece; gyro (rad/s)."""
        d = self.mj.data
        w, x, y, z = d.qpos[self._qadr + 3 : self._qadr + 7]
        pitch = np.degrees(np.arcsin(np.clip(2 * (w * y - z * x), -1.0, 1.0)))
        roll = np.degrees(np.arctan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)))
        egim = np.degrees(np.arccos(np.clip(1 - 2 * (x * x + y * y), -1.0, 1.0)))
        gx, gy, gz = d.qvel[self._dofadr + 3 : self._dofadr + 6]  # govde ekseninde
        return dict(roll=float(roll), pitch=float(pitch), egim=float(egim),
                    gyro=float(np.sqrt(gx * gx + gy * gy + gz * gz)),
                    gyro_x=float(gx), gyro_y=float(gy), z=float(d.qpos[self._qadr + 2]))

    def _geom_id(self, ad):
        return self._mujoco.mj_name2id(self.mj.model, self._mujoco.mjtObj.mjOBJ_GEOM, ad)

    def ayak_temas(self):
        """(sol, sag) ayak zeminle temasta mi."""
        if not hasattr(self, "_ayak_geom"):
            self._ayak_geom = (self._geom_id("left_foot_bottom_tpu"),
                               self._geom_id("right_foot_bottom_tpu"),
                               self._geom_id("floor"))
        gl, gr, fl = self._ayak_geom
        sol = sag = False
        d = self.mj.data
        for c in d.contact[: d.ncon]:
            pair = (c.geom1, c.geom2)
            if fl in pair:
                sol = sol or gl in pair
                sag = sag or gr in pair
        return sol, sag

    @property
    def guvenlik_durum(self):
        if not self.guvenlik:
            return "KAPALI"
        if self._tehlike:
            return "OFSET AZALTILDI"
        if self.dance_scale < 0.999:
            return "TOPARLANIYOR"
        return "NORMAL"

    # ---- itme -----------------------------------------------------------
    @property
    def itme_aktif(self):
        return self._itme_kalan > 1e-9 or self._itme_istek is not None

    @property
    def itme_impuls(self):
        """Son itmede o ana kadar uygulanan impuls (N*s)."""
        return self._itme_impuls

    @property
    def itme_bitis_zamani(self):
        return self._itme_bitis

    def itme_baslat(self, kuvvet, yon_dunya, sure=1.0):
        """Govdeye `sure` saniye boyunca dunya ekseninde sabit kuvvet uygular (N)."""
        v = np.zeros(3)
        y = np.asarray(yon_dunya, dtype=float).ravel()
        v[: min(3, y.size)] = y[:3]
        n = np.linalg.norm(v)
        v = v / n if n > 0 else v
        self._itme_istek = (float(kuvvet) * v, float(sure))

    def itme_baslat_yerel(self, kuvvet, yerel_yon, sure=1.0):
        """Robotun o anki yonune gore itme: yerel_yon=(x ileri, y sol)."""
        yaw = self._yaw()
        c, s = np.cos(yaw), np.sin(yaw)
        lx, ly = float(yerel_yon[0]), float(yerel_yon[1])
        self.itme_baslat(kuvvet, (c * lx - s * ly, s * lx + c * ly, 0.0), sure)

    def _itme_guncelle(self):
        d = self.mj.data
        if self._itme_istek is not None:
            self._itme_vec, self._itme_kalan = self._itme_istek
            self._itme_istek = None
            self._itme_impuls = 0.0
            self.itme_son = (float(np.linalg.norm(self._itme_vec)), float(self._itme_kalan))
        if self._itme_kalan > 1e-9:
            d.xfrc_applied[self._govde_id, :3] = self._itme_vec
            self._itme_impuls += float(np.linalg.norm(self._itme_vec)) * self.mj.sim_dt
            self._itme_kalan -= self.mj.sim_dt
            if self._itme_kalan <= 1e-9:
                self._itme_kalan = 0.0
                d.xfrc_applied[self._govde_id, :3] = 0.0
                self._itme_bitis = d.time
        # Itme yokken xfrc_applied'a dokunulmaz: deneyler (kalkma, rota, IMU,
        # toparlanma) govdeye kendi dis kuvvetlerini dogrudan yaziyor.

    # ---- adim -----------------------------------------------------------
    def step(self, vx=0.0, vy=0.0, wz=0.0, neck_pitch=0.0, head_pitch=0.0,
             head_yaw=0.0, head_roll=0.0, seconds=0.02):
        """Komutu `seconds` saniye boyunca uygular (politika 50 Hz -> 0.02 s'de bir)."""
        m = self.mj
        if self.itme_komut_sustur and (
            self.itme_aktif or self.time - self._itme_bitis < self.itme_sustur_sonrasi_s
        ):
            vx = vy = wz = 0.0
        m.commands[:] = [vx, vy, wz, neck_pitch, head_pitch, head_yaw, head_roll]
        n = max(1, int(round(seconds / m.sim_dt)))
        for _ in range(n):
            self._itme_guncelle()
            self._mujoco.mj_step(m.model, m.data)
            self._counter += 1
            if self._counter % m.decimation == 0:
                self._policy_tick()
            yaw = self._yaw()
            d = (yaw - self._yaw_prev + np.pi) % (2 * np.pi) - np.pi
            self.yaw_total += d
            self._yaw_prev = yaw
        for kanca in self.adim_kancalari:
            kanca(self)

    def _policy_tick(self):
        m = self.mj
        if not m.standing:
            m.imitation_i = (m.imitation_i + m.phase_frequency_factor) % m.PRM.nb_steps_in_period
            ph = m.imitation_i / m.PRM.nb_steps_in_period * 2 * np.pi
            m.imitation_phase = np.array([np.cos(ph), np.sin(ph)])
        # Upstream applies calibration in place on its MuJoCo sensor view.
        # Preserve the calibrated inference input and keep raw logging intact.
        accelerometer = m.get_accelerometer(m.data)
        raw_acceleration = accelerometer.copy()
        try:
            obs = m.get_obs(m.data, m.commands)
        finally:
            accelerometer[:] = raw_acceleration
        action = self.policy_action(obs)
        m.last_last_last_action = m.last_last_action.copy()
        m.last_last_action = m.last_action.copy()
        m.last_action = action.copy()
        self._koruma_guncelle(m.sim_dt * m.decimation)
        m.motor_targets = m.default_actuator + action * m.action_scale * self.politika_kazanci
        lim = m.max_motor_velocity * (m.sim_dt * m.decimation)
        m.motor_targets = np.clip(m.motor_targets, m.prev_motor_targets - lim, m.prev_motor_targets + lim)
        m.prev_motor_targets = m.motor_targets.copy()
        m.data.ctrl = m.motor_targets.copy()
        self._ofset_uygula()

    def policy_action(self, observation):
        """Politika cikisi; deneyler (aynalama, PPO) bu kancayi ezer."""
        return self.mj.policy.infer(observation)

    # ---- IMU ile itme korumasi --------------------------------------------
    def _imu_ivme_xy(self):
        m = self.mj
        a = m.data.sensordata[m.accelerometer_addr : m.accelerometer_addr + 3]
        return np.array([a[0], a[1]], dtype=float)

    def _koruma_guncelle(self, dt):
        if not self.itme_koruma:
            self.politika_kazanci = 1.0
            self._koruma_aktif = False
            return
        o = self.olcum()
        ivme = self._imu_ivme_xy()
        t = self.time
        if self._ema is None:
            self._ema = (o["egim"], ivme.copy())
        ema_egim, ema_ivme = self._ema
        if not self._koruma_aktif:
            sapma_egim = o["egim"] - ema_egim
            sapma_ivme = float(np.linalg.norm(ivme - ema_ivme))
            if (sapma_egim > self.koruma_egim_esik or o["gyro"] > self.koruma_gyro_esik
                    or sapma_ivme > self.koruma_ivme_esik):
                self._koruma_aktif = True
                self._koruma_t0 = t
                self._koruma_sakin = 0.0
                self.koruma_sayisi += 1
            else:
                k = min(1.0, dt / 1.5)   # taban yalniz normal calisirken guncellenir
                self._ema = (ema_egim + k * (o["egim"] - ema_egim), ema_ivme + k * (ivme - ema_ivme))
        else:
            sakin = o["gyro"] < self.koruma_sakin_gyro and o["egim"] < self.koruma_sakin_egim
            self._koruma_sakin = self._koruma_sakin + dt if sakin else 0.0
            if t - self._koruma_t0 >= self.koruma_min_s and self._koruma_sakin >= self.koruma_sakin_s:
                self._koruma_aktif = False
                self._ema = (o["egim"], ivme.copy())
        if self._koruma_aktif:
            self.politika_kazanci = max(self.koruma_taban_kazanc, self.politika_kazanci - dt / self.koruma_sondurme_s)
        else:
            self.politika_kazanci = min(1.0, self.politika_kazanci + dt / self.koruma_acilma_s)

    # ---- offset / guvenlik / denge --------------------------------------
    def _guvenlik_guncelle(self, dt):
        if not self.guvenlik:
            self._tehlike = False
            self.dance_scale = 1.0
            return
        o = self.olcum()
        tehlike = (o["egim"] > self.guvenlik_egim_deg or o["gyro"] > self.guvenlik_gyro
                   or o["z"] < self.guvenlik_z_min or self._koruma_aktif)
        if tehlike and not self._tehlike:
            self.guvenlik_tetik_sayisi += 1
        self._tehlike = tehlike
        if tehlike:
            self._sakin_s = 0.0
            self.dance_scale = max(0.0, self.dance_scale - dt / self.guvenlik_sondurme_s)
        else:
            self._sakin_s += dt
            if self._sakin_s > self.guvenlik_bekleme_s:
                self.dance_scale = min(1.0, self.dance_scale + dt / self.guvenlik_acilma_s)

    def _denge_duzeltmesi(self):
        """Gyro + egim geri beslemesi (kp=kd=0 ise sifir)."""
        duz = np.zeros(self.mj.model.nu)
        if self.denge_kp == 0.0 and self.denge_kd == 0.0:
            return duz
        o = self.olcum()
        pitch, roll = np.radians(o["pitch"]), np.radians(o["roll"])
        a = self.denge_isaret_pitch * (self.denge_kp * pitch + self.denge_kd * o["gyro_y"])
        r = self.denge_isaret_roll * (self.denge_kp * roll + self.denge_kd * o["gyro_x"])
        a = float(np.clip(a, -self.denge_maks, self.denge_maks))
        r = float(np.clip(r, -self.denge_maks, self.denge_maks))
        duz[4] = duz[13] = a   # ayak bilekleri ayni isaretle ayni yone etkir
        duz[1] = duz[10] = r   # kalca roll: ayni isaret = govde yanal kayar
        return duz

    def _ofset_uygula(self):
        m = self.mj
        dt = m.sim_dt * m.decimation
        self._guvenlik_guncelle(dt)
        hedef = np.zeros(m.model.nu)
        if self._dance_offsets is not None:
            hedef += self._dance_offsets
        if self.head_offsets is not None:
            hedef[5:9] += np.asarray(self.head_offsets, dtype=float)
        hedef *= self.dance_scale
        hedef += self._denge_duzeltmesi()
        # Offset degisimi hiz sinirli: anlik hedef atlamalari politikayi sarsmaz.
        self._ofs_etkin += np.clip(hedef - self._ofs_etkin, -self._ofs_lim, self._ofs_lim)
        if np.any(self._ofs_etkin):
            m.data.ctrl[:] = np.clip(m.motor_targets + self._ofs_etkin, self._ctrl_lo, self._ctrl_hi)

    def sifirla(self):
        """Robotu baslangic (home) pozuna ve politika durumunu sifira dondurur."""
        m = self.mj
        mj = self._mujoco
        mj.mj_resetDataKeyframe(m.model, m.data, m.model.keyframe("home").id)
        m.data.ctrl[:] = m.default_actuator
        m.data.xfrc_applied[:] = 0.0
        mj.mj_forward(m.model, m.data)
        m.last_action = np.zeros(m.num_dofs)
        m.last_last_action = np.zeros(m.num_dofs)
        m.last_last_last_action = np.zeros(m.num_dofs)
        m.motor_targets = m.default_actuator.copy()
        m.prev_motor_targets = m.default_actuator.copy()
        m.commands[:] = [0.0] * 7
        m.imitation_i = 0
        m.imitation_phase = np.array([0, 0])
        self._counter = 0
        self._yaw_prev = self._yaw()
        self.yaw_total = 0.0
        self._dance_offsets = None
        self.head_offsets = None
        self.dance_scale = 1.0
        self._ofs_etkin[:] = 0.0
        self._tehlike = False
        self._sakin_s = 99.0
        self.guvenlik_tetik_sayisi = 0
        self.koruma_sayisi = 0
        self.politika_kazanci = 1.0
        self._koruma_aktif = False
        self._ema = None
        self._itme_istek = None
        self._itme_vec = np.zeros(3)
        self._itme_kalan = 0.0
        self._itme_impuls = 0.0
        self._itme_bitis = -1e9

    def run(self, seconds, **cmd):
        t_end = self.time + seconds
        while self.time < t_end - 1e-9:
            self.step(**cmd)


def demo(playground_dir, onnx_path):
    sim = DuckSim(playground_dir, onnx_path)
    plan = [
        ("ileri",   dict(vx=0.15), 10),
        ("sola don", dict(wz=1.0), 10),
        ("saga don", dict(wz=-1.0), 10),
        ("dur",     dict(), 5),
    ]
    print(f"{'asama':10s} {'x':>7s} {'y':>7s} {'z':>6s} {'yaw(derece)':>12s}")
    for name, cmd, sec in plan:
        sim.run(sec, **cmd)
        x, y, z, yaw = sim.pose()
        print(f"{name:10s} {x:7.2f} {y:7.2f} {z:6.3f} {np.degrees(yaw):12.0f}")


if __name__ == "__main__":
    demo(sys.argv[1], sys.argv[2])
