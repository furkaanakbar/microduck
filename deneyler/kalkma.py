"""Fizik temas modeli ve eklem hedefleriyle deneysel ayağa kalkma."""
import argparse
import csv
from itertools import product
import json
from pathlib import Path

import mujoco
import numpy as np

from toparlanma import DIRECTIONS, DT, ROOT, Toparlanma
from microduck_4N_toparlanma import DURUM

OUT = ROOT / "sonuclar" / "kalkma-rota"
SCENE = (Path.home() / "Open_Duck_Playground" / "playground" /
         "open_duck_mini_v2" / "xmls" / "scene_flat_terrain.xml")
HULLS = {"body_front", "body_back", "body_middle_bottom", "body_middle_top",
         "trunk_bottom", "trunk_top", "left_cache", "right_cache", "head",
         "head_bot_sheet"}
SEGMENT = .36
INIT_PHASES = (0., .04, .10, .14, .16, .24, .28, .36, .40)
TEST_PHASES = (.06, .20, .32, .44)
ARTIFACT = "kalkma_hedefleri.json"


def write_rows(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def hull_model():
    spec = mujoco.MjSpec.from_file(str(SCENE))
    # New collision bit connects the existing visual shells only to the floor.
    spec.geom("floor").conaffinity |= 2
    for index, geom in enumerate(spec.geoms):
        if geom.meshname in HULLS and not geom.contype and not geom.conaffinity:
            geom.name = f"kalkma_kabuk_{index}_{geom.meshname}"
            geom.contype = 2
    return spec.compile()


class RecoveryDuck(Toparlanma):
    def __init__(self, variant="kabuk"):
        super().__init__()
        if variant == "kabuk":
            startup = self.kaydet()[0]
            self.mj.model = hull_model()
            self.mj.data = mujoco.MjData(self.mj.model)
            mujoco.mj_setState(self.mj.model, self.mj.data, startup, DURUM)
            mujoco.mj_forward(self.mj.model, self.mj.data)
        self.model, self.data = self.mj.model, self.mj.data
        self.names = self.mj.actuator_names
        self.qid = self.model.jnt_qposadr[self.model.actuator_trnid[:, 0]]
        self.nominal = self.model.key_ctrl[0].copy()
        self.limit = self.mj.max_motor_velocity * DT
        self.steps_per_target = round(DT / self.model.opt.timestep)
        self.floor = self.model.geom("floor").id
        self.soles = {foot[0] for foot in self.ayaklar}
        self.shell_ids = set(np.flatnonzero(self.model.geom_contype == 2))
        self.initial = self.kaydet()

    def sense(self):
        up = self.data.sensor("upvector").data
        return (float(self.data.qpos[self._qadr + 2]),
                float(np.degrees(np.arccos(np.clip(up[2], -1, 1)))),
                float(np.linalg.norm(self.data.sensor("gyro").data)))

    def contact(self):
        shell = soles = 0
        for contact in self.data.contact:
            a, b = contact.geom
            if self.floor not in (a, b):
                continue
            other = b if a == self.floor else a
            shell += other in self.shell_ids
            soles += other in self.soles
        return shell, soles

    def direct(self, desired):
        target = np.clip(desired, self.data.ctrl - self.limit, self.data.ctrl + self.limit)
        self.data.ctrl[:] = np.clip(target, *self.model.actuator_ctrlrange.T)
        mujoco.mj_step(self.model, self.data, nstep=self.steps_per_target)
        # Refresh site and sensor quantities at the final integration state.
        mujoco.mj_forward(self.model, self.data)

    def reopen_policy(self):
        m = self.mj
        m.prev_motor_targets = self.data.ctrl.copy()
        m.motor_targets = self.data.ctrl.copy()
        action = (self.data.ctrl - m.default_actuator) / m.action_scale
        m.last_action = action.copy()
        m.last_last_action = action.copy()
        m.last_last_last_action = action.copy()
        self._counter = 0
        self._yaw_prev = self._yaw()

    def shell_clearance(self):
        """Lowest selected original shell vertex relative to the floor, without changing contacts."""
        minima = []
        for g in range(self.model.ngeom):
            mesh = self.model.geom_dataid[g]
            if mesh < 0:
                continue
            name = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_MESH, int(mesh))
            if name not in HULLS:
                continue
            start = self.model.mesh_vertadr[mesh]
            stop = start + self.model.mesh_vertnum[mesh]
            z = self.model.mesh_vert[start:stop] @ self.data.geom_xmat[g].reshape(3, 3)[2]
            minima.append(z.min() + self.data.geom_xpos[g, 2])
        return float(min(minima))


def direction_from_imu(sim, yaw):
    up = sim.data.sensor("upvector").data
    basis = np.array([[np.cos(yaw), np.sin(yaw)], [-np.sin(yaw), np.cos(yaw)]])
    front, left = basis @ up[:2]
    if abs(front) >= abs(left):
        return "on" if front >= 0 else "arka"
    return "sol" if left >= 0 else "sag"


def record(sim, elapsed, state, force, trace):
    if trace is None:
        return
    d = sim.data
    z, tilt, speed = sim.sense()
    shell, sole = sim.contact()
    row = dict(t_s=round(elapsed, 3), durum=state, x_m=float(d.qpos[sim._qadr]),
               y_m=float(d.qpos[sim._qadr+1]), z_m=z, egim_deg=tilt, gyro_norm=speed,
               kabuk_temas=shell, taban_temas=sole)
    for label, values in (("kuvvet_N", force), ("gyro_rad_s", d.sensor("gyro").data),
                          ("ivme_m_s2", d.sensor("accelerometer").data)):
        row.update({f"{label}_{axis}": round(float(v), 7) for axis, v in zip("xyz", values)})
    for label, values in (("aci_rad", d.qpos[sim.qid]), ("hedef_rad", d.ctrl),
                          ("tork_Nm", d.actuator_force)):
        row.update({f"{name}_{label}": round(float(v), 7) for name, v in zip(sim.names, values)})
    trace.append(row)


def provoke(sim, requested, phase, trace=None, draw=None):
    """Apply a physical pulse, detect the fall, then let the modeled contacts settle."""
    sim.yukle(sim.initial)
    sim.run(1. + phase, vx=.15)
    forward, left = sim.eksenler()
    pulse = 4 * (np.asarray(DIRECTIONS[requested]) @ np.stack((forward, left)))
    yaw = sim._yaw()
    detected = None
    elapsed = 0.
    for tick in range(150):
        elapsed = (tick + 1) * DT
        force = pulse if tick < 50 and detected is None else np.zeros(3)
        sim.data.xfrc_applied[sim.govde, :3] = force
        if detected is None:
            sim.step(vx=.15)
        else:
            sim.direct(frozen)
        z, tilt, gyro = sim.sense()
        if detected is None and (z < .10 or tilt >= 60):
            detected = direction_from_imu(sim, yaw)
            fallen = elapsed
            frozen = sim.data.qpos[sim.qid].copy()
        state = f"Yatış: {detected}" if detected else "Dış kuvvet"
        record(sim, elapsed, state, force, trace)
        if draw and not draw(sim, elapsed, state, force):
            return detected, None, elapsed, True
        if detected and elapsed - fallen >= .20 and (gyro < 1.5 or elapsed - fallen >= .66):
            # Body-frame gravity resolves the pose after a tumble. If nearly
            # inverted, the initial falling direction is the better cue.
            vertical = -sim.data.site_xmat[sim.imu].reshape(3, 3)[2,:2]
            if np.linalg.norm(vertical) >= .35:
                forward, left = vertical
                detected = ("on" if forward > 0 else "arka") if abs(forward) >= abs(left) else (
                    "sol" if left > 0 else "sag")
            return detected, fallen, elapsed, False
    return detected, fallen if detected else None, elapsed, False


def seeds(sim, direction):
    """Initial fold, support transfer, then extension. q signs match XML axes."""
    target = np.tile(sim.nominal, (3, 1))
    by_name = {name: index for index, name in enumerate(sim.names)}
    for side, sign in (("left", 1), ("right", -1)):
        i = [by_name[f"{side}_{n}"] for n in ("hip_roll", "hip_pitch", "knee", "ankle")]
        if direction == "on":
            target[:, i] = [[-.18*sign, .15*sign, 1.5, -.30],
                            [.1*sign, -.96*sign, 1.54, -.55],
                            [.08*sign, -.62*sign, 1.43, -.78]]
        elif direction == "arka":
            target[:, i] = [[-.2*sign, -1.09*sign, .42, 1.30],
                            [.03*sign, -.15*sign, 1.46, -.87],
                            [.08*sign, -.60*sign, 1.42, -.76]]
        else:
            grounded = (direction == "sol" and side == "left") or (direction == "sag" and side == "right")
            lean = -1 if direction == "sol" else 1
            target[:, i] = [[lean*.42, (-.5 if grounded else -1.05)*sign, 1.52, .30],
                            [-lean*.32, -.62*sign, 1.52, -1.12],
                            [.1*sign, -.55*sign, 1.45, -.81]]
    target[:, by_name["neck_pitch"]] = (.70, .50, .14)
    return np.clip(target, *sim.model.actuator_ctrlrange.T)


def motion(sim, target, inspect):
    landing = target[-1] if len(target) == 4 else sim.nominal
    points = np.vstack((sim.data.ctrl.copy(), target[:3], landing, landing))
    for index, (a, b) in enumerate(zip(points, points[1:])):
        count = round((SEGMENT if index < 4 else 1.20) / DT)
        for i in range(count):
            u = (i + 1) / count
            sim.direct(a + u*u*(3-2*u)*(b-a))
            if not inspect(index):
                return False
    return True


def score(sim, state, target):
    sim.yukle(state)
    best = -np.inf
    tail = []
    consecutive = peak = 0
    def observe(segment):
        nonlocal best, consecutive, peak
        z, tilt, gyro = sim.sense()
        shell, soles = sim.contact()
        value = 9 * min(z, .16) + 2.4*np.cos(np.deg2rad(tilt)) - .035*min(gyro, 15)
        value += .28 * bool(soles) - .06 * bool(shell)
        if tilt < 42 and z >= .11 and soles:
            value += .70
        consecutive = consecutive + 1 if z >= .13 and tilt <= 20 and soles else 0
        peak = max(peak, consecutive)
        best = max(best, value)
        if segment == 4:
            tail.append(value)
        return True
    motion(sim, target, observe)
    return float(.82*np.mean(tail) + .50*best + .036*peak)


def optimize(sim, states, seed, candidates, iterations):
    rng = np.random.default_rng(seed)
    final = {}
    log = []
    for direction, examples in states.items():
        if not examples:
            continue
        mean = np.vstack((seeds(sim, direction),sim.nominal))
        std = np.tile([.35, .38, .57, .64, .80, .66, .35, .32, .36,
                       .35, .38, .57, .64, .80], (4, 1))
        std[-1] *= .55
        best = mean
        best_value = -np.inf
        for iteration in range(iterations):
            population = np.concatenate(([best, mean], mean + rng.normal(
                size=(candidates-2, *mean.shape))*std))
            population = np.clip(population, *sim.model.actuator_ctrlrange.T)
            values = np.array([np.mean([score(sim, state, angles) for state in examples])
                               for angles in population])
            selected = np.argsort(values)[-max(4, candidates//6):]
            lead = selected[-1]
            if values[lead] > best_value:
                best_value, best = values[lead], population[lead].copy()
            elite = population[selected]
            mean = .25*mean + .75*elite.mean(axis=0)
            std = np.maximum(.075, .42*std + .58*elite.std(axis=0))
            log.extend(dict(yon=direction,tur=iteration,aday=i,puan=round(float(value),7))
                       for i,value in enumerate(values))
        final[direction] = best.tolist()
        print(f"{direction}: {len(examples)} seçim örneği, en iyi puan {best_value:.3f}", flush=True)
    return final, log


def run_recovery(sim, requested, phase, targets, walk, trace=None, draw=None):
    detected, fallen, elapsed, aborted = provoke(sim, requested, phase, trace, draw)
    result = dict(istenen_yon=requested,baslangic_s=phase,algilanan_yon=detected or "",
                  dustu=int(fallen is not None),duruma_dondu=0,dengede=0,yurudu=0,
                  kalkma_s="",ileri_m="",kesildi=int(aborted),kabuk_min_m=round(sim.shell_clearance(),6))
    if fallen is None or aborted:
        return result
    target = np.asarray(targets[detected]) if detected in targets else seeds(sim, detected)
    start_walk = None
    upright = balance = 0
    def frame(label):
        nonlocal elapsed
        elapsed += DT
        force = np.zeros(3)
        record(sim, elapsed, label, force, trace)
        return not draw or draw(sim, elapsed, label, force)
    def stage(index):
        nonlocal upright
        z, tilt, _ = sim.sense()
        upright = upright + 1 if z >= .13 and tilt <= 20 else 0
        if upright >= 50 and not result["duruma_dondu"]:
            result.update(duruma_dondu=1,kalkma_s=round(elapsed + DT - fallen, 3))
        return frame(("Topla", "Desteğe aktar", "Yükselt", "Dikleş", "Hedefi tut")[index])
    if not motion(sim, target, stage):
        result["kesildi"] = 1
        return result
    if result["duruma_dondu"]:
        sim.reopen_policy()
        for i in range(100 + (150 if walk else 0)):
            if i == 100 and not result["dengede"]:
                break
            if i == 100:
                start_walk = np.asarray(sim.pose()[:2])
                heading = sim.eksenler()[0][:2]
            sim.step(vx=.15 if i >= 100 else 0.)
            z, tilt, gyro = sim.sense()
            if i < 100:
                speed = np.linalg.norm(sim.data.sensor("global_linvel").data[:2])
                balance += int(z >= .13 and tilt <= 15 and gyro <= 3 and speed <= .10)
                result["dengede"] = int(balance == 100)
            if not frame("Yürüyüşe geç" if i >= 100 else "Dengede dur"):
                result["kesildi"] = 1
                break
            if z < .10 or tilt >= 60:
                break
        if start_walk is not None:
            advance = float(heading @ (np.asarray(sim.pose()[:2])-start_walk))
            result.update(ileri_m=round(advance,5),
                          yurudu=int(i == 249 and z >= .13 and tilt <= 20 and advance >= .10))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=OUT)
    p.add_argument("--search", action="store_true")
    p.add_argument("--targets", type=Path, help="Arama yerine ölçülecek dondurulmuş hedefler")
    p.add_argument("--candidates", type=int, default=32)
    p.add_argument("--iterations", type=int, default=6)
    args = p.parse_args()
    if args.search and args.targets:
        p.error("--search ve --targets birlikte kullanılamaz.")
    if args.candidates < 8 or args.iterations < 1:
        p.error("En az sekiz aday ve bir arama turu gerekli.")
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    sim = RecoveryDuck()
    stored = out / ARTIFACT
    if args.search:
        start_states = {direction: [] for direction in DIRECTIONS}
        for direction, phase in product(DIRECTIONS, INIT_PHASES):
            detected, fallen, _, _ = provoke(sim, direction, phase)
            if fallen is not None:
                start_states[detected].append(sim.kaydet())
        examples = {}
        for direction, poses in start_states.items():
            if poses:
                indices = np.unique(np.linspace(0,len(poses)-1,min(2,len(poses))).astype(int))
                examples[direction] = [poses[i] for i in indices]
        if not examples:
            raise RuntimeError("Optimizasyon için doğal düşüş kaydı alınamadı.")
        targets, search_data = optimize(sim, examples, 231221, args.candidates, args.iterations)
        stored.write_text(json.dumps(targets, indent=2)+"\n")
        write_rows(out/"kalkma_arama.csv", search_data)
    elif args.targets or stored.exists():
        targets = json.loads((args.targets or stored).read_text())
    else:
        targets = {}
    results, data = [], []
    for variant in ("orijinal", "kabuk"):
        model = RecoveryDuck(variant)
        for direction, phase in product(DIRECTIONS, TEST_PHASES):
            trace = []
            result = run_recovery(model, direction, phase, targets, True, trace)
            results.append(dict(sahne=variant, **result))
            data.extend(dict(sahne=variant,yon=direction,baslangic_s=phase,**row) for row in trace)
    write_rows(out/"kalkma_ozet.csv", results)
    write_rows(out/"kalkma_iz.csv", data)
    meta = dict(mass_kg=float(sim.model.body_mass.sum()), timestep_s=float(sim.model.opt.timestep),
                gravity=sim.model.opt.gravity.tolist(), axes=sim.names, target_rad=sim.model.actuator_ctrlrange.tolist(),
                torque_Nm=sim.model.actuator_forcerange.tolist(), shell_geom_count=len(sim.shell_ids))
    (out/"kalkma_model.json").write_text(json.dumps(meta, indent=2)+"\n")
    for label in ("orijinal","kabuk"):
        group = [r for r in results if r["sahne"] == label]
        print(label, {metric: sum(r[metric] for r in group) for metric in
                      ("dustu","duruma_dondu","dengede","yurudu")}, flush=True)


if __name__ == "__main__":
    main()
