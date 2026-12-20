"""Kalkış/iniş telemetrisi ve tek destekten koşma adayı."""
from dataclasses import asdict
from itertools import product
import json

import mujoco
import numpy as np

from faz_denge import OUT, ROOT, contacts, write
from hareketler import Profile, ProfileDuck, Yuruyus, measure, setting


class LandingDuck(ProfileDuck):
    def __init__(self, profile, gain, delay):
        super().__init__(profile)
        self.gain = gain
        self.delay = delay

    def _policy_tick(self):
        d,m = self.mj.data,self.mj.model
        before = d.ctrl.copy()
        # Call the nominal controller, then use a phase-specific impulse only
        # in single support. Dual-support takeoff caused a paired knee thrust.
        Yuruyus._policy_tick(self)
        if not self.yuruyor:
            return
        feet = np.asarray(self.mj.get_feet_contacts(d),dtype=bool)
        self.contact_age = np.where(feet,self.contact_age+.02,0.)
        self.swing_age = np.where(feet,0.,self.swing_age+.02)
        forward,left = self.eksenler()
        up = d.xmat[self.govde].reshape(3,3)[:,2]
        gyro = d.site_xmat[self.mj.model.site("imu").id].reshape(3,3)@d.sensor("gyro").data
        lean = up + .06*np.cross(gyro,up)
        for i,(geom,_,dofs,motors) in enumerate(self.tabanlar):
            other = 1-i
            a = self.profile
            if feet[i]:
                t = np.clip((self.swing_age[other]-self.delay)/a.push_duration,0.,1.)
                push = a.push_off*np.sin(np.pi*t)**2 if not feet[other] else 0.
                target = np.array([-.28*push,0.,-push,
                                  -self.gain*(left@lean)*.04,
                                  -self.gain*(forward@lean)*.04])
            else:
                duration = .18/a.tempo
                t = min(self.swing_age[i]/duration,1.)
                arc = np.sin(np.pi*t)**2
                land = t*t
                target = np.array([arc*a.forward+land*.035*(forward@lean),
                                   land*.035*(left@lean),arc*a.raise_foot,
                                   0.,-.04*.75*self.taban_egimi(i,forward)*land])
            mujoco.mj_jacGeom(m,d,self.jac,self.jac_aci,geom)
            j = np.vstack((forward@self.jac[:,dofs],left@self.jac[:,dofs],self.jac[2,dofs],
                           .04*forward@self.jac_aci[:,dofs],.04*left@self.jac_aci[:,dofs]))
            d.ctrl[motors] += np.clip(j.T@np.linalg.solve(j@j.T+.00045*np.eye(5),target),-.64,.64)
        lim = self.mj.max_motor_velocity*.02
        d.ctrl[:] = np.clip(np.clip(d.ctrl,before-lim,before+lim),*m.actuator_ctrlrange.T)


def timeline(sim, a, wait, label):
    sim.run(wait)
    sim.yuruyor=True
    sim.mj.phase_frequency_factor=a.tempo
    d=sim.mj.data
    dt=sim.mj.sim_dt
    was_ground=True
    rows=[]
    for j in range(round(7/dt)):
        sim.step(vx=setting("kosma")[0],seconds=dt)
        _,f=contacts(sim)
        is_ground=bool(len(f))
        event = ("inis" if is_ground else "kalkis") if is_ground!=was_ground else ""
        was_ground=is_ground
        tilt=np.degrees(np.arccos(np.clip(d.xmat[sim.govde,8],-1.,1.)))
        left,right=sim.mj.get_feet_contacts(d)
        rows.append(dict(kontrol=label,bekleme=wait,t=(j+1)*dt,olay=event,sol=int(left),sag=int(right),
                         havada=int(not is_ground),tilt=tilt,z=sim.pose()[2],
                         fz=f[:,2].sum(),**{f"tq_{n}":x for n,x in zip(sim.mj.actuator_names,d.actuator_force)}))
        if sim.pose()[2]<.10 or tilt>=60.:
            break
    return rows


def main():
    OUT.mkdir(exist_ok=True)
    old=Profile(**json.loads((ROOT/"sonuclar"/"hareket_ayar.json").read_text())["kosma"])
    # Screen impulses by single-support delay, then rank across fresh waits.
    pool=[(Profile(tempo,.025,.018,0.,thrust,.075),gain,delay)
          for tempo,thrust,gain,delay in product((1.2,1.55),(.05,.085),(.65,1.25),(.00,.04))]
    def assess(a,g,d,wait):
        return measure("kosma",wait,a,simulator=LandingDuck(a,g,d))
    def score(rows):
        return (sum(r["kosma"] for r in rows),sum(r["ayakta"] for r in rows),
                sum(r["ucus_ge_20ms"] for r in rows),sum(r["sure_s"] for r in rows),
                -sum(r["egim_deg"] for r in rows))
    fit = [assess(*p,1.14) for p in pool]
    winners=sorted(range(len(pool)),key=lambda i:score([fit[i]]),reverse=True)[:5]
    select={i: [assess(*pool[i],w) for w in (1.18,1.30)] for i in winners}
    index=max(winners,key=lambda i:score(select[i]))
    a,g,d=pool[index]
    all_rows=[]
    trace=[]
    for w in (1.04,1.22,1.36,1.48):
        for label,profile,sim in (("onceki",old,ProfileDuck(old)),("tek_destek",a,LandingDuck(a,g,d))):
            all_rows.append(dict(kontrol=label,**measure("kosma",w,profile,simulator=sim)))
        if w in (1.04,1.36):
            trace.extend(timeline(ProfileDuck(old),old,w,"onceki"))
            trace.extend(timeline(LandingDuck(a,g,d),a,w,"tek_destek"))
    write("kosma_test.csv",all_rows)
    write("kosma_iz.csv",trace)
    (OUT/"kosma_checkpoint.json").write_text(json.dumps(dict(winner=index,profile=asdict(a),gain=g,
        delay=d,fit=fit,select=select,pool=[(asdict(p),g,d) for p,g,d in pool]),indent=2))
    print(index,[(r["kontrol"],r["ayakta"],r["ucus_ge_20ms"],r["max_ucus_s"]) for r in all_rows])


if __name__=="__main__":
    main()
