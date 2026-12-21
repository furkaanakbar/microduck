"""XML ve ONNX çalışma zamanından doğrulanmış kontrol döngüsü çizimi."""
import argparse
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from kalkma import ROOT, SCENE, RecoveryDuck

ROLES = {"hip_yaw":"Yön ekseninde döndürme", "hip_roll":"Yanal yük aktarımı",
         "hip_pitch":"İleri–geri bacak salınımı", "knee":"Diz bükme / salınım",
         "ankle":"Taban açısı ve temas", "neck_pitch":"Boynu öne–arkaya eğme",
         "head_pitch":"Başı öne–arkaya eğme", "head_yaw":"Başı sağa–sola çevirme",
         "head_roll":"Başı yana eğme"}
FOLDER = ROOT / "belgeler" / "diyagram"


def verify():
    name = ElementTree.parse(SCENE).getroot().find("include").attrib["file"]
    xml = SCENE.with_name(name)
    spec = ElementTree.parse(xml).getroot()
    motors = [(a.attrib["name"],a.attrib["joint"]) for a in spec.findall("actuator/position")]
    sim = RecoveryDuck("orijinal")
    m, d = sim.model, sim.data
    observed = [(m.actuator(i).name,m.joint(int(m.actuator_trnid[i,0])).name) for i in range(m.nu)]
    assert motors == observed and len(motors)==14 and {a.attrib["name"] for a in spec.findall("sensor/*")} >= {
        "gyro","accelerometer","orientation","upvector"}
    obs = sim.mj.get_obs(d,sim.mj.commands)
    action = sim.policy_action(obs)
    assert obs.shape == (101,) and action.shape == (14,)
    assert m.actuator_gainprm[:,0].min() == m.actuator_gainprm[:,0].max()
    assert all(m.actuator_forcelimited)
    return dict(xml=name, xml_sha256=hashlib.sha256(xml.read_bytes()).hexdigest(),
                motorlar=[dict(id=i,ad=motor,eklem=joint,gorev=ROLES[motor.removeprefix("left_").removeprefix("right_")],
                               sinir_rad=m.actuator_ctrlrange[i].tolist(),torque_Nm=m.actuator_forcerange[i].tolist())
                          for i,(motor,joint) in enumerate(motors)],
                gozlem=int(obs.size),eylem=int(action.size),physics_hz=round(1/sim.mj.sim_dt),
                policy_hz=round(1/(sim.mj.sim_dt*sim.mj.decimation)),kp=float(m.actuator_gainprm[0,0]),
                scale=sim.mj.action_scale,hiz_rad_s=sim.mj.max_motor_velocity)


def render(data, dest):
    fig,ax=plt.subplots(figsize=(15,9.15))
    fig.subplots_adjust(0,0,1,1)
    fig.set_facecolor("#f8fafc")
    ax.set(xlim=(0,15),ylim=(0,9.15))
    ax.axis("off")
    navy="#163249"
    teal="#167567"
    slate="#39536f"

    def panel(x,y,w,h,title,lines,color=navy,body_size=10.7):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.025,rounding_size=.11",
                                    edgecolor=color,linewidth=1.1,facecolor="white"))
        ax.text(x+.19,y+h-.19,title,ha="left",va="top",color=color,fontweight="bold",fontsize=12)
        if lines:
            ax.text(x+.19,y+h-.58,"\n".join(lines),ha="left",va="top",color=navy,fontsize=body_size,
                    linespacing=1.32)

    def arrow(points,color=slate):
        if len(points)>2:
            ax.plot(*zip(*points[:-1]),color=color,lw=1.7)
        ax.annotate("",xy=points[-1],xytext=points[-2],arrowprops=dict(
            arrowstyle="-|>",color=color,linewidth=1.7,shrinkA=0,shrinkB=0,mutation_scale=12))

    ax.text(.30,8.79,"Open Duck Mini v2  /  Yürüme kontrol sistemi",fontsize=23,color=navy,
            weight="bold",va="center")
    ax.text(.33,8.41,"Görev seçimi  →  öğrenilmiş karar  →  fiziksel hareket  →  sensör geri beslemesi",
            color=slate,fontsize=11)
    panel(.32,5.72,3.18,2.29,"1  Görev ve durum makinesi",
          ["Hedef ileri / yanal hız, yön", "Yürüme makrosu", "İleri → dur → 180° dön → geri",
           "Geçiş ölçümleri: konum ve yön", "Çıkış: vx, vy, wz + baş komutları"],teal,10.4)
    panel(4.04,5.72,3.60,2.29,f"2  Gözlem · {data['gozlem']} eleman",
          ["6 IMU + 7 komut", "14 eklem açısı + 14 eklem hızı",
           "42 geçmiş eylem + 14 önceki hedef", "2 ayak teması + 2 sin/cos faz", "Hazırlama: 50 Hz"],navy,10.4)
    panel(8.17,6.87,3.12,1.14,"3  Hazır ONNX politikası",
          [f"{data['policy_hz']} Hz  ·  {data['eylem']} sürekli eylem"],navy,10.3)
    panel(8.17,5.07,3.12,1.35,"4  Hedef eklem açıları",
          ["Nominal + 0,25 × eylem", "Hız sınırı: 5,24 rad/s"],navy,10.3)
    panel(4.04,3.36,3.60,1.68,"7  Fizikten alınan ölçümler",
          ["IMU: jiroskop ve ivmeölçer", "Eklem açıları ve hızları",
           "Sol / sağ taban temasları"],teal,10.4)
    panel(4.04,1.20,3.60,1.62,"8  Durum ve hafıza",
          ["Referans döneminden sin/cos faz", "3 eylem geçmişi ve önceki hedef",
           "Makro için x, y ve yönelim"],teal,10.3)
    panel(.32,1.20,3.18,2.29,"Algoritma ve kapalı çevrim",
          ["Üst düzey algoritma görevi", "ve komutu seçer.",
           "ONNX eylemi hesaplar.",
           "Aktüatör, fizik ve ölçümle", "geri besleme çevrimi kapanır."],teal,10.3)
    panel(8.17,.43,6.49,1.03,"6  MuJoCo fizik simülasyonu",
          [f"{data['physics_hz']} Hz (2 ms) · 10 fizik adımı / politika adımı · temas ve dinamik"],teal,10.4)
    panel(8.17,1.96,6.49,2.70,"5  Konum servoları · XML doğrulamalı 14 motor",[],navy)
    ax.text(8.37,4.09,"Eklem konum hatası → STS3215 konum aktüatörü → tork",
            color=slate,fontsize=10.2)
    ax.text(8.37,3.85,"Kp 13,37 N·m/rad   ·   simülasyon tork sınırı ±3,23 N·m",
            color=slate,fontsize=9.3)
    motors = data["motorlar"]
    for i,key in enumerate(("hip_yaw","hip_roll","hip_pitch","knee","ankle")):
        pair = [m for m in motors if m["ad"] in (f"left_{key}",f"right_{key}")]
        ax.text(8.37,3.60-i*.205," / ".join(m["ad"] for m in pair),fontsize=8.1,family="monospace",color=navy)
        ax.text(12.22,3.60-i*.205,ROLES[key],fontsize=8.8,color=navy)
    for i,name in enumerate(("neck_pitch","head_pitch","head_yaw","head_roll")):
        ax.text(8.37,2.51-i*.125,name,fontsize=7.6,family="monospace",color=navy)
        ax.text(12.22,2.51-i*.125,ROLES[name],fontsize=8,color=navy)
    arrow([(3.52,6.85),(4.01,6.85)])
    arrow([(7.67,7.42),(8.15,7.42)])
    arrow([(9.73,6.85),(9.73,6.44)])
    arrow([(9.73,5.05),(9.73,4.68)])
    arrow([(11.4,1.94),(11.4,1.48)])
    arrow([(8.15,.90),(3.77,.90),(3.77,4.17),(4.01,4.17)],teal)
    arrow([(5.32,5.07),(5.32,5.70)],teal)
    arrow([(7.04,2.84),(7.04,3.12),(7.88,3.12),(7.88,5.48),(7.38,5.48),(7.38,5.70)],teal)
    arrow([(5.32,3.34),(5.32,2.84)],teal)
    arrow([(4.01,2.36),(3.56,2.36),(3.56,5.42),(1.86,5.42),(1.86,5.69)],teal)
    fig.savefig(dest/"Microduck_Kontrol_Diyagrami.png",dpi=300,facecolor=fig.get_facecolor())
    fig.savefig(dest/"Microduck_Kontrol_Diyagrami.pdf",facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=FOLDER)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    evidence=verify()
    (args.output/"Aktuator_Dogrulamasi.json").write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+"\n")
    render(evidence,args.output)
