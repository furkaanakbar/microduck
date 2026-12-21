"""Build the joined training and validation report from recorded evidence."""
import csv
import json
from pathlib import Path
from statistics import median

import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/"sonuclar/egitim"
I=ROOT/"sonuclar/imu-guvenlik"
TASKS=("walk4","balance4","run")


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def sub(rows,**terms):
    return [r for r in rows if all(r[k]==str(v) for k,v in terms.items())]


def score(rows,k):
    return f"{sum(int(r[k]) for r in rows)}/{len(rows)}"


def main():
    recent={}
    choices={}
    history={}
    for task in TASKS:
        history[task]=[json.loads(x) for x in (E/task/"progress.jsonl").read_text().splitlines()]
        recent[task]=history[task][-1]
        choices[task]=json.loads((E/f"{task}-dogrula"/"secim.json").read_text())["chosen"]
        assert (E/task/choices[task]).is_file()
    follow=json.loads((E/"walk4-gated/progress.jsonl").read_text().splitlines()[-1])
    gated_select=json.loads((E/"walk4-gated-dogrula/secim.json").read_text())["chosen"]
    through=[r["step"]/r["elapsed_s"] for r in recent.values()]
    lo,hi=min(through),max(through)
    lines=["# Microduck · Politika eğitimi ve bütünleşik doğrulama","",
           "Üç hedef ve eşik denetimli bir tekrar için MuJoCo ortamında PPO eğitimleri tamamlandı. Hazır ONNX öğretmen olarak sabit tutuldu. "
           "Yeni adaylar varsayılan kontrolcüye alınmadan önce farklı başlangıçlarla ölçüldü. "
           "Sonuçları eğitim ödülünden ayrı değerlendiriyoruz.","",
           "[Eğitim kaynağı, ortam, donanım ve komutlar](Model_Egitimi.md) · "
           "[CPU/JAX/MuJoCo ölçümü](../sonuclar/egitim/ortam.json) · "
           "[Eğitim eğrileri](../sonuclar/egitim/ilerleme.png)","",
           "| Eğitim | Kontrol geçişi | Süre | Ortalama geçiş/sn | Kör test için seçilen checkpoint |",
           "| --- | ---: | ---: | ---: | --- |"]
    for t,r in recent.items():
        lines.append(f"| {t} | {r['step']:,} | {r['elapsed_s']:.1f} s | "
                     f"{r['step']/r['elapsed_s']:.0f} | [{choices[t]}](../sonuclar/egitim/{t}/{choices[t]}) |")
    lines.append(f"| walk4-gated | {follow['step']:,} | {follow['elapsed_s']:.1f} s | "
                 f"{follow['step']/follow['elapsed_s']:.0f} | [{gated_select}](../sonuclar/egitim/walk4-gated/{gated_select}) |")
    lines += ["",
      f"İlk üç çalıştırmanın ölçülen uçtan uca hızları {lo:.0f}–{hi:.0f} kontrol geçişi/s. "
      f"Aynı hız doğrusal sürse 1 milyon geçiş {1e6/hi/3600:.2f}–{1e6/lo/3600:.2f} saat, "
      f"10 milyon {1e7/hi/3600:.1f}–{1e7/lo/3600:.1f} saat. "
      f"Upstream runner’daki 150 milyon geçiş sayısına sadece yerel CPU hattının hızını uygularsak "
      f"{150e6/hi/86400:.1f}–{150e6/lo/86400:.1f} gün çıkar. "
      "Bu değer upstream MJX hızını, aynı genelleme düzeyini veya gerekli eğitim bütçesini ölçmez. "
      "İlk 1.024 adım ve optimizer dosyasından 1.536'ya devam etme kanıtı "
      "[duman çıktısında](../sonuclar/egitim/duman/progress.jsonl).","",
      "## 4 N bağımsız doğrulaması","",
      "1 s itme ve 3 s toparlanma korunuyor. Eğitime ve checkpoint seçimine katılmayan iki tohumda "
      "her yön ve kontrol için 54 eşlenmiş koşu kullanıldı.","",
      "| Eğitim | Hız | Kontrol | İtmesiz | Öne | Arkaya | Sağa | Sola |",
      "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for task in ("walk4","balance4","walk4-gated"):
        data=read(E/f"{task}-dogrula/kor_test.csv")
        for vx in ((0.,.15) if task=="balance4" else (.15,)):
            scoped=sub(data,vx=vx)
            for role in dict.fromkeys(r["model"] for r in scoped):
                group=sub(scoped,model=role)
                buckets=[sub(group,force=0.,yon="yok"),
                         *(sub(group,force=4.,yon=d) for d in ("on","arka","sag","sol"))]
                assert all(len(x)==54 for x in buckets)
                lines.append(f"| {task} | {vx:.2f} m/s | {role} | "
                             + " | ".join(score(x,"toparlandi") for x in buckets)+" |")
    lines+=["","| Eğitim / koşul | 2 N sağ | 2 N sol | 3 N sağ | 3 N sol |",
            "| --- | ---: | ---: | ---: | ---: |"]
    for task in ("walk4","balance4","walk4-gated"):
        data=read(E/f"{task}-dogrula/kor_test.csv")
        for role in ("yon_referans","ppo"):
            scoped=sub(data,vx=.15,model=role)
            buckets=[sub(scoped,force=f,yon=d) for f in (2.,3.) for d in ("sag","sol")]
            lines.append(f"| {task} / {role} | "+" | ".join(score(b,"toparlandi") for b in buckets)+" |")
    lines+=["","İlk yürüyüş ve karma PPO adayları itmesiz yürüyüşte regresyon gösterdi. "
             "Yeni walk4-gated eğitiminde aktörün katkısı, ölçülen gövde eğimi ve hız nominal bölgeden "
             "uzaklaşınca devreye girecek biçimde baştan yeniden eğitildi. Ayrı seçim ve kör tohumları kullanıldı. "
             "[Eşikli PPO ham kabul](../sonuclar/egitim/walk4-gated-dogrula/kor_test.csv)","",
             "[Yürüyüş ham kabul](../sonuclar/egitim/walk4-dogrula/kor_test.csv) · "
             "[Dört yön ham kabul](../sonuclar/egitim/balance4-dogrula/kor_test.csv)","",
             "## Koşma bağımsız doğrulaması","",
             "| Kontrol | Ayakta | Koşma kabulü | Medyan ileri hız | ≥20 ms uçuşların toplamı | En uzun uçuş |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    data=read(E/"run-dogrula/kor_test.csv")
    assert len(data)==8
    for label in ("onnx","ppo"):
        p=sub(data,model=label)
        lines.append(f"| {label} | {score(p,'ayakta')} | {score(p,'kosma')} | "
                     f"{median(float(r['hiz_m_s']) for r in p):.3f} m/s | "
                     f"{sum(int(r['ucus_ge_20ms']) for r in p)} | "
                     f"{max(1000*float(r['max_ucus_s']) for r in p):.0f} ms |")
    lines+=["","Seçilen koşma adayı ayakta kaldı fakat ileri hız ve uçuş üretmedi. "
             "Eğitim ödülünde ayakta kalmak pozitif katkı veriyor ve uçuş kabulü zorunlu bir bölüm sonu şartı "
             "olarak kodlanmadı. Bu nedenle eğitim ödülü tek başına kararlı koşmaya kanıt oluşturmaz.","",
             "[Koşma ham kabul](../sonuclar/egitim/run-dogrula/kor_test.csv)","",
             "## IMU emniyet eşiği","",
             "Adaylar iki yeni test kümesinde karşılaştırıldı. ‘Erken’ 250 ms içinde. "
             "Yanlış alarm itmesiz koşu düzeyinde, gecikme sadece erken algılanan koşuların medyanı.","",
             "| Yöntem | Model | 4 N erken algılama | İtmesiz yanlış alarm | Gecikme |",
             "| --- | --- | ---: | ---: | ---: |"]
    for label,file in (("Koruma kapısı","kor_test.csv"),("Zor negatif kalibrasyonu","kalibre_kor_test.csv")):
        data=read(I/file)
        for name in dict.fromkeys(r["model"] for r in data):
            p=sub(data,model=name,N=4.)
            q=sub(data,model=name,N=0.)
            assert len(p)==384 and len(q)==96
            hits=[float(r["delay"]) for r in p if r["hit"]=="1"]
            lines.append(f"| {label} | {name} | {score(p,'hit')} | {score(q,'any')} | {1000*median(hits):.0f} ms |")
    shadow=read(I/"golge_test.csv")
    assert len(shadow)==50 and all(r["commands_equal"]==r["causal_scores_equal"]=="1" for r in shadow)
    lines+=["","Yeni IMU kararı aktif kontrol akışına geçirilmedi. 50 eşlenmiş fizik koşusunda "
             "çevrim içi skorlar toplu skorlarla eşleşti ve motor hedefleri bit düzeyinde aynı kaldı. "
             "Kapı bir bölümde tek olaya izin veriyor, "
             "sakin pencere dolmadan yeniden kurulmuyor ve bölüm sıfırlamasında geçmişi temizliyor. "
             "[Kapı kör testi](../sonuclar/imu-guvenlik/kor_test.csv) · "
             "[Kalibrasyon kör testi](../sonuclar/imu-guvenlik/kalibre_kor_test.csv) · "
             "[Gölge fizik testi](../sonuclar/imu-guvenlik/golge_test.csv)","",
             "## Stiller, canlı prova ve ortak çalışma","",
             "Mevcut iki kararlı aday korundu ve yeni stil optimizasyonu yapılmadı. "
             "[Subay videosu](../sonuclar/ucuncu/stil_korumali/subay_korumali.gif) · "
             "[Subay motor grafiği](../sonuclar/ucuncu/stil_korumali/motor.png) · "
             "[Mizahi video](../sonuclar/ucuncu/stil_temkinli/sener-sen_ritim.gif) · "
             "[Mizahi motor grafiği](../sonuclar/ucuncu/stil_temkinli/stil_ritim_motor.png)","",
             "Kullanıcı Mac Terminal’de pasif küre penceresini doğruladı. Microduck başlatıcısına aynı pasif akış için "
             "seçmeli prova eklendi. 15 penceresiz bölüm ve mevcut regresyonlar tekrar çalıştı. "
             "Canlı Macro, robot, kuvvet oku ve tam 15 bölüm kullanıcı Terminal provası bekliyor. "
             "[Tek blok canlı prova](Canli_Sunum_Teshisi.md#kullanıcı-testi-ve-microduck-pasif-prova-yolu)","",
             "Eğitim, IMU, sunum ve rapor ayrı dallarda ve çalışma dizinlerinde yürütüldü. "
             "Aktif Moonwalk kodu çalışma kapsamı dışında kaldı."]
    (ROOT/"belgeler/Egitim_Dogrulama_Raporu.md").write_text("\n".join(lines)+"\n")
    fig,ax=plt.subplots(figsize=(9,4.5))
    for task in (*TASKS,"walk4-gated"):
        h=history.get(task) or [json.loads(line) for line in (E/task/"progress.jsonl").read_text().splitlines()]
        k=12
        x=[r["step"] for r in h]
        y=[median(r["reward"] for r in h[max(0,i-k+1):i+1]) for i in range(len(h))]
        ax.plot(x,y,label=task)
    ax.set(xlabel="CPU kontrol geçişi",ylabel="Son 12 rollout medyan eğitim ödülü")
    ax.legend()
    ax.grid(alpha=.25)
    fig.tight_layout()
    fig.savefig(E/"ilerleme.png",dpi=140)
    plt.close(fig)


if __name__=="__main__":
    main()
