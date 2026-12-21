"""Fizik açık karşılaştırma, aynı kamera açısında mesh animasyonu."""
from dataclasses import replace
from itertools import product
import json

import matplotlib.pyplot as plt
import mujoco
import numpy as np
from PIL import Image, ImageDraw

from faz_denge import OUT,write
from hareketler import Yuruyus,STYLE,SECILEN,create,measure,setting


class StyleDuck(Yuruyus):
    def __init__(self, style, params):
        lift, reach, _,_,_,_=params
        base=SECILEN if style=="subay" else STYLE
        super().__init__(replace(base,ileri_mm=reach,yukari_mm=lift))
        self.style=style
        self.params=params

    def _policy_tick(self):
        _,_,straight,pitch,roll,cadence=self.params
        d,m=self.mj.data,self.mj.model
        old=d.ctrl.copy()
        phase=2*np.pi*self.mj.imitation_i/27.
        if self.style=="sener-sen" and self.yuruyor:
            self.head_offsets=(.035*np.sin(phase),pitch*np.sin(2*phase),
                               .12*np.sin(phase),.08*np.cos(phase))
            self.mj.phase_frequency_factor=self.secim.tempo*(1+cadence*np.cos(phase))
        super()._policy_tick()
        if not self.yuruyor:
            return
        forward,left=self.eksenler()
        up=d.xmat[self.govde].reshape(3,3)[:,2]
        for side,(geom,_,dofs,motors) in enumerate(self.tabanlar):
            duration=self.hava_suresi[side]
            arc=np.sin(np.pi*min(duration/self.secim.salinim_s,1.))**2
            if self.style=="subay":
                # Knee extension in the swing nullspace of foot height and
                # pitch, with a weak stance feedback on torso pitch.
                if arc:
                    mujoco.mj_jacGeom(m,d,self.jac,self.jac_aci,geom)
                    j=np.stack((.40*forward@self.jac[:,dofs],self.jac[2,dofs],
                                .055*left@self.jac_aci[:,dofs]))
                    n=np.zeros(len(dofs))
                    name=f'{"left" if side==0 else "right"}_knee'
                    n[list(motors).index(m.actuator(name).id)]=-1.
                    null=n-j.T@np.linalg.solve(j@j.T+.00006*np.eye(3),j@n)
                    d.ctrl[motors]+=straight*arc*null
                else:
                    name=f'{"left" if side==0 else "right"}_ankle'
                    d.ctrl[m.actuator(name).id]+=pitch*(forward@up)
            else:
                name=f'{"left" if side==0 else "right"}_hip_roll'
                d.ctrl[m.actuator(name).id]+=roll*np.sin(phase+side*np.pi)*(.3+.7*arc)
        limit=self.mj.max_motor_velocity*.02
        d.ctrl[:]=np.clip(np.clip(d.ctrl,old-limit,old+limit),*m.actuator_ctrlrange.T)
        self.onceki_komut=d.ctrl.copy()


def assess(style, par, wait, trace=None):
    sim=StyleDuck(style,par) if par else create(style)
    return measure(style,wait,trace=trace,simulator=sim)


def score(style,r):
    valid=bool(r["ayakta"] and r["hiz_m_s"]>.06 and r["egim_deg"]<=22.)
    if not valid:
        return 0,-r["egim_deg"]
    rise=min(r[k] or 0 for k in ("sol_yukseklik_mm","sag_yukseklik_mm"))
    reach=min(r[k] or 0 for k in ("sol_uzanma_m","sag_uzanma_m"))
    knee=max(r[k] or 90 for k in ("sol_diz_deg","sag_diz_deg"))
    if style=="subay":
        return 1,1000*reach+rise-.80*knee-.6*r["egim_deg"]
    return 1,rise-.6*r["egim_deg"]-20*abs(r["yanal_m"])


class Camera:
    """Orthographic CPU preview from MuJoCo geom transforms and mesh triangles."""
    def __init__(self,sim):
        self.mesh=[]
        m=sim.mj.model
        for i in range(m.ngeom):
            if m.geom_type[i]!=mujoco.mjtGeom.mjGEOM_MESH or m.geom_group[i]!=2:
                continue
            mesh=m.geom_dataid[i]
            nv,nf=m.mesh_vertnum[mesh],m.mesh_facenum[mesh]
            v,f=m.mesh_vertadr[mesh],m.mesh_faceadr[mesh]
            rgb=m.geom_rgba[i,:3]
            if m.geom_matid[i]>=0:
                rgb=m.mat_rgba[m.geom_matid[i],:3]
            self.mesh.append((i,m.mesh_vert[v:v+nv].copy(),m.mesh_face[f:f+nf].copy(),rgb))
        sight=np.array([.20,-.97,.19]); sight/=np.linalg.norm(sight)
        x=np.cross([0,0,1.],sight); x/=np.linalg.norm(x)
        self.rotation=np.stack((x,np.cross(sight,x),sight))

    def frame(self,sim,label):
        d=sim.mj.data
        im=Image.new("RGB",(300,254),"#eef1f5")
        draw=ImageDraw.Draw(im)
        origin=np.array([*sim.pose()[:2],.145])
        scale=530
        ref=np.array([149.,139.])
        for delta in (-.20,-.10,0,.10,.20):
            a=np.array([[-.22,delta,0.],[.22,delta,0.]])
            u=((a+np.r_[origin[:2],0]-origin)@self.rotation.T)[:,:2]*[scale,-scale]+ref
            draw.line([tuple(p) for p in u],fill="#aab2bd")
        faces=[]
        for i,verts,indices,rgb in self.mesh:
            rot=d.geom_xmat[i].reshape(3,3)
            world=verts@rot.T+d.geom_xpos[i]-origin
            view=world@self.rotation.T
            tri=view[indices]
            normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            light=np.clip(normal@np.array([-.28,.65,.69])/np.maximum(1e-10,np.linalg.norm(normal,axis=1)),0.,1.)
            for k,face in enumerate(tri):
                p=face[:,:2]*[scale,-scale]+ref
                color=tuple(np.asarray(np.clip((.61+.39*light[k])*rgb*255,0,255),dtype=int))
                faces.append((float(face[:,2].mean()),[tuple(q) for q in p],color))
        for _,points,color in sorted(faces,key=lambda face:face[0]):
            draw.polygon(points,fill=color)
        draw.text((12,11),label,fill="#152536")
        return im


def montage(images,columns):
    w,h=images[0].size
    out=Image.new("RGB",(columns*w,((len(images)+columns-1)//columns)*h),"white")
    for j,im in enumerate(images):
        out.paste(im,(j%columns*w,j//columns*h))
    return out


def capture(styles):
    prepared=[]
    for key,label,par in styles:
        sim=StyleDuck(key,par) if par else create(key)
        sim.run(1.26)
        sim.yuruyor=True
        sim.mj.phase_frequency_factor=setting(key)[2]
        prepared.append((sim,Camera(sim),label))
    frames=[]
    markers=[]
    for i in range(126):
        for sim,_,_ in prepared:
            sim.step(vx=.15)
        if i%4==0:
            frames.append(montage([cam.frame(sim,label) for sim,cam,label in prepared],len(styles)))
            markers.append(max(prepared[-1][0].taban_mm()))
    apex=max(range(4,len(frames)-4),key=lambda j:markers[j])
    return frames, (apex-2,apex,apex+2)


def main():
    OUT.mkdir(exist_ok=True)
    chosen={}
    comparisons=[]
    selected={}
    mainstyles=("subay","sener-sen")
    for style in mainstyles:
        if style=="subay":
            pool=[(h,r,k,.35,0.,0.) for h,r,k in product((19,25),(20,30),(.26,.46))]
        else:
            pool=[(h,13,0.,p,.07,c) for h,p,c in product((16,22),(.14,.21),(.07,.16))]
        fit=[assess(style,a,1.12) for a in pool]
        candidates=sorted(range(len(pool)),key=lambda i:score(style,fit[i]),reverse=True)[:3]
        sel={i:assess(style,pool[i],1.34) for i in candidates}
        if style=="sener-sen":
            idx=max(candidates,key=lambda i:(score(style,sel[i])[0],
                min(score(style,sel[i])[0],score(style,fit[i])[0]),pool[i][3]+pool[i][5],score(style,sel[i])[1]))
        else:
            idx=max(candidates,key=lambda i:score(style,sel[i]))
        chosen[style]=pool[idx]
        selected[style]=dict(pool=pool,fit=fit,selection=sel,index=idx)
    styles=[("normal","Normal",None)]
    for key,label in (("subay","Subay"),("sener-sen","Mizahi")):
        styles += [(key,label+" - onceki",None),(key,label+" - aday",chosen[key])]
    traces=[]
    for key,label,a in styles:
        for w in (1.00,1.20,1.38,1.48):
            trace=[] if w==1.20 else None
            r=assess(key,a,w,trace)
            comparisons.append(dict(grup=label,**r))
            if trace:
                traces.append((label,np.asarray(trace)))
    write("stil_test.csv",comparisons)
    (OUT/"stil_checkpoint.json").write_text(json.dumps(selected,indent=2))
    motors=create("normal").mj.actuator_names
    motor_rows=[]
    fig,axes=plt.subplots(4,1,sharex=True,figsize=(10,8))
    for label,v in traces:
        for row in v:
            motor_rows.append(dict(grup=label,t=row[0],sol=row[1],sag=row[2],tilt=row[3],
                 **{f"angle_{n}":q for n,q in zip(motors,row[4:18])},
                 **{f"target_{n}":q for n,q in zip(motors,row[18:32])}))
        for ax,motor in zip(axes,("left_hip_pitch","left_knee","left_ankle","head_pitch")):
            j=motors.index(motor)
            cut=(v[:,0]>=1.)&(v[:,0]<=2.1)
            ax.plot(v[cut,0],v[cut,4+j],label=label)
            ax.set_ylabel(motor+" °")
            ax.grid(alpha=.25)
    axes[0].legend(fontsize=7,ncol=3)
    axes[-1].set_xlabel("Zaman (s)")
    fig.tight_layout()
    fig.savefig(OUT/"stil_motor.png",dpi=135)
    plt.close(fig)
    write("stil_motor.csv",motor_rows)
    for i,key in enumerate(mainstyles):
        group=[styles[0],*styles[1+2*i:3+2*i]]
        frames, poses=capture(group)
        frames[0].save(OUT/f"{key}_karsilastirma.gif",save_all=True,append_images=frames[1:],
                       duration=80,loop=0,optimize=True)
        montage([frames[j] for j in poses],1).save(OUT/f"{key}_poz.png")


if __name__=="__main__":
    main()
