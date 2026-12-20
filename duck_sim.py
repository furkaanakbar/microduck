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
"""
import sys
import numpy as np


class DuckSim:
    def __init__(self, playground_dir, onnx_path):
        sys.path.insert(0, playground_dir)
        from playground.open_duck_mini_v2.mujoco_infer import MjInfer

        base = f"{playground_dir}/playground/open_duck_mini_v2"
        self.mj = MjInfer(
            f"{base}/xmls/scene_flat_terrain.xml",
            f"{base}/data/polynomial_coefficients.pkl",
            onnx_path,
            False,  # standing=False -> yurume modu
        )
        import mujoco

        self._mujoco = mujoco
        m = self.mj
        self._qadr = m.model.jnt(m.floating_base_name).qposadr[0]
        self._yaw_prev = self._yaw()
        self.yaw_total = 0.0  # sarmasiz (unwrapped) toplam donus, radyan
        self._counter = 0
        self.head_joint_ids = {
            n: m.model.joint(n).qposadr[0]
            for n in ("neck_pitch", "head_pitch", "head_yaw", "head_roll")
        }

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

    # ---- adim -----------------------------------------------------------
    def step(self, vx=0.0, vy=0.0, wz=0.0, neck_pitch=0.0, head_pitch=0.0,
             head_yaw=0.0, head_roll=0.0, seconds=0.02):
        """Komutu `seconds` saniye boyunca uygular (politika 50 Hz -> 0.02 s'de bir)."""
        m = self.mj
        m.commands[:] = [vx, vy, wz, neck_pitch, head_pitch, head_yaw, head_roll]
        n = max(1, int(round(seconds / m.sim_dt)))
        for _ in range(n):
            self._mujoco.mj_step(m.model, m.data)
            self._counter += 1
            if self._counter % m.decimation == 0:
                self._policy_tick()
            yaw = self._yaw()
            d = (yaw - self._yaw_prev + np.pi) % (2 * np.pi) - np.pi
            self.yaw_total += d
            self._yaw_prev = yaw

    def _policy_tick(self):
        m = self.mj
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
        m.motor_targets = m.default_actuator + action * m.action_scale
        lim = m.max_motor_velocity * (m.sim_dt * m.decimation)
        m.motor_targets = np.clip(m.motor_targets, m.prev_motor_targets - lim, m.prev_motor_targets + lim)
        m.prev_motor_targets = m.motor_targets.copy()
        m.data.ctrl = m.motor_targets.copy()
        # Hazir politikalar bas komutlarini kendiliginden UYGULAMIYOR (olculdu).
        # Gercek robotun Runtime kodu (v2_rl_walk_mujoco.py) bas komutlarini politikanin
        # bas hedefine EKLER; ayni davranisi taklit etmek icin:
        # head_offsets = [neck_pitch, head_pitch, head_yaw, head_roll] (radyan, toplamsal)
        if self.head_offsets is not None:
            m.data.ctrl[5:9] = m.motor_targets[5:9] + np.asarray(self.head_offsets)

        if self.dance_offsets is not None:
            target = m.data.ctrl + np.asarray(self.dance_offsets)
            previous = self._dance_target
            if previous is not None:
                target = np.clip(target, previous - lim, previous + lim)
            ranges = m.model.actuator_ctrlrange
            m.data.ctrl[:] = np.clip(target, ranges[:, 0], ranges[:, 1])
            self._dance_target = m.data.ctrl.copy()
        else:
            self._dance_target = m.data.ctrl.copy()

    def policy_action(self, observation):
        return self.mj.policy.infer(observation)

    head_offsets = None
    dance_offsets = None
    _dance_target = None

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
