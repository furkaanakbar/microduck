"""Checkpoint selection on independent seeds and blind acceptance tests."""
import argparse
import csv
import json
from itertools import product
from pathlib import Path
import numpy as np
import jax.numpy as jnp

from ppo_cpu import ROOT,DT,DIRECTIONS,TrainingDuck,PhaseDuck,starts,inputs,load,outputs,LIMIT,balance_engagement
from toparlanma import trial,old_parameters
from yone_duyarli import DirectionalDuck
from hareketler import Yuruyus,NORMAL,Profile,measure

SELECT=411109
BLIND=(411141,411149)
RUN_SELECT=(1.08,1.32)
RUN_TEST=(1.02,1.24,1.47,1.61)
CONDITIONS=[("on",0.),*((d,4.) for d in DIRECTIONS)]
GUARD=[(d,f) for d,f in product(("sag","sol"),(2.,3.))]


def numpy_actor(params):
    layers=[(np.array(w),np.array(b)) for w,b in params]
    def compute(x):
        for w,b in layers[:-1]:
            x=np.tanh(x@w+b)
        return (x@layers[-1][0]+layers[-1][1])[:-1]
    np.testing.assert_allclose(compute(np.zeros(layers[0][0].shape[0],np.float32)),
        np.asarray(outputs(params,jnp.zeros(layers[0][0].shape[0]))[0]),atol=1e-6)
    return compute


class EvaluationDuck(TrainingDuck):
    actor=None
    gated=False

    def step(self,vx=0.,**kwargs):
        self.residual=self.actor(inputs(self,vx,False)) if self.actor else np.zeros(len(self.legs))
        self.engagement=balance_engagement(self,vx) if self.actor and self.gated else 1.
        return super().step(vx=vx,**kwargs)


class RunningDuck(Yuruyus):
    def __init__(self,actor):
        super().__init__(NORMAL)
        self.actor=actor
        self.legs=[i for i,n in enumerate(self.mj.actuator_names) if n.startswith(("left_","right_"))]
        self.residual=np.zeros(len(self.legs))
        self.action_clock=-1

    def step(self,vx=0.,**kwargs):
        tick=self._counter//self.mj.decimation
        if self.actor and self.yuruyor and self.action_clock!=tick:
            self.residual=self.actor(inputs(self,vx,True))
            self.action_clock=tick
        return super().step(vx=vx,**kwargs)

    def policy_action(self,obs):
        action=super().policy_action(obs).copy()
        action[self.legs]+=LIMIT*np.tanh(self.residual)
        return action


def push_rows(sim,states,vx,seed,role,conditions):
    return [dict(vx=vx,seed=seed,start=k,model=role,force=f,yon=d if f else "yok",
                 **trial(sim,s,vx,d,f))
            for k,s in enumerate(states) for d,f in conditions]


def rank_push(rows):
    clean=sum(r["toparlandi"] for r in rows if not r["force"])
    groups=[]
    for vx in sorted({r["vx"] for r in rows}):
        groups.extend(sum(r["toparlandi"] for r in rows if r["vx"]==vx and r["yon"]==d) for d in DIRECTIONS)
    stand_lateral=sum(r["toparlandi"] for r in rows if r["vx"]==0. and r["yon"] in ("sol","sag"))
    return clean,stand_lateral,min(groups),sum(groups),round(sum(r["gozlem_s"] for r in rows),3)


def rank_run(data):
    return (sum(r["kosma"] for r in data),sum(r["ayakta"] for r in data),
            sum(r["ucus_ge_20ms"] for r in data),sum(r["sure_s"] for r in data),
            -sum(r["egim_deg"] for r in data))


def write(path,rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("task",choices=("walk4","balance4","run"))
    p.add_argument("checkpoint_dir",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--selection-only",action="store_true")
    p.add_argument("--selection-seed",type=int,default=SELECT)
    p.add_argument("--blind-seeds",type=int,nargs=2,default=BLIND)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    paths=sorted(args.checkpoint_dir.glob("adim_*.npz"))
    if not paths:
        p.error("No training checkpoint")
    models={x.name:numpy_actor(load(x)[0]) for x in paths}
    gates=set()
    for path in paths:
        with np.load(path,allow_pickle=False) as saved:
            gates.add(bool(saved["gated"]) if "gated" in saved else False)
    if len(gates)!=1:
        p.error("Do not mix checkpoints with different engagement settings")
    gated=gates.pop()
    selection={}
    if args.task=="run":
        profile=Profile(1.28,0.,0.)
        def evaluate(actor,starts,role):
            return [dict(model=role,**measure("kosma",w,profile,simulator=RunningDuck(actor))) for w in starts]
        selection={k:rank_run(evaluate(m,RUN_SELECT,k)) for k,m in models.items()}
        chosen=max(selection,key=selection.get)
        rows=[] if args.selection_only else evaluate(None,RUN_TEST,"onnx")+evaluate(models[chosen],RUN_TEST,"ppo")
    else:
        speeds=(0.,.15) if args.task=="balance4" else (.15,)
        sim=EvaluationDuck()
        sim.gated=gated
        standing=np.array(json.loads((ROOT/"sonuclar/durus_ayar.json").read_text())["parameter"])
        for k,actor in models.items():
            sim.actor=actor
            evaluation=[]
            for vx in speeds:
                sim.par=standing.copy() if not vx else np.zeros_like(standing)
                evaluation.extend(push_rows(sim,starts(PhaseDuck(),vx,args.selection_seed,7),vx,args.selection_seed,k,CONDITIONS))
            selection[k]=rank_push(evaluation)
        chosen=max(selection,key=selection.get)
        rows=[]
        for vx in (() if args.selection_only else speeds):
            sim.par=standing.copy() if not vx else np.zeros_like(standing)
            ref=DirectionalDuck() if vx else None
            if ref:
                ref.set_legacy(old_parameters(vx))
                ref.params=np.array(json.loads((ROOT/"sonuclar/yon_ayar.json").read_text())["results"][str(vx)]["settings"])
            for seed in args.blind_seeds:
                states=starts(PhaseDuck(),vx,seed,27)
                for role,actor in (("onnx",None),("ppo",models[chosen])):
                    sim.actor=actor
                    rows.extend(push_rows(sim,states,vx,seed,role,CONDITIONS+GUARD))
                if ref:
                    rows.extend(push_rows(ref,states,vx,seed,"yon_referans",CONDITIONS+GUARD))
    (args.out/"secim.json").write_text(json.dumps(dict(selection=selection,chosen=chosen,
        fit_checkpoint_directory=args.checkpoint_dir.name,selection_seed=args.selection_seed,blind=args.blind_seeds,gated=gated,
        run_selection=RUN_SELECT,run_blind=RUN_TEST),indent=2))
    if rows:
        write(args.out/"kor_test.csv",rows)
    print(args.task,chosen,selection[chosen],len(rows),flush=True)


if __name__=="__main__":
    main()
