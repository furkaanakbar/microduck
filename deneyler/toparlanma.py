"""Dört yönde itme ve destek noktası geri beslemesi."""
import argparse
import csv
from dataclasses import asdict, dataclass
from itertools import product
import json
from pathlib import Path
import sys

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "itme-toparlama"), str(ROOT / "microduck-bitirme")]
from microduck_4N_toparlanma import Toparlanma, DT
from microduck_son_adim_egitimi import YanAdim
from itme_bitirme import saves

DIRECTIONS = {"on": (1., 0.), "arka": (-1., 0.), "sol": (0., 1.), "sag": (0., -1.)}
TRAIN = 927101
VALIDATE = 927117
TEST = (927131, 927133)
PUSH = 1.
FOLLOW = 3.
MIN_HEIGHT = .10
MAX_FALL_TILT = 60.
STABLE_TILT = 10.5
STABLE_LATERAL = .08


@dataclass(frozen=True)
class Gains:
    step: float = 0.
    support: float = 0.
    velocity: float = 0.
    brake: float = 0.
    lift: float = 0.
    trigger: float = .055
    gyro: float = .09


class CaptureDuck(Toparlanma):
    """Nominal ONNX policy with gated planar foot-placement corrections."""

    def __init__(self):
        super().__init__()
        self.gains = Gains()
        self.plan = np.zeros(2)
        self.activity = 0.
        self.raw_accel = np.zeros(3)

    def yukle(self, record):
        super().yukle(record)
        self.plan[:] = 0.
        self.activity = 0.

    def step(self, vx=0., vy=0., wz=0., **kwargs):
        g = self.gains
        if g.step or g.support or g.velocity or g.brake or g.lift:
            d = self.mj.data
            forward, left = self.eksenler()
            basis = np.stack((forward, left))
            up = d.xmat[self.govde].reshape(3, 3)[:, 2]
            rotation = d.site_xmat[self.imu].reshape(3, 3)
            self.raw_accel = d.sensor("accelerometer").data.copy()
            gyro = rotation @ d.sensor("gyro").data
            velocity = rotation @ d.sensor("local_linvel").data
            # (axis x up) is the world-frame derivative of vertical orientation.
            lean = basis @ up + g.gyro * (basis @ np.cross(gyro, up))
            error = basis @ velocity - np.array([vx * .62, vy])
            self.plan = np.clip(.13 * lean + .17 * error, -.12, .12)
            magnitude = np.linalg.norm(self.plan)
            self.activity = float(np.clip((magnitude - g.trigger) / .035, 0., 1.))
            dx, dy = g.velocity * self.activity * self.plan
            vx = float(np.clip(vx * (1 - g.brake * self.activity) + dx, -.15, .15))
            vy = float(np.clip(vy + dy, -.20, .20))
        return super().step(vx=vx, vy=vy, wz=wz, **kwargs)

    def _policy_tick(self):
        previous = self.son_komut.copy()
        super()._policy_tick()
        if not self.activity:
            return
        mj = self.mj
        m, d = mj.model, mj.data
        g = self.gains
        forward, left = self.eksenler()
        for (geom, dofs, motors), contact in zip(self.ayaklar, mj.get_feet_contacts(d)):
            mujoco.mj_jacGeom(m, d, self.jac, None, geom)
            j = np.stack((forward @ self.jac[:, dofs], left @ self.jac[:, dofs],
                          self.jac[2, dofs]))
            horizontal = self.plan * (g.support if contact else g.step)
            delta = self.activity * np.r_[horizontal, 0. if contact else g.lift]
            change = j.T @ np.linalg.solve(j @ j.T + .0005 * np.eye(3), delta)
            d.ctrl[motors] += np.clip(change, -.35, .35)
        limit = mj.max_motor_velocity * DT
        d.ctrl[:] = np.clip(np.clip(d.ctrl, previous-limit, previous+limit),
                            *m.actuator_ctrlrange.T)
        self.son_komut = d.ctrl.copy()


def old_parameters(vx):
    path = ROOT / "microduck-bitirme" / "olcum" / "itme" / f"itme_secilen_{vx:.2f}.npz"
    with np.load(path, allow_pickle=False) as f:
        return f["agirliklar"], f["yan_adim"]


def initial_states(sim, vx, seed, count):
    if isinstance(sim, CaptureDuck):
        sim.gains = Gains()
    return saves(sim, vx, seed, count, (.002, .006, .014, .016, .018))


def stable(window, vx):
    speed = window[:, 1].mean()
    return (window[:, 0].max() <= STABLE_TILT
            and np.abs(window[:, 2]).mean() <= STABLE_LATERAL
            and (abs(speed) <= .06 if vx == 0 else .06 <= speed <= .24))


def trial(sim, state, vx, direction, force=4., trace=None, draw=None):
    sim.yukle(state)
    model, data = sim.mj.model, sim.mj.data
    forward, left = sim.eksenler()
    axes = np.stack((forward, left))
    world_force = np.asarray(DIRECTIONS[direction]) @ axes * force
    origin = data.xipos[sim.govde].copy()
    root_dof = model.joint(sim.mj.floating_base_name).dofadr[0]
    support = "".join(str(int(x)) for x in sim.mj.get_feet_contacts(data))
    phase = int(sim.mj.imitation_i)
    result = []
    fallen = False
    active_steps = 0
    try:
        for i in range(round((PUSH + FOLLOW) / DT)):
            active = i < round(PUSH / DT) and force != 0
            active_steps += int(active)
            data.xfrc_applied[sim.govde, :3] = world_force if active else 0.
            sim.step(vx=vx, seconds=DT)
            tilt = float(np.degrees(np.arccos(np.clip(data.xmat[sim.govde, 8], -1, 1))))
            velocity = axes @ data.qvel[root_dof:root_dof+3]
            delta = axes @ (data.xipos[sim.govde]-origin)
            height = float(sim.pose()[2])
            result.append((tilt,*velocity,*delta,height))
            fallen = height < MIN_HEIGHT or tilt >= MAX_FALL_TILT
            if trace is not None:
                trace.append(((i+1)*DT, int(active), tilt, height, *velocity, *delta,
                              *data.sensor("gyro").data, *data.sensor("accelerometer").data,
                              *map(int, sim.mj.get_feet_contacts(data))))
            if draw is not None and not draw(world_force if active else np.zeros(3), fallen):
                return None
            if fallen:
                break
    finally:
        data.xfrc_applied[sim.govde] = 0.
    samples = np.asarray(result)
    window = round(1./DT)
    recovered = not fallen and stable(samples[-window:],vx)
    time = None
    if recovered:
        flags = [stable(samples[j-window:j],vx)
                 for j in range(round(PUSH/DT)+window,len(samples)+1)]
        last_bad = max((j for j, ok in enumerate(flags) if not ok),default=-1)
        time = (window+last_bad+1)*DT
    return dict(faz=phase,destek=support,ayakta=int(not fallen),toparlandi=int(recovered),
                toparlanma_s=time,gozlem_s=len(samples)*DT,uygulanan_s=DT*active_steps,
                egim_tepe_deg=float(samples[:,0].max()),ileri_sapma_m=float(samples[-1,3]),
                yanal_sapma_m=float(samples[-1,4]),yanal_tepe_m=float(np.abs(samples[:,4]).max()),
                son_ileri_m_s=float(samples[-window:,1].mean()),
                son_egim_deg=float(samples[-window:,0].max()))


def learn(vx, candidates):
    sim = CaptureDuck()
    training = initial_states(sim,vx,TRAIN,6)
    validation = initial_states(sim,vx,VALIDATE,8)
    rng = np.random.default_rng(TRAIN+int(100*vx))
    pool = [Gains(), Gains(.65,.40,1.5,.65,.014,.035),
            Gains(1.,-.45,1.7,.7,.018,.022), Gains(.5,.4,-1.3,.8,.01,.025)]
    for _ in range(candidates):
        pool.append(Gains(float(rng.uniform(-.6,1.6)),float(rng.uniform(-1.,1.)),
                          float(rng.uniform(-3.,4.)),float(rng.uniform(0.,1.)),
                          float(rng.uniform(0.,.025)),float(rng.uniform(.013,.053)),
                          float(rng.uniform(.05,.20))))

    def assess(config, states):
        sim.gains = config
        rows = [[trial(sim,s,vx,d) for s in states.values()] for d in DIRECTIONS]
        nominal = [trial(sim,s,vx,"on",0.) for s in list(states.values())[:2]]
        direction_scores = [sum(r["toparlandi"] for r in group) for group in rows]
        alive = sum(r["ayakta"] for group in rows for r in group)
        survival = sum(r["gozlem_s"] for group in rows for r in group)
        return (sum(r["toparlandi"] for r in nominal),min(direction_scores),
                sum(direction_scores),alive,round(survival,4)), direction_scores

    ranked = [(assess(config,training),config) for config in pool]
    ranked.sort(key=lambda item:item[0][0],reverse=True)
    finalists = [(assess(config,validation),config) for _,config in ranked[:6]]
    score, champion = max(finalists,key=lambda item:item[0][0])
    return champion, dict(selection=score,training_candidates=len(pool),
                          train=[dict(score=s,gains=asdict(g)) for s,g in ranked],
                          validation=[dict(score=s,gains=asdict(g)) for s,g in finalists])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"sonuclar")
    parser.add_argument("--candidates",type=int,default=44)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    params,info={},{}
    for vx in (0.,.15):
        params[vx],info[str(vx)] = learn(vx,args.candidates)
        print("SEÇİM",vx,params[vx],info[str(vx)]["selection"],flush=True)
    (args.output/"toparlanma_ayar.json").write_text(
        json.dumps({"train_seed":TRAIN,"selection_seed":VALIDATE,"test_seeds":TEST,
                    "criteria":{"push":PUSH,"follow":FOLLOW,"min_height":MIN_HEIGHT,
                                "fall_tilt":MAX_FALL_TILT,"stable_tilt":STABLE_TILT,
                                "stable_lateral":STABLE_LATERAL},
                    "gains":{str(v):asdict(p) for v,p in params.items()},"search":info},indent=2))
    rows=[]
    for vx, seed, controller in product(params,TEST,("baz","onceki","capture")):
        sim = YanAdim() if controller == "onceki" else CaptureDuck()
        states=initial_states(sim,vx,seed,27)
        if controller=="onceki":
            sim.agirliklar,sim.param=old_parameters(vx)
        elif controller=="capture":
            sim.gains=params[vx]
        for (command,case), state in states.items():
            for direction in DIRECTIONS:
                result=trial(sim,state,vx,direction)
                rows.append(dict(vx=command,seed=seed,kosu=case,kontrol=controller,
                                 yon=direction,kuvvet_N=4.,**result))
            if controller != "onceki":
                result=trial(sim,state,vx,"on",0.)
                rows.append(dict(vx=command,seed=seed,kosu=case,kontrol=controller,
                                 yon="yok",kuvvet_N=0.,**result))
        print("TEST",vx,seed,controller,flush=True)
    with (args.output/"toparlanma_test.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    main()
