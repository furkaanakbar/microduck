"""Önceki 44 satırın ölçütleriyle akıbet tablosunu üretir."""
import argparse
import csv
from collections import Counter
from pathlib import Path
import re

import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"sonuclar"
DOC=ROOT/"belgeler"
PATTERN=re.compile(r"^\| ([^|]+?) \| (✅|🟡|❌) \|",re.M)
DONE="✅"
PART="🟡"
NO="❌"


def read(file):
    with (OUT/file).open() as f:
        return list(csv.DictReader(f))


def matches(rows, **keys):
    return [r for r in rows if all(r.get(k)==str(v) for k,v in keys.items())]


def count(rows):
    return f"{sum(int(r['toparlandi']) for r in rows)}/{len(rows)}"


def directions(rows):
    return " | ".join(count(matches(rows,yon=d)) for d in ("on","arka","sag","sol"))


def pct(x,n):
    return f"%{100*x/n:.1f}".replace(".",",")


def write_graph(a,b,stand):
    fig,axes=plt.subplots(1,2,figsize=(11,4),sharey=True)
    dirs=("on","arka","sag","sol")
    for vx,ax in zip((0.,.15),axes):
        seq=[("Orijinal",matches(a,vx=vx,kontrol="baz")),
             ("Önceki artık",matches(b,vx=vx,kontrol="onceki",kuvvet_N=4.)),
             ("Yöne duyarlı",matches(b,vx=vx,kontrol="yone_duyarli",kuvvet_N=4.))]
        if vx==0.:
            seq.append(("Yeni duruş",matches(stand,kontrol="durus_adaptif",kuvvet_N=4.)))
        x=np.arange(4)
        width=.82/len(seq)
        for i,(label,rows) in enumerate(seq):
            counts=[sum(int(r["toparlandi"]) for r in matches(rows,yon=d)) for d in dirs]
            bars=ax.bar(x+(i-(len(seq)-1)/2)*width,counts,width=.9*width,label=label)
            ax.bar_label(bars,padding=2,fontsize=8)
        ax.set_xticks(x,("Öne","Arkaya","Sağa","Sola"))
        ax.set_ylim(0,60)
        ax.set_title("Sıfır hız" if vx==0 else "Yürüyüş")
        ax.axhline(49,color="#a02c2c",ls="--",alpha=.75)
        ax.grid(axis="y",alpha=.2)
    axes[0].set_ylabel("Toparlanan / 54")
    for ax in axes:
        ax.legend(fontsize=7,loc="upper left")
    fig.suptitle("4 N · 1 saniye · ayrılmış başlangıç koşulları")
    fig.tight_layout()
    fig.savefig(OUT/"toparlanma_karsilastirma.png",dpi=140)
    plt.close(fig)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--github-dogrulandi",action="store_true")
    args=p.parse_args()
    initial=PATTERN.findall((DOC/"Baslangic_Denetimi.md").read_text())[:44]
    assert len(initial)==44 and Counter(v for _,v in initial)=={DONE:28,PART:14,NO:2}
    walk=read("hareket_test.csv")
    push=read("toparlanma_test.csv")
    mirror=read("ayna_test.csv")
    contact=read("temas_toparlanma.csv")
    lateral=read("yon_toparlanma.csv")
    guard=read("yon_3N_gerileme.csv")
    stand=read("durus_toparlanma.csv")
    routes=read("parkur_ozet.csv")
    clean=matches(lateral,vx=.15,kontrol="yone_duyarli",kuvvet_N=0.)
    candidate=matches(lateral,kontrol="yone_duyarli",kuvvet_N=4.)
    assert all(len(matches(candidate,vx=vx,yon=d))==54
               for vx in (0.,.15) for d in ("sag","sol","on","arka"))
    assert len(routes)==54 and len(walk)==36
    new={
        12:DONE,24:DONE,28:DONE,34:DONE,37:DONE,40:DONE,
        43:DONE if args.github_dogrulandi else PART,
    }
    evidence=[
        "Yürü–dur–dön–geri makrosu 7 cm ile bitti.",
        "ONNX, faz ve sınırlı oransal yaw ayrı katmanlarda doğrulandı.",
        "Makro, hareket politikası ve konum aktüatör döngüsü ayrı belgelerde.",
        "Hazır model korundu. Deneysel artıklar ayrı; modelin eğitim checkpoint kaynağı bilinmiyor.",
        "14 motor, XML eklemleri, motor yönleri ve faza göre ölçüm.",
        "stil_motor_faz.png ve zaman izleri yeniden üretildi.",
        "0,54 s referans, temas/gösterim ve motor fazı belgeleri mevcut.",
        "50 Hz politika, 500 Hz fizik ve sensör geri beslemesi doğrulandı.",
        "Mermaid blok diyagramı hazır.",
        "Ham ve kalibre IMU ayrıldı, iki giriş regresyonla doğrulandı.",
        "Motor isimleri ve aday geri besleme düğümleri belgeli.",
        "6 senaryo × 5 başlangıç. Ölçülen ve hedef açı RMS karşılaştırması.",
        "Başlangıç denetiminde 300 koşu raporlandı. 30 faz eşlemeli yeni koşunun ham verisi mevcut.",
        "Önceki düşme zarfı ve yeni konum/eğim izleri korundu.",
        "Fizik açık normal yürüyüş 4/4 ve makro provası.",
        "4/4 ayakta. Daha düz diz deneyi ileri uzanma ve taban yüksekliğini azalttı. İnsan referansı kabulü açık.",
        "4/4 ayakta. Baş ve ayak hareketleri ayrık; dış görsel referans doğrulanmadı.",
        "0,10 m/s komut, dört ayrı deney. Ayrı öğrenilmiş model yok.",
        "Tempo 1,40 ile dört ayrı normal yürüyüş, dört ayakta.",
        "Ayrı aktüatör itişi kısa uçuş üretti. Son doğrulama 0/4 ayakta.",
        "Sol/sağ dönüş ve 180 derece makro doğrulandı.",
        "Gözlenen düşük ileri hız ile durma 4/4 ayakta.",
        "Faz/hız ayarı ile stil artık hedefleri ayrıldı.",
        "Aynı ayak basış fazına hizalanan 14 motorun hedef ve ölçüm izi.",
        "Koşma doğrulanmadı. Kalan yedi ana hareket fizik açıkken koşuldu.",
        "Kalibrasyon politikaya veriliyor, ham ivme aynı kalıyor.",
        "Model tabanlı ve IMU girdili algılama sınandı. IMU-only yanlış tetikleme deneyi açık.",
        "Deneysel aktif aday çalıştırılabiliyor. Ayrı seçenek olarak itme demosuna bağlandı.",
        "Yürürken sağa ve sola %90 kabulü geçilmedi. Ayakta kalma ayrı sayıldı.",
        "4 N, 1 s, gövde kütle merkezi; fiilen uygulanan süre sütunu.",
        "Dört eksen, iki hız ve ayrılmış başlangıç kümeleri.",
        "Dört yön için MjvScene oku birim testte doğrulandı; canlı ekran açılamadı.",
        "Önceki ön/son IMU izi korundu, yeni eşlenmiş doğru ham veri eklendi.",
        "İlk sürekli kabul penceresinin tamamlanma zamanı ve düşme eşiği kayıtlı.",
        "Eğitim, seçim ve holdout tohumları kodda; aynı tohumlar adaylar arasında eşleştirildi.",
        "Konum ve sentetik görüntü yolları ayrı doğrulandı.",
        "Gerçek ve sanal kameradan bağımsız konum modu, 27/27.",
        "MuJoCo resmî Apache 2.0 dosyası doğrulandı.",
        "Model/katsayı hash'i ve revision kayıtlı; iki dış deponun genel lisansı doğrulanmadı.",
        "Stil parametreleri, frekans, ayak fazı, adım ve açı karşılaştırmaları belgeli.",
        "Makro, kontrol ve itme akışı Mermaid ile belgeli.",
        "Faz grafiği, çevre ısı haritası, IMU/parkur grafiği ve deney tabloları.",
        ("Geliştirme dalı GitHub'a gönderildi. Ayrı uzak klonda regressions ve başlatıcı çalıştı."
         if args.github_dogrulandi else "Kod ve çalıştırma tarifi hazır. Uzak klon doğrulaması henüz kayıtlı değil."),
        "Tek giriş tüm senaryoları penceresiz koştu. Mac canlı pencere CG bağlantısı yüzünden doğrulanmadı.",
    ]
    assert len(evidence)==44
    parts=[(1,7),(8,14),(15,25),(26,35),(36,44)]
    labels=("Makro","Kontrol","Yürüyüş ve koşma","IMU ve 4 N","Ek gereksinimler")
    old=28
    total=sum(new.get(i,s)==DONE for i,(_,s) in enumerate(initial,1))
    lines=["# Microduck · Geliştirme ve nihai kabul denetimi","",
           f"Katı tamamlanma puanı {pct(old,44)} → **{pct(total,44)} ({total}/44)**. "
           "Her satır eşit ağırlıklıdır. Kısmi durumlara tamamlama puanı verilmez. "
           "Fiziksel kamera ve OMÜ şablonu kapsam dışı.","",
           "4 N iki yönlü yürüyüş kabulü ve gerçek koşma açık. "
           "Adaylar hazır ONNX'i değiştirmedi. GitHub ana dalına deneysel kontrol alınmadı.","",
           "## Bölüm karşılaştırması","",
           "| Bölüm | Önce | Sonra |","| --- | ---: | ---: |"]
    for g,(a,b) in zip(labels,parts):
        entries=list(enumerate(initial[a-1:b],a))
        before=sum(s==DONE for _,(_,s) in entries)
        after=sum(new.get(i,s)==DONE for i,(_,s) in entries)
        lines.append(f"| {g} | {before}/{len(entries)} | {after}/{len(entries)} |")
    lines.extend(["","## 44 gereksinim","",
                  "| No | Gereksinim | Önce | Sonra | Test veya kanıt |",
                  "| ---: | --- | :---: | :---: | --- |"])
    for i,(name,s) in enumerate(initial,1):
        lines.append(f"| {i} | {name} | {s} | {new.get(i,s)} | {evidence[i-1]} |")
    lines.extend(["","## 4 N ve gerileme kontrolleri","",
        "Hücreler toparlanan/toplam. Kuvvet yönü uygulama vektörüdür. Her satır 54 koşu/yön. "
        "İlk üç deney kümesi ile yön-duyarlı deney ayrı kör tohumlarla yapıldı. "
        "Kıyas için önceki artık aynı kör tohumlarda tekrar çalıştırıldı.","",
        "| Hız | Kontrol | Öne | Arkaya | Sağa | Sola |",
        "| --- | --- | ---: | ---: | ---: | ---: |"])
    for vx,h in ((0.,"Duruş"),(.15,"Yürüyüş")):
        for label,z in (
            ("Orijinal",matches(push,vx=vx,kontrol="baz",kuvvet_N=4.)),
            ("Önceki artık",matches(push,vx=vx,kontrol="onceki",kuvvet_N=4.)),
            ("Yakalama noktası yaklaşımı",matches(push,vx=vx,kontrol="capture",kuvvet_N=4.)),
            ("Temas torku",matches(contact,vx=vx,kuvvet_N=4.)),
            ("Aynalı ONNX",matches(mirror,vx=vx,ayna=1.)),
            ("Yön eğitimi · aynı tohumda önceki",matches(lateral,vx=vx,kontrol="onceki",kuvvet_N=4.)),
            ("Yön eğitimi · yeni",matches(lateral,vx=vx,kontrol="yone_duyarli",kuvvet_N=4.)),
        ):
            lines.append(f"| {h} | {label} | {directions(z)} |")
    lines.append(f"| Duruş | Ayak açıklığı ve açı geri beslemesi | {directions(matches(stand,kontrol='durus_adaptif',kuvvet_N=4.))} |")
    lines.extend(["","Yeni duruş kontrolcüsünde medyanlar:"])
    for d,label in (("sag","Sağa"),("sol","Sola")):
        group=matches(stand,kontrol="durus_adaptif",kuvvet_N=4.,yon=d)
        t,angle,disp=[np.median([float(r[k]) for r in group if r[k]])
                      for k in ("toparlanma_s","egim_tepe_deg","yanal_tepe_m")]
        lines.append(f"- {label} itmede kararlılık penceresi {t:.2f} s, tepe eğim {angle:.2f}°, "
                     f"tepe yanal sapma {100*disp:.2f} cm.")
    lines.extend(["","Aynalı ONNX duruşta başarı tarafını ters çevirdi. Bu müdahale, yön farkının "
                  "sabit geometriden tek başına çıkmadığını ve hazır politika ile oluşturduğu "
                  "başlangıç duruşunun etkili olduğunu gösteriyor. Motor başına tekil neden belirlenmedi.",
                  "",
                  f"Yöne duyarlı aday itmesiz yürüyüşte {count(clean)}. Yürüyüşte 2 N sağı "
                  f"{count(matches(lateral,vx=.15,kontrol='yone_duyarli',kuvvet_N=2.,yon='sag'))}, solu "
                  f"{count(matches(lateral,vx=.15,kontrol='yone_duyarli',kuvvet_N=2.,yon='sol'))}.",
                  "",
                  "| 3 N | Yön | Aynı tohumlarda önceki | Yeni |",
                  "| --- | --- | ---: | ---: |"])
    for vx in (0.,.15):
        for d in ("sag","sol"):
            o,n=[count(matches(guard,vx=vx,kontrol=k,yon=d)) for k in ("onceki","yone_duyarli")]
            lines.append(f"| {'Yürüyüş' if vx else 'Duruş'} | {d} | {o} | {n} |")
    lines.extend(["","Yöne duyarlı aday yürürken sağa 3 N gerileme kontrolünü geçemedi. "
                  "Yanal 4 N duruş adayı aynı bekleme örneklerinde açı geri beslemesini sınadı ve "
                  "yürüyüş kontrolüne uygulanmadı.","","[Toparlanma grafiği](../sonuclar/toparlanma_karsilastirma.png) · "
                  "[Eşlenmiş ham IMU, eğim ve sapma](../sonuclar/eslesmis_imu_profili.csv) · "
                  "[Yön deneyinin tüm satırları](../sonuclar/yon_toparlanma.csv)","",
                  "## Yürüyüş, koşma ve parkur","",
                  "| Hareket | Ayakta | Medyan gerçekleşen ileri hız (m/s) | En uzun uçuş (ms) |",
                  "| --- | ---: | ---: | ---: |"])
    for name in dict.fromkeys(r["stil"] for r in walk):
        z=matches(walk,stil=name)
        lines.append(f"| {name} | {sum(int(r['ayakta']) for r in z)}/{len(z)} | "
                     f"{np.median([float(r['hiz_m_s']) for r in z]):.3f} | "
                     f"{1000*max(float(r['max_ucus_s']) for r in z):.0f} |")
    lines.extend(["","Koşma taramasında 18 aktüatör profili denendi. Seçilen dört doğrulama koşusu "
                  "kararlı ve tekrarlanan uçuş ölçütünü geçmedi. Maksimum gözlenen tork 3,23 Nm. "
                  "Uzanma prototipi diz açısını küçülttü ve önceki yüksek adımın erişim/yükseklik "
                  "ölçümlerini geriletti. Bu nedenle eski subay varyantı ana stil seçeneğinde kaldı.","",
                  "| Parkur | Yöntem | Geçti / toplam | Ortalama RMS sapma (cm) |",
                  "| --- | --- | ---: | ---: |"])
    for course in ("duz","egik","viraj"):
        for mode in ("goruntu","konum"):
            z=matches(routes,parkur=course,mod=mode)
            lines.append(f"| {course} | {mode} | {sum(int(r['gecti']) for r in z)}/{len(z)} | "
                         f"{np.mean([float(r['rmse_cm']) for r in z]):.2f} |")
    lines.extend(["","## Değişiklik ve teslim","",
                  "- duck_sim.py ham IMU koruması ve dans motor artıklarını uygular. moonwalk.py penceresiz doğrulama sunar.",
                  "- deneyler/ altında dört yönlü itme, temas torku, aynalama, yöne duyarlı arama, duruş araması, stil ve koşma profilleri, çevre motoru, parkur, grafik ve regresyon çalıştırıcıları yer alır.",
                  "- sunum.py ve Microduck_Sunum.command ortak sunum girişidir. Altı otomatik regresyon ve 15 aşamalı penceresiz sunum tamamlandı.",
                  "- Model ve temel hareket kodları korunarak uzak main'den bir geliştirme dalı ayrıldı. Çalışma sırasında gelen 1dc8b56 ekip değişikliği normal Git merge ile birleştirildi. Robot Shuffle seçmeli gösterime eklendi ve penceresiz çalıştı. Force push kullanılmadı.",
                  "- Canlı GUI sonucu doğrulanmadı. mjpython dönüşü -6; bağımsız Renderer deneyi invalid CoreGraphics connection. Yerel Terminal otomasyonuna erişim kapalı.",
                  "- Dört ana hedefi kapatmak için yürürken 4 N kabulü, kararlı koşma ve stillerin hedef referans doğrulaması açık. Öğrenilen adaylar deney parametresi olarak tutuldu.",
                  "",
                  "[Kurulum](Calistirma.md) · [Algoritmalar ve diyagramlar](Kontrol_ve_Algoritmalar.md) · [Lisans](06_Lisans.md)",""])
    (DOC/"Kabul_Denetimi.md").write_text("\n".join(lines))
    write_graph(push,lateral,stand)
    print(total,"/ 44",pct(total,44))


if __name__=="__main__":
    main()
