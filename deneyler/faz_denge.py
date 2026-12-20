"""Temas poligonu telemetrisi ve faza bağlı, sınırlı denge adayları."""
import argparse
import csv
import json
from itertools import product
from collections import defaultdict
import numpy as np
import mujoco

from durus_denge import StandDuck, poses
from toparlanma import DIRECTIONS, DT, ROOT, YanAdim, initial_states, old_parameters, trial

OUT = ROOT / "sonuclar" / "ikinci"
FIT, SELECT, BLIND = 170301, 170309, (170341, 170349)


def write(name, rows):
    with (OUT/name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def contacts(sim):
    """Return ground contact positions and forces acting on the robot."""
    d, m = sim.mj.data, sim.mj.model
    floor = m.geom("floor").id
    positions, forces = [], []
    contact_wrench = np.zeros(6)
    for i, c in enumerate(d.contact):
        if floor not in (c.geom1, c.geom2):
            continue
        mujoco.mj_contactForce(m, d, i, contact_wrench)
        sign = 1 if c.geom1 == floor else -1
        forces.append(sign * c.frame.reshape(3, 3).T @ contact_wrench[:3])
        positions.append(c.pos.copy())
    return np.asarray(positions).reshape(-1, 3), np.asarray(forces).reshape(-1, 3)


def posture(sim):
    d, m = sim.mj.data, sim.mj.model
    mujoco.mj_subtreeVel(m, d)
    basis = np.stack(sim.eksenler())
    com = d.subtree_com[sim.govde].copy()
    velocity = basis @ d.subtree_linvel[sim.govde]
    cp = basis @ com + velocity * np.sqrt(max(.06, com[2])/9.81)
    return basis, com, velocity, cp


class PhaseDuck(StandDuck):
    """Branch policy targets only during a measured stance or swing event."""

    def __init__(self):
        super().__init__()
        self.setting = None

    def yukle(self, state):
        super().yukle(state)
        self.age = np.zeros(2)
        self.blend = 0.
        self.command = 0.

    def step(self, vx=0., **kwargs):
        self.command = vx
        if self.setting is not None:
            d = self.mj.data
            b, _, v, _ = posture(self)
            up = d.xmat[self.govde].reshape(3, 3)[:, 2]
            risk = np.linalg.norm(b@up) + .6*np.linalg.norm(v-[.60*vx,0.])
            target = np.clip((risk-self.setting[4])/.13,0.,1.)
            self.blend += np.clip(target-self.blend,-.12,.55)
            vx *= 1-self.blend*self.setting[3]
        return super().step(vx=vx, **kwargs)

    def _policy_tick(self):
        previous = self.son_komut.copy()
        super()._policy_tick()
        if self.setting is None or self.blend < .001:
            return
        method, step, stance, _, _, lift, tilt_gain = self.setting
        m, d = self.mj.model, self.mj.data
        basis, com, velocity, cp = posture(self)
        up = d.xmat[self.govde].reshape(3,3)[:,2]
        world_gyro = d.site_xmat[self.imu].reshape(3,3)@d.sensor("gyro").data
        tilt = basis@(up+.09*np.cross(world_gyro,up))
        foot = np.array([basis@d.geom_xpos[g] for g, _, _ in self.ayaklar])
        points, forces = contacts(self)
        contact = np.asarray(self.mj.get_feet_contacts(d),dtype=bool)
        self.age = np.where(contact,0.,self.age+DT)
        weights = forces[:,2].clip(min=0.)
        center = foot[contact].mean(axis=0) if contact.any() else foot.mean(axis=0)
        if method == 1 and weights.sum() > 1.:
            center = (points.T@weights/weights.sum())@basis.T
        if method == 2:
            center = basis@com
        error = cp - center - [.05*self.command,0.]
        error += .07*tilt
        # A direction can be limited to the sagittal plane to preserve the
        # selected lateral stance on sideways perturbations.
        if not self.command:
            sagittal = np.clip((abs(velocity[0])+2*abs(tilt[0])-.13)/.20,0.,1.)
            lateral = np.clip(1.-abs(velocity[1])/.05,0.,1.)
            error *= [sagittal*lateral,0.]
        for i,(geom,dofs,motors) in enumerate(self.ayaklar):
            mujoco.mj_jacGeom(m,d,self.jac,self.jac_rot,geom)
            jac = np.vstack((basis@self.jac[:,dofs],self.jac[2,dofs],
                             .04*basis@self.jac_rot[:,dofs]))
            if contact[i]:
                delta = np.r_[np.clip(stance*error,-.10,.10),0.,
                              -.04*tilt_gain*np.array([-tilt[1],tilt[0]])]
            else:
                envelope = np.clip((.22-self.age[i])/.09,0.,1.)
                delta = np.r_[envelope*np.clip(step*error,-.09,.09),lift*envelope,0.,0.]
            correction = jac.T@np.linalg.solve(jac@jac.T+.00035*np.eye(5),delta)
            use = self.blend if self.command else self.blend*sagittal*lateral
            d.ctrl[motors] += use*np.clip(correction,-.70,.70)
        limit = self.mj.max_motor_velocity*DT
        d.ctrl[:] = np.clip(np.clip(d.ctrl, previous-limit, previous+limit),*m.actuator_ctrlrange.T)
        self.son_komut = d.ctrl.copy()


def observed(sim, state, vx, dname, force):
    rows = []
    t0 = state[0][0]

    def record(force_vector, fallen):
        data = sim.mj.data
        basis, com, velocity, cp = posture(sim)
        p, f = contacts(sim)
        proj = p@basis.T
        cop = basis@(p.T@f[:,2]/f[:,2].sum()) if len(p) and f[:,2].sum() > 1 else [np.nan]*2
        margin = np.minimum(cp-proj.min(0),proj.max(0)-cp) if len(p) else [np.nan]*2
        roll_pitch = basis@data.xmat[sim.govde].reshape(3,3)[:,2]
        rows.append(dict(t=round(data.time-t0,5), force=np.linalg.norm(force_vector),
            phase=sim.mj.imitation_i, contacts=sum(int(x) for x in sim.mj.get_feet_contacts(data)),
            com_z=com[2], lincp_x=cp[0], lincp_y=cp[1], cop_x=cop[0], cop_y=cop[1],
            margin_x=margin[0],margin_y=margin[1],tilt_x=roll_pitch[0],tilt_y=roll_pitch[1],
            vx=velocity[0],vy=velocity[1],
            **{f"gyro_{i}":x for i,x in enumerate(data.sensor("gyro").data)},
            **{f"acc_{i}":x for i,x in enumerate(data.sensor("accelerometer").data)},
            **{f"tq_{n}":x for n,x in zip(sim.mj.actuator_names,data.actuator_force)},
            **{f"ctrl_{n}":x for n,x in zip(sim.mj.actuator_names,data.ctrl)}))
        return True

    result = trial(sim,state,vx,dname,force,draw=record)
    return result,rows


def starts(sim, vx, seed, count):
    if vx:
        return list(initial_states(sim,vx,seed,count).values())
    sim.setting = None
    sim.par = np.zeros(8)
    sim.run(1.)
    anchor = sim.kaydet()
    par = np.asarray(json.loads((ROOT/"sonuclar"/"durus_ayar.json").read_text())["parameter"])
    return poses(sim,anchor,par,np.random.default_rng(seed).uniform(1.1,3.1,count))


def score(rows, vx):
    counts = defaultdict(int)
    for r in rows:
        counts[r["yon"]] += r["toparlandi"]
    directions = [counts[d] for d in DIRECTIONS]
    guards = (counts["yok"],) if vx else (counts["yok"],counts["sag"]+counts["sol"])
    return (*guards,min(directions),sum(directions),sum(r["ayakta"] for r in rows),
            round(sum(r["gozlem_s"] for r in rows),3))


def assess(sim, states, vx, config, name, seed):
    sim.setting = config
    rows = []
    for k, state in enumerate(states):
        for d, f in [("on",0.),*((d,4.) for d in DIRECTIONS)]:
            r = trial(sim,state,vx,d,f)
            rows.append(dict(vx_komut=vx,seed=seed,kosu=k,kontrol=name,
                             yon=d if f else "yok",kuvvet_N=f,**r))
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume",action="store_true")
    args=parser.parse_args()
    OUT.mkdir(exist_ok=True)
    rng = np.random.default_rng(FIT)
    all_rows, traces, selection = [], [], {}
    if args.resume:
        selection=json.loads((OUT/"faz_checkpoint.json").read_text())
        for key,file in (("rows","faz_test.csv"),("traces","faz_iz.csv")):
            with (OUT/file).open() as f:
                dst=all_rows if key=="rows" else traces
                dst.extend(r for r in csv.DictReader(f) if r["vx_komut"]=="0.15")
        if len(all_rows)!=540:
            raise ValueError("Resume requires complete walking results")
    for vx in ((0.,) if args.resume else (.15,0.)):
        # Fresh instances for snapshot production. Candidate parameters do not
        # influence starts and all candidates at one speed see the same states.
        fit, select = [starts(PhaseDuck(),vx,s,5) for s in (FIT,SELECT)]
        sim = PhaseDuck()
        if not vx:
            sim.par = np.asarray(json.loads((ROOT/"sonuclar"/"durus_ayar.json").read_text())["parameter"])
        pool = [None]
        for m, strength in product(range(3),(.6,1.2)):
            pool += [(m,strength,sign*.45,brake,.11,.014,sign*.8)
                     for sign,brake in ((1.,.7),(-1.,.35))]
        search_rng = rng if vx else np.random.default_rng(FIT)
        for _ in range(20):
            raw = search_rng.uniform([.25,-.95,0.,.07,.003,-1.4],[1.7,.95,.9,.25,.030,1.4])
            pool.append((int(search_rng.integers(3)),*map(float,raw)))
        ranked = sorted([(score(assess(sim,fit,vx,a,"ara",FIT),vx),i)
                         for i,a in enumerate(pool)],reverse=True)
        finalists = sorted(set([0,*(i for _,i in ranked[:5])]))
        result = sorted([(score(assess(sim,select,vx,pool[i],"secim",SELECT),vx),i)
                         for i in finalists],reverse=True)
        best_i = result[0][1]
        selection[str(vx)] = dict(winner=best_i, setting=pool[best_i], fit=ranked,
                                   select=result, candidates=pool)
        (OUT/"faz_checkpoint.json").write_text(json.dumps(selection,indent=2))
        print("SECIM",vx,best_i,result[:3],flush=True)
        legacy = YanAdim() if vx else sim
        if vx:
            legacy.agirliklar,legacy.param=old_parameters(vx)
        for seed in BLIND:
            states = starts(PhaseDuck(),vx,seed,27)
            if vx:
                for k,state in enumerate(states):
                    for d,f in [("on",0.),*((d,4.) for d in DIRECTIONS)]:
                        r=trial(legacy,state,vx,d,f)
                        all_rows.append(dict(vx_komut=vx,seed=seed,kosu=k,kontrol="onceki",
                                             yon=d if f else "yok",kuvvet_N=f,**r))
            else:
                all_rows.extend(assess(sim,states,vx,None,"onceki",seed))
            all_rows.extend(assess(sim,states,vx,pool[best_i],"faz_adayi",seed))
            for name, model, setting in (("onceki",legacy,None),("faz_adayi",sim,pool[best_i])):
                model.setting = setting
                if seed == BLIND[0]:
                    for k,d in product((0,8,16),DIRECTIONS):
                        _, rows = observed(model,states[k],vx,d,4.)
                        traces.extend(dict(vx_komut=vx,kosu=k,yon=d,kontrol=name,**r) for r in rows)
            print("KOR",vx,seed,flush=True)
        write("faz_test.csv",all_rows)
        write("faz_iz.csv",traces)


if __name__ == "__main__":
    main()
