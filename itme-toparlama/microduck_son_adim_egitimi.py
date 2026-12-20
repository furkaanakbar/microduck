"""Temasa duyarlı yan destek adımı eğitimi ve kör MuJoCo doğrulaması."""
import argparse
import csv
from pathlib import Path

import mujoco
import numpy as np

from microduck_4N_toparlanma import Toparlanma
from microduck_toparlanma_egitimi import kos, DT
from microduck_toparlanma_kapsamli import KarmaDuck, SHAPE, HEADER, guvenli_puan

ROOT = Path(__file__).resolve().parent / "egitim"
TUNE = (2.82, 3.00, 3.12, 3.28, 3.46, 3.68, 3.92, 4.08)
VALID = (4.22, 4.34, 4.50, 4.68, 4.84, 4.98)
BLIND = (3.03, 3.17, 3.31, 3.45, 3.59, 3.73, 3.87, 4.01)
LOW = np.array([-.5, -.4, -.10, -.04, -.65, .035])
HIGH = np.array([.5, 1., .10, .06, .65, .38])
NULL = np.array([0., 0., 0., 0., 0., .18])
SCALES = np.array([.15, .30, .034, .022, .23, .08])


class YanAdim(KarmaDuck):
    def __init__(self):
        super().__init__()
        self.param = np.tile(NULL, (2, 1))
        self.uyari = 0.
        self.yon = 0.

    def yukle(self, kayit):
        super().yukle(kayit)
        self.uyari = 0.
        self.yon = 0.

    def step(self, vx=0., vy=0., **kwargs):
        g = self.hareket()
        tahmin = .20*g[0] + .26*g[1] + .095*g[3]
        self.yon = float(np.sign(tahmin))
        row = self.param[int(tahmin >= 0)]
        esik = row[5]
        self.uyari = float(np.clip((abs(tahmin)-esik)/.16, 0., 1.))
        if not np.any(row[:5]):
            self.uyari = 0.
        duzeltme = self.agirliklar[10:] @ g
        vy = float(np.clip(vy + duzeltme[0] + self.yon*self.uyari*row[0], -.28, .28))
        vx = float(np.clip(vx + duzeltme[1] - self.uyari*row[1]*vx, -.15, .15))
        # Apply the learned modifiers once, followed by the normal simulation step.
        return Toparlanma.step(self, vx=vx, vy=vy, **kwargs)

    def _policy_tick(self):
        onceki = self.son_komut.copy()
        Toparlanma._policy_tick(self)
        mj = self.mj
        m, d = mj.model, mj.data
        if not self.uyari and not np.any(self.agirliklar):
            return
        hedef = d.ctrl.copy()
        hedef[self.bacak_motorlari] += np.clip(self.agirliklar[:10] @ self.hareket(), -.38, .38)
        if self.uyari:
            row = self.param[int(self.yon > 0)]
            ileri, sol = self.eksenler()
            temas = mj.get_feet_contacts(d)
            for i, (geom,dofs,motor) in enumerate(self.ayaklar):
                if temas[i]:
                    joint = f"{'left' if i == 0 else 'right'}_hip_roll"
                    sign = np.sign(ileri @ d.xaxis[m.joint(joint).id])
                    hedef[m.actuator(joint).id] += self.yon*self.uyari*row[4]*sign
                else:
                    mujoco.mj_jacGeom(m, d, self.jac, self.jac_rot, geom)
                    j = np.stack((ileri @ self.jac[:,dofs], sol @ self.jac[:,dofs],
                                  self.jac[2,dofs], .035*(ileri @ self.jac_rot[:,dofs])))
                    x = self.uyari*np.array([0., self.yon*row[2], row[3], 0.])
                    u = j.T @ np.linalg.solve(j @ j.T + .00045*np.eye(4), x)
                    hedef[motor] += np.clip(u, -.44, .44)
        lim = mj.max_motor_velocity*DT
        d.ctrl[:] = np.clip(np.clip(hedef, onceki-lim, onceki+lim), *m.actuator_ctrlrange.T)
        self.son_komut = d.ctrl.copy()


def snapshots(sim, vx, times, wait):
    sim.agirliklar = np.zeros(SHAPE)
    sim.param = np.tile(NULL,(2,1))
    sim.run(wait)
    # Split a policy tick when capturing sub-tick starts. The phase counter
    # remains the same, since every integration step updates DuckSim's counter.
    states = {}
    t0 = sim.time
    for t in sorted(times):
        delta = t0+t-sim.time
        sim.step(vx=vx,seconds=delta)
        assert abs(sim.time-t0-t) < .003
        states[vx,t] = sim.kaydet()
    return states


def runs(sim, states, base, params, cases):
    sim.param = params
    return [(k,kos(sim,states,base,k)) for k in cases]


def fitness(rows):
    total = 0.
    for (_,_,f),r in rows:
        score, safe, result, *_ = r
        total += (score + 3*result) if abs(f)==4 else (score-7*(1-safe)-3*(1-result))
    return total/len(rows)


def suite(vx,times,forces):
    return [(vx,t,f) for t in times for f in forces]


def train(sim, states, base, vx, seed, n, path):
    rng = np.random.default_rng(seed)
    old = np.tile(NULL,(2,1))
    center = np.stack(([.12,.4,.025,.015,-.14,.20],[.12,.4,.025,.015,-.14,.20]))
    champion = old.copy()
    val_cases = suite(vx,VALID,(0.,-2.,2.,-3.,3.,-4.,4.))
    best = guvenli_puan(runs(sim,states,base,champion,val_cases))
    with (path/"egitim.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.writer(f)
        w.writerow(("nesil","aday","egitim_puani","0_2N_ayakta","0_2N_toparladi",
                    "4N_toparladi","4N_ayakta","3N_toparladi","3N_ayakta"))
        for i in range(n):
            t = rng.choice(TUNE,3,replace=False)
            k = suite(vx,t[:1],(0.,-2.,2.,-3.,3.,-4.,4.)) + suite(vx,t[1:],(-4.,4.))
            scale = SCALES * max(.4, .89**i)
            deltas = rng.normal(size=(5,2,6))*scale
            p = [center,champion,old,*(center+deltas),*(center-deltas)]
            if i%4==0:
                p.append(champion+rng.normal(size=(2,6))*SCALES)
            p = [np.clip(a,LOW,HIGH) for a in p]
            ranking = sorted([(fitness(runs(sim,states,base,a,k)), j) for j,a in enumerate(p)],
                             reverse=True)
            elite = np.array([p[j] for _,j in ranking[:4]])
            center = .32*center + .68*elite.mean(axis=0)
            for a in (p[ranking[0][1]], center, p[ranking[1][1]]):
                result = guvenli_puan(runs(sim,states,base,a,val_cases))
                if result > best:
                    best,champion=result,a.copy()
            w.writerow((i+1,len(p),ranking[0][0],*best[:6]))
            f.flush()
            np.savez(path/"secilen.npz",agirliklar=base,yan_adim=champion)
            print(f"YAN ADIM {vx} {i+1}/{n}: {best[:6]}",flush=True)
    return champion


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hiz",type=float,choices=(0.,.15),required=True)
    p.add_argument("--nesil",type=int,default=10)
    p.add_argument("--seed",type=int,default=711)
    p.add_argument("--cikti",type=Path,required=True)
    args=p.parse_args()
    if args.nesil < 1:
        p.error("nesil en az 1 olmalı")
    args.cikti.mkdir(parents=True,exist_ok=True)
    vx=args.hiz
    with np.load(ROOT/"son-kontrol"/f"secilen_vx_{vx:.2f}.npz",allow_pickle=False) as f:
        base=f["agirliklar"]
    sim=YanAdim()
    states=snapshots(sim,vx,(*TUNE,*VALID),1.)
    selected=train(sim,states,base,vx,args.seed,args.nesil,args.cikti)
    before = np.tile(NULL,(2,1))
    forces=(0.,-1.,1.,-2.,2.,-3.,3.,-4.,4.)
    with (args.cikti/"kor_dogrulama.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.writer(f)
        w.writerow(("yer_surtunme","baslangic_beklemesi",*HEADER))
        for friction, wait in ((.60,1.10),(.50,1.34),(.70,1.58)):
            s=YanAdim()
            s.mj.model.geom("floor").friction[0]=friction
            fresh=snapshots(s,vx,BLIND,wait)
            cases=suite(vx,BLIND,forces)
            for ad,matrix,params in (("orijinal",np.zeros(SHAPE),before),("karma",base,before),
                                     ("yan_adim",base,selected)):
                data=runs(s,fresh,matrix,params,cases)
                w.writerows((friction,wait,ad,*case,*r) for case,r in data)
            f.flush()
            print(f"KÖR DOĞRULAMA {vx} sürtünme={friction}",flush=True)


if __name__=="__main__":
    main()
