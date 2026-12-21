"""Mevcut yürüyüş, konum ve görüntüye ek olarak görüntü kaybından arama."""
import argparse
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import mujoco
import numpy as np

from kalkma import DT, OUT, RecoveryDuck, write_rows
from parkur import COURSES, camera_image, command, cross_track, tangent
from toparlanma import DIRECTIONS

MODES = ("normal", "konum", "goruntu", "goruntu-arama")
STARTS = ((0., 0., 0.), (.12, -.018, -7.), (.26, .018, 7.))
SECONDS = 15.
GOAL = .78


@dataclass(frozen=True)
class Case:
    friction: float = .60
    wind: float = 0.
    pulses: tuple = ()
    missing: tuple = ()
    outside_view: bool = False


CASES = {
    "normal": Case(),
    "kaygan": Case(friction=.15),
    "ruzgar": Case(wind=8.),
    "itme1": Case(pulses=((3., 4., 1., "sol"),)),
    "itme2": Case(pulses=((3., 4., 2., "sol"),)),
    "itme3": Case(pulses=((3., 4., 3., "sol"),)),
    "itme4": Case(pulses=((3., 4., 4., "sol"),)),
    "ters2": Case(pulses=((3., 4., 2., "sag"),)),
    "on2": Case(pulses=((3., 4., 2., "on"),)),
    "arka2": Case(pulses=((3., 4., 2., "arka"),)),
    "coklu": Case(pulses=((3., 4., 1., "sol"), (6., 7., 2., "sag"))),
    "birlesik": Case(friction=.15, wind=8., pulses=((3., 4., 2., "sag"),)),
    "kayip": Case(missing=((3., 5.2),)),
    "kayip-itme": Case(pulses=((3., 4., 2., "sol"),), missing=((3., 5.2),)),
    "goruntu-disi": Case(outside_view=True),
}


def angle_error(angle):
    return float(np.arctan2(np.sin(angle), np.cos(angle)))


class ImageSearch:
    """Pixel-only follow, short memory and a bounded alternate scan."""
    def __init__(self):
        self.missing = 0.
        self.visible = False
        self.last_turn = 0.
        self.scan_sign = 1.
        self.scan_index = 0
        self.scan_yaw = None

    def step(self, gray, imu_yaw):
        speed, turn, offset, heading = command(gray)
        if offset is not None:
            previous_gap = self.missing
            self.missing = 0.
            self.last_turn = turn
            if abs(turn) > .07:
                self.scan_sign = int(np.sign(turn))
            self.visible = True
            self.scan_yaw = None
            self.scan_index = 0
            # Keep the established response when the line is visible. Slow briefly
            # on reacquisition, when an edge-of-image fit is less reliable.
            speed = min(speed,.10) if previous_gap >= .25 else speed
            return speed, turn, True, "izle", offset, heading
        self.missing += .10
        if self.visible and self.missing <= .41:
            return .085, .65*self.last_turn, False, "kisa-hafiza", None, None
        # Sweep around the measured yaw at loss. A static floor line cannot be
        # located from a blank frame, so use no global x/y in this controller.
        if self.scan_yaw is None:
            self.scan_yaw = imu_yaw
        offsets = (.58, -.58, 1.06, -1.06, 0.)
        deviation = angle_error(self.scan_yaw + self.scan_sign*offsets[self.scan_index] - imu_yaw)
        if abs(deviation) < .11:
            self.scan_index = (self.scan_index+1) % len(offsets)
            deviation = angle_error(self.scan_yaw + self.scan_sign*offsets[self.scan_index] - imu_yaw)
        return 0., float(np.clip(2.1*deviation,-.75,.75)), False, "ara", None, None


def input_step(sim, course, mode, hidden, tracker):
    if mode == "normal":
        return .15, 0., None, "acik-cevrim", None, None
    if mode == "konum":
        x,y,_,_ = sim.pose()
        error = cross_track(x,y,course)
        delta = angle_error(tangent(x+.16,course)-sim._yaw())
        turn = float(np.clip(1.45*delta-3.2*error,-.60,.60))
        return .15-.026*abs(turn)/.60,turn,True,"izle",None,None
    d = sim.data
    gray = (np.full((64,96),226,dtype=np.uint8) if hidden else
            camera_image(d.xpos[sim.govde],d.xmat[sim.govde].reshape(3,3),course))
    if mode == "goruntu-arama":
        w,a,b,c = d.sensor("orientation").data
        yaw = np.arctan2(2*(w*c+a*b), 1-2*(b*b+c*c))
        return tracker.step(gray, yaw)
    speed, turn, offset, heading = command(gray)
    return speed, turn, offset is not None, "izle" if offset is not None else "dur", offset, heading


def initial(sim, course, start):
    wait, shift, degrees = start
    sim.yukle(sim.initial)
    sim.run(1.+wait)
    base = sim._qadr
    data = sim.data
    data.qpos[base+1] += shift
    angle = np.deg2rad(degrees) + tangent(float(data.qpos[base]),course)
    rotation = np.array([np.cos(angle/2),0.,0.,np.sin(angle/2)])
    q = data.qpos[base+3:base+7]
    mujoco.mju_mulQuat(q, rotation, q.copy())
    mujoco.mj_forward(sim.model,data)
    sim._yaw_prev = sim._yaw()
    return sim.kaydet()


def case_end(case):
    return max([4.]+[b for _,b,*_ in case.pulses]+[b for _,b in case.missing])


@dataclass
class RouteFrame:
    t: float
    x: float
    y: float
    error: float
    yaw: float
    tilt: float
    force: np.ndarray
    wind: float
    hidden: bool
    visible: bool | None
    state: str
    vx: float
    wz: float
    image_offset: float | None
    image_heading: float | None
    period: str
    fell: bool

    def row(self):
        return dict(t_s=round(self.t,3),x_m=round(self.x,6),y_m=round(self.y,6),
                    sapma_cm=round(100*self.error,4),yon_hata_deg=round(self.yaw,4),egim_deg=round(self.tilt,4),
                    fx_N=round(self.force[0],6),fy_N=round(self.force[1],6),ruzgar_m_s=self.wind,
                    gizli=int(self.hidden),goruldu=None if self.visible is None else int(self.visible),
                    durum=self.state,vx=round(self.vx,6),wz=round(self.wz,6),pencere=self.period,
                    goruntu_ofseti=self.image_offset,goruntu_yonu=self.image_heading,dustu=int(self.fell))


def route_trial(sim, state, course, mode, case, draw=None, seconds=SECONDS):
    sim.model.geom_friction[sim.floor,0] = case.friction
    sim.model.opt.wind[:] = 0.
    sim.model.opt.density = 1.2 if case.wind else 0.
    sim.model.opt.viscosity = .00002 if case.wind else 0.
    sim.yukle(state)
    initial_x = sim.pose()[0]
    frames = []
    tracker = ImageSearch()
    pulse_vectors = {}
    return_time = acquired = None
    out = False
    corridor = 0
    hidden_lost, lost, incomplete = False, False, False
    first_loss = reacquired_at = None
    end = case_end(case)
    for tick in range(round(seconds/DT)):
        now = round(tick*DT, 4)
        force = np.zeros(3)
        for a,b,magnitude,direction in case.pulses:
            if a <= now < b:
                if a not in pulse_vectors:
                    pulse_vectors[a] = magnitude * (np.array(DIRECTIONS[direction]) @ np.stack(sim.eksenler()))
                force += pulse_vectors[a]
        wind = case.wind if 3. <= now < 4. else 0.
        hidden = any(a <= now < b for a,b in case.missing)
        sim.data.xfrc_applied[sim.govde,:3] = force
        sim.model.opt.wind[:] = (0.,wind,0.)
        if tick % 5 == 0:
            vx,wz,visible,behavior,off,head = input_step(sim,course,mode,hidden,tracker)
            lost |= visible is False
            if visible is False and first_loss is None:
                first_loss = now
            if visible and first_loss is not None and reacquired_at is None:
                reacquired_at = now
            if hidden:
                hidden_lost |= visible is False
            if hidden_lost and not hidden and visible and acquired is None:
                acquired = now
        sim.step(vx=vx,wz=wz)
        x,y,z,_ = sim.pose()
        error = cross_track(x,y,course)
        yaw = float(np.degrees(angle_error(sim._yaw()-tangent(x,course))))
        tilt = sim.sense()[1]
        fell = z < .10 or tilt >= 60
        inside = abs(error)<=.05 and abs(yaw)<=10
        if (now >= 3 or case.outside_view) and not inside:
            out = True
        if now >= (0. if case.outside_view else end) and inside and not fell and out:
            corridor += 1
            if corridor == 50:
                return_time = now + DT - (0. if case.outside_view else end) if return_time is None else return_time
        else:
            corridor = 0
        frame = RouteFrame(now+DT,x,y,error,yaw,tilt,force,wind,hidden,visible,
                           behavior,vx,wz,off,head,"once" if now<3 else "sonra" if now>=end else "sira",fell)
        frames.append(frame)
        if draw and (tick % 2 == 0 or fell) and not draw(sim,frame):
            incomplete = True
            break
        if fell:
            break
    sim.data.xfrc_applied[sim.govde,:3] = 0.
    sim.model.opt.wind[:] = 0.
    rms = lambda v: float(np.sqrt(np.mean(np.square(v))))
    lasted = not fell and not incomplete
    walking = lasted and all(frames[i].x-frames[i-50].x>=.025 for i in range(50,len(frames)))
    continued = lasted and len(frames)>50 and frames[-1].x-frames[-51].x>=.04
    reached = lasted and x-initial_x>=GOAL
    result = dict(dustu=int(fell),kesildi=int(incomplete),sure_s=round(frames[-1].t,3),cikti=int(out),
                  dondu=int(return_time is not None),donus_s=None if return_time is None else round(return_time,3),
                  kaybetti=int(lost),ortulu_kayip=int(hidden_lost),yeniden_buldu=int(acquired is not None),
                  yeniden_bulma_s=None if acquired is None else round(acquired-end,3),
                  herhangi_kayip_s=None if first_loss is None else round(first_loss,3),
                  ilk_bulma_s=None if reacquired_at is None else round(reacquired_at-first_loss,3),
                  hedefe_vardi=int(reached),ilerleme_m=round(x-initial_x,5),
                  kesintisiz=int(walking),sonda_yurudu=int(continued),
                  dondu_ve_yurudu=int(return_time is not None and continued),
                  takip_basari=int(reached and rms([f.error for f in frames]) <= .05),
                  maks_cm=round(max(abs(f.error) for f in frames)*100,4),
                  rms_cm=round(rms([f.error for f in frames])*100,4),
                  yon_rms_deg=round(rms([f.yaw for f in frames]),4))
    for period in ("once","sira","sonra"):
        a = [f for f in frames if f.period == period]
        result[f"{period}_rms_cm"] = round(100*rms([f.error for f in a]),4) if a else None
        result[f"{period}_yon_rms_deg"] = round(rms([f.yaw for f in a]),4) if a else None
    return result,frames


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=OUT)
    p.add_argument("--cases",nargs="+",choices=tuple(CASES),default=tuple(CASES))
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    sim=RecoveryDuck("orijinal")
    summaries=[]
    with (args.output/"rota_iz.csv.gz").open("wb") as stream:
        import csv
        import gzip
        import io
        # Deterministic gzip header. Write one trial at a time.
        with gzip.GzipFile(filename="", mode="wb", fileobj=stream, mtime=0) as zipfile:
            with io.TextIOWrapper(zipfile,encoding="utf-8",newline="") as text:
                writer=None
                for course, index in product(COURSES, range(len(STARTS))):
                    state=initial(sim,course,STARTS[index])
                    outside=(STARTS[index][0], (.23,-.23,.27)[index], (16.,-16.,13.)[index])
                    far=initial(sim,course,outside) if "goruntu-disi" in args.cases else None
                    for label,mode in product(args.cases,MODES):
                        case=CASES[label]
                        result,rows=route_trial(sim,far if case.outside_view else state,course,mode,case)
                        keys=dict(parkur=course,baslangic=index,kosul=label,mod=mode)
                        summaries.append(dict(**keys,**result))
                        for frame in rows:
                            row=dict(**keys,**frame.row())
                            if writer is None:
                                writer=csv.DictWriter(text,fieldnames=row.keys(),lineterminator="\n")
                                writer.writeheader()
                            writer.writerow(row)
                    print(f"{course} başlangıç {index+1}: {len(summaries)} koşu",flush=True)
    write_rows(args.output/"rota_ozet.csv",summaries)


if __name__=="__main__":
    main()
