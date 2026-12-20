"""Üçüncü tur ölçümleri ve değişmeyen kabul ölçütleri."""
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import median

import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"sonuclar/ucuncu"
DOC=ROOT/"belgeler"


def rows(path):
    with (OUT/path).open(newline="") as f:
        return list(csv.DictReader(f))


def take(rs,**query):
    return [r for r in rs if all(r[k]==str(v) for k,v in query.items())]


def total(rs,key):
    return sum(int(r[key]) for r in rs)


def count(rs,key):
    return f"{total(rs,key)}/{len(rs)}"


def main():
    a=rows("denge_ucuncu.csv")
    b=rows("denge_darbe_suz/denge_ucuncu.csv")
    c=rows("kosma_ucuncu.csv")
    h=rows("kosma_hibrit_test.csv")
    i=rows("imu_ucuncu.csv")
    j=rows("imu_birlesim.csv")
    styles=rows("stil_temkinli/stil_ucuncu.csv")
    guarded=rows("stil_korumali/stil_korumali.csv")
    live=json.loads((OUT/"sunum_ucuncu.json").read_text())
    assert len(a)==len(b)==1944 and len(i)==1296 and len(j)==1944
    assert len(styles)==24 and len(guarded)==18 and len(c)==8 and len(h)==4
    assert len(live["sections"])==15 and len(live["arrow"])==4
    old=(DOC/"Ikinci_Kabul_Denetimi.md").read_text()
    baseline=[]
    for line in old.splitlines():
        cols=line.strip("|").split("|")
        if line.startswith("| ") and cols[0].strip().isdigit():
            n,name,first,prior,last,old_proof=map(str.strip,cols)
            baseline.append((n,name,last,old_proof))
    flags=Counter(r[2] for r in baseline)
    assert len(baseline)==44 and flags=={"✅":35,"🟡":7,"❌":2}
    lines=["# Microduck · Üçüncü geliştirme kabulü","",
           "**%63,6 → %79,5 → %79,5 → %79,5 (35/44).** "
           "35 tamam, 7 kısmi ve 2 eksik. Fiziksel kamera ve OMÜ şablonu kapsam dışında. "
           "Adaylar varsayılan kontrol akışına alınmadı.","",
           "## 4 N toparlanma","",
           "Kuvvet 1 s, toparlanma gözlemi 3 s. Gövde merkezine dört yönde kuvvet uygulandı. "
           "Her karşılaştırmada yön başına 54 eşlenmiş doğrulama koşusu var. "
           "İtki adayı kütle merkezi momentum farkından ölçülen zemin temas itkisinin payını çıkarır; "
           "sonra mevcut temasla bir destek ve bir salınım ayağı seçer. Dış kuvvet etiketini aday okumaz. "
           "Darbe süzgeci kısa temas sıçramalarına karşı son beş kontrol adımının ortancasını kullanır.","",
           "| Mod ve küme | Kontrol | Öne | Arkaya | Sağa | Sola | İtmesiz |",
           "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    dirs=("on","arka","sag","sol","yok")
    balance=[]
    for vx,mode in ((0.,"Duruş"),(.15,"Yürüyüş")):
        for data,variant in ((a,"İtki"),(b,"Süzgeçli")):
            for code,label in (("referans","Önceki kontrol"),("momentum","Yeni aday")):
                g=take(data,vx=vx,model=code)
                selected=[take(g,yon=d,N=4. if d!="yok" else 0.) for d in dirs]
                assert all(len(x)==54 for x in selected)
                lines.append(f"| {mode} · {variant} | {label} | {' | '.join(count(x,'toparlandi') for x in selected)} |")
                balance.append((f"{mode}\n{variant} · {label}",[total(x,"toparlandi") for x in selected]))
    lines+=["","| Yürürken yanal gerileme | Model | 2 N sağ | 2 N sol | 3 N sağ | 3 N sol |",
            "| --- | --- | ---: | ---: | ---: | ---: |"]
    for data,label in ((a,"İtki"),(b,"Süzgeçli")):
        for model in ("referans","momentum"):
            q=take(data,vx=.15,model=model)
            cols=[count(take(q,yon=d,N=f),"toparlandi") for f in (2.,3.) for d in ("sag","sol")]
            lines.append(f"| {label} | {model} | {' | '.join(cols)} |")
    lines+=["","İlk adayda itmesiz yürüyüşte de sorun oluştu. 2 ms temas itkisinin kontrol penceresi içinde "
            "toplanmasına rağmen temas değişimindeki artık sıçraması eşik üstüne çıkabiliyor. "
            "Süzgeçli aday yeni başlangıçlarda itmesiz 54/54'e döndü, ancak 2 N ve 3 N'da referansa göre geriledi. "
            "İki adaydan hiçbiri yürürken 4 N kabulüne alınmadı.","",
            "[İtki ham ölçüm ve adaylar](../sonuclar/ucuncu/denge_ucuncu.csv) · "
            "[Süzgeçli ham ölçüm](../sonuclar/ucuncu/denge_darbe_suz/denge_ucuncu.csv) · "
            "[Ayar araması](../sonuclar/ucuncu/denge_checkpoint.json)","",
            "## Koşma","",
            "| Aday | Ayakta | Koşma kabulü | En uzun uçuş | 20 ms ve üzeri uçuş adedi |",
            "| --- | ---: | ---: | ---: | ---: |"]
    for label,data in (("Önceki profil, eşlenmiş",take(c,model="onceki")),
                       ("Uçuş adayı",take(c,model="ucus_adayi")),("Temas tetiklemeli hibrit",h)):
        lines.append(f"| {label} | {count(data,'ayakta')} | {count(data,'kosma')} | "
                     f"{max(float(r['max_ucus_s'])*1000 for r in data):.0f} ms | {total(data,'ucus_ge_20ms')} |")
    lines+=["","500 Hz fizik izlendi. Bir uçuşun 20 ms geçmesi tek başına yeterli değildir. "
            "Üç uçuş, iki destek değişimi, hız, 7 s ayakta kalma ve eğim koşulları korundu. "
            "Hazır ONNX yeniden eğitilmedi. Bu profil aramaları ayrı ve küçük aday kümelerinden oluşuyor.","",
            "[Kalkış ve iniş izi](../sonuclar/ucuncu/kosma_ucus_izi.csv) · "
            "[Hibrit doğrulama](../sonuclar/ucuncu/kosma_hibrit_test.csv)","",
            "## Stiller","",
            "| Görsel seri | Model | Ayakta | Ayak yüksekliği sol / sağ (mm) | "
            "İleri erişim sol / sağ (mm) | Diz sol / sağ (°) | Adım sol / sağ (mm) |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for label,data,names in (("Korumalı subay",guarded,("normal","onceki_aday","korumali")),
                             ("Temkinli mizahi",take(styles,comparison="sener-sen"),
                              ("normal","onceki_aday","yeni_aday"))):
        for name in names:
            sq=take(data,model=name)
            def pair(metric,scale=1):
                return " / ".join(f"{median(float(r[f'{s}_{metric}'])*scale for r in sq if r[f'{s}_{metric}']):.1f}"
                                  for s in ("sol","sag"))
            lines.append(f"| {label} | {name} | {count(sq,'ayakta')} | "
                         f"{pair('yukseklik_mm')} | {pair('uzanma_m',1000)} | "
                         f"{pair('diz_deg')} | {pair('adim_m',1000)} |")
    lines+=["","İlk subay ritim adayı doğrulamada ayakta kalamadı. Temkinli tekrar dört koşudan üçünü tamamladı. "
            "Üçüncü subay adayı, deneysel adım artışını gövde eğimine göre azaltır. "
            "Her iki karşılaştırmanın görsel kabulü açık.","",
            "[Subay videosu](../sonuclar/ucuncu/stil_korumali/subay_korumali.avi) · "
            "[Subay diz izi](../sonuclar/ucuncu/stil_korumali/motor.png) · "
            "[Mizahi video](../sonuclar/ucuncu/stil_temkinli/sener-sen_ritim.avi) · "
            "[Mizahi motor izi](../sonuclar/ucuncu/stil_temkinli/stil_ritim_motor.png)","",
            "## IMU","",
            "Modeller yalnız faz, komut bağlamı, ivmeölçer ve jiroskop geçmişini kullanır. "
            "Yeni özellikler kısa zaman değişimini, artığın enerjisini ve faz etkileşimini ekler. "
            "Birleşim iki sabit model skorunu ayrı seçim kümesinde ağırlıklandırır. "
            "Sonuçlar 250 ms penceresinde. Yanlış alarm sütunu itmesiz koşu düzeyindedir. "
            "Gecikme başarılı erken olaylardan hesaplandı. Bu sonuçlarla aktif kontrolcü entegrasyonu yapılmadı.","",
            "| Kör küme | Algılayıcı | 4 N tespit | Kaçan | İtmesiz yanlış alarm | Gecikme medyanı |",
            "| --- | --- | ---: | ---: | ---: | ---: |"]
    imu=[]
    for label,data,names in (("A",i,("zaman","yenilik")),("B",j,("zaman","yenilik","birlesim"))):
        for name in names:
            matched=take(data,model=name,N=4.)
            nominal=take(data,model=name,N=0.)
            hit=[r for r in matched if r["hit"]=="1"]
            assert len(matched)==288 and len(nominal)==72
            lines.append(f"| {label} | {name} | {len(hit)}/{len(matched)} | {len(matched)-len(hit)} | "
                         f"{count(nominal,'any')} | {1000*median(float(r['delay']) for r in hit):.0f} ms |")
            imu.append((f"{label} · {name}",len(hit),total(nominal,"any")))
    lines+=["","[Faz ve yön içeren küme A](../sonuclar/ucuncu/imu_ucuncu.csv) · "
            "[Yeniden körlenen küme B](../sonuclar/ucuncu/imu_birlesim.csv)","",
            "## Canlı sunum ve lisans","",
            f"Penceresiz **{len(live['sections'])}/15** bölüm. Ok gözlemleri "
            f"{[r['arrow_frames'] for r in live['arrow']]} fizik/kontrol örneğinde doğrulandı. "
            f"Boş model görüntüleyici çıkışı {live['empty_model_renderer']['returncode']}, "
            f"mjpython denemesi {live['mjpython_viewer']['returncode']}. Canlı pencere kabulü ve gözle görülen ok açık. "
            "Playground ve referans üreteci genel lisansı doğrulanamadı.","",
            "[Mac Terminal doğrulaması](Canli_Sunum_Teshisi.md) · "
            "[Lisans ve kaynaklar](06_Lisans.md) · "
            "[Kontrol akışları](Aday_Kontrol_Akisi.md) · "
            "[Kurulum ve tekrar](../SETUP.md) · [Ölçüm grafiği](../sonuclar/ucuncu/kabul_ucuncu.png)","",
            "## 44 kabul ölçütü","",
            "| No | Gereksinim | Önceki durum | Bu tur | Kanıt |",
            "| ---: | --- | :---: | :---: | --- |"]
    notes={
        "16":"Eğim korumalı subay adayı bağımsız 6/6 ayakta. Görsel onay açık.",
        "17":"Yeni mizahi aday temkinli seride 4/4 ayakta. Görsel onay açık.",
        "20":"Hibrit profil tek koşuda 22 ms uçuş üretti. Tam koşma kabulü 0/4.",
        "25":"Mevcut hareketler duruyor. Koşma kabulü açık.",
        "27":"Yeni algılayıcı iki kör kümede tespiti artırdı. Yanlış alarm ve entegrasyon açık.",
        "29":"İtki ve darbe süzgeci adayları ayrı test edildi. Dört yön yürüyüş hedefi açık.",
        "32":"Fizik sırasında dört yön arrow geometrisi doğrulandı. Canlı ekran açık.",
        "39":"MuJoCo/Open Duck Mini v2 Apache 2.0. Diğer dış depoların genel lisansı açık.",
        "44":"15/15 penceresiz bölüm. Mac görünür pencere CoreGraphics hatası nedeniyle açık.",
    }
    for n,name,status,proof in baseline:
        lines.append(f"| {n} | {name} | {status} | {status} | {notes.get(n,proof)} |")
    (DOC/"Ucuncu_Kabul_Denetimi.md").write_text("\n".join(lines)+"\n")
    figure(balance,imu)
    print("35 / 44 = %79,5")


def figure(balance,imu):
    fig,axes=plt.subplots(1,2,figsize=(13,5),gridspec_kw={"width_ratios":[1.5,1]})
    labels=[name for name,_ in balance]
    x=np.arange(len(labels))
    for j,d in enumerate(("Öne","Arkaya","Sağa","Sola")):
        axes[0].bar(x+.19*(j-1.5),[r[j] for _,r in balance],width=.18,label=d)
    axes[0].set_xticks(x,labels,rotation=30,ha="right",fontsize=8)
    axes[0].set(ylabel="Toparlandı / 54",ylim=(0,58))
    axes[0].legend(ncol=2)
    y=np.arange(len(imu))
    axes[1].barh(y,[x[1] for x in imu],color="#238797")
    for yi,(_,hit,fp) in enumerate(imu):
        axes[1].text(hit-4,yi,f"{hit}/288  |  {fp}/72 yanlış alarm",ha="right",va="center",
                     color="white",fontsize=8)
    axes[1].set_yticks(y,[x[0] for x in imu])
    axes[1].invert_yaxis()
    axes[1].set(xlabel="4 N erken algılama",xlim=(0,290))
    fig.tight_layout()
    fig.savefig(OUT/"kabul_ucuncu.png",dpi=145)
    plt.close(fig)


if __name__=="__main__":
    main()
