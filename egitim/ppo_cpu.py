"""Native MuJoCo rollouts and JAX/Optax PPO for a trainable leg policy."""
import argparse
import json
from pathlib import Path
import sys
import time

import jax
import jax.numpy as jnp
import numpy as np
import optax
from flax import serialization

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"deneyler"))
from durus_denge import StandDuck
from faz_denge import PhaseDuck,starts
from toparlanma import DT,DIRECTIONS

LEG_COUNT=10
LIMIT=0.85  # Residual units before the existing ONNX 0.25 rad scale.
STD=.22


def inputs(sim,vx,run):
    m,d=sim.mj.model,sim.mj.data
    rid=m.joint(sim.mj.floating_base_name).dofadr[0]
    joints=m.actuator_trnid[:,0]
    forward,left=sim.eksenler()
    speed=d.qvel[rid:rid+3]
    phase=sim.mj.imitation_i*2*np.pi/27
    up=d.xmat[sim.govde].reshape(3,3)[:,2]
    return np.asarray(np.r_[2*(d.qpos[m.jnt_qposadr[joints]]-sim.mj.default_actuator),
        .10*d.qvel[m.jnt_dofadr[joints]], .35*d.sensor("gyro").data,
        .09*d.sensor("accelerometer").data,4*np.array([up@forward,up@left,up[2]-1]),
        3*np.array([speed@forward,speed@left,speed[2]]),8*(sim.pose()[2]-.16),
        sim.mj.get_feet_contacts(d),np.cos(phase),np.sin(phase),vx/.15,float(run)],np.float32).clip(-8,8)


class TrainingDuck(StandDuck):
    def __init__(self):
        super().__init__()
        self.legs=[i for i,n in enumerate(self.mj.actuator_names) if n.startswith(("left_","right_"))]
        self.residual=np.zeros(LEG_COUNT)
        self.engagement=1.

    def policy_action(self,obs):
        original=super().policy_action(obs).copy()
        original[self.legs]+=self.engagement*LIMIT*np.tanh(self.residual)
        return original


def balance_engagement(sim,vx):
    """Leave the working policy in control during quiet nominal gait."""
    d=sim.mj.data
    forward,left=sim.eksenler()
    up=d.xmat[sim.govde].reshape(3,3)[:,2]
    index=sim.mj.model.joint(sim.mj.floating_base_name).dofadr[0]
    v=d.qvel[index:index+3]
    if vx:
        return float(np.clip((max(abs(v@left),abs(v@forward-.10)*.60,
                                  1.1*np.linalg.norm(up[:2]))-.145)/.115,0.,1.))
    # Stationary residual acts sagittally. The proven lateral stance stays in charge.
    return float(np.clip((abs(v@forward)+.72*abs(up@forward)-.085)/.14,0.,1.) *
                 np.clip(1.25-6.*abs(v@left),0.,1.))


class Episode:
    def __init__(self,task,seed,gated=False):
        self.task=task
        self.gated=gated
        self.rng=np.random.default_rng(seed)
        self.sim=TrainingDuck()
        self.par=np.array(json.loads((ROOT/"sonuclar/durus_ayar.json").read_text())["parameter"])
        modes=(0.,.15) if task=="balance4" else (.15,)
        self.bank={vx:starts(PhaseDuck(),vx,seed+19,23) for vx in modes}
        self.floor=self.sim.mj.model.geom("floor").id
        self.reset()

    def reset(self):
        self.vx=float(self.rng.choice(list(self.bank)))
        bank=self.bank[self.vx]
        self.sim.yukle(bank[int(self.rng.integers(len(bank)))])
        self.sim.par=self.par.copy() if not self.vx else np.zeros_like(self.par)
        self.sim.residual[:]=0.
        self.sim.mj.phase_frequency_factor=1.28 if self.task=="run" else 1.
        self.tick,self.flight,self.last_foot,self.last_launch=0,0,None,None
        power=float(self.rng.choice((0.,2.,3.,4.,4.,4.)))
        direction=list(DIRECTIONS.values())[int(self.rng.integers(4))]
        self.force=power*(np.array(direction)@np.stack(self.sim.eksenler()))
        self.onset=int(self.rng.integers(4,23))
        return inputs(self.sim,self.vx,self.task=="run")

    def step(self,action):
        d=self.sim.mj.data
        self.sim.residual=action
        self.sim.engagement=balance_engagement(self.sim,self.vx) if self.gated else 1.
        is_run=self.task=="run"
        d.xfrc_applied[self.sim.govde,:3]=self.force if (
            not is_run and self.onset<=self.tick<self.onset+50) else 0.
        flight_reward=0.
        if is_run:
            for _ in range(round(DT/self.sim.mj.sim_dt)):
                self.sim.step(vx=self.vx,seconds=self.sim.mj.sim_dt)
                foot=self.sim.mj.get_feet_contacts(d)
                if any(self.floor in (c.geom1,c.geom2) for c in d.contact):
                    if self.flight>=10 and self.last_foot is not None and self.last_foot!=self.last_launch:
                        flight_reward+=.50
                        self.last_launch=self.last_foot
                    self.flight=0
                    if sum(foot)==1:
                        self.last_foot=int(foot[1])
                else:
                    self.flight+=1
                    if 5<=self.flight<=19:
                        flight_reward+=.026
        else:
            self.sim.step(vx=self.vx)
        self.tick+=1
        x=inputs(self.sim,self.vx,is_run)
        forward,left=self.sim.eksenler()
        qvel=d.qvel[self.sim.mj.model.joint(self.sim.mj.floating_base_name).dofadr[0]:]
        tilt=float(np.degrees(np.arccos(np.clip(d.xmat[self.sim.govde,8],-1.,1.))))
        fallen=self.sim.pose()[2]<.10 or tilt>=60.
        vx=forward@qvel[:3]
        lateral=left@qvel[:3]
        target=.22 if is_run else (.11 if self.vx else 0.)
        track=np.exp(-14*(vx-target)**2-4*lateral*lateral)
        reward=.45+.5*track-1.1*(tilt/42.)**2-.025*np.mean(np.tanh(action)**2)+flight_reward
        if fallen:
            reward-=7.
        return x,float(reward),fallen or self.tick>=235


def params_init(n,seed):
    rng=np.random.default_rng(seed)
    def layer(i,o,gain):
        w=rng.normal(size=(i,o)).astype(np.float32)*(gain/np.sqrt(i))
        return jnp.asarray(w),jnp.zeros(o)
    return [layer(n,64,1.),layer(64,64,1.),layer(64,LEG_COUNT+1,.01)]


@jax.jit
def outputs(params,x):
    for w,b in params[:-1]:
        x=jnp.tanh(x@w+b)
    w,b=params[-1]
    y=x@w+b
    return y[...,:LEG_COUNT],y[...,-1]


def logp(action,mean):
    return -.5*jnp.sum(((action-mean)/STD)**2,axis=-1)


def clipped_loss(params,x,a,old,adv,returns):
    mean,value=outputs(params,x)
    ratio=jnp.exp(jnp.clip(logp(a,mean)-old,-12.,12.))
    p=jnp.minimum(ratio*adv,jnp.clip(ratio,.8,1.2)*adv)
    return -p.mean()+.45*jnp.square(returns-value).mean()


OPT=optax.chain(optax.clip_by_global_norm(.65),optax.adam(2.5e-4))


@jax.jit
def gradient_step(params,opt_state,*batch):
    loss,grads=jax.value_and_grad(clipped_loss)(params,*batch)
    changes,opt_state=OPT.update(grads,opt_state,params)
    return optax.apply_updates(params,changes),opt_state,loss


def save(path,params,opt_state,steps,task,seed,elapsed,gated):
    checkpoint=path/f"adim_{steps:08d}.npz"
    temp=path/".checkpoint.npz"
    np.savez_compressed(temp, **{f"{k}_{j}":np.array(a) for j,layer in enumerate(params)
                               for k,a in zip(("w","b"),layer)},
        task=task,seed=seed,steps=steps,elapsed_s=elapsed,gated=gated)
    temp.replace(checkpoint)
    opt_file=path/f"adim_{steps:08d}.opt"
    temp_opt=path/".checkpoint.opt"
    temp_opt.write_bytes(serialization.to_bytes(opt_state))
    temp_opt.replace(opt_file)
    return checkpoint


def load(path):
    with np.load(path,allow_pickle=False) as f:
        params=[(jnp.asarray(f[f"w_{j}"]),jnp.asarray(f[f"b_{j}"])) for j in range(3)]
        return params,int(f["steps"]),str(f["task"]),int(f["seed"]),float(f["elapsed_s"])


def fit(args):
    clock=time.monotonic()
    rng=np.random.default_rng(args.seed)
    environments=[Episode(args.task,args.seed+1000*k,args.gated) for k in range(args.envs)]
    obs=np.stack([env.reset() for env in environments])
    params=params_init(obs.shape[1],args.seed)
    state=OPT.init(params)
    done_steps,previous_elapsed=0,0.
    if args.resume:
        params,done_steps,task,seed,previous_elapsed=load(args.resume)
        if (task,seed)!=(args.task,args.seed):
            raise ValueError("Resume task and seed must match the checkpoint")
        with np.load(args.resume,allow_pickle=False) as saved:
            gated=bool(saved["gated"]) if "gated" in saved else False
        if gated!=args.gated:
            raise ValueError("Resume requires the same engagement setting")
        state=serialization.from_bytes(OPT.init(params),args.resume.with_suffix(".opt").read_bytes())
        rng=np.random.default_rng(args.seed+done_steps)
    args.out.mkdir(parents=True,exist_ok=True)
    n=done_steps
    baseline=[np.array(w,copy=True) for w,b in params]
    while n<args.steps:
        observations,actions,logps,values,rewards,terminals=[],[],[],[],[],[]
        for _ in range(args.horizon):
            mean,v=outputs(params,jnp.asarray(obs))
            mean=np.asarray(mean)
            a=(mean+rng.normal(0,STD,mean.shape)).astype(np.float32)
            old=-.5*np.square((a-mean)/STD).sum(axis=-1)
            observations.append(obs)
            actions.append(a)
            logps.append(old)
            values.append(np.asarray(v))
            steps=[env.step(act) for env,act in zip(environments,a)]
            rewards.append([s[1] for s in steps])
            terminals.append([s[2] for s in steps])
            obs=np.stack([env.reset() if s[2] else s[0] for env,s in zip(environments,steps)])
        bootstrap=np.asarray(outputs(params,jnp.asarray(obs))[1])
        v=np.asarray(values)
        r=np.asarray(rewards,np.float32)
        done=np.asarray(terminals)
        gae=np.zeros(args.envs,np.float32)
        adv=np.empty_like(v)
        for t in reversed(range(args.horizon)):
            continuation=1.-done[t]
            delta=r[t]+.99*bootstrap*continuation-v[t]
            gae=delta+.99*.95*continuation*gae
            adv[t]=gae
            bootstrap=v[t]
        target=adv+v
        adv=(adv-adv.mean())/(adv.std()+1e-6)
        samples=(np.vstack(observations),np.vstack(actions),np.ravel(logps),adv.ravel(),target.ravel())
        size=args.envs*args.horizon
        for _ in range(4):
            for idx in np.split(rng.permutation(size),size//args.batch):
                params,state,loss=gradient_step(params,state,*[x[idx] for x in samples])
        n+=size
        elapsed=time.monotonic()-clock+previous_elapsed
        row=dict(step=n,reward=float(r.mean()),ends=int(done.sum()),loss=float(loss),elapsed_s=round(elapsed,3),
                 actor_delta=float(np.linalg.norm(np.asarray(params[-1][0])[:,:LEG_COUNT]-baseline[-1][:,:LEG_COUNT])))
        with (args.out/"progress.jsonl").open("a") as file:
            file.write(json.dumps(row)+"\n")
        if n%args.save_every==0 or n>=args.steps:
            checkpoint=save(args.out,params,state,n,args.task,args.seed,elapsed,args.gated)
            print(checkpoint.name,row,flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("task",choices=("walk4","balance4","run"))
    p.add_argument("--steps",type=int,default=20480)
    p.add_argument("--envs",type=int,default=2)
    p.add_argument("--horizon",type=int,default=128)
    p.add_argument("--batch",type=int,default=128)
    p.add_argument("--seed",type=int,default=41001)
    p.add_argument("--save-every",type=int,default=4096)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--resume",type=Path)
    p.add_argument("--gated",action="store_true")
    args=p.parse_args()
    size=args.envs*args.horizon
    if min(args.envs,args.horizon,args.batch,args.steps,args.save_every)<=0 or size%args.batch or args.steps%size or args.save_every%size:
        p.error("Batch must divide rollout; steps and save interval must be rollout multiples")
    if args.gated and args.task=="run":
        p.error("--gated applies to walking or balance only")
    fit(args)


if __name__=="__main__":
    main()
